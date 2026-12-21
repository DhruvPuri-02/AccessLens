import React, { useState } from "react";
import { Plus, ArrowUpRight, ArrowLeft } from "lucide-react";
import { call, Export } from "./workflow.jsx";
const band = (n) =>
  n >= 20 ? "Critical" : n >= 12 ? "High" : n >= 6 ? "Medium" : "Low";
const steps = [1, 2, 3, 4, 5];
const badge = (n) => (
  <b className={"tag " + band(n)}>
    {n} · {band(n)}
  </b>
);
function Matrix({ rows, mode, setMode, cell, pick }) {
  return (
    <section className="matrix">
      <div className="row">
        <h3>Risk heatmap</h3>
        <select
          aria-label="Score type"
          value={mode}
          onChange={(e) => {
            setMode(e.target.value);
            pick("");
          }}
        >
          <option value="r">Residual</option>
          <option value="i">Inherent</option>
        </select>
      </div>
      <div className="chart">
        <span className="vertical">Likelihood</span>
        <div className="tiles">
          {[5, 4, 3, 2, 1].map((l) => (
            <React.Fragment key={l}>
              <small>{l}</small>
              {steps.map((i) => {
                const key = l + "-" + i,
                  n = rows.filter(
                    (r) => r[mode + "l"] === l && r[mode + "i"] === i,
                  ).length;
                return (
                  <button
                    key={i}
                    className={band(l * i)}
                    aria-label={
                      "Likelihood " + l + ", impact " + i + ", " + n + " risks"
                    }
                    aria-pressed={cell === key}
                    onClick={() => pick(key === cell ? "" : key)}
                  >
                    {n || "·"}
                  </button>
                );
              })}
            </React.Fragment>
          ))}
          <span />
          {steps.map((i) => (
            <small key={i}>{i}</small>
          ))}
        </div>
      </div>
      <center>Impact</center>
      <div className="scale">
        {["Low 1–5", "Medium 6–11", "High 12–19", "Critical 20–25"].map((s) => (
          <span key={s} className={"tag " + s.split(" ")[0]}>
            {s}
          </span>
        ))}
      </div>
    </section>
  );
}
function Assessment({ r, today }) {
  const [scores, set] = useState({
    il: r.il || 3,
    ii: r.ii || 3,
    rl: r.rl || 3,
    ri: r.ri || 3,
  });
  return (
    <>
      {!r.cid && (
        <label>
          Risk title
          <input required name="title" minLength={5} maxLength={130} />
        </label>
      )}
      <div className="pair">
        <label>
          Owner
          <input
            required
            name="owner"
            defaultValue={r.owner}
            minLength={2}
            maxLength={70}
          />
        </label>
        <label>
          Treatment deadline
          <input
            required
            type="date"
            name="due"
            defaultValue={r.due || today}
          />
        </label>
      </div>
      {["i", "r"].map((k) => (
        <div className="scoreline" key={k}>
          <b>{k === "i" ? "Inherent" : "Residual"}</b>
          {["l", "i"].map((v) => (
            <label key={v}>
              {v === "l" ? "Likelihood" : "Impact"}
              <select
                name={k + v}
                value={scores[k + v]}
                onChange={(e) => set({ ...scores, [k + v]: +e.target.value })}
              >
                {steps.map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
          ))}
          {badge(scores[k + "i"] * scores[k + "l"])}
        </div>
      ))}
      <p>
        Rate each factor from 1 to 5. Use existing controls to justify any
        reduction.
      </p>
      <label>
        Treatment
        <select
          name="treatment"
          defaultValue={r.treatment === "Assess" ? "Mitigate" : r.treatment}
        >
          {["Mitigate", "Avoid", "Transfer", "Accept"].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </label>
      <label>
        Action plan and existing controls
        <textarea
          name="plan"
          minLength={8}
          required
          maxLength={500}
          defaultValue={r.plan}
        />
      </label>
      <p>
        Accept sends this case for independent review. Editing an accepted case
        replaces the approval.
      </p>
    </>
  );
}
export default function Risks({ d, refresh, Table, go, profile }) {
  const [id, select] = useState(null),
    [mode, setMode] = useState("r"),
    [cell, pick] = useState(""),
    [scope, filter] = useState("Unclosed"),
    [owner, assign] = useState(""),
    [q, search] = useState(""),
    [action, edit] = useState(""),
    [error, warn] = useState(""),
    [busy, wait] = useState(false),
    [msg, note] = useState("");
  const rows = d.risks,
    live = rows.filter((r) => r.status !== "Closed"),
    item = rows.find((r) => r.cid === id) || {};
  const admin = d.user === "admin",
    review = d.user === "reviewer";
  const groups = {
    Unclosed: live,
    Critical: live.filter((r) => r.residual >= 20),
    Overdue: live.filter((r) => r.overdue),
    "To review": live.filter((r) =>
      ["Verify", "Pending acceptance"].includes(r.status),
    ),
  };
  const base = (groups[scope] || rows.filter((r) => r.status === scope)).filter(
    (r) =>
      (!owner || owner === r.owner) &&
      (
        "G" +
        r.cid +
        " " +
        r.title +
        " " +
        r.code +
        " " +
        r.owner +
        " " +
        r.subject
      )
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  const visible = base.filter(
    (r) => !cell || r[mode + "l"] + "-" + r[mode + "i"] === cell,
  );
  function open(r, a = "") {
    select(r.cid || 0);
    edit(a);
    warn("");
    note("");
  }
  function choose(s) {
    filter(s);
    pick("");
    assign("");
    search("");
  }
  async function submit(e) {
    e.preventDefault();
    warn("");
    wait(true);
    const data = {
      ...Object.fromEntries(new FormData(e.currentTarget)),
      version: item.version || 0,
    };
    if (action !== "Assess") data.action = action;
    try {
      const res = await call(
        "risks/" + id + (action === "Assess" ? "" : "/decision"),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        },
      );
      const out = await res.json();
      if (!res.ok)
        throw Error(
          typeof out.detail === "string"
            ? out.detail
            : "Check the dates, reason and required inputs.",
        );
      select(null);
      edit("");
      note("G" + out.cid + " saved.");
      choose("Unclosed");
      await refresh().catch(() =>
        note("Saved. Refresh to reload the register."),
      );
    } catch (e) {
      warn(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <>
      {msg && <p className="notice">{msg}</p>}
      <div className="metrics">
        {Object.entries(groups).map(([k, list]) => (
          <button key={k} onClick={() => choose(k)} aria-pressed={scope === k}>
            {k === "Critical" ? "Critical residual" : k}
            <strong>{list.length}</strong>
          </button>
        ))}
      </div>
      <div className="riskpanels">
        <Matrix
          rows={base}
          mode={mode}
          setMode={setMode}
          cell={cell}
          pick={pick}
        />
        <section>
          <h3>Risk ownership</h3>
          <p>
            Case counts for the current filters. Select a team to narrow the
            register.
          </p>
          {[...new Set(base.map((r) => r.owner))]
            .map((o) => [o, base.filter((r) => r.owner === o).length])
            .sort((a, b) => b[1] - a[1])
            .slice(0, 6)
            .map(([o, n]) => (
              <button
                key={o}
                className="bar"
                onClick={() => assign(owner === o ? "" : o)}
              >
                {o}
                <span>
                  <i style={{ width: (100 * n) / base.length + "%" }} />
                </span>
                <b>{n}</b>
              </button>
            ))}
          <p>
            Each heatmap cell counts cases. Select a cell to inspect them below.
            Likelihood × impact gives the severity score.
          </p>
        </section>
      </div>
      <div className="row">
        <h3>
          {visible.length} cases {cell && " · " + cell.replace("-", " × ")}
        </h3>
        <div className="actions">
          <Export kind="history" />
          {admin && (
            <button className="primary" onClick={() => open({}, "Assess")}>
              <Plus size={15} />
              New risk
            </button>
          )}
        </div>
      </div>
      <div className="tools">
        <input
          placeholder="Search case or control"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Case status"
          value={scope}
          onChange={(e) => {
            filter(e.target.value);
            pick("");
          }}
        >
          {[
            ...Object.keys(groups),
            "Open",
            "In treatment",
            "Pending acceptance",
            "Accepted",
            "Expired",
            "Verify",
            "Closed",
          ].map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select
          aria-label="Case owner"
          value={owner}
          onChange={(e) => assign(e.target.value)}
        >
          <option value="">All owners</option>
          {[...new Set(rows.map((r) => r.owner))].map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
        <button onClick={() => choose("Unclosed")}>Clear filters</button>
      </div>
      <Table
        key={scope + q + cell + owner}
        rows={visible}
        onPick={(r) => open(r)}
        cols={{
          Case: (r) => (
            <>
              <b>{r.title}</b>
              <br />
              <small>
                G{r.cid} · {r.code}
              </small>
            </>
          ),
          Owner: "owner",
          Inherent: (r) => r.inherent,
          Residual: (r) => badge(r.residual),
          Status: "status",
          Deadline: (r) => (
            <span className={r.overdue ? "danger" : ""}>
              {r.deadline}
              {r.overdue ? " · overdue" : ""}
            </span>
          ),
        }}
      />
      {id !== null && (
        <div className="overlay">
          <form
            className="caseform"
            role="dialog"
            aria-label="Risk case"
            onSubmit={submit}
          >
            <div className="row">
              <small>
                {id ? "G" + id + " · " + item.code : "MANUAL ENTRY"}
              </small>
              <button
                disabled={busy}
                type="button"
                onClick={() => select(null)}
              >
                Dismiss
              </button>
            </div>
            <h2>{item.title || "New risk"}</h2>
            {!action ? (
              <>
                <p>
                  {item.owner} · {item.status} · {item.deadline}
                </p>
                <div className="actions">
                  Inherent {badge(item.inherent)} → Residual{" "}
                  {badge(item.residual)}
                </div>
                <h3>{item.treatment}</h3>
                <p>{item.plan || "No action plan recorded yet."}</p>
                {item.subject && (
                  <p>
                    Source {item.subject} ·{" "}
                    {item.present ? "Finding still present" : "Finding cleared"}
                  </p>
                )}
                <div className="actions">
                  {item.employee && (
                    <button
                      type="button"
                      onClick={() => {
                        go(1);
                        profile(item.employee);
                      }}
                    >
                      Employee #{item.employee}
                      <ArrowUpRight size={14} />
                    </button>
                  )}
                  {item.code === "AC-04" && (
                    <button type="button" onClick={() => go(8)}>
                      Inspect accounts
                    </button>
                  )}
                  {admin && !["Verify", "Closed"].includes(item.phase) && (
                    <button
                      type="button"
                      className="primary"
                      onClick={() => edit("Assess")}
                    >
                      Assess risk
                    </button>
                  )}
                  {review && item.phase === "Pending acceptance" && (
                    <>
                      <button type="button" onClick={() => edit("Return")}>
                        Return
                      </button>
                      <button
                        type="button"
                        className="primary"
                        onClick={() => edit("Accept")}
                      >
                        Accept risk
                      </button>
                    </>
                  )}
                  {review &&
                    (item.phase === "Verify" ||
                      (item.code === "Manual" &&
                        item.phase === "In treatment")) && (
                      <button
                        type="button"
                        className="primary"
                        onClick={() => edit("Close")}
                      >
                        Verify and close
                      </button>
                    )}
                </div>
                <h3>Decision history</h3>
                {d.history
                  .filter((h) => h.cid === id)
                  .map((h) => (
                    <div className="entry" key={h.seq}>
                      <small>
                        {new Date(h.at_time).toLocaleString()} · {h.actor}
                      </small>
                      <p>
                        <b>{h.phase}</b> · {h.note}
                      </p>
                      <small>
                        {h.snapshot.owner} · {h.snapshot.il * h.snapshot.ii} →{" "}
                        {h.snapshot.rl * h.snapshot.ri} ·{" "}
                        {h.snapshot.until_date || h.snapshot.due}
                      </small>
                    </div>
                  ))}
              </>
            ) : (
              <>
                {action === "Assess" && <Assessment r={item} today={d.today} />}
                {action === "Accept" && (
                  <label>
                    Accept through (1–90 days)
                    <input required name="until" type="date" />
                  </label>
                )}
                <label>
                  {action === "Close"
                    ? "Verification evidence"
                    : "Decision reason"}
                  <input name="reason" minLength={8} maxLength={200} required />
                </label>
                <p role="alert" className="danger">
                  {error}
                </p>
                <div className="actions">
                  {id > 0 && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => edit("")}
                    >
                      <ArrowLeft size={14} />
                      Back
                    </button>
                  )}
                  <button type="submit" className="primary" disabled={busy}>
                    {action === "Assess"
                      ? "Save assessment"
                      : "Confirm " + action.toLowerCase()}
                  </button>
                </div>
              </>
            )}
          </form>
        </div>
      )}
    </>
  );
}
