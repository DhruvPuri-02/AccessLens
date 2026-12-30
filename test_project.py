"""Integration checks in a disposable PostgreSQL schema."""

import csv
import io
import os
import unittest
import uuid
from datetime import date, timedelta
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient

import main


class Governance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = "test_" + uuid.uuid4().hex
        with main.connect() as db:
            db.execute("create schema " + schema)

        def cleanup():
            with main.connect() as db:
                db.execute("drop schema " + schema + " cascade")

        cls.addClassCleanup(cleanup)
        original = main.connect

        def isolated():
            c = original()
            c.execute("set search_path to " + schema)
            c.commit()
            return c

        cls.enterClassContext(patch.object(main, "connect", isolated))
        cls.client = cls.enterClassContext(TestClient(main.api))

    def auth(self, user):
        return user, os.environ[user.upper() + "_PASSWORD"]

    def state(self):
        return self.client.get("/api/state", auth=self.auth("auditor")).json()

    def act(self, action, target=0, user="admin", status=200, **fields):
        r = self.client.post(
            "/api/change",
            auth=self.auth(user),
            json=dict(action=action, target=target, reason="Control test", **fields),
        )
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def test_01_inventory(self):
        d = self.state()
        self.assertEqual(
            [len(d[k]) for k in ["people", "apps", "access"]], [500, 200, 2089]
        )
        self.assertEqual(len(d["risks"]), 212)
        self.assertEqual(sum(r["residual"] >= 20 for r in d["risks"]), 47)
        self.assertEqual(sum(r["score"] > 0 for r in d["people"]), 157)

    def test_02_authorization(self):
        self.assertEqual(self.client.get("/api/state").status_code, 401)
        self.act("Leave", 1, "reviewer", 403)
        self.act("Revoke", 1, "auditor", 403)

    def test_03_remediation(self):
        d = self.state()
        g = next(g for g in d["access"] if g["id"] == 1 and g["privilege"] == "Approve")
        self.assertTrue(g["conflict"] and g["excessive"])

        def score(data):
            return next(r["score"] for r in data["people"] if r["id"] == 1)

        self.assertEqual(score(d), 95)
        self.act("Revoke", g["gid"], "reviewer", quarter=d["quarter"])
        self.assertEqual(score(self.state()), 20)
        self.act("Keep", g["gid"], "reviewer", 409, quarter=d["quarter"])

    def test_04_lifecycle(self):
        eid = self.act("Join", name="Test User", job="Developer")["id"]

        def apps():
            return {r["app"] for r in self.state()["access"] if r["id"] == eid}

        self.assertIn("Repository", apps())
        self.act("Move", eid, job="Recruiter")
        self.assertEqual(apps(), {"Mail", "Directory", "People"})
        self.act("Leave", eid)
        self.assertFalse(apps())
        self.act("Move", eid, status=409, job="Developer")

    def test_05_leaver(self):
        d = self.state()
        g = next(g for g in d["access"] if g["leaver"])
        self.act("Keep", g["gid"], status=409, quarter=d["quarter"])
        self.act("Leave", g["id"])
        self.assertFalse(any(r["id"] == g["id"] for r in self.state()["access"]))

    def test_06_certification(self):
        d = self.state()
        g = next(g for g in d["access"] if g["id"] == 2)
        self.act("Keep", g["gid"], quarter=d["quarter"])
        self.act("Keep", g["gid"], status=409, quarter=d["quarter"])
        with main.connect() as db:
            db.execute(
                "update reviews set quarter=(quarter-interval '3 months')::date where gid=%s",
                (g["gid"],),
            )
        self.assertEqual(
            next(r["review"] for r in self.state()["access"] if r["gid"] == g["gid"]),
            "Pending",
        )

    def test_07_threshold(self):
        with main.connect() as db:
            for days in (89, 90):
                db.execute(
                    "update grants set last_used=current_date-%s where employee=3 and app='Mail'",
                    (days,),
                )
                self.assertEqual(
                    db.execute(
                        "select dormant from exposure where id=3 and app='Mail'"
                    ).fetchone()["dormant"],
                    days == 90,
                )

    def test_08_csv(self):
        self.act("Join", job="Developer", name="=Test")
        r = self.client.get("/api/report/people", auth=self.auth("auditor"))
        self.assertIn("'=Test", r.text)

    def post(self, path, user="admin", status=200, **kwargs):
        res = self.client.post(
            "/api/" + path,
            auth=self.auth(user),
            json={"reason": "Approved change window", **kwargs},
        )
        self.assertEqual(res.status_code, status, res.text)
        return res.json()

    def ticket(
        self, employee, app="Workspace 190", privilege="Read", minutes=15, status=200
    ):
        return self.post(
            "requests",
            employee=employee,
            app=app,
            privilege=privilege,
            minutes=minutes,
            status=status,
        ).get("rid")

    def test_09_privileged_chain(self):
        rid = self.ticket(3, "Repository", "Admin")
        path = f"requests/{rid}/Approve"
        for role in ["manager", "security", "admin", "reviewer", "auditor"]:
            self.post(path, role, 403)
        self.assertEqual(self.post(path, "director")["stage"], "Security")
        self.assertFalse(
            any(
                g["id"] == 3 and g["privilege"] == "Admin"
                for g in self.state()["access"]
            )
        )
        self.post(path, "director", 403)
        self.post(path, "security")
        self.post(path, "security", 409)
        r = next(t for t in self.state()["requests"] if t["rid"] == rid)
        self.assertEqual(r["status"], "Active")
        self.assertTrue(r["manager_at"] and r["security_at"])
        self.post(f"grants/{r['gid']}/revoke", "reviewer", 403)
        self.post(f"grants/{r['gid']}/revoke")
        self.assertEqual(
            next(t["status"] for t in self.state()["requests"] if t["rid"] == rid),
            "Revoked",
        )

    def test_10_expire(self):
        rid = self.ticket(2)
        self.ticket(2, status=409)
        self.post(f"requests/{rid}/Approve", "manager")
        self.ticket(2, status=409)
        with main.connect() as c:
            c.execute(
                "update grants set expires=now()-interval '1 second' where gid=(select gid from tickets where rid=%s)",
                (rid,),
            )
        d = self.state()
        self.assertEqual(
            next(r["status"] for r in d["requests"] if r["rid"] == rid), "Expired"
        )
        self.assertFalse(
            any(r["id"] == 2 and r["app"] == "Workspace 190" for r in d["access"])
        )
        self.ticket(2)
        self.assertTrue(
            any(
                r["action"] == "Expired" and r["employee"] == 2
                for r in self.state()["events"]
            )
        )

    def test_11_request_policy(self):
        self.ticket(1, "Repository", "Admin", status=409)
        self.ticket(3, "Repository", "Admin", 61, 409)
        self.ticket(1, "Directory", "Admin", status=409)
        self.ticket(3, minutes=0, status=422)
        self.ticket(37, status=409)
        self.post(
            "requests",
            "reviewer",
            403,
            employee=1,
            app="Mail",
            privilege="Read",
            minutes=5,
        )

    def test_12_move_leave(self):
        eid = self.act("Join", name="Move Demo", job="Developer")["id"]
        rid = self.ticket(eid)
        self.post(f"requests/{rid}/Approve", "director")
        waiting = self.ticket(eid, "Repository", "Admin")
        self.act("Move", eid, job="Analyst")
        self.post(f"requests/{waiting}/Approve", "director", 409)
        self.assertFalse(
            any(r["id"] == eid and r["expires"] for r in self.state()["access"])
        )
        waiting = self.ticket(eid)
        self.act("Leave", eid)
        self.post(f"requests/{waiting}/Approve", "manager", 409)

    def test_13_deny_cancel_and_scope(self):
        rid = self.ticket(4)
        for role in ["manager", "security"]:
            d = self.client.get("/api/state", auth=self.auth(role)).json()
            self.assertNotIn("people", d)
            self.assertFalse(any(t["rid"] == rid for t in d["requests"]))
            self.assertEqual(
                self.client.get(
                    "/api/report/requests", auth=self.auth(role)
                ).status_code,
                403,
            )
        self.post(f"requests/{rid}/Deny", "director")
        self.post(f"requests/{rid}/Approve", "director", 409)
        rid = self.ticket(4)
        self.post(f"requests/{rid}/Cancel")
        self.post(f"requests/{rid}/Approve", "director", 409)

    def test_14_orphans(self):
        def count():
            return next(
                c["exceptions"]
                for c in self.state()["controls"]
                if c["code"] == "AC-04"
            )

        before = count()
        self.post("accounts/build-old/disable", "auditor", 403)
        self.post("accounts/aditi.rao/disable", status=409)
        self.post("accounts/build-old/disable")
        self.assertEqual(count(), before - 1)
        self.post("accounts/build-old/disable", status=409)

    def test_15_recheck_conflict(self):
        with main.connect() as c:
            c.execute(
                "update grants set revoked=now() where employee=16 and app='Payments' and privilege='Create'"
            )
        self.ticket(16, "Payments", "Create", status=409)

    def assessment(self, treatment="Mitigate"):
        today = date.fromisoformat(self.state()["today"])
        return {
            "title": "Backup access review",
            "owner": "Infrastructure",
            "il": 4,
            "ii": 5,
            "rl": 2,
            "ri": 4,
            "due": str(today + timedelta(days=14)),
            "plan": "Limit backup console to approved staff",
            "treatment": treatment,
        }

    def test_16_manual(self):
        x = self.assessment()
        self.post("risks/0", "auditor", 403, **x)
        self.post("risks/0", "reviewer", 403, **x)
        item = self.post("risks/0", **x)
        cid = item["cid"]
        row = next(r for r in self.state()["risks"] if r["cid"] == cid)
        self.assertEqual((row["inherent"], row["residual"]), (20, 8))
        self.post(f"risks/{cid}/decision", "reviewer", version=1, action="Close")
        self.post(f"risks/{cid}", status=409, version=2, **x)

    def test_17_expiration(self):
        x = self.assessment("Accept")
        cid = self.post("risks/0", **x)["cid"]
        path = f"risks/{cid}/decision"
        self.post(path, "admin", 403, version=1, action="Accept", until=x["due"])
        self.post(path, "reviewer", 422, version=1, action="Accept", until="2099-01-01")
        self.post(path, "reviewer", version=1, action="Accept", until=x["due"])
        self.post(path, "reviewer", 409, version=1, action="Return")
        with main.connect() as c:
            c.execute("update cases set until_date=current_date-1 where cid=%s", (cid,))
        r = next(r for r in self.state()["risks"] if r["cid"] == cid)
        self.assertEqual((r["status"], r["overdue"]), ("Expired", True))

    def test_18_controls(self):
        a = self.state()
        b = self.state()
        self.assertEqual(len(a["history"]), len(b["history"]))
        for c in a["controls"]:
            self.assertEqual(
                c["exceptions"],
                sum(r["code"] == c["code"] and r["present"] for r in a["risks"]),
            )

    def test_19_recurrence(self):
        def risk():
            return next(
                r
                for r in self.state()["risks"]
                if r["code"] == "AC-04" and r["subject"] == "pay-contract"
            )

        r = risk()
        path = f"risks/{r['cid']}/decision"
        self.post(path, "reviewer", 409, action="Close", version=r["version"])
        self.post("accounts/pay-contract/disable")
        self.assertEqual(risk()["status"], "Verify")
        self.post(path, "reviewer", action="Close", version=risk()["version"])
        self.assertEqual(risk()["status"], "Closed")
        with main.connect() as c:
            c.execute(
                "update external_accounts set disabled=null where login='pay-contract'"
            )
        fresh = risk()
        self.assertEqual((fresh["cid"], fresh["status"]), (r["cid"], "Open"))
        self.assertEqual(fresh["version"], r["version"] + 3)

    def test_20_scoring(self):
        x = self.assessment()
        for bad in [{"ii": 6}, {"rl": 0}, {"rl": 5, "ri": 5}, {"owner": ""}]:
            self.post("risks/0", status=422, **(x | bad))

    def test_21_treatment(self):
        r = next(
            r for r in self.state()["risks"] if r["code"] == "AC-03" and r["present"]
        )
        x = self.assessment("Accept")
        path = f"risks/{r['cid']}"
        out = self.post(path, version=r["version"], **x)
        self.post(path, version=r["version"], status=409, **x)
        self.post(
            path + "/decision", "reviewer", action="Return", version=out["version"]
        )
        with main.connect() as c:
            c.execute("update cases set due=current_date-1 where cid=%s", (r["cid"],))
        item = next(a for a in self.state()["risks"] if a["cid"] == r["cid"])
        self.assertTrue(item["overdue"])
        self.assertEqual(item["status"], "Open")

    def test_22_reports(self):
        for kind in ("history", "risks"):
            self.assertEqual(
                self.client.get(
                    "/api/report/" + kind, auth=self.auth("manager")
                ).status_code,
                403,
            )
            res = self.client.get("/api/report/" + kind, auth=self.auth("auditor"))
            self.assertIn("cid", res.text.splitlines()[0])

    def capture(self, code):
        return self.post("audit/capture/" + code, reference="Internal control sample")[
            "eid"
        ]

    def test_23_access(self):
        for role in ("manager", "auditor", "reviewer"):
            self.post("audit/capture/AC-01", role, 403, reference="Test scope")
        self.post("audit/capture/AC-99", status=404, reference="Unknown scope")
        self.post("audit/review/1", "admin", 403, verdict="Effective")

    def test_24_scope(self):
        rows = self.state()["compliance"]
        self.assertEqual(len(rows), 6)
        for r in rows:
            self.assertEqual(r["exceptions"], len(r["affected"]))
            self.assertTrue(all(r[k] for k in ("iso", "nist", "soc")))
        eid = self.capture("AC-06")
        self.post(f"audit/review/{eid}", "reviewer", 409, verdict="Effective")

    def test_25_positive_sample(self):
        employee = self.act("Join", name="Elevation audit", job="Developer")["id"]
        rid = self.ticket(employee, "Repository", "Admin")
        for user in ("director", "security"):
            self.post(f"requests/{rid}/Approve", user)
        eid = self.capture("AC-06")
        path = f"audit/review/{eid}"
        self.post(path, "reviewer", verdict="Effective")
        self.post(path, "reviewer", 409, verdict="Effective")

        def status():
            return next(
                s["readiness"]
                for s in self.state()["compliance"]
                if s["code"] == "AC-06"
            )

        self.assertEqual(status(), "Effective")
        self.act("Leave", employee)
        self.assertEqual(status(), "No population")

    def test_26_snapshot(self):
        eid = self.capture("AC-02")
        self.post(f"audit/review/{eid}", "reviewer", 409, verdict="Effective")
        self.post(f"audit/review/{eid}", "reviewer", 422, verdict="Partial", cid=-1)
        latest = self.capture("AC-02")
        self.post(f"audit/review/{eid}", "reviewer", 409, verdict="Ineffective")
        with main.connect() as c:
            c.execute(
                "update audit_evidence set captured=now()-interval '31 days' where eid=%s",
                (latest,),
            )
        self.post(f"audit/review/{latest}", "reviewer", 409, verdict="Partial")

    def test_27_corrective_action(self):
        with main.connect() as c:
            c.execute(
                "insert into external_accounts(login,app) values('audit-orphan','Repository')"
            )
        cid = next(
            r["cid"] for r in self.state()["risks"] if r["subject"] == "audit-orphan"
        )
        eid = self.capture("AC-04")
        due = self.state()["today"]
        data = {
            "verdict": "Partial",
            "cid": cid,
            "owner": "Operations",
            "due": due,
            "plan": "Disable the unmatched login",
        }
        fid = self.post(f"audit/review/{eid}", "reviewer", **data)["fid"]
        duplicate = self.capture("AC-04")
        self.post(f"audit/review/{duplicate}", "reviewer", 409, **data)
        path = f"audit/findings/{fid}"
        self.post(path, "admin", 409, action="Submit", revision=1)
        self.post("accounts/audit-orphan/disable")
        self.post(f"audit/review/{duplicate}", "reviewer", 409, **data)
        self.post(path, action="Submit", revision=1)
        self.post(path, "admin", 403, action="Close", revision=2)
        self.post(path, "reviewer", 409, action="Close", revision=2)
        self.post(path, "reviewer", action="Return", revision=2)
        self.post(path, action="Submit", revision=3)
        version = next(r["version"] for r in self.state()["risks"] if r["cid"] == cid)
        self.post(f"risks/{cid}/decision", "reviewer", action="Close", version=version)
        self.post(path, "reviewer", action="Close", revision=4)
        self.post(path, "reviewer", 409, action="Close", revision=4)
        d = self.state()
        self.assertEqual(
            next(r["progress"] for r in d["findings"] if r["fid"] == fid), "Closed"
        )
        self.assertEqual(len([r for r in d["steps"] if r["fid"] == fid]), 5)

    def test_28_audit_report(self):
        self.post("audit/capture/AC-05", reference="<script>alert(1)</script>")
        path = "/api/audit/report"
        self.assertEqual(
            self.client.get(path, auth=self.auth("director")).status_code, 403
        )
        r = self.client.get(path, auth=self.auth("auditor"))
        self.assertIn("&lt;script&gt;", r.text)
        self.assertNotIn("<script>", r.text)
        for kind in ("findings", "compliance", "evidence", "steps"):
            self.assertEqual(
                self.client.get(
                    "/api/report/" + kind, auth=self.auth("auditor")
                ).status_code,
                200,
            )

    def soc(self):
        return self.client.get("/api/state", auth=self.auth("analyst")).json()

    def simulate(self, scenario, employee=1):
        data = self.post("monitor/demo", scenario=scenario, employee=employee)
        result = [r for r in self.soc()["alerts"] if r["batch"] == data["batch"]]
        self.assertEqual(len(result), data["alerts"])
        return result

    def step(self, a, action, status=200):
        return self.post(
            "monitor/alerts/" + str(a["aid"]),
            "analyst",
            status,
            action=action,
            revision=a["revision"],
        )

    def test_29_roles(self):
        self.assertEqual(set(self.soc()), {"user", "alerts", "telemetry", "timeline"})
        for path in ("report/requests", "report/risks", "audit/report"):
            self.assertEqual(
                self.client.get("/api/" + path, auth=self.auth("analyst")).status_code,
                403,
            )
        for role in ("admin", "auditor", "security", "reviewer"):
            self.post("monitor/alerts/1", role, 403, action="Claim", revision=1)
        self.post("monitor/demo", "analyst", 403, scenario="Night", employee=1)
        self.act("Leave", 1, "analyst", 403)
        for kind in ("alerts", "timeline", "telemetry"):
            self.assertEqual(
                self.client.get(
                    "/api/report/" + kind, auth=self.auth("analyst")
                ).status_code,
                200,
            )
            self.assertEqual(
                self.client.get(
                    "/api/report/" + kind, auth=self.auth("manager")
                ).status_code,
                403,
            )

    def test_30_scenarios(self):
        self.assertEqual(self.simulate("Normal"), [])
        self.assertEqual(self.simulate("Night")[0]["severity"], "Medium")
        self.assertEqual(self.simulate("Failures")[0]["rule"], "Repeated failures")
        self.assertEqual(self.simulate("Normal", 37)[0]["rule"], "Departed user login")
        a, b = self.simulate("Recovery")
        self.assertEqual(
            (a["rule"], len(a["evidence"]), len(b["evidence"])),
            ("Success after failures", 6, 5),
        )
        self.post("monitor/demo", status=404, scenario="Night", employee=999999)

    def test_31_threshold(self):
        with main.connect() as db:
            for offset, expected in [(600, 1), (601, 0)]:
                batch = "Window" + str(offset)
                for sec in (0, 1, 2, 3, offset):
                    db.execute(
                        """insert into telemetry(employee,app,kind,observed,source,batch)
                    values(1,'Mail','Failure',now()+%s*interval '1 second','192.0.2.5',%s)""",
                        (sec, batch),
                    )
                n = db.execute(
                    "select count(*) as n from alert_queue where batch=%s", (batch,)
                ).fetchone()["n"]
                self.assertEqual(n, expected)

    def test_32_response(self):
        a = self.simulate("Recovery")[0]
        self.step(a, "Resolve", 409)
        b = self.step(a, "Claim")
        self.step(a, "Claim", 409)
        b = self.step(b, "Note")
        b = self.step(b, "Confirm")
        self.assertTrue(b["cid"])
        self.assertEqual(b["risk_phase"], "Open")
        self.step(b, "Resolve", 409)
        b = self.step(b, "Contain")
        b = self.step(b, "Resolve")
        self.assertEqual(b["risk_phase"], "Verify")
        self.step(b, "Note", 409)
        self.assertEqual(
            len([t for t in self.soc()["timeline"] if t["aid"] == b["aid"]]), 5
        )

    def test_33_grants(self):
        a = next(
            r
            for r in self.soc()["alerts"]
            if r["rule"] == "Missing approval" and r["grant_live"]
        )
        b = self.step(self.step(a, "Claim"), "Confirm")
        self.step(b, "Contain", 409)
        self.post(f"grants/{a['gid']}/revoke")
        self.step(self.step(b, "Contain"), "Resolve")
        self.assertEqual(sum(r["gid"] == a["gid"] for r in self.soc()["alerts"]), 1)
        employee = self.act("Join", name="SOC Test", job="Developer")["id"]
        rid = self.ticket(employee, "Repository", "Admin")
        for role in ("director", "security"):
            self.post(f"requests/{rid}/Approve", role)
        d = self.soc()
        event = next(t for t in d["telemetry"] if t["rid"] == rid)
        self.assertTrue(event["approved"])
        self.assertFalse(any(a["sid"] == event["sid"] for a in d["alerts"]))

    def test_34_dismiss(self):
        a = self.simulate("Night")[0]
        b = self.step(self.step(a, "Claim"), "Dismiss")
        self.assertIsNone(b["cid"])
        self.assertIsNone(b["incident"])
        self.step(b, "Confirm", 409)
        c = self.step(self.step(self.simulate("Night")[0], "Claim"), "Confirm")
        self.assertIsNone(c["cid"])
        self.assertTrue(c["incident"])

    def test_35_incident_report(self):
        a = self.simulate("Recovery")[0]
        path = f"/api/monitor/incidents/{a['aid']}/report"
        self.assertEqual(
            self.client.get(path, auth=self.auth("analyst")).status_code, 404
        )
        self.step(self.step(a, "Claim"), "Confirm")
        self.post(
            f"monitor/alerts/{a['aid']}",
            "analyst",
            action="Note",
            revision=3,
            reason="<script>exercise</script>",
        )
        self.assertEqual(
            self.client.get(path, auth=self.auth("security")).status_code, 403
        )
        report = self.client.get(path, auth=self.auth("auditor"))
        self.assertIn("&lt;script&gt;", report.text)
        self.assertIn("Success after failures", report.text)

    def analytics(self, kind="dashboard", user="auditor"):
        return self.client.get("/api/analytics/" + kind, auth=self.auth(user))

    def test_36_analytics_scope(self):
        for role in ["manager", "director", "security", "analyst"]:
            for kind in ("dashboard", "powerbi", "management"):
                self.assertEqual(self.analytics(kind, role).status_code, 403)
        self.assertEqual(self.client.get("/api/analytics/dashboard").status_code, 401)

    def test_37_teams(self):
        d = self.analytics().json()
        s = d["summary"][0]
        for key in ("high_risk", "flagged", "identities", "review_scope", "reviewed"):
            self.assertEqual(s[key], sum(r[key] for r in d["teams"]))
        self.assertEqual(s["identities"], len(d["people"]))
        self.assertEqual(d["teams"][0]["exposure_rank"], 1)
        self.assertEqual(s["open_risks"], d["daily"][-1]["open_risks"])
        self.assertEqual(
            sum(r["alerts_opened"] for r in d["daily"]), len(self.soc()["alerts"])
        )

    def test_38_review_denominator(self):
        eid = self.act("Join", name="Reporting Test", job="Developer")["id"]
        d = self.state()
        g = next(g for g in d["access"] if g["id"] == eid)
        a = self.analytics().json()["summary"][0]
        self.act("Revoke", g["gid"], quarter=d["quarter"])
        b = self.analytics().json()["summary"][0]
        self.assertEqual(b["review_scope"], a["review_scope"])
        self.assertEqual(b["reviewed"], a["reviewed"] + 1)
        self.assertEqual(b["revoked"], a["revoked"] + 1)

    def test_39_timing(self):
        x = self.simulate("Recovery")[0]
        y = self.step(self.step(x, "Claim"), "Confirm")
        with main.connect() as c:

            def read():
                return c.execute(
                    "select * from bi_response where alert_id=%s", (x["aid"],)
                ).fetchone()

            self.assertEqual(read()["exercise_detection_min"], 5)
            self.assertIsNone(read()["resolution_min"])
        self.step(self.step(y, "Contain"), "Resolve")
        with main.connect() as c:
            c.execute(
                "update alerts set finished=opened+interval '17 minutes' where aid=%s",
                (x["aid"],),
            )
            self.assertEqual(
                c.execute(
                    "select resolution_min from bi_response where alert_id=%s",
                    (x["aid"],),
                ).fetchone()["resolution_min"],
                17,
            )
            self.assertFalse(
                c.execute(
                    "select 1 from bi_response where rule='Missing approval' and exercise_detection_min is not null"
                ).fetchone()
            )

    def test_40_pack(self):
        with ZipFile(io.BytesIO(self.analytics("powerbi").content)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(sum(n.endswith(".csv") for n in z.namelist()), 8)

            def read(name):
                return list(
                    csv.DictReader(
                        io.StringIO(z.read(name + ".csv").decode("utf-8-sig"))
                    )
                )

            s = read("summary")[0]
            self.assertEqual(len(read("people")), int(s["identities"]))
            self.assertEqual(len(read("reviews")), int(s["review_scope"]))
            self.assertEqual(len(read("practice")), 90)
            self.assertIn("measures.dax", z.namelist())
            self.assertNotIn("name", read("people")[0])
        self.assertIn("Department exposure", self.analytics("management").text)

    def test_41_windows(self):
        demo = self.analytics().json()["practice"]
        self.assertEqual(len(demo), 90)
        for i in (0, 6, 7, 47, 89):
            days = demo[max(0, i - 6) : i + 1]
            self.assertAlmostEqual(
                float(demo[i]["rolling_alerts"]),
                sum(d["alerts_opened"] for d in days) / len(days),
                delta=0.0051,
            )

    def test_42_history_reopens(self):
        with main.connect() as c:
            cid = c.execute("""insert into cases(code,title,owner,due,il,ii,rl,ri)
            values('Manual','Historical exercise','Lab',current_date,3,4,2,3) returning cid""").fetchone()[
                "cid"
            ]
            c.execute("update case_log set at_time=current_date-5 where cid=%s", (cid,))
            for delta, phase in [(3, "Closed"), (1, "Open")]:
                c.execute(
                    "update cases set phase=%s,version=version+1 where cid=%s",
                    (phase, cid),
                )
                c.execute(
                    "update case_log set at_time=current_date-%s where cid=%s and at_time::date=current_date",
                    (delta, cid),
                )
            rows = c.execute("""select open_risks from bi_daily
             where day between current_date-5 and current_date-1 order by day""").fetchall()
            self.assertEqual([r["open_risks"] for r in rows], [1, 1, 0, 0, 1])
            c.rollback()

    def ml(self, user="analyst"):
        return self.client.get("/api/ml", auth=self.auth(user))

    def test_43_ml_roles(self):
        for user in ("manager", "director", "security"):
            self.assertEqual(self.ml(user).status_code, 403)
            self.assertEqual(
                self.client.get("/api/ml/export", auth=self.auth(user)).status_code, 403
            )
        for user in ("admin", "auditor", "reviewer"):
            self.post("ml/Login/1", user, 403)
        self.post("ml/Login/1", "analyst", 409)
        self.post("ml/Permission/999999", "analyst", 409)

    def test_44_ml_signin(self):
        run = self.post("monitor/demo", scenario="Unfamiliar", employee=1)
        self.assertEqual(run["alerts"], 0)
        data = self.ml().json()["Login"]
        item = next(i for i in data["flags"] if i["batch"] == run["batch"])
        self.assertFalse(item["rule_hit"])
        self.assertGreater(item["score"], item["threshold"])
        self.assertEqual(len(item["failures"]), 2)
        path = f"ml/Login/{item['record_id']}"
        aid = self.post(path, "analyst")["aid"]
        self.post(path, "analyst", 409)
        alert = next(a for a in self.soc()["alerts"] if a["aid"] == aid)
        self.assertEqual(alert["rule"], "ML sign-in")
        self.assertEqual(len(alert["evidence"]), 3)
        self.assertIsNone(alert["cid"])
        self.assertEqual(alert["ml_score"], item["score"])
        self.assertEqual(
            self.step(self.step(alert, "Claim"), "Confirm")["risk_phase"], "Open"
        )

    def test_45_ml_permission(self):
        items = self.ml().json()["Permission"]["flags"]
        existing = next(r for r in items if r["alert_id"])
        self.post(f"ml/Permission/{existing['record_id']}", "analyst", 409)
        item = next(r for r in items if not r["alert_id"])
        path = f"ml/Permission/{item['record_id']}"
        aid = self.post(path, "analyst")["aid"]
        self.post(path, "analyst", 409)
        a = next(a for a in self.soc()["alerts"] if a["aid"] == aid)
        self.assertEqual(a["rule"], "ML permission")
        self.assertTrue(a["grant_live"])
        self.post(f"grants/{item['record_id']}/revoke")
        self.post(path, "analyst", 409)

    def test_46_ml_metrics(self):
        import json

        res = self.client.get("/api/ml/export", auth=self.auth("auditor"))
        with ZipFile(io.BytesIO(res.content)) as z:
            self.assertIsNone(z.testzip())
            for kind in ("Login", "Permission"):
                report = json.loads(z.read(kind + "-metrics.json"))
                rows = list(
                    csv.DictReader(io.StringIO(z.read(kind + "-test.csv").decode()))
                )
                self.assertEqual(len(rows), 2500)
                self.assertTrue(
                    all(
                        (float(r["score"]) > report["threshold"])
                        == bool(int(r["model"]))
                        for r in rows
                    )
                )
                for mode, decisions in [
                    ("Rules", ["rule"]),
                    ("Isolation Forest", ["model"]),
                    ("Either", ["rule", "model"]),
                ]:
                    truth = [int(r["label"]) for r in rows]
                    predicted = [any(int(r[k]) for k in decisions) for r in rows]
                    tp = sum(y and p for y, p in zip(truth, predicted, strict=True))
                    stats = report["measures"][mode]
                    self.assertEqual(tp, stats["tp"])
                    self.assertEqual(stats["fp"], sum(predicted) - tp)
                    self.assertEqual(stats["fn"], sum(truth) - tp)
                    self.assertAlmostEqual(
                        stats["f1"], 2 * tp / (sum(truth) + sum(predicted)), places=3
                    )

    def test_47_ml_baseline(self):
        from models import detector, distance

        self.assertEqual(distance(23, 1), 2)
        m = detector("Login")
        self.assertEqual(m.report["training"], 6000)
        self.assertEqual(m.report["calibration"], 2000)
        normal = (1, "Analyst", (11, "198.51.100.8", 0))
        odd = (1, "Analyst", (20.666, "203.0.113.11", 2))
        a, b = m.evaluate([normal, odd])
        self.assertFalse(a["flagged"])
        self.assertTrue(b["flagged"])
        self.assertGreater(b["details"][0]["delta"], 0)
        self.assertAlmostEqual(b["score"], m.evaluate([odd])[0]["score"])

    def test_48_health_and_headers(self):
        for path in ["/health/live", "/health/ready", "/api/auth/config"]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(
                response.headers["content-security-policy"],
                response.headers["content-security-policy"].strip(),
            )
            self.assertIn(
                "frame-ancestors 'none'", response.headers["content-security-policy"]
            )
        self.assertEqual(self.client.get("/api/auth/config").json()["mode"], "demo")

    def test_49_throttle(self):
        import identity

        with patch.object(identity, "failures", {}):
            for _ in range(10):
                self.assertEqual(
                    self.client.get("/api/state", auth=("admin", "wrong")).status_code,
                    401,
                )
            self.assertEqual(
                self.client.get("/api/state", auth=self.auth("admin")).status_code, 429
            )

    def test_50_hosted_requires_https(self):
        import identity

        with patch.dict(os.environ, DEPLOYMENT="hosted"):
            self.assertRaises(RuntimeError, identity.validate)
            url = "http://localhost/realms/accesslens"
            with patch.multiple(
                identity,
                MODE="keycloak",
                ISSUER=url,
                JWKS=url + "/protocol/openid-connect/certs",
            ):
                self.assertRaises(RuntimeError, identity.validate)
            url = "https://id.example.org/realms/accesslens"
            with patch.multiple(
                identity,
                MODE="keycloak",
                ISSUER=url,
                JWKS=url + "/protocol/openid-connect/certs",
            ):
                identity.validate()

    def test_51_no_basic_fallback(self):
        with patch("identity.MODE", "keycloak"):
            self.assertEqual(
                self.client.get("/api/state", auth=self.auth("admin")).status_code, 401
            )

    def test_52_signed_identity(self):
        import time

        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa

        import identity

        key = rsa.generate_private_key(65537, 2048)
        url = "https://id.example.org/realms/accesslens"

        def access(*roles):
            return {identity.CLIENT: {"roles": list(roles)}}

        now = int(time.time())
        claims = {
            "sub": "operator-123",
            "sid": "test-session",
            "iss": url,
            "aud": identity.AUDIENCE,
            "azp": identity.CLIENT,
            "typ": "Bearer",
            "iat": now,
            "exp": now + 180,
            "resource_access": access("admin"),
        }

        def headers(**changes):
            token = jwt.encode(
                claims | changes, key, algorithm="RS256", headers={"kid": "unit"}
            )
            return {"Authorization": "Bearer " + token}

        with (
            patch.multiple(identity, MODE="keycloak", ISSUER=url),
            patch("identity.keys") as keys,
        ):
            keys.return_value.get_signing_key_from_jwt.return_value.key = (
                key.public_key()
            )
            with patch.dict(os.environ, DEPLOYMENT="hosted"):
                for amr in [None, "pwd otp", ["pwd"], ["otp"]]:
                    self.assertEqual(
                        self.client.get(
                            "/api/state", headers=headers(amr=amr)
                        ).status_code,
                        403,
                    )
                self.assertEqual(
                    identity.verify(
                        headers(amr=["pwd", "otp"])["Authorization"].split()[1]
                    )[0],
                    "admin",
                )
            for change in [
                {"aud": "other"},
                {"azp": "other"},
                {"iss": "other"},
                {"exp": now - 1},
                {"typ": "ID"},
                {"sid": ""},
                {"exp": now + 600},
            ]:
                self.assertEqual(
                    self.client.get(
                        "/api/state", headers=headers(**change)
                    ).status_code,
                    401,
                )
            for value in [None, access(), access("guest"), access("admin", "auditor")]:
                self.assertEqual(
                    self.client.get(
                        "/api/state", headers=headers(resource_access=value)
                    ).status_code,
                    403,
                )
            data = {
                "action": "Join",
                "name": "Identity Check",
                "job": "Developer",
                "target": 0,
                "reason": "Control test",
            }
            self.assertEqual(
                self.client.post(
                    "/api/change",
                    headers=headers(resource_access=access("auditor")),
                    json=data,
                ).status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    "/api/change", headers=headers(), json=data
                ).status_code,
                200,
            )
            events = self.client.get("/api/state", headers=headers()).json()["events"]
            self.assertTrue(
                any(
                    e["principal"] == "operator-123" and e["actor"] == "admin"
                    for e in events
                )
            )

    def test_53_logout_and_token_limits(self):
        import identity

        def client_get():
            return self.client.get(
                "/api/state", headers={"Authorization": "Bearer test"}
            )

        with (
            patch.object(identity, "MODE", "keycloak"),
            patch("identity.verify", return_value=("admin", "a", "sid53")),
        ):
            self.assertEqual(client_get().status_code, 200)
            self.assertEqual(
                self.client.post(
                    "/api/auth/logout", headers={"Authorization": "Bearer test"}
                ).status_code,
                204,
            )
            self.assertEqual(client_get().status_code, 401)

    def test_54_session_limits(self):
        from fastapi import HTTPException

        import identity

        for sid, age in [
            ("idle", "seen=now()-interval '21 minutes'"),
            ("absolute", "started=now()-interval '9 hours'"),
        ]:
            identity.session_check(main.connect, sid, "alice", False)
            with self.assertRaises(HTTPException):
                identity.session_check(main.connect, sid, "bob", False)
            with main.connect() as c:
                c.execute(
                    "update operator_sessions set " + age + " where sid=%s", (sid,)
                )
            with self.assertRaises(HTTPException):
                identity.session_check(main.connect, sid, "alice", False)

    def test_55_append_only(self):
        import psycopg

        for rel in [
            "events",
            "incident_steps",
            "audit_steps",
            "ticket_actors",
            "evidence_actors",
        ]:
            for stmt in ["DELETE FROM " + rel + " WHERE false", "TRUNCATE " + rel]:
                with (
                    self.assertRaises(psycopg.errors.InsufficientPrivilege),
                    main.connect() as c,
                ):
                    c.execute(stmt)
        with (
            self.assertRaises(psycopg.errors.InsufficientPrivilege),
            main.connect() as c,
        ):
            c.execute("UPDATE events SET action=action WHERE false")

    def test_56_distinct_approvers(self):
        import identity

        emp = self.act("Join", name="Approval Check", job="Developer")["id"]
        rid = self.ticket(emp, "Repository", "Admin")
        path = f"/api/requests/{rid}/Approve"

        def approve(role, principal):
            with (
                patch.object(identity, "MODE", "keycloak"),
                patch(
                    "identity.verify", return_value=(role, principal, role + principal)
                ),
            ):
                return self.client.post(
                    path,
                    headers={"Authorization": "Bearer test"},
                    json={"reason": "Approve release window"},
                ).status_code

        self.assertEqual(approve("director", "demo:admin"), 403)
        self.assertEqual(approve("director", "team56"), 200)
        self.assertEqual(approve("security", "team56"), 403)
        self.assertEqual(approve("security", "security56"), 200)

    def test_57_independent_evidence(self):
        import identity

        eid = self.capture("AC-02")
        with (
            patch.object(identity, "MODE", "keycloak"),
            patch("identity.verify", return_value=("reviewer", "demo:admin", "s57")),
        ):
            r = self.client.post(
                f"/api/audit/review/{eid}",
                headers={"Authorization": "Bearer test"},
                json={"verdict": "Effective", "reason": "Review evidence"},
            )
            self.assertEqual(r.status_code, 403, r.text)

    def test_58_legacy_ticket(self):
        emp = self.act("Join", name="Legacy Check", job="Developer")["id"]
        with main.connect() as c:
            rid = c.execute(
                """insert into tickets(employee,requested_by,job,supervisor,app,privilege,minutes,reason)
             values (%s,'admin','Developer','director','Repository','Admin',15,'Imported example') returning rid""",
                (emp,),
            ).fetchone()["rid"]
        self.post(f"requests/{rid}/Approve", "director", 409)
        self.post(f"requests/{rid}/Cancel", "admin")

    def test_59_boundary(self):
        import json

        import psycopg

        with self.assertLogs("accesslens.security") as logs:
            auth = self.auth("admin")
            r = self.client.post(
                "/api/change?value=private_marker",
                auth=auth,
                json={"action": "private_marker"},
            )
            self.assertEqual(r.status_code, 422)
            self.assertNotIn("private_marker", r.text)
            self.assertEqual(
                json.loads(logs.records[-1].message)["request_id"],
                r.headers["X-Request-ID"],
            )
            for body in [b"x" * 65537, iter([b"a" * 65000, b"b" * 537])]:
                self.assertEqual(
                    self.client.post("/api/change", content=body).status_code, 413
                )
            for exc, code in [
                (RuntimeError("private_marker"), 500),
                (psycopg.Error("private_marker"), 503),
            ]:
                with patch("main.connect", side_effect=exc):
                    r = self.client.get("/api/state", auth=auth)
                    self.assertEqual(r.status_code, code)
                    self.assertNotIn("private_marker", r.text)
                    self.assertEqual(r.headers["Cache-Control"], "no-store")
            self.assertNotIn("private_marker", str(logs.output))
            self.assertNotIn(auth[1], str(logs.output))

    def test_60_session_rate(self):
        import identity

        sid = "rate-test"
        with (
            patch.multiple(identity, MODE="keycloak"),
            patch("identity.verify", return_value=("auditor", "one", sid)),
        ):
            headers = {"Authorization": "Bearer example"}
            identity.session_check(main.connect, sid, "one", False)
            with main.connect() as c:
                c.execute("UPDATE operator_sessions SET hits=300 WHERE sid=%s", (sid,))
            r = self.client.get("/api/state", headers=headers)
            self.assertEqual(r.status_code, 429)
            self.assertEqual(r.headers["Retry-After"], "60")
            self.assertEqual(
                self.client.post("/api/auth/logout", headers=headers).status_code, 204
            )

    def test_61_incident_assignment(self):
        import identity

        alert = self.simulate("Night")[0]
        url = "/api/monitor/alerts/" + str(alert["aid"])

        def step(name, action, rev):
            with patch(
                "identity.verify", return_value=("analyst", name, "test-" + name)
            ):
                return self.client.post(
                    url,
                    headers={"Authorization": "Bearer example"},
                    json={
                        "action": action,
                        "revision": rev,
                        "reason": "Test investigation",
                    },
                )

        with patch.multiple(identity, MODE="keycloak"):
            claim = step("alex", "Claim", alert["revision"])
            self.assertEqual(claim.status_code, 200)
            rev = claim.json()["revision"]
            # Reproduce a Phase 9 claim, then apply only the migration.
            from pathlib import Path

            with main.connect() as db:
                db.execute("DELETE FROM incident_owners WHERE aid=%s", (alert["aid"],))
                db.execute(Path("hardening.sql").read_text(encoding="utf8"))
            self.assertEqual(step("jo", "Dismiss", rev).status_code, 403)
            self.assertEqual(step("alex", "Dismiss", rev).status_code, 200)
