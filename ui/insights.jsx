import React, { useEffect, useState } from "react";
import { call } from "./workflow.jsx";
import {
  ArrowUpRight,
  Download,
  FileText,
  Users,
  ShieldAlert,
  ClipboardCheck,
  Siren,
} from "lucide-react";
const pct = (n) => (n == null ? "—" : Number(n).toFixed(1) + "%");
const mins = (n) => (n == null ? "No sample" : Number(n).toFixed(2) + " min");
const fmt = (n) => Number(n).toLocaleString("en-IN");
function Trend({ data }) {
  const [source, choose] = useState("daily"),
    [days, range] = useState(30),
    [metric, plot] = useState("alerts_opened"),
    [hover, point] = useState(null);
  const series = data[source].slice(-days),
    n = series.length,
    alerts = metric === "alerts_opened";
  if (!n) return <section>No dates recorded.</section>;
  const idx = Math.min(n - 1, hover ?? n - 1),
    row = series[idx],
    peak = Math.max(
      1,
      ...series.flatMap((r) =>
        alerts ? [r.alerts_opened, Number(r.rolling_alerts)] : [r.open_risks],
      ),
    );
  const top = Math.ceil(peak / 4) * 4,
    x = (i) => 42 + ((i + 0.5) * 604) / n,
    y = (v) => 179 - (v / top) * 152;
  const line = (k) =>
    series.map((r, i) => (i ? "L" : "M") + x(i) + " " + y(r[k])).join(" ");
  return (
    <section className="historyPlot">
      <div className="row">
        <h3>Risk and security trends</h3>
        <div className="actions">
          <select
            aria-label="History source"
            value={source}
            onChange={(e) => {
              choose(e.target.value);
              point(null);
            }}
          >
            <option value="daily">Workspace history</option>
            <option value="practice">Practice data</option>
          </select>
          <select
            aria-label="Period"
            value={days}
            onChange={(e) => {
              range(+e.target.value);
              point(null);
            }}
          >
            {[7, 30, 90].map((d) => (
              <option value={d} key={d}>
                {d} days
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="row">
        <div className="filters">
          <button
            className={alerts ? "primary" : ""}
            onClick={() => plot("alerts_opened")}
          >
            Alerts opened
          </button>
          <button
            className={!alerts ? "primary" : ""}
            onClick={() => plot("open_risks")}
          >
            Unclosed risks
          </button>
        </div>
        <span className={"tag " + (source === "practice" ? "gold" : "green")}>
          {source === "practice"
            ? "Illustrative series only"
            : n + " recorded day" + (n === 1 ? "" : "s")}
        </span>
      </div>
      <div className="readout">
        <b>{row.day}</b>
        <span>
          {row[metric]} {alerts ? "alerts" : "cases"}
        </span>
        {alerts && (
          <span>7-day mean · {Number(row.rolling_alerts).toFixed(2)}</span>
        )}
      </div>
      <svg
        role="img"
        aria-label={n + " days of " + metric}
        viewBox="0 0 666 211"
        onMouseLeave={() => point(null)}
      >
        {[0, 1, 2, 3, 4].map((i) => (
          <g key={i}>
            <text x="31" textAnchor="end" y={y((top * i) / 4) + 4}>
              {(top * i) / 4}
            </text>
            <line
              x1="42"
              x2="646"
              y1={y((top * i) / 4)}
              y2={y((top * i) / 4)}
              stroke="#e5e7f3"
            />
          </g>
        ))}
        {alerts &&
          series.map((r, i) => (
            <rect
              key={i}
              x={x(i) - Math.min(22, 225 / n)}
              width={Math.min(44, 450 / n)}
              y={y(r.alerts_opened)}
              height={179 - y(r.alerts_opened)}
              rx={Math.min(4, 70 / n)}
              fill={idx === i ? "#5546d6" : "#bcb8fc"}
            />
          ))}
        <path
          d={line(alerts ? "rolling_alerts" : metric)}
          stroke={alerts ? "#108879" : "#6154d9"}
          strokeWidth="3"
          fill="none"
        />
        <circle
          cx={x(idx)}
          cy={y(alerts ? row.rolling_alerts : row[metric])}
          r="5"
          fill={alerts ? "#108879" : "#6154d9"}
          stroke="white"
          strokeWidth="2"
        />
        {series.map((r, i) => (
          <rect
            key={i}
            x={42 + (i * 604) / n}
            width={604 / n}
            y="10"
            height="173"
            fill="transparent"
            onMouseEnter={() => point(i)}
            onClick={() => point(i)}
          >
            <title>
              {r.day} · {r[metric]}
            </title>
          </rect>
        ))}
        <text x="42" y="203">
          {series[0].day}
        </text>
        {n > 1 && (
          <text x="646" y="203" textAnchor="end">
            {series[n - 1].day}
          </text>
        )}
      </svg>
      <p>
        {source === "practice"
          ? "Generated examples for chart practice. Excluded from the workspace metrics."
          : n === 1
            ? "One day recorded. Choose Practice data to explore a longer series."
            : "Today is incomplete. Counts use database calendar days."}{" "}
        {alerts && "The green line averages up to seven days."}
      </p>
      <details>
        <summary>Read daily values</summary>
        <div className="dailyTable">
          <table>
            <thead>
              <tr>
                <th>Day</th>
                <th>Opened</th>
                <th>7-day mean</th>
                <th>Unclosed</th>
              </tr>
            </thead>
            <tbody>
              {series.map((r) => (
                <tr key={r.day}>
                  <td>{r.day}</td>
                  <td>{r.alerts_opened}</td>
                  <td>{r.rolling_alerts}</td>
                  <td>{r.open_risks}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
export default function Insights({ d, Table, go, profile }) {
  const [data, load] = useState(null),
    [err, warn] = useState(""),
    [team, pick] = useState(""),
    [level, focus] = useState("High risk"),
    [busy, wait] = useState(false);
  useEffect(() => {
    let alive = true;
    load(null);
    warn("");
    call("analytics/dashboard")
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((v) => {
        if (alive) load(v);
      })
      .catch(() => {
        if (alive) warn("Analytics unavailable. Use Refresh to retry.");
      });
    return () => {
      alive = false;
    };
  }, [d]);
  async function download(kind, name) {
    wait(true);
    warn("");
    try {
      const res = await call("analytics/" + kind);
      if (!res.ok) throw Error();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await res.blob());
      a.download = name;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    } catch {
      warn("Download failed. Refresh and try again.");
    } finally {
      wait(false);
    }
  }
  if (!data)
    return <p role="status">{err || "Calculating workspace metrics…"}</p>;
  const s = data.summary[0],
    highest = data.teams[0],
    names = new Map(d.people.map((p) => [p.id, p.name]));
  const members = data.people
    .filter(
      (p) =>
        p.department === team &&
        (level === "Everyone" ||
          (level === "High risk" ? p.score >= 70 : p.score > 0)),
    )
    .sort((a, b) => b.score - a.score || a.employee_id - b.employee_id);
  return (
    <>
      <div className="row">
        <span className="tag">
          {s.as_of} · {s.quarter} · Synthetic workspace
        </span>
        <div className="actions">
          <button
            disabled={busy}
            onClick={() => download("management", "AccessLens-management.html")}
          >
            <FileText size={15} />
            Management report
          </button>
          <button
            className="primary"
            disabled={busy}
            onClick={() => download("powerbi", "AccessLens-PowerBI.zip")}
          >
            <Download size={15} />
            Power BI data
          </button>
        </div>
      </div>
      {err && <p role="alert">{err}</p>}
      <div className="metrics executive">
        {[
          [
            "High-risk identities",
            s.high_risk,
            fmt(s.identities) + " employee records",
            Users,
            1,
          ],
          [
            "Critical risks",
            s.critical_risks,
            s.overdue + " overdue across all risks",
            ShieldAlert,
            9,
          ],
          [
            "Reviews complete",
            pct(s.completion_pct),
            fmt(s.reviewed) + " of " + fmt(s.review_scope) + " decisions",
            ClipboardCheck,
            3,
          ],
          [
            "Open alerts",
            s.open_alerts,
            s.incidents + " active incidents",
            Siren,
            11,
          ],
        ].map(([label, n, hint, Icon, t]) => (
          <button key={label} onClick={() => go(t, t === 1 ? "high" : "")}>
            <Icon size={18} />
            {label}
            <strong>{n}</strong>
            <small>{hint}</small>
          </button>
        ))}
      </div>
      <div className="insightLayout">
        <Trend data={data} />
        <section className="response">
          <h3>Incident response</h3>
          <p>All recorded incident activity</p>
          <div>
            <small>EXERCISE MTTD</small>
            <strong>{mins(s.mttd)}</strong>
            <p>{s.detected_n} confirmed sign-in incidents</p>
          </div>
          <div>
            <small>MEAN TIME TO RESOLVE</small>
            <strong>{mins(s.mttr)}</strong>
            <p>{s.resolved_n} resolved incidents</p>
          </div>
          <p>
            MTTD measures the first linked sign-in through the triggering event.
            MTTR runs from alert creation to resolution.
          </p>
          <button onClick={() => go(11)}>
            Open monitoring <ArrowUpRight size={15} />
          </button>
        </section>
      </div>
      <div className="row">
        <h3>{team || "Department exposure"}</h3>
        {team && (
          <div className="actions">
            <select
              aria-label="Employee risk"
              value={level}
              onChange={(e) => focus(e.target.value)}
            >
              {["High risk", "Flagged", "Everyone"].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
            <button onClick={() => pick("")}>All departments</button>
          </div>
        )}
      </div>
      {team ? (
        <>
          <p>
            {members.length} records · Select an employee for permissions and
            evidence.
          </p>
          <Table
            key={team + level}
            rows={members}
            onPick={(p) => {
              go(1);
              profile(p.employee_id);
            }}
            cols={{
              Employee: (p) =>
                names.get(p.employee_id) + " · #" + p.employee_id,
              Role: "job",
              Status: (p) => (p.active ? "Active" : "Departed"),
              Score: "score",
              Grants: "permissions",
              Pending: "pending",
            }}
          />
        </>
      ) : (
        <>
          {highest && (
            <p>
              {highest.department} has {highest.high_risk} of {s.high_risk}{" "}
              high-risk identities. Select a team to explore its records.
            </p>
          )}
          <Table
            rows={data.teams}
            onPick={(r) => {
              pick(r.department);
              focus("High risk");
            }}
            cols={{
              Department: (r) => <b>{r.department}</b>,
              Identities: "identities",
              Flagged: "flagged",
              "High risk": "high_risk",
              "High-risk rate": (r) => (
                <div className="deptRate">
                  <span>
                    <i style={{ width: r.high_pct + "%" }} />
                  </span>
                  {pct(r.high_pct)}
                </div>
              ),
              Reviewed: (r) => fmt(r.reviewed) + " / " + fmt(r.review_scope),
              Completion: (r) => pct(r.completion_pct),
            }}
          />
        </>
      )}
      <details>
        <summary>How to interpret the metrics</summary>Employee records include
        departures. Current department comes from the current job. High-risk
        identities score at least 70/100. Critical cases have residual scores of
        20–25. Reviews count this quarter’s decisions including revocations,
        plus pending live grants. Empty measures have no eligible records. All
        timings come from simulated activity.
      </details>
    </>
  );
}
