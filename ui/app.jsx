import Insights from "./insights.jsx";
import Monitor from "./monitor.jsx";
import Audit from "./audit.jsx";
import Risks from "./risks.jsx";
import React, { useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Menu,
  X,
  Fingerprint,
  LayoutDashboard,
  Users,
  Blocks,
  ClipboardCheck,
  History,
  KeyRound,
  ListChecks,
  Grid3X3,
  FileCheck2,
  Radio,
  ChartNoAxesCombined,
  ArrowLeft,
  ArrowRight,
  UserPlus,
  Search,
  ShieldAlert,
  BookOpen,
} from "lucide-react";
import { call, Login, Session, Workflow, Export } from "./workflow.jsx";
const tabs = [
  "Overview",
  "Employees",
  "Applications",
  "Certification",
  "Role policy",
  "Audit log",
  "Application grants",
  "Requests",
  "Controls",
  "Risk register",
  "Compliance",
  "Monitoring",
  "Analytics",
];
const icons = [
  LayoutDashboard,
  Users,
  Blocks,
  ClipboardCheck,
  BookOpen,
  History,
  null,
  KeyRound,
  ListChecks,
  Grid3X3,
  FileCheck2,
  Radio,
  ChartNoAxesCombined,
];
const rules = {
  leaver: "Leaver access",
  conflict: "Conflicting duties",
  excessive: "Outside role",
  dormant: "Dormant account",
};
const flags = (g) => Object.keys(rules).filter((k) => g[k]);
const fmt = (n) => n.toLocaleString("en-US");
const person = (r) => (
  <span className="person">
    <i>
      {r.name
        .split(" ")
        .map((s) => s[0])
        .join("")
        .slice(0, 2)}
    </i>
    {r.name} <small>#{r.id}</small>
  </span>
);
const score = (r) => (
  <b className={"tag " + (r.score >= 70 ? "red" : r.score ? "gold" : "green")}>
    {r.score} / 100
  </b>
);
function Table({ rows, cols, onPick }) {
  const [n, set] = useState(0);
  const page = Math.min(n, Math.max(0, Math.ceil(rows.length / 10) - 1));
  return (
    <section>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {Object.keys(cols).map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(page * 10, page * 10 + 10).map((r, i) => (
              <tr
                key={i}
                className={onPick ? "link" : ""}
                tabIndex={onPick ? 0 : undefined}
                onKeyDown={(e) => e.key === "Enter" && onPick?.(r)}
                onClick={() => onPick?.(r)}
              >
                {Object.entries(cols).map(([k, v]) => (
                  <td key={k}>{typeof v === "function" ? v(r) : r[v]}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <footer>
        {rows.length
          ? page * 10 +
            1 +
            "–" +
            Math.min(rows.length, page * 10 + 10) +
            " of " +
            fmt(rows.length)
          : "No matching records"}
        <div>
          <button disabled={!page} onClick={() => set(page - 1)}>
            Previous
          </button>{" "}
          <button
            disabled={(page + 1) * 10 >= rows.length}
            onClick={() => set(page + 1)}
          >
            Next
          </button>
        </div>
      </footer>
    </section>
  );
}
function App() {
  const [drawer, toggleDrawer] = useState(false);
  const [d, load] = useState(null),
    [tab, nav] = useState(0),
    [q, search] = useState(""),
    [rule, filter] = useState(""),
    [emp, select] = useState(null),
    [dialog, show] = useState(null),
    [msg, note] = useState(""),
    [busy, wait] = useState(false),
    [err, error] = useState("");
  async function refresh() {
    const r = await call("state", { cache: "no-store" });
    if (!r.ok) throw Error("Sign in and reload.");
    load(await r.json());
  }
  if (!d) return <Login refresh={refresh} />;
  if (d.user === "analyst")
    return (
      <main className="limited">
        <header>
          <h2>
            <Fingerprint />
            AccessLens
          </h2>
          <Session d={d} refresh={refresh} />
        </header>
        <h1>Security monitoring</h1>
        <p>Northstar · Analyst workspace · All times are IST</p>
        <Monitor d={d} refresh={refresh} Table={Table} />
      </main>
    );
  if (!d.people)
    return (
      <main className="limited">
        <header>
          <h2>
            <Fingerprint /> AccessLens
          </h2>
          <Session d={d} refresh={refresh} />
        </header>
        <h1>Approval queue</h1>
        <p>Assigned requests · {d.user}</p>
        <Workflow d={d} refresh={refresh} Table={Table} />
      </main>
    );
  const { people, apps, access, events, user, quarter, policy } = d;
  const admin = user === "admin",
    write = user !== "auditor",
    p = people.find((r) => r.id === emp);
  const pending = access.filter((g) => g.review === "Pending"),
    risks = people.filter((r) => r.score),
    high = people.filter((r) => r.score >= 70);
  const counts = Object.keys(rules)
    .map((k) => [k, new Set(access.filter((g) => g[k]).map((g) => g.id)).size])
    .sort((a, b) => b[1] - a[1]);
  const ids = new Set(access.filter((r) => r[rule]).map((r) => r.id));
  function go(i, f = "", term = "") {
    toggleDrawer(false);
    nav(i);
    select(null);
    filter(f);
    search(term);
    note("");
    window.scrollTo(0, 0);
  }
  function open(action, target = 0) {
    error("");
    show({ action, target });
  }
  async function submit(e) {
    e.preventDefault();
    wait(true);
    try {
      const body = {
        ...dialog,
        quarter,
        ...Object.fromEntries(new FormData(e.target)),
      };
      const res = await call("change", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const out = await res.json();
      if (!res.ok)
        throw Error(
          typeof out.detail === "string"
            ? out.detail
            : "Check the name and reason.",
        );
      show(null);
      await refresh();
      if (dialog.action === "Join") {
        go(1);
        select(out.id);
      }
      note(dialog.action + " recorded · " + out.message);
    } catch (e) {
      error(e.message);
      if (e instanceof TypeError)
        note("Connection interrupted. Reload to check the audit log.");
    } finally {
      wait(false);
    }
  }
  const matches = (r) =>
    Object.values(r).join(" ").toLowerCase().includes(q.toLowerCase());
  const employees = people.filter(
    (r) =>
      matches(r) &&
      (!rule || (rule === "high" ? r.score >= 70 : ids.has(r.id))),
  );
  const grants = p
    ? access.filter((g) => g.id === p.id)
    : pending.filter((g) => matches(g) && (!rule || g[rule]));
  const cols = {
    Employee: person,
    Role: "job",
    Status: (r) => (r.active ? "Active" : "Departed"),
    Grants: "permissions",
    Pending: "pending",
    Risk: score,
    " ": () => <ArrowRight size={16} />,
  };
  const grantCols = {
    ...(p ? {} : { Employee: person }),
    Application: "app",
    Permission: (r) => (
      <>
        {r.privilege}
        {r.expires && <p>Until {new Date(r.expires).toLocaleString()}</p>}
      </>
    ),
    Idle: (r) => r.idle_days + "d",
    Findings: (r) =>
      flags(r).map((k) => (
        <span className="tag gold" key={k}>
          {rules[k]}
        </span>
      )),
    Review: (r) =>
      !write || r.review !== "Pending" ? (
        r.review
      ) : (
        <div className="actions">
          {!r.leaver && (
            <button onClick={() => open("Keep", r.gid)}>Keep</button>
          )}
          <button className="danger" onClick={() => open("Revoke", r.gid)}>
            Revoke
          </button>
        </div>
      ),
  };
  const csv = p
    ? "access"
    : [
        "people",
        "people",
        "apps",
        "reviews",
        "policy",
        "events",
        "access",
        "requests",
        "controls",
        "risks",
        "compliance",
        "alerts",
      ][tab];
  const target = dialog && access.find((g) => g.gid === dialog.target);
  return (
    <>
      {drawer && (
        <button
          aria-label="Close menu"
          className="scrim"
          onClick={() => toggleDrawer(false)}
        />
      )}
      <aside className={drawer ? "expanded" : ""}>
        <h2>
          <Fingerprint size={30} />
          AccessLens
          <button
            aria-label="Hide navigation"
            className="mobile"
            onClick={() => toggleDrawer(false)}
          >
            <X size={20} />
          </button>
        </h2>
        {Object.entries({
          WORKSPACE: [0, 12],
          IDENTITY: [1, 2, 7, 3, 4],
          "SECURITY & RISK": [11, 9, 10, 8, 5],
        }).map(([label, items]) => (
          <nav key={label} aria-label={label}>
            <small>{label}</small>
            {items.map((i) => {
              const Icon = icons[i];
              return (
                <button
                  key={i}
                  aria-current={tab === i ? "page" : undefined}
                  className={tab === i ? "active" : ""}
                  onClick={() => go(i)}
                >
                  <Icon size={17} />
                  {tabs[i]}
                </button>
              );
            })}
          </nav>
        ))}
        <div className="account">
          <span className="north">N</span>
          <div>
            <b>Northstar</b>
            <br />
            <small>Synthetic workspace</small>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <div className="actions">
            <button
              aria-label="Open navigation"
              className="mobile"
              onClick={() => toggleDrawer(true)}
            >
              <Menu size={18} />
            </button>
            <span className="crumb">Northstar &nbsp; / &nbsp; </span>
            <b>{tabs[tab]}</b>
          </div>
          <b className="tag green">● &nbsp; {quarter} review</b>
          <Session d={d} refresh={refresh} />
        </header>
        {p && (
          <button
            onClick={() => {
              select(null);
              note("");
            }}
          >
            <ArrowLeft size={15} /> Back to {tabs[tab]}
          </button>
        )}
        <div className="row">
          <div>
            <h1>{p ? p.name : tab === 0 ? "Access overview" : tabs[tab]}</h1>
            <p>
              {p
                ? "#" +
                  p.id +
                  " · " +
                  p.job +
                  " · " +
                  (p.active ? "Active" : "Departed") +
                  " · Risk " +
                  p.score +
                  "/100"
                : [
                    "Review access, resolve conflicts and follow up on outstanding decisions.",
                    "Select an employee to inspect access and manage role changes.",
                    "Select an application to see its current grants.",
                    "Review live grants once per quarter. Kept access stays visible on employee profiles.",
                    "Allowed permissions by role. Workspace access is optional.",
                    "Lifecycle events and certification decisions, newest first.",
                    "Live application permissions.",
                    "Manage temporary grants and review approval evidence.",
                    "Internal checks on live data. Orphans have no HR match.",
                    "Assess findings, assign owners and track treatment decisions.",
                    "Internal readiness review across six IAM controls. Framework references are illustrative.",
                    "Investigate sign-in activity and administrative grants. All times are IST.",
                    "Review exposure, certification progress and incident response.",
                  ][tab]}
            </p>
          </div>
          <div className="actions">
            {p && admin && (
              <>
                {p.active && (
                  <button onClick={() => open("Move", p.id)}>Move role</button>
                )}
                {(p.active || p.permissions > 0) && (
                  <button
                    className="danger"
                    onClick={() => open("Leave", p.id)}
                  >
                    {p.active ? "Offboard" : "Remove residual access"}
                  </button>
                )}
              </>
            )}
            {!p && tab < 11 && <Export kind={csv} />}
            {tab === 1 && !p && admin && (
              <button className="primary" onClick={() => open("Join")}>
                <UserPlus size={16} />
                Joiner
              </button>
            )}
          </div>
        </div>
        {msg && <p className="notice">{msg}</p>}
        {p ? (
          <>
            <h3>Current access</h3>
            <Table rows={grants} cols={grantCols} />
            <h3>Activity</h3>
            <Table
              rows={events.filter((e) => e.employee === p.id)}
              cols={{
                Action: "action",
                Actor: (r) => (
                  <span title={r.principal || r.actor}>
                    {r.actor}
                    {r.principal && !r.principal.startsWith("demo:") && (
                      <small> · {r.principal.slice(0, 8)}</small>
                    )}
                  </span>
                ),
                Details: "details",
                Date: (r) => r.happened.slice(0, 10),
              }}
            />
          </>
        ) : (
          <>
            {tab === 12 && (
              <Insights d={d} Table={Table} go={go} profile={select} />
            )}
            {tab === 11 && (
              <Monitor
                d={d}
                refresh={refresh}
                Table={Table}
                go={go}
                profile={select}
              />
            )}
            {tab === 10 && (
              <Audit d={d} refresh={refresh} go={go} Table={Table} />
            )}
            {tab === 9 && (
              <Risks
                d={d}
                refresh={refresh}
                Table={Table}
                go={go}
                profile={select}
              />
            )}
            {tab >= 7 && tab < 9 && (
              <Workflow
                key={tab}
                d={d}
                refresh={refresh}
                page={tab}
                Table={Table}
              />
            )}
            {tab === 0 && (
              <>
                <div className="priorities">
                  <div>
                    <small>REVIEW PRIORITY</small>
                    <h2>{high.length} high-risk identities</h2>
                    <p>
                      {counts.find(([k]) => k === "leaver")[1]} departed
                      employees still have access.{" "}
                      {counts.find(([k]) => k === "conflict")[1]} people can
                      both create and approve payments.
                    </p>
                  </div>
                  <button onClick={() => go(1, "high")}>
                    Review identities <ArrowRight size={16} />
                  </button>
                </div>
                <div className="metrics">
                  {[
                    ["Employees", people.length, Users, 1],
                    ["Applications", apps.length, Blocks, 2],
                    ["High risk · ≥70", high.length, ShieldAlert, 1],
                    ["Pending reviews", pending.length, ClipboardCheck, 3],
                  ].map(([name, n, Icon, i]) => (
                    <button
                      key={name}
                      onClick={() =>
                        go(i, name.startsWith("High") ? "high" : "")
                      }
                    >
                      <Icon size={19} />
                      {name}
                      <strong>{fmt(n)}</strong>
                    </button>
                  ))}
                </div>
                <div className="cards">
                  <section>
                    <h3>Findings by rule</h3>
                    <p>Unique employees · categories can overlap</p>
                    {counts.map(([k, n]) => (
                      <button
                        className={"bar " + k}
                        key={k}
                        onClick={() => go(1, k)}
                      >
                        {rules[k]}
                        <span>
                          <i
                            style={{
                              width:
                                (n / Math.max(1, counts[0][1])) * 100 + "%",
                            }}
                          />
                        </span>
                        <b>{n}</b>
                      </button>
                    ))}
                  </section>
                  <section>
                    <h3>Employee risk</h3>
                    <div
                      className="ring"
                      style={{
                        background:
                          "conic-gradient(#ee6559 " +
                          (high.length / people.length) * 100 +
                          "%,#f5bb58 0 " +
                          (risks.length / people.length) * 100 +
                          "%,#dfe4f0 0)",
                      }}
                    >
                      <div>
                        <strong>{risks.length}</strong>flagged
                      </div>
                    </div>
                    <center>
                      High {high.length} · Moderate {risks.length - high.length}{" "}
                      · Clear {people.length - risks.length}
                    </center>
                  </section>
                </div>
                <div className="row">
                  <h3>Highest-risk employees</h3>
                  <button onClick={() => go(1)}>
                    All employees <ArrowRight size={15} />
                  </button>
                </div>
                <Table
                  rows={risks.slice(0, 5)}
                  cols={cols}
                  onPick={(r) => select(r.id)}
                />
                <details>
                  <summary>How scores work</summary>Leaver access +70, creating
                  and approving payments +45, access outside the role +30,
                  inactivity of at least 90 days +20. Count each rule once per
                  employee, capped at 100. Scores prioritize review.
                </details>
              </>
            )}
            {tab > 0 && tab < 6 && (
              <div className="tools">
                <Search size={17} />
                <input
                  placeholder="Search records"
                  value={q}
                  onChange={(e) => search(e.target.value)}
                />
                {[1, 3].includes(tab) && (
                  <select value={rule} onChange={(e) => filter(e.target.value)}>
                    <option value="">All findings</option>
                    {tab === 1 && <option value="high">High risk</option>}
                    {Object.entries(rules).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                )}
                {tab === 3 && <Export kind="access" />}
              </div>
            )}
            {tab === 1 && (
              <Table
                key={q + rule}
                rows={employees}
                cols={cols}
                onPick={(r) => {
                  select(r.id);
                  window.scrollTo(0, 0);
                }}
              />
            )}
            {tab === 2 && (
              <Table
                key={q}
                rows={apps.filter(matches)}
                cols={{
                  Application: "app",
                  Owner: "owner",
                  Users: "users",
                  Grants: "permissions",
                }}
                onPick={(r) => go(6, "", r.app)}
              />
            )}
            {tab === 6 && (
              <>
                <button onClick={() => go(2)}>Back to applications</button>
                <Table
                  key={q}
                  rows={access.filter((g) => g.app === q)}
                  cols={grantCols}
                />
              </>
            )}
            {tab === 3 && (
              <Table key={q + rule} rows={grants} cols={grantCols} />
            )}
            {tab === 4 && (
              <Table
                key={q}
                rows={policy.filter(matches)}
                cols={{
                  Role: "job",
                  Application: "app",
                  Permission: "privilege",
                }}
              />
            )}
            {tab === 5 && (
              <Table
                key={q}
                rows={events.filter(matches)}
                cols={{
                  Time: (r) => new Date(r.happened).toLocaleString(),
                  Actor: (r) => (
                    <span title={r.principal || r.actor}>
                      {r.actor}
                      {r.principal && !r.principal.startsWith("demo:") && (
                        <small> · {r.principal.slice(0, 8)}</small>
                      )}
                    </span>
                  ),
                  Action: "action",
                  Employee: "employee",
                  Details: "details",
                }}
              />
            )}
          </>
        )}
      </main>
      {dialog && (
        <div className="overlay">
          <form onSubmit={submit}>
            <h2>
              {dialog.action}{" "}
              {dialog.action === "Join" ? "employee" : p?.name || target?.name}
            </h2>
            {["Keep", "Revoke"].includes(dialog.action) && (
              <p>
                {target.app} · {target.privilege} · {quarter}
              </p>
            )}
            {dialog.action === "Leave" && (
              <p>
                Disable this identity and remove all {p.permissions} live
                grants.
              </p>
            )}
            {dialog.action === "Move" && (
              <p>
                End temporary access, cancel pending requests, remove
                incompatible grants and provision the new role’s default
                permissions.
              </p>
            )}
            {dialog.action === "Join" && (
              <input
                required
                name="name"
                maxLength={70}
                placeholder="Full name"
              />
            )}
            {["Join", "Move"].includes(dialog.action) && (
              <select name="job">
                {[...new Set(policy.map((r) => r.job))]
                  .filter((j) => j !== p?.job)
                  .map((j) => (
                    <option key={j}>{j}</option>
                  ))}
              </select>
            )}
            <input
              required
              name="reason"
              minLength={4}
              maxLength={200}
              placeholder="Reason for this decision"
            />
            <p className="danger">{err}</p>
            <div className="actions">
              <button type="button" onClick={() => show(null)}>
                Cancel
              </button>
              <button disabled={busy} className="primary">
                Confirm {dialog.action.toLowerCase()}
              </button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
