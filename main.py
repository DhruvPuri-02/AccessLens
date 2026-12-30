"""Program: AccessLens
Topic: Identity governance
Approach: PostgreSQL policy views and transactional lifecycle changes behind FastAPI.
"""

import csv
import io
import os
import secrets
from contextlib import asynccontextmanager, contextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field

import anomaly
import reporting
from audit_report import incident_report, render
from identity import MODE, actor, install, subject


def connect():
    options = {}
    if os.getenv("DEPLOYMENT", "local") != "local":
        password = (
            Path(os.environ["DB_PASSWORD_FILE"]).read_text(encoding="utf8").strip()
        )
        if not password:
            raise RuntimeError("Empty database secret")
        options["password"] = password
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, **options)


def migrate():
    with connect() as c:
        c.execute("SELECT pg_advisory_xact_lock(8851)")
        c.execute(Path("schema.sql").read_text(encoding="utf8"))
        if not c.execute("select 1 from employees limit 1").fetchone():
            c.execute(Path("seed.sql").read_text(encoding="utf8"))
        c.execute(Path("workflow.sql").read_text(encoding="utf8"))
        c.execute(Path("monitoring.sql").read_text(encoding="utf8"))
        c.execute(Path("anomaly.sql").read_text(encoding="utf8"))
        c.execute(Path("register.sql").read_text(encoding="utf8"))
        c.execute(Path("compliance.sql").read_text(encoding="utf8"))
        c.execute(Path("hardening.sql").read_text(encoding="utf8"))
        c.execute(Path("insights.sql").read_text(encoding="utf8"))
        c.execute("select reconcile_cases()")


@asynccontextmanager
async def lifespan(app):
    if os.getenv("DEPLOYMENT", "local") == "local":
        migrate()
    else:
        with connect() as c:
            check = c.execute("""SELECT current_user='lens_runtime' AND NOT rolsuper
              AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolbypassrls
              AND NOT pg_has_role(current_user,'lens_app','MEMBER')
              AND NOT has_schema_privilege('public','CREATE')
              AND NOT has_table_privilege('events','DELETE') AS ok
              FROM pg_roles WHERE rolname=current_user""").fetchone()
            if not check or not check["ok"]:
                raise RuntimeError("Hosted web requires restricted lens_runtime")
            c.execute("SELECT principal FROM incident_owners LIMIT 0")
    yield


api = FastAPI(
    lifespan=lifespan, openapi_url="/openapi.json" if MODE == "demo" else None
)
install(api, lambda: connect())


@api.get("/health/live")
def live():
    return {"status": "alive"}


@api.get("/health/ready")
def ready():
    try:
        with connect() as c:
            c.execute("select 1 from employees limit 1")
    except psycopg.Error as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ready"}


restricted = {"manager", "director", "security", "analyst"}


def lock(c):
    c.execute("SELECT pg_advisory_xact_lock(8851)")
    # The view already excludes expired grants. Release the unique slot on the next write.
    c.execute("""WITH ended AS (
 UPDATE grants SET revoked=expires WHERE revoked IS NULL AND expires<=now()
 RETURNING gid,employee,expires)
 INSERT INTO events(actor,action,employee,details)
 SELECT 'system','Expired',employee,'Grant #'||gid||' ended at '||expires FROM ended""")


def event(c, user, action, eid, note):
    c.execute(
        "insert into events(actor,action,employee,details,principal) values(%s,%s,%s,%s,%s)",
        (user, action, eid, note, subject.get()),
    )


class Reason(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    reason: str = Field(min_length=8, max_length=200)


class Request(Reason):
    employee: int
    app: str
    privilege: str
    minutes: int = Field(ge=1, le=43200)


def check(c, x):
    e = c.execute(
        "select * from reporting where id=%s and active", (x.employee,)
    ).fetchone()
    if not e:
        raise HTTPException(409, "Employee is inactive or missing")
    if x.privilege == "Admin":
        if x.app != "Repository" or e["job"] != "Developer" or x.minutes > 60:
            raise HTTPException(
                409,
                "Repository elevation is limited to developers for at most 60 minutes",
            )
    elif not c.execute(
        "select 1 from policy where job=%s and app=%s and privilege=%s",
        (e["job"], x.app, x.privilege),
    ).fetchone():
        raise HTTPException(409, "Access is outside this role")
    for g in c.execute(
        "select privilege from exposure where id=%s and app=%s", (x.employee, x.app)
    ):
        if g["privilege"] == x.privilege:
            raise HTTPException(409, "Access already exists")
        if x.app == "Payments" and {g["privilege"], x.privilege} == {
            "Create",
            "Approve",
        }:
            raise HTTPException(409, "Conflicting payment duties")
    return e


@api.post("/api/requests")
def request_access(x: Request, user: Annotated[str, Depends(actor)]):
    if user != "admin":
        raise HTTPException(403, "Only the delegated requester can submit")
    with iam_write() as c:
        e = check(c, x)
        r = c.execute(
            """insert into tickets(employee,requested_by,job,supervisor,app,privilege,minutes,reason)
  values(%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing returning rid""",
            (
                x.employee,
                user,
                e["job"],
                e["supervisor"],
                x.app,
                x.privilege,
                x.minutes,
                x.reason,
            ),
        ).fetchone()
        if not r:
            raise HTTPException(409, "A request is already pending")
        c.execute(
            "INSERT INTO ticket_actors VALUES (%s,'request',%s)",
            (r["rid"], subject.get()),
        )
        event(
            c,
            user,
            "Requested",
            x.employee,
            f"R{r['rid']} · {x.app} {x.privilege} · {x.minutes} min · {x.reason}",
        )
        return r


@api.post("/api/requests/{rid}/{action}")
def decide(
    rid: int,
    action: Literal["Approve", "Deny", "Cancel"],
    x: Reason,
    user: Annotated[str, Depends(actor)],
):
    with iam_write() as c:
        t = c.execute("select * from tickets where rid=%s", (rid,)).fetchone()
        if not t or t["stage"] not in ("Manager", "Security"):
            raise HTTPException(409, "Request is no longer pending")
        first = t["stage"] == "Manager"
        approver = t["supervisor"] if first else "security"
        eid = t["employee"]
        actors = {
            r["step"]: r["principal"]
            for r in c.execute(
                "SELECT step,principal FROM ticket_actors WHERE rid=%s", (rid,)
            )
        }
        if action == "Cancel":
            if (
                user != t["requested_by"]
                or actors.get("request", subject.get()) != subject.get()
            ):
                raise HTTPException(403, "Requester only")
            stage = "Cancelled"
        else:
            if user != approver or user == t["requested_by"]:
                raise HTTPException(403, "Assigned approver only")
            if "request" not in actors or (not first and "team" not in actors):
                raise HTTPException(
                    409, "Legacy request. Cancel and submit a fresh request."
                )
            if subject.get() in actors.values():
                raise HTTPException(403, "A different operator must decide this step")
            c.execute(
                "INSERT INTO ticket_actors VALUES (%s,%s,%s)",
                (rid, "team" if first else "security", subject.get()),
            )
            if first:
                c.execute(
                    "update tickets set manager_note=%s,manager_at=now() where rid=%s",
                    (x.reason, rid),
                )
            else:
                c.execute(
                    "update tickets set security_note=%s,security_at=now() where rid=%s",
                    (x.reason, rid),
                )
            stage = "Denied"
            if action == "Approve":
                e = check(c, Request(**{k: t[k] for k in Request.model_fields}))
                if (e["job"], e["supervisor"]) != (t["job"], t["supervisor"]):
                    raise HTTPException(409, "Employment changed")
                if first and t["privilege"] == "Admin":
                    stage = "Security"
                else:
                    stage = "Approved"
                    gid = c.execute(
                        """insert into grants(employee,app,privilege,last_used,expires)
     values(%s,%s,%s,current_date,now()+%s*interval '1 minute') returning gid""",
                        (eid, t["app"], t["privilege"], t["minutes"]),
                    ).fetchone()["gid"]
                    c.execute("update tickets set gid=%s where rid=%s", (gid, rid))
        c.execute("update tickets set stage=%s where rid=%s", (stage, rid))
        event(c, user, action, eid, f"R{rid} · {stage} · {x.reason}")
        return {"stage": stage}


@api.post("/api/grants/{gid}/revoke")
def emergency(gid: int, x: Reason, user: Annotated[str, Depends(actor)]):
    if user != "admin":
        raise HTTPException(403)
    with iam_write() as c:
        g = c.execute(
            "update grants set revoked=now() where gid=%s and revoked is null returning employee,app,privilege",
            (gid,),
        ).fetchone()
        if not g:
            raise HTTPException(409, "Grant already closed")
        event(
            c,
            user,
            "Withdraw",
            g["employee"],
            f"Grant #{gid} · {g['app']} {g['privilege']} · {x.reason}",
        )
        return {"gid": gid}


@api.post("/api/accounts/{login}/disable")
def disable(login: str, x: Reason, user: Annotated[str, Depends(actor)]):
    if user != "admin":
        raise HTTPException(403)
    with iam_write() as c:
        r = c.execute(
            "select * from reconciliation where login=%s and status in ('Orphan','Departed')",
            (login,),
        ).fetchone()
        if not r:
            raise HTTPException(409, "No open exception")
        c.execute(
            "update external_accounts set disabled=now() where login=%s", (login,)
        )
        event(
            c,
            user,
            "Disable",
            r["hr_id"] if r["name"] else None,
            f"{login} · {r['app']} · {r['status']} · {x.reason}",
        )
        return {"login": login}


@contextmanager
def iam_write():
    with connect() as c:
        lock(c)
        yield c
        c.execute("select monitor_grants()")
        c.execute("select reconcile_cases()")


class Assessment(Reason):
    title: str = Field(default="", max_length=130)
    owner: str = Field(min_length=2, max_length=70)
    due: date
    il: int = Field(ge=1, le=5)
    ii: int = Field(ge=1, le=5)
    rl: int = Field(ge=1, le=5)
    ri: int = Field(ge=1, le=5)
    treatment: Literal["Mitigate", "Avoid", "Transfer", "Accept"]
    plan: str = Field(min_length=8, max_length=500)
    version: int = 0


class Outcome(Reason):
    version: int
    action: Literal["Accept", "Return", "Close"]
    until: date | None = None


def current_case(c, cid, version):
    row = c.execute("select * from register where cid=%s", (cid,)).fetchone()
    if not row or row["version"] != version:
        raise HTTPException(409, "The case changed. Refresh before continuing.")
    return row


def record(c, cid, user, action, reason):
    row = c.execute(
        "select employee,version from cases where cid=%s", (cid,)
    ).fetchone()
    event(c, user, "Risk " + action, row["employee"], f"G{cid} · {reason}")
    return {"cid": cid, "version": row["version"]}


@api.post("/api/risks/{cid}")
def assess(cid: int, x: Assessment, user: Annotated[str, Depends(actor)]):
    if user != "admin":
        raise HTTPException(403, "Risk coordinator only")
    with connect() as c:
        lock(c)
        c.execute("select reconcile_cases()")
        today = c.execute("select current_date d").fetchone()["d"]
        if x.rl * x.ri > x.il * x.ii:
            raise HTTPException(
                422, "Residual score cannot exceed inherent score in this model."
            )
        phase = "Pending acceptance" if x.treatment == "Accept" else "In treatment"
        values = (
            x.owner,
            x.due,
            x.il,
            x.ii,
            x.rl,
            x.ri,
            x.treatment,
            x.plan,
            phase,
            user,
            x.reason,
        )
        if cid == 0:
            if len(x.title) < 5:
                raise HTTPException(422, "Enter a descriptive risk title.")
            if x.due < today:
                raise HTTPException(422, "Choose today or a future deadline.")
            cid = c.execute(
                """insert into cases(title,code,owner,due,il,ii,rl,ri,treatment,plan,phase,actor,note)
            values(%s,'Manual',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning cid""",
                (x.title, *values),
            ).fetchone()["cid"]
        else:
            r = current_case(c, cid, x.version)
            if r["phase"] in ("Closed", "Verify"):
                raise HTTPException(409, "Review the source status first.")
            if x.due < today and x.due != r["due"]:
                raise HTTPException(422, "Choose today or a future deadline.")
            c.execute(
                """update cases set owner=%s,due=%s,il=%s,ii=%s,rl=%s,ri=%s,treatment=%s,plan=%s,
            phase=%s,actor=%s,note=%s,version=version+1,until_date=null where cid=%s""",
                (*values, cid),
            )
        return record(c, cid, user, phase, x.reason)


@api.post("/api/risks/{cid}/decision")
def decision(cid: int, x: Outcome, user: Annotated[str, Depends(actor)]):
    if user != "reviewer":
        raise HTTPException(403, "Independent reviewer required")
    with connect() as c:
        lock(c)
        c.execute("select reconcile_cases()")
        r = current_case(c, cid, x.version)
        phase = r["phase"]
        until = None
        if x.action == "Close":
            if not (
                phase == "Verify" or (r["code"] == "Manual" and phase == "In treatment")
            ):
                raise HTTPException(
                    409,
                    "Resolve the source finding or complete manual treatment first.",
                )
            phase = "Closed"
        elif phase != "Pending acceptance":
            raise HTTPException(409, "No acceptance request is pending")
        elif x.action == "Return":
            phase = "Open"
        else:
            today = c.execute("select current_date d").fetchone()["d"]
            if not x.until or not 1 <= (x.until - today).days <= 90:
                raise HTTPException(422, "Acceptance must end in 1 to 90 days.")
            until = x.until
            phase = "Accepted"
        c.execute(
            """update cases set phase=%s,until_date=%s,actor=%s,note=%s,version=version+1 where cid=%s""",
            (phase, until, user, x.reason, cid),
        )
        return record(c, cid, user, phase, x.reason)


class Capture(Reason):
    reference: str = Field(min_length=3, max_length=150)


class Rating(Reason):
    verdict: Literal["Effective", "Partial", "Ineffective"]
    cid: int | None = None
    owner: str = Field(default="", max_length=80)
    due: date | None = None
    plan: str = Field(default="", max_length=400)


class Followup(Reason):
    revision: int
    action: Literal["Submit", "Return", "Close"]


def audit_lock(c):
    c.execute("SELECT pg_advisory_xact_lock(8851)")
    c.execute("select reconcile_cases()")


@api.post("/api/audit/capture/{code}")
def collect(code: str, x: Capture, user: Annotated[str, Depends(actor)]):
    if user != "admin":
        raise HTTPException(403, "Evidence collector required")
    with connect() as c:
        audit_lock(c)
        row = c.execute(
            """insert into audit_evidence(code,collector,reference,notes,sample)
          select code,%s,%s,%s,to_jsonb(s) from control_scope s where code=%s returning eid""",
            (user, x.reference, x.reason, code),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Unknown control")
        c.execute(
            "INSERT INTO evidence_actors VALUES (%s,%s)", (row["eid"], subject.get())
        )
        event(c, user, "Evidence", None, f"{code} · E{row['eid']} · {x.reference}")
        return row


@api.post("/api/audit/review/{eid}")
def rate(eid: int, x: Rating, user: Annotated[str, Depends(actor)]):
    if user != "reviewer":
        raise HTTPException(403, "Independent reviewer required")
    with connect() as c:
        audit_lock(c)
        s = c.execute(
            "select *,current_date as today from compliance where eid=%s", (eid,)
        ).fetchone()
        if not s or s["readiness"] != "Awaiting review":
            raise HTTPException(
                409,
                "Use the latest unreviewed snapshot with a nonempty, unchanged population.",
            )
        collector = c.execute(
            "SELECT principal FROM evidence_actors WHERE eid=%s", (eid,)
        ).fetchone()
        if not collector:
            raise HTTPException(409, "Recapture legacy evidence before reviewing")
        if collector["principal"] == subject.get():
            raise HTTPException(403, "Collector cannot assess their own evidence")
        fid = None
        if x.verdict == "Effective":
            if s["exceptions"] or s["open_findings"]:
                raise HTTPException(409, "Clear exceptions and close findings first.")
        else:
            if not any(k["cid"] == x.cid for k in s["affected"]):
                raise HTTPException(422, "Choose a live exception in this sample.")
            if not x.due or x.due < s["today"] or len(x.owner) < 2 or len(x.plan) < 8:
                raise HTTPException(
                    422, "Supply an owner, current or future deadline and action plan."
                )
            f = c.execute(
                """insert into findings(eid,cid,owner,due,corrective_action)
               values(%s,%s,%s,%s,%s) on conflict do nothing returning fid""",
                (eid, x.cid, x.owner, x.due, x.plan),
            ).fetchone()
            if not f:
                raise HTTPException(409, "This case already has an open finding.")
            fid = f["fid"]
            c.execute(
                "insert into audit_steps(fid,actor,action,note) values(%s,%s,'Open',%s)",
                (fid, user, x.plan),
            )
        c.execute(
            "update audit_evidence set verdict=%s,reviewer=%s,rationale=%s,reviewed=now() where eid=%s",
            (x.verdict, user, x.reason, eid),
        )
        event(
            c,
            user,
            "Assessment",
            None,
            f"{s['code']} · E{eid} · {x.verdict} · {x.reason}",
        )
        return {"eid": eid, "fid": fid}


@api.post("/api/audit/findings/{fid}")
def followup(fid: int, x: Followup, user: Annotated[str, Depends(actor)]):
    submit = x.action == "Submit"
    if user != ("admin" if submit else "reviewer"):
        raise HTTPException(403, "Wrong role for this step")
    with connect() as c:
        audit_lock(c)
        f = c.execute("select * from audit_findings where fid=%s", (fid,)).fetchone()
        if (
            not f
            or f["revision"] != x.revision
            or f["progress"] != ("Open" if submit else "Submitted")
        ):
            raise HTTPException(409, "Refresh the finding before continuing.")
        if x.action != "Return" and f["present"]:
            raise HTTPException(409, "The source exception is still live.")
        if x.action == "Close" and f["phase"] != "Closed":
            raise HTTPException(409, "Verify and close the linked risk first.")
        status = {"Submit": "Submitted", "Return": "Open", "Close": "Closed"}[x.action]
        c.execute(
            """update findings set progress=%s,revision=revision+1,
        evidence=case when %s then %s else evidence end,
        verification=case when %s then null else %s end,
        closed_at=case when %s then now() else null end where fid=%s""",
            (status, submit, x.reason, submit, x.reason, x.action == "Close", fid),
        )
        c.execute(
            "insert into audit_steps(fid,actor,action,note) values(%s,%s,%s,%s)",
            (fid, user, x.action, x.reason),
        )
        event(
            c,
            user,
            "Audit " + x.action,
            f["employee"],
            f"F{fid} · G{f['cid']} · {x.reason}",
        )
        return {"progress": status}


class Simulation(BaseModel):
    scenario: Literal["Normal", "Failures", "Recovery", "Night", "Unfamiliar"]
    employee: int = Field(gt=0)


class Investigation(Reason):
    action: Literal["Claim", "Confirm", "Contain", "Resolve", "Dismiss", "Note"]
    revision: int = Field(gt=0)


monitor_queries = {
    "telemetry": """select t.*,e.name from telemetry t join employees e on e.id=t.employee order by sid desc""",
    "alerts": """select q.*,m.score as ml_score,m.cutoff as ml_threshold,m.version as ml_version,m.rationale as ml_note from alert_queue q left join anomaly_reviews m using(aid) order by finished is not null,
 case severity when 'Critical' then 1 when 'High' then 2 else 3 end,aid desc""",
    "timeline": "select * from incident_steps order by step desc",
}


@api.post("/api/monitor/demo")
def simulate(x: Simulation, user: Annotated[str, Depends(actor)]):
    if user != "admin":
        raise HTTPException(403, "Only the demo administrator can add synthetic events")
    with connect() as c:
        c.execute("select pg_advisory_xact_lock(8851)")
        if not c.execute(
            "select 1 from employees where id=%s", (x.employee,)
        ).fetchone():
            raise HTTPException(404, "Unknown employee")
        batch = "Demo " + secrets.token_hex(6)
        c.execute("select demo_signins(%s,%s,%s)", (x.scenario, x.employee, batch))
        count = c.execute(
            "select count(*) as n from alerts join telemetry using(sid) where batch=%s",
            (batch,),
        ).fetchone()["n"]
        event(
            c,
            user,
            "Simulation",
            x.employee,
            f"{batch} · {x.scenario} · {count} alerts",
        )
        return {"batch": batch, "alerts": count}


@api.post("/api/monitor/alerts/{aid}")
def investigate(aid: int, x: Investigation, user: Annotated[str, Depends(actor)]):
    if user != "analyst":
        raise HTTPException(403, "SOC analyst required")
    with connect() as c:
        c.execute("select pg_advisory_xact_lock(8851)")
        a = c.execute("select * from alert_queue where aid=%s", (aid,)).fetchone()
        if not a or a["revision"] != x.revision:
            raise HTTPException(409, "Alert changed. Refresh and try again.")
        allowed = {
            "New": {"Claim": "Investigating"},
            "Investigating": {
                "Confirm": "Confirmed",
                "Dismiss": "Dismissed",
                "Note": "Investigating",
            },
            "Confirmed": {"Contain": "Contained", "Note": "Confirmed"},
            "Contained": {"Resolve": "Resolved", "Note": "Contained"},
        }
        target = allowed.get(a["status"], {}).get(x.action)
        if not target:
            raise HTTPException(409, "Invalid investigation step")
        if x.action == "Claim":
            c.execute(
                "INSERT INTO incident_owners VALUES (%s,%s)", (aid, subject.get())
            )
        elif not c.execute(
            "SELECT 1 FROM incident_owners WHERE aid=%s AND principal=%s",
            (aid, subject.get()),
        ).fetchone():
            raise HTTPException(
                403, "Only the assigned analyst can change this incident"
            )
        if a["grant_live"] and x.action in ("Contain", "Resolve"):
            raise HTTPException(
                409,
                "The admin grant remains live. Have an administrator revoke it first.",
            )
        c.execute(
            """update alerts set owner=%s,status=%s,revision=revision+1,
           confirmed=case when %s='Confirm' then now() else confirmed end,
           finished=case when %s in ('Resolve','Dismiss') then now() else finished end where aid=%s""",
            (user, target, x.action, x.action, aid),
        )
        c.execute(
            "insert into incident_steps(aid,actor,action,note) values(%s,%s,%s,%s)",
            (aid, user, x.action, x.reason),
        )
        event(
            c,
            user,
            "SOC " + x.action,
            a["employee"],
            f"A{aid} · {a['rule']} · {x.reason}",
        )
        c.execute("select reconcile_cases()")
        return c.execute("select * from alert_queue where aid=%s", (aid,)).fetchone()


queries = {
    **monitor_queries,
    "compliance": "select * from compliance order by code",
    "evidence": "select * from audit_evidence order by eid desc",
    "findings": "select * from audit_findings order by fid desc",
    "steps": "select * from audit_steps order by seq desc",
    "risks": "select * from register order by (status='Closed'),overdue desc,residual desc,deadline,cid",
    "history": "select seq,at_time,cid,snapshot->>'actor' as actor,snapshot->>'phase' as phase,snapshot->>'note' as note,snapshot->>'version' as version,snapshot from case_log order by seq desc",
    "requests": "select * from request_log order by rid desc",
    "accounts": "select * from reconciliation order by login",
    "controls": "select * from controls order by code",
    "people": "select * from risk order by score desc,id",
    "access": "select * from exposure order by id,gid",
    "apps": "select a.app,a.owner,count(distinct x.id) as users,count(x.gid) as permissions from apps a left join exposure x using(app) group by a.app order by users desc,a.app",
    "events": "select * from events order by seq desc",
    "reviews": "select * from reviews order by reviewed desc",
    "policy": "select * from policy order by job,app",
}


@api.get("/api/state")
def state(user: Annotated[str, Depends(actor)]):
    with connect() as c:
        c.execute("SELECT pg_advisory_xact_lock(8851)")
        if user == "analyst":
            c.execute("select monitor_grants()")
            return {
                "user": user,
                **{k: c.execute(q).fetchall() for k, q in monitor_queries.items()},
            }
        if user in restricted:
            rows = c.execute(
                "select * from request_log where supervisor=%s or (%s='security' and privilege='Admin' and manager_at is not null) order by rid desc",
                (user, user),
            ).fetchall()
            return {"user": user, "requests": rows}
        c.execute("select monitor_grants()")
        c.execute("select reconcile_cases()")
        return dict(
            today=c.execute("select current_date d").fetchone()["d"],
            user=user,
            quarter=c.execute(
                "select to_char(current_date,'YYYY-\"Q\"Q') q"
            ).fetchone()["q"],
            **{k: c.execute(v).fetchall() for k, v in queries.items()},
        )


@api.get("/api/report/{kind}")
def report(kind: str, user: Annotated[str, Depends(actor)]):
    if user in restricted and not (user == "analyst" and kind in monitor_queries):
        raise HTTPException(403)
    if kind not in queries:
        raise HTTPException(404)
    buf = io.StringIO()
    writer = csv.writer(buf)
    with connect() as c:
        if kind in monitor_queries:
            c.execute("select pg_advisory_xact_lock(8851)")
            c.execute("select monitor_grants()")
        if kind in ("risks", "history", "compliance", "findings"):
            c.execute("SELECT pg_advisory_xact_lock(8851)")
            c.execute("select reconcile_cases()")
        sql = queries[kind]
        if kind == "compliance":
            sql = "select code,objective,iso,nist,soc,population,exceptions,unit,readiness,open_findings,eid,captured,verdict,reviewed,procedure_text from compliance order by code"
        if kind == "evidence":
            sql = "select eid,code,captured,collector,reference,notes,verdict,reviewer,reviewed,rationale,sample::text as sample_json from audit_evidence order by eid desc"
        if kind == "history":
            sql = """select seq,at_time,cid,snapshot->>'title' as title,snapshot->>'actor' as actor,
            snapshot->>'phase' as phase,snapshot->>'owner' as owner,snapshot->>'note' as note,
            snapshot->>'version' as version,snapshot::text as snapshot_json from case_log order by seq desc"""
        rows = c.execute(sql)
        writer.writerow([col.name for col in rows.description])
        for row in rows:
            writer.writerow(
                [
                    "'" + v
                    if isinstance(v, str)
                    and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v
                    for v in row.values()
                ]
            )
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'},
    )


class Change(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["Join", "Move", "Leave", "Keep", "Revoke"]
    target: int = 0
    name: str = Field(default="", max_length=70)
    job: str = ""
    reason: str = Field(min_length=4, max_length=200)
    quarter: str = ""


@api.post("/api/change")
def change(x: Change, user: Annotated[str, Depends(actor)]):
    review = x.action in ("Keep", "Revoke")
    if user != "admin" and not (review and user == "reviewer"):
        raise HTTPException(403, "Insufficient privileges")
    with iam_write() as c:
        eid = x.target
        if review:
            g = c.execute(
                """select * from exposure where gid=%s and review='Pending'
   and to_char(current_date,'YYYY-"Q"Q')=%s""",
                (x.target, x.quarter),
            ).fetchone()
            if not g:
                raise HTTPException(409, "Review changed. Refresh the page.")
            if g["leaver"] and x.action == "Keep":
                raise HTTPException(409, "Departed users cannot keep access")
            eid = g["id"]
            c.execute(
                "insert into reviews(quarter,gid,decision,reviewer,reason) values(date_trunc('quarter',current_date)::date,%s,%s,%s,%s)",
                (x.target, x.action, user, x.reason),
            )
            if x.action == "Revoke":
                c.execute("update grants set revoked=now() where gid=%s", (x.target,))
            detail = f"#{x.target} {g['app']} / {g['privilege']}"
        else:
            if (
                x.action != "Leave"
                and not c.execute(
                    "select 1 from policy where job=%s", (x.job,)
                ).fetchone()
            ):
                raise HTTPException(422, "Select a valid role")
            if x.action == "Join":
                if not x.name:
                    raise HTTPException(422, "Enter a name")
                eid = c.execute(
                    "insert into employees(name,job) values(%s,%s) returning id",
                    (x.name, x.job),
                ).fetchone()["id"]
                detail = f"{x.name} · {x.job}"
            else:
                old = c.execute(
                    "select * from employees where id=%s", (eid,)
                ).fetchone()
                if not old:
                    raise HTTPException(404, "Unknown employee")
                if x.action == "Move" and (not old["active"] or old["job"] == x.job):
                    raise HTTPException(
                        409, "Select an active employee and a different role"
                    )
                for t in c.execute(
                    "update tickets set stage='Cancelled' where employee=%s and stage in ('Manager','Security') returning rid",
                    (eid,),
                ):
                    event(
                        c, user, "Cancel", eid, f"R{t['rid']} · {x.action} · {x.reason}"
                    )
                if x.action == "Leave":
                    c.execute(
                        "update external_accounts set disabled=now() where hr_id=%s and disabled is null",
                        (eid,),
                    )
                    c.execute("update employees set active=false where id=%s", (eid,))
                    removed = c.execute(
                        "update grants set revoked=now() where employee=%s and revoked is null",
                        (eid,),
                    ).rowcount
                    detail = f"{removed} grants removed"
                else:
                    c.execute("update employees set job=%s where id=%s", (x.job, eid))
                    removed = c.execute(
                        """update grants g set revoked=now() where employee=%s and revoked is null
     and (expires is not null or not exists(select from policy p where p.job=%s and p.app=g.app and p.privilege=g.privilege))""",
                        (eid, x.job),
                    ).rowcount
                    detail = f"{old['job']} → {x.job} · {removed} removed"
            if x.action != "Leave":
                added = c.execute(
                    """insert into grants(employee,app,privilege,last_used)
    select %s,app,privilege,current_date from policy where job=%s and app not like 'Workspace %%'
    on conflict do nothing""",
                    (eid, x.job),
                ).rowcount
                detail += f" · {added} added"
        event(c, user, x.action, eid, detail + " · " + x.reason)
        return {"id": eid, "message": detail}


@api.get("/api/audit/report")
def audit_download(user: Annotated[str, Depends(actor)]):
    if user in restricted:
        raise HTTPException(403)
    with connect() as c:
        audit_lock(c)
        return Response(
            render(c),
            media_type="text/html",
            headers={
                "Content-Disposition": 'attachment; filename="AccessLens-audit.html"',
                "Cache-Control": "no-store",
            },
        )


@api.get("/api/monitor/incidents/{aid}/report")
def download_incident(aid: int, user: Annotated[str, Depends(actor)]):
    if user in restricted and user != "analyst":
        raise HTTPException(403)
    with connect() as c:
        c.execute("select pg_advisory_xact_lock(8851)")
        a = c.execute(
            "select * from alert_queue where aid=%s and confirmed is not null", (aid,)
        ).fetchone()
        if not a:
            raise HTTPException(404, "No confirmed incident")
        return Response(
            incident_report(c, a),
            media_type="text/html",
            headers={
                "Content-Disposition": f'attachment; filename="Incident-I{aid}.html"',
                "Cache-Control": "no-store",
            },
        )


@api.get("/api/analytics/{kind}")
def insights(
    kind: Literal["dashboard", "powerbi", "management"],
    user: Annotated[str, Depends(actor)],
):
    if user in restricted:
        raise HTTPException(403, "Executive reporting access required")
    with connect() as c:
        c.execute("select pg_advisory_xact_lock(8851)")
        c.execute("select monitor_grants()")
        c.execute("select reconcile_cases()")
        if kind == "dashboard":
            return reporting.dashboard(c)
        if kind == "powerbi":
            data = reporting.powerbi(c)
            filename = "AccessLens-PowerBI.zip"
            mime = "application/zip"
        else:
            data = reporting.management(c)
            filename = "AccessLens-management.html"
            mime = "text/html"
        return Response(
            data,
            media_type=mime,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )


def ml_access(user):
    if user in restricted and user != "analyst":
        raise HTTPException(403, "Monitoring access required")


@api.get("/api/ml")
def ml_dashboard(user: Annotated[str, Depends(actor)]):
    ml_access(user)
    with connect() as c:
        c.execute("set transaction isolation level repeatable read read only")
        return anomaly.dashboard(c)


@api.get("/api/ml/export")
def ml_download(user: Annotated[str, Depends(actor)]):
    ml_access(user)
    return Response(
        anomaly.export(),
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="AccessLens-evaluation.zip"',
            "Cache-Control": "no-store",
        },
    )


@api.post("/api/ml/{kind}/{record_id}")
def ml_review(
    kind: Literal["Login", "Permission"],
    record_id: int,
    x: Reason,
    user: Annotated[str, Depends(actor)],
):
    if user != "analyst":
        raise HTTPException(403, "Analyst required")
    with connect() as c:
        c.execute("select pg_advisory_xact_lock(8851)")
        c.execute("select monitor_grants()")
        aid, employee = anomaly.promote(c, kind, record_id, x.reason, user)
        event(
            c, user, "ML review", employee, f"A{aid} · {kind} #{record_id} · {x.reason}"
        )
        return {"aid": aid}


api.mount("/", StaticFiles(directory="static", html=True))
