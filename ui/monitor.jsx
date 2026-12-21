import Behaviour from "./behaviour.jsx";
import React, { useState } from "react";
import {
  Activity,
  Siren,
  ShieldCheck,
  OctagonAlert,
  Radio,
  ArrowUpRight,
} from "lucide-react";
import { call, Export } from "./workflow.jsx";
const clock = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  month: "short",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});
const stamp = (t) => clock.format(new Date(t));
const meanings = {
  "ML sign-in":
    "An analyst selected this unusual sign-in for investigation. Compare the source and timing with the employee's normal activity.",
  "ML permission":
    "An analyst selected this unusual permission for investigation. Review the role and any approved exceptions.",
  "Repeated failures":
    "Five failed sign-ins within ten minutes for the same employee, application and source in one run.",
  "Success after failures":
    "A successful sign-in followed at least five failures in the preceding ten minutes. Check whether the user recognizes the session.",
  "After-hours login":
    "Successful sign-in outside 06:00–22:00 IST. Check the employee’s shift and approved work windows.",
  "Departed user login":
    "The identity was marked departed when the sign-in was processed. Check the offboarding record.",
  "Missing approval":
    "An Admin grant was observed without a matching ticket that passed the approval checks. Verify the authorization record before deciding.",
};
const actions = {
  New: ["Claim"],
  Investigating: ["Confirm", "Dismiss", "Note"],
  Confirmed: ["Contain", "Note"],
  Contained: ["Resolve", "Note"],
};
const guidance = {
  Claim: "Record the scope of your investigation.",
  Confirm:
    "Explain why this alert is an incident. High and critical incidents open a risk case.",
  Dismiss: "Record why you consider this a false positive.",
  Contain: "Document the containment already performed in the scenario.",
  Resolve: "Record recovery checks and remaining follow-up.",
  Note: "Add investigation evidence.",
};
const severity = (t) => <span className={"tag " + t}>{t}</span>;
export default function Monitor({ d, refresh, Table, go, profile }) {
  const [ml, mode] = useState(false);
  const [tab, view] = useState("Alerts"),
    [filter, pick] = useState("Open"),
    [rule, choose] = useState("All rules"),
    [q, search] = useState(""),
    [detail, set] = useState(null),
    [action, edit] = useState(""),
    [msg, note] = useState(""),
    [warning, warn] = useState(""),
    [busy, wait] = useState(false);
  const admin = d.user === "admin",
    analyst = d.user === "analyst",
    open = d.alerts.filter((a) => !a.finished),
    critical = open.filter((a) => a.severity === "Critical"),
    incidents = open.filter((a) => a.incident),
    done = d.alerts.filter((a) => a.status === "Resolved");
  const row = d.alerts.find((a) => a.aid === detail);
  const matches = (r) =>
    Object.values(r).join(" ").toLowerCase().includes(q.toLowerCase());
  const rows = (
    tab === "Incidents" ? d.alerts.filter((a) => a.incident) : d.alerts
  ).filter(
    (a) =>
      matches(a) &&
      (rule === "All rules" || a.rule === rule) &&
      (filter === "All" ||
        (filter === "Open"
          ? !a.finished
          : filter === "Critical"
            ? !a.finished && a.severity === "Critical"
            : a.status === filter)),
  );
  function change(t, f = "All") {
    view(t);
    pick(f);
    choose("All rules");
    search("");
  }
  function panel(id) {
    set(id);
    edit("");
    warn("");
    note("");
  }
  async function submit(e) {
    e.preventDefault();
    wait(true);
    warn("");
    const demo = detail === "demo",
      values = Object.fromEntries(new FormData(e.currentTarget));
    try {
      const res = await call(
        demo ? "monitor/demo" : "monitor/alerts/" + row.aid,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(
            demo ? values : { ...values, action, revision: row.revision },
          ),
        },
      );
      const out = await res.json();
      if (!res.ok)
        throw Error(
          typeof out.detail === "string"
            ? out.detail
            : "Check the required fields.",
        );
      if (demo) {
        change("Telemetry");
        search(out.batch);
        set(null);
        note(
          out.batch +
            " · " +
            out.alerts +
            " alerts generated. Clear search to see all events.",
        );
      } else {
        edit("");
        note("A" + row.aid + " · " + out.status);
      }
      await refresh().catch(() =>
        note("Saved. Refresh to reload the workspace."),
      );
    } catch (e) {
      warn(e.message);
    } finally {
      wait(false);
    }
  }
  const events = {
    Event: (t) => "E" + t.sid,
    "Observed · IST": (t) => stamp(t.observed),
    Employee: "name",
    Application: "app",
    Activity: (t) => (
      <>
        <b>{t.kind}</b>
        {t.gid && (
          <p>
            Grant #{t.gid} ·{" "}
            {t.kind === "Permission review"
              ? "ML review"
              : t.approved
                ? "Approved R" + t.rid
                : "Missing approval"}
          </p>
        )}
      </>
    ),
    Source: "source",
    Run: "batch",
  };
  const cols = {
    Alert: (a) => (
      <>
        <b>{a.rule}</b>
        <br />
        <small>
          A{a.aid} {a.incident && " · " + a.incident} {a.cid && " · G" + a.cid}
        </small>
      </>
    ),
    Severity: (a) => severity(a.severity),
    Employee: (a) => (
      <>
        {a.name} <small>#{a.employee}</small>
      </>
    ),
    App: "app",
    Status: "status",
    "Observed · IST": (a) => stamp(a.observed),
    " ": () => <ArrowUpRight size={15} />,
  };
  if (ml)
    return (
      <Behaviour
        d={d}
        refresh={refresh}
        Table={Table}
        back={(aid) => {
          mode(false);
          if (aid) {
            change("Alerts");
            panel(aid);
          }
        }}
      />
    );
  return (
    <>
      <div className="row">
        <button className="primary" onClick={() => mode(true)}>
          Behaviour analysis
        </button>
        <small>ML · Sign-ins and permissions</small>
      </div>
      <div className="metrics">
        {[
          ["Open alerts", open, Activity, "Alerts", "Open"],
          ["Critical open", critical, OctagonAlert, "Alerts", "Critical"],
          ["Active incidents", incidents, Siren, "Incidents", "Open"],
          ["Resolved", done, ShieldCheck, "Incidents", "Resolved"],
        ].map(([k, list, Icon, t, f]) => (
          <button
            key={k}
            aria-pressed={tab === t && filter === f}
            onClick={() => change(t, f)}
          >
            <Icon size={19} />
            {k}
            <strong>{list.length}</strong>
          </button>
        ))}
      </div>
      <div className="socgrid">
        <section>
          <h3>Open alerts by rule</h3>
          {Object.keys(meanings).map((k) => {
            const n = open.filter((a) => a.rule === k).length;
            return (
              <button
                key={k}
                className="bar"
                onClick={() => {
                  change("Alerts", "Open");
                  choose(k);
                }}
              >
                {k}
                <span>
                  <i
                    style={{
                      width: (100 * n) / Math.max(open.length, 1) + "%",
                    }}
                  />
                </span>
                <b>{n}</b>
              </button>
            );
          })}
        </section>
        <section className="dispatch">
          <div className="row">
            <h3>Priority queue</h3>
            <Radio size={18} />
          </div>
          {open.slice(0, 3).map((a) => (
            <button key={a.aid} onClick={() => panel(a.aid)}>
              {severity(a.severity)}
              <span>
                {a.rule}
                <small>
                  {a.name} · A{a.aid}
                </small>
              </span>
              <ArrowUpRight size={15} />
            </button>
          ))}
          {!open.length && <p>No open alerts.</p>}
        </section>
      </div>
      <div className="row">
        <div className="filters">
          {["Alerts", "Incidents", "Telemetry", "Activity"].map((t) => (
            <button
              className={t === tab ? "primary" : ""}
              key={t}
              onClick={() => change(t, t === "Alerts" ? "Open" : "All")}
            >
              {t}
            </button>
          ))}
        </div>
        <div className="actions">
          {admin && <button onClick={() => panel("demo")}>Run scenario</button>}
          <Export
            kind={
              tab === "Activity"
                ? "timeline"
                : tab === "Telemetry"
                  ? "telemetry"
                  : "alerts"
            }
          />
        </div>
      </div>
      {msg && (
        <p className="notice" role="status">
          {msg}
        </p>
      )}
      <div className="tools">
        <input
          placeholder="Search records"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        {["Alerts", "Incidents"].includes(tab) && (
          <>
            <select
              aria-label="Status"
              value={filter}
              onChange={(e) => pick(e.target.value)}
            >
              {[
                "All",
                "Open",
                "Critical",
                "New",
                "Investigating",
                "Confirmed",
                "Contained",
                "Resolved",
                "Dismissed",
              ].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
            <select
              aria-label="Rule"
              value={rule}
              onChange={(e) => choose(e.target.value)}
            >
              {["All rules", ...Object.keys(meanings)].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </>
        )}
        <button onClick={() => change(tab)}>Clear filters</button>
      </div>
      {tab === "Telemetry" ? (
        <Table key={tab + q} rows={d.telemetry.filter(matches)} cols={events} />
      ) : tab === "Activity" ? (
        <Table
          key={tab + q}
          rows={d.timeline.filter(matches)}
          cols={{
            Alert: (t) => "A" + t.aid,
            Actor: "actor",
            Action: "action",
            Notes: "note",
            "Logged · IST": (t) => stamp(t.logged),
          }}
        />
      ) : (
        <Table
          key={tab + q + rule + filter}
          rows={rows}
          cols={cols}
          onPick={(r) => panel(r.aid)}
        />
      )}
      <p className="auditnote">
        Sign-ins are simulated in independent runs. Admin grants are recorded
        when first observed in this workspace. CSV exports include all rows for
        the selected dataset.
      </p>
      {detail !== null && (
        <div className="overlay">
          <form role="dialog" className="caseform" onSubmit={submit}>
            <div className="row">
              <small>
                {row ? "A" + row.aid + " · " + row.status : "SYNTHETIC EVENTS"}
              </small>
              <button type="button" disabled={busy} onClick={() => panel(null)}>
                Back to queue
              </button>
            </div>
            {detail === "demo" ? (
              <>
                <h2>Run sign-in scenario</h2>
                <p>
                  Creates synthetic records on the previous IST day. No external
                  sign-in is attempted.
                </p>
                <label>
                  Employee
                  <select name="employee">
                    {[...d.people]
                      .sort((a, b) => a.id - b.id)
                      .map((p) => (
                        <option key={p.id} value={p.id}>
                          #{p.id} · {p.name} ·{" "}
                          {p.active ? "Active" : "Departed"}
                        </option>
                      ))}
                  </select>
                </label>
                <label>
                  Scenario
                  <select name="scenario">
                    <option value="Recovery">
                      Five failures, then success
                    </option>
                    <option value="Failures">Five failures</option>
                    <option value="Unfamiliar">
                      Unfamiliar sign-in · ML demo
                    </option>
                    <option value="Night">Late-night success</option>
                    <option value="Normal">Daytime success</option>
                  </select>
                </label>
                <button disabled={busy} className="primary">
                  Generate events
                </button>
              </>
            ) : (
              row && (
                <>
                  <h2>
                    {row.rule} {severity(row.severity)}
                  </h2>
                  <p>
                    {row.name} · #{row.employee} · {row.app} · {row.source}
                  </p>
                  <p>{meanings[row.rule]}</p>
                  {row.ml_version && (
                    <p className="route">
                      {row.ml_version} · {row.ml_score.toFixed(4)} above{" "}
                      {row.ml_threshold.toFixed(4)} · {row.ml_note}
                    </p>
                  )}
                  {row.incident && (
                    <p className="route">
                      Incident {row.incident}{" "}
                      {row.cid
                        ? " · Risk G" + row.cid + " · " + row.risk_phase
                        : ""}
                    </p>
                  )}
                  {row.gid && (
                    <p>
                      Grant #{row.gid} · {row.grant_live ? "Live" : "Inactive"}
                    </p>
                  )}
                  {go && (
                    <div className="actions">
                      <button
                        type="button"
                        onClick={() => {
                          go(1);
                          profile(row.employee);
                        }}
                      >
                        Employee profile
                      </button>
                      {row.cid && (
                        <button type="button" onClick={() => go(9)}>
                          Risk register
                        </button>
                      )}
                    </div>
                  )}
                  {row.incident && (
                    <button
                      type="button"
                      onClick={async () => {
                        const result = await call(
                          "monitor/incidents/" + row.aid + "/report",
                        );
                        if (!result.ok) return warn("Report unavailable.");
                        const a = document.createElement("a");
                        a.href = URL.createObjectURL(await result.blob());
                        a.download = "Incident-" + row.incident + ".html";
                        a.click();
                        setTimeout(() => URL.revokeObjectURL(a.href), 3000);
                      }}
                    >
                      Download incident report
                    </button>
                  )}
                  <h3>Source evidence</h3>
                  {row.evidence
                    .map((id) => d.telemetry.find((t) => t.sid === id))
                    .map((t) => (
                      <div className="entry row" key={t.sid}>
                        <b>
                          E{t.sid} · {t.kind}
                        </b>
                        <span>{stamp(t.observed)} IST</span>
                      </div>
                    ))}
                  <h3>Investigation history</h3>
                  {d.timeline
                    .filter((t) => t.aid === row.aid)
                    .map((t) => (
                      <div className="entry" key={t.step}>
                        <small>
                          {stamp(t.logged)} IST · {t.actor}
                        </small>
                        <p>
                          <b>{t.action}</b> · {t.note}
                        </p>
                      </div>
                    ))}
                  {analyst && actions[row.status] && !action && (
                    <div className="actions">
                      {actions[row.status].map((k) => (
                        <button
                          key={k}
                          type="button"
                          className={k === "Dismiss" ? "danger" : "primary"}
                          onClick={() => edit(k)}
                        >
                          {k}
                        </button>
                      ))}
                    </div>
                  )}
                  {!analyst && <p>Sign in as analyst to record a decision.</p>}
                  {action && (
                    <>
                      <label>
                        {guidance[action]}
                        <textarea
                          name="reason"
                          required
                          minLength={8}
                          maxLength={200}
                        />
                      </label>
                      <div className="actions">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => {
                            edit("");
                            warn("");
                          }}
                        >
                          Cancel
                        </button>
                        <button className="primary" disabled={busy}>
                          Save {action.toLowerCase()}
                        </button>
                      </div>
                    </>
                  )}
                </>
              )
            )}
            <p className="danger" role="alert">
              {warning}
            </p>
          </form>
        </div>
      )}
    </>
  );
}
