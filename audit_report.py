"""Program: AccessLens
Topic: Internal audit reporting
Approach: Escape all database content in a portable, printable HTML snapshot.
"""

from html import escape


def render(c):
    def safe(value):
        return escape(str(value)) if value is not None else "—"

    def table(headers, rows):
        body = "".join(
            "<tr>" + "".join(f"<td>{safe(value)}</td>" for value in row) + "</tr>"
            for row in rows
        )
        return (
            "<table><thead><tr>"
            + "".join(f"<th>{safe(h)}</th>" for h in headers)
            + "</tr></thead><tbody>"
            + body
            + "</tbody></table>"
            if body
            else "<p>No records.</p>"
        )

    tests = c.execute("select * from compliance order by code").fetchall()
    findings = c.execute("select * from audit_findings order by fid").fetchall()
    evidence = c.execute("select * from audit_evidence order by eid desc").fetchall()
    stamp = (
        c.execute("select now() as ts").fetchone()["ts"].isoformat(timespec="seconds")
    )
    metrics = [
        ("Internal checks", len(tests)),
        ("With exceptions", sum(t["exceptions"] > 0 for t in tests)),
        ("Rated effective", sum(t["readiness"] == "Effective" for t in tests)),
        ("Overdue actions", sum(f["overdue"] for f in findings)),
    ]
    parts = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><title>AccessLens | Internal audit</title>
<style>body{color:#202643;font:14px/1.5 Arial;margin:4% auto;padding:0 3%;max-width:1140px}h1{font-size:32px;margin:6px 0}h2{margin:28px 0 6px;color:#383572}header{border-top:6px solid #6658d9;padding-top:18px}small{color:#565289;letter-spacing:2px}p{color:#4b546a}table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;border-bottom:1px solid #dde0ea;padding:10px;vertical-align:top;overflow-wrap:anywhere}th{background:#eef0fc}tr{break-inside:avoid}article{display:flex;flex-wrap:wrap;gap:8px}article div{background:#eff2fa;flex:1;padding:14px}b{display:block;font-size:24px}@media print{body{margin:0}table{font-size:10px}h2{break-after:avoid}td,th{padding:5px}}</style>
<header><small>ACCESSLENS / NORTHSTAR / INTERNAL AUDIT</small><h1>Identity control review</h1></header>""",
        f"<p>Generated {safe(stamp)} · Synthetic data · Point-in-time review of six internal checks.</p>",
        "<article>"
        + "".join(f"<div>{label}<b>{n}</b></div>" for label, n in metrics)
        + "</article>",
        "<h2>Control results</h2><p>Counts use different units and can overlap. No population means the check had nothing to test. Retest means the sample changed or aged past 30 days.</p>",
        table(
            ["Control", "Scope", "Exceptions", "Review state", "Evidence"],
            [
                (
                    r["code"] + " · " + r["objective"],
                    str(r["population"]) + " " + r["unit"],
                    r["exceptions"],
                    r["readiness"],
                    "E" + str(r["eid"]) if r["eid"] else None,
                )
                for r in tests
            ],
        ),
        "<h2>Corrective actions</h2>",
        table(
            [
                "Finding / case",
                "Owner and deadline",
                "Action",
                "Progress",
                "Remediation evidence",
                "Verification",
            ],
            [
                (
                    f"F{r['fid']} / G{r['cid']} / E{r['eid']} · {r['title']}",
                    f"{r['owner']} · {r['due']}",
                    r["corrective_action"],
                    r["progress"] + (" · overdue" if r["overdue"] else ""),
                    r["evidence"],
                    r["verification"],
                )
                for r in findings
            ],
        ),
        "<h2>Evidence and assessment history</h2><p>Historical assessments apply to the captured population. See the control results for current status.</p>",
        table(
            [
                "Snapshot",
                "Reference and notes",
                "Exceptions / population",
                "Review",
                "Rationale",
            ],
            [
                (
                    f"E{r['eid']} · {r['code']} · {r['collector']} · {r['captured']}",
                    r["reference"] + " · " + r["notes"],
                    f"{r['sample']['exceptions']} / {r['sample']['population']}",
                    f"{r['verdict']} · {r['reviewer']} · {r['reviewed']}"
                    if r["verdict"]
                    else "Unrated",
                    r["rationale"],
                )
                for r in evidence
            ],
        ),
        "<h2>Selected framework references</h2><p>Illustrative crosswalk only. This review does not establish certification, assurance or full framework coverage.</p>",
        table(
            ["Check", "ISO 27001:2022", "NIST CSF 2.0", "SOC 2", "Procedure"],
            [
                (r["code"], r["iso"], r["nist"], r["soc"], r["procedure_text"])
                for r in tests
            ],
        ),
        "</html>",
    ]
    return "".join(parts)


def incident_report(c, a):
    def safe(x):
        return escape(str(x))

    def table(headers, data):
        head = "".join(f"<th>{safe(h)}</th>" for h in headers)
        rows = "".join(
            "<tr>" + "".join(f"<td>{safe(v)}</td>" for v in row) + "</tr>"
            for row in data
        )
        return f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"

    evidence = c.execute(
        """select sid,observed at time zone 'Asia/Kolkata' as at,kind,source,gid,rid from telemetry where sid=any(%s) order by observed,sid""",
        (a["evidence"],),
    ).fetchall()
    actions = c.execute(
        """select logged at time zone 'Asia/Kolkata' as at,actor,action,note from incident_steps where aid=%s order by step""",
        (a["aid"],),
    ).fetchall()
    risk = f"G{a['cid']} · {a['risk_phase']}" if a["cid"] else "No linked escalation"
    telemetry = table(
        ["Record", "Observed · IST", "Event", "Source", "Grant / request"],
        [
            (
                f"E{t['sid']}",
                t["at"].isoformat(timespec="seconds"),
                t["kind"],
                t["source"],
                f"{t['gid'] or '—'} / {t['rid'] or '—'}",
            )
            for t in evidence
        ],
    )
    history = table(
        ["Logged · IST", "Actor", "Decision", "Analyst notes"],
        [
            (t["at"].isoformat(timespec="seconds"), t["actor"], t["action"], t["note"])
            for t in actions
        ],
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>AccessLens | {safe(a["incident"])}</title>
    <style>body{{max-width:990px;padding:32px;margin:auto;font:14px/1.5 Arial;color:#202440}}header{{background:#202440;color:white;padding:24px;border-left:8px solid #8579ff}}h1{{margin:8px 0}}h2{{margin:28px 0 8px;color:#484294}}small{{letter-spacing:2px}}table{{border-collapse:collapse;width:100%}}th,td{{padding:10px;text-align:left;border-bottom:1px solid #dee2ee;vertical-align:top;overflow-wrap:anywhere}}th{{background:#eff1fd}}p{{color:#576179}}tr{{break-inside:avoid}}@media print{{body{{padding:0;font-size:11px}}header{{background:white;color:#202440}}}}</style>
    <header><small>ACCESSLENS / INCIDENT {safe(a["incident"])} / SYNTHETIC EXERCISE</small>
    <h1>{safe(a["rule"])}</h1>Alert A{a["aid"]} · {safe(a["severity"])} · {safe(a["status"])} · Owner: {safe(a["owner"])}</header>
    <h2>Investigation scope</h2><b>{safe(a["name"])} (#{a["employee"]}) · {safe(a["app"])}</b>
    <p>Risk register: {safe(risk)}. Source run: {safe(a["batch"])}.</p>
    <h2>Source evidence</h2>{telemetry}
    <h2>Response timeline</h2>{history}
    <p>Sign-ins and analyst actions are simulated. Grant timestamps indicate first observation. Times use Asia/Kolkata. This report reflects the records present at export.</p></html>"""
