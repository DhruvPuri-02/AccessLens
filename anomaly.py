"""Program: AccessLens
Topic: Model integration
Approach: score the database on demand and require human triage before escalation.
"""

import csv
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from models import FEATURES, USERS, VERSION, detector


def score(c, kind, record_id=None):
    view = {"Login": "login_features", "Permission": "permission_features"}[kind]
    if record_id is not None:
        rows = c.execute(
            f"select * from {view} where record_id=%s", (record_id,)
        ).fetchall()
    else:
        rows = c.execute(f"select * from {view} order by record_id").fetchall()
    items = []
    for r in rows:
        observation = (
            (float(r["hour_ist"]), r["source"], len(r["failures"]))
            if kind == "Login"
            else (r["app"], r["privilege"])
        )
        items.append((r["employee"], r["job"], observation))
    model = detector(kind)
    for r, result in zip(rows, model.evaluate(items), strict=True):
        r.update(result)
        r["profile"] = (
            "Synthetic history" if r["employee"] <= USERS else "Fallback profile"
        )
        if kind == "Login":
            r["usual_hour"] = round(model.profiles.get(r["employee"], (12, None))[0], 2)
    return rows


def dashboard(c):
    result = {}
    for kind in FEATURES:
        rows = score(c, kind)
        flagged = sorted([r for r in rows if r["flagged"]], key=lambda r: -r["score"])
        result[kind] = {
            "total": len(rows),
            "flags": flagged,
            "rule_count": sum(r["rule_hit"] for r in rows),
            "overlap": sum(r["rule_hit"] for r in flagged),
            "report": detector(kind).report,
        }
    return result


def promote(c, kind, record_id, reason, user):
    rows = score(c, kind, record_id)
    if not rows or not rows[0]["flagged"]:
        raise HTTPException(
            409, "Record is absent or no longer above threshold. Refresh the analysis."
        )
    r = rows[0]
    if r["alert_id"]:
        raise HTTPException(409, "A monitoring alert already exists for this record.")
    if kind == "Login":
        sid = record_id
        evidence = [*r["failures"], sid]
        rule = "ML sign-in"
    else:
        sid = r["sid"]
        if not sid:
            sid = c.execute(
                """insert into telemetry(observed,employee,app,kind,source,batch,gid)
              values(now(),%s,%s,'Permission review','AccessLens','ML review',%s) returning sid""",
                (r["employee"], r["app"], record_id),
            ).fetchone()["sid"]
        evidence = [sid]
        rule = "ML permission"
    aid = c.execute(
        """insert into alerts(sid,rule,severity,evidence)
                 values(%s,%s,'High',%s) returning aid""",
        (sid, rule, evidence),
    ).fetchone()["aid"]
    c.execute(
        """insert into anomaly_reviews(aid,kind,record_id,version,score,cutoff,explanation,rationale,reviewed_by)
               values(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (
            aid,
            kind,
            record_id,
            VERSION,
            r["score"],
            r["threshold"],
            Jsonb(r["details"]),
            reason,
            user,
        ),
    )
    c.execute(
        """insert into incident_steps(aid,actor,action,note) values(%s,%s,'ML review',%s)""",
        (
            aid,
            user,
            f"{VERSION} · {kind} #{record_id} · score {r['score']:.4f} > {r['threshold']:.4f} · {reason}",
        ),
    )
    return aid, r["employee"]


def export():
    data = io.BytesIO()
    with ZipFile(data, "w", ZIP_DEFLATED) as z:
        for kind in FEATURES:
            m = detector(kind)
            buf = io.StringIO(newline="")
            writer = csv.DictWriter(buf, fieldnames=list(m.predictions[0]))
            writer.writeheader()
            writer.writerows(m.predictions)
            z.writestr(kind + "-test.csv", buf.getvalue())
            z.writestr(kind + "-metrics.json", json.dumps(m.report, indent=2))
        z.write(Path("MODEL-CARD.md"))
    return data.getvalue()
