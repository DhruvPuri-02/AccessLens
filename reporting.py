"""Program: AccessLens
Topic: Executive reporting
Approach: Share one set of PostgreSQL measures across React, HTML and CSV exports.
"""

import csv
import io
from html import escape
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

tables = {
    "summary": "select * from bi_summary",
    "teams": "select * from bi_teams order by exposure_rank,department",
    "daily": "select * from bi_daily order by day",
    "practice": "select * from bi_practice order by day",
    "people": "select * from bi_people order by employee_id",
    "cases": "select * from bi_cases order by risk_id",
    "reviews": "select * from bi_reviews order by grant_id",
    "response": "select * from bi_response order by alert_id",
}


def dashboard(c):
    return {
        k: c.execute(tables[k]).fetchall()
        for k in ("summary", "teams", "daily", "practice", "people")
    }


def powerbi(c):
    data = io.BytesIO()
    with ZipFile(data, "w", compression=ZIP_DEFLATED) as package:
        for name, sql in tables.items():
            cursor = c.execute(sql)
            buf = io.StringIO(newline="")
            w = csv.writer(buf)
            w.writerow([col.name for col in cursor.description])
            for row in cursor:
                w.writerow(
                    [
                        "'" + x
                        if isinstance(x, str)
                        and x.lstrip().startswith(("=", "+", "-", "@"))
                        else x
                        for x in row.values()
                    ]
                )
            package.writestr(name + ".csv", buf.getvalue().encode("utf-8-sig"))
        for path in ("POWER-BI.md", "measures.dax"):
            package.write(Path(path))
    return data.getvalue()


def management(c):
    data = dashboard(c)
    s = data["summary"][0]

    def num(v):
        return "No sample" if v is None else str(v) + " min"

    def pct(v):
        return "—" if v is None else f"{v}%"

    cards = [
        ("High-risk identities", f"{s['high_risk']} / {s['identities']}"),
        ("Critical cases", s["critical_risks"]),
        ("Reviews complete", pct(s["completion_pct"])),
        ("Open alerts", s["open_alerts"]),
    ]
    html = """<!doctype html><html lang="en"><meta charset="utf-8"><title>AccessLens | Executive review</title>
<style>body{max-width:1040px;margin:30px auto;padding:10px 3%;font:15px/1.5 Arial;color:#1e2546}header{background:#1b2044;color:white;padding:22px;border-top:6px solid #7364ee}h1{margin:6px 0}small{letter-spacing:2px}section{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:18px 0}article{background:#f1f1fc;padding:16px;border-radius:9px}strong{display:block;font-size:24px}table{width:100%;font-size:14px;border-collapse:collapse}th,td{padding:10px 6px;border-bottom:1px solid #dfe3ef;text-align:left}th{color:#515b83}h2{font-size:19px;margin:22px 0 6px}p{color:#485475;margin:7px 0}aside{border-left:4px solid #6b55df;padding:10px 16px;background:#f6f5ff}i{display:inline-block;height:9px;background:#7159dc;border-radius:4px}tr{break-inside:avoid} @media(max-width:640px){section{grid-template-columns:1fr 1fr}table{font-size:11px}}@media print{body{font-size:12px;margin:0}header{color:#1e2546}h2{break-after:avoid}th,td{padding:6px}}</style>"""
    html += f"""<header><small>ACCESSLENS / NORTHSTAR / {s["quarter"]}</small><h1>Identity and security review</h1>Workspace snapshot · {s["as_of"]} · Synthetic company data</header><section>"""
    html += (
        "".join(f"<article>{k}<strong>{v}</strong></article>" for k, v in cards)
        + "</section>"
    )
    if data["teams"] and s["high_risk"]:
        first = data["teams"][0]
        html += f"""<aside><b>Review priority · {escape(first["department"])}</b><br>This team has {first["high_risk"]} of the {s["high_risk"]} high-risk identities. Start with role exceptions and unresolved access for departed employees. Teams are ranked by their own high-risk rate.</aside>"""
    html += "<h2>Department exposure</h2><table><tr><th>Current team</th><th>Identities</th><th>High risk</th><th>Rate</th><th>Reviewed / scope</th></tr>"
    for r in data["teams"]:
        html += f"""<tr><td>{escape(r["department"])}</td><td>{r["identities"]}</td><td>{r["high_risk"]}</td><td>{pct(r["high_pct"])}</td><td>{r["reviewed"]} / {r["review_scope"]}</td></tr>"""
    html += f"""</table><p>Includes departed records. High risk starts at 70/100. Departments are inferred from current job roles.</p>
    <h2>Governance workload</h2><p>{s["review_scope"] - s["reviewed"]} pending reviews this quarter. Of {s["reviewed"]} decisions, {s["revoked"]} revoked access. The register has {s["open_risks"]} unclosed cases including {s["overdue"]} past deadline.</p>
    <h2>Incident response · all recorded activity</h2><p>{s["incidents"]} confirmed incidents still active. Exercise MTTD: {num(s["mttd"])} (n={s["detected_n"]}). MTTR: {num(s["mttr"])} (n={s["resolved_n"]}).</p>
    <p>Exercise detection measures the evidence window for confirmed sign-in incidents. Resolution measures time from alert creation to resolution. Simulated timings cannot establish production performance.</p>
    <h2>Recorded history · latest seven days available</h2><table><tr><th>Date</th><th>Unclosed cases</th><th>Alerts opened</th><th>Rolling daily alerts</th></tr>"""
    history = data["daily"][-7:]
    peak = max([r["alerts_opened"] for r in history] + [1])
    for day in history:
        html += f"""<tr><td>{day["day"]}</td><td>{day["open_risks"]}</td><td>{day["alerts_opened"]} <i style="width:{90 * day["alerts_opened"] / peak:.0f}px"></i></td><td>{day["rolling_alerts"]}</td></tr>"""
    return (
        html
        + "</table><p>The current day is incomplete. The rolling average uses up to seven recorded days. Practice data is excluded.</p></html>"
    )
