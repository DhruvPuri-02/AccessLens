import React, { useState } from "react";
import {
  Download,
  ClipboardList,
  FileCheck2,
  CalendarClock,
  ShieldAlert,
} from "lucide-react";
import { call, Export } from "./workflow.jsx";
const date = (t) => new Date(t).toLocaleString();
const chip = (s) => (
  <span
    className={
      "tag " +
      (["Effective", "Closed"].includes(s)
        ? "green"
        : s === "Ineffective"
          ? "red"
          : s === "No population"
            ? ""
            : "gold")
    }
  >
    {s}
  </span>
);
const refs = { iso: "ISO 27001:2022", nist: "NIST CSF 2.0", soc: "SOC 2" };
async function download() {
  const r = await call("audit/report");
  if (!r.ok) return alert("Report unavailable");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(await r.blob());
  a.download = "AccessLens-audit.html";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
export default function Audit({ d, Table, refresh, go }) {
  const [view, show] = useState("Readiness"),
    [modal, set] = useState(null),
    [msg, note] = useState(""),
    [error, warn] = useState(""),
    [busy, lock] = useState(false),
    [ref, choose] = useState("iso"),
    [filter, focus] = useState("All");
  const admin = d.user === "admin",
    review = d.user === "reviewer",
    rows = d.compliance;
  const open = d.findings.filter((f) => f.progress !== "Closed");
  function launch(action, r) {
    note("");
    warn("");
    set({ action, r });
  }
  const { action, r } = modal || {};
  const assessment = action === "Assess",
    capture = action === "Collect",
    control = assessment || capture,
    summary = action === "Details";
  const sample = control && d.evidence.find((e) => e.eid === r.eid);
  const current = rows.filter(
    (t) =>
      filter === "All" ||
      (filter === "Gaps" ? t.exceptions > 0 : t.readiness === filter),
  );
  function switchTo(v, f = "All") {
    show(v);
    focus(f);
  }
  async function submit(e) {
    e.preventDefault();
    lock(true);
    warn("");
    let body = Object.fromEntries(new FormData(e.currentTarget));
    let path = capture
      ? "capture/" + r.code
      : assessment
        ? "review/" + r.eid
        : "findings/" + r.fid;
    if (!control) body = { ...body, action, revision: r.revision };
    try {
      const response = await call("audit/" + path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const out = await response.json();
      if (!response.ok)
        throw Error(
          typeof out.detail === "string"
            ? out.detail
            : "Check all required fields and the deadline.",
        );
      note(
        out.fid
          ? "Opened finding F" + out.fid
          : out.eid
            ? "Saved evidence E" + out.eid
            : "F" + r.fid + " · " + out.progress,
      );
      set(null);
      await refresh().catch(() => note("Saved. Refresh to update the audit."));
    } catch (e) {
      warn(e.message);
    } finally {
      lock(false);
    }
  }
  return (
    <>
      <div className="metrics">
        {[
          [
            "Controls with gaps",
            rows.filter((x) => x.exceptions).length,
            ShieldAlert,
            "Readiness",
            "Gaps",
          ],
          [
            "Rated effective",
            rows.filter((x) => x.readiness === "Effective").length,
            FileCheck2,
            "Readiness",
            "Effective",
          ],
          ["Open findings", open.length, ClipboardList, "Findings", "Open"],
          [
            "Overdue actions",
            open.filter((f) => f.overdue).length,
            CalendarClock,
            "Findings",
            "Overdue",
          ],
        ].map(([label, n, Icon, v, f]) => (
          <button key={label} onClick={() => switchTo(v, f)}>
            <Icon size={19} />
            {label}
            <strong>{n}</strong>
          </button>
        ))}
      </div>
      <div className="row">
        <div className="filters">
          {["Readiness", "Evidence", "Findings"].map((v) => (
            <button
              key={v}
              className={view === v ? "primary" : ""}
              onClick={() => switchTo(v)}
            >
              {v}
            </button>
          ))}
        </div>
        <button onClick={download}>
          <Download size={15} />
          Audit report · HTML
        </button>
      </div>
      {msg && (
        <p role="status" className="notice">
          {msg}
        </p>
      )}
      {filter !== "All" && (
        <button onClick={() => focus("All")}>{filter} · Clear filter ×</button>
      )}
      {view === "Readiness" && (
        <>
          <div className="row">
            <h3>Control testing</h3>
            <select
              aria-label="Framework"
              value={ref}
              onChange={(e) => choose(e.target.value)}
            >
              {Object.entries(refs).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <Table
            rows={current}
            cols={{
              Control: (t) => (
                <>
                  <b>
                    {t.code} · {t.objective}
                  </b>
                  <p>{t.procedure_text}</p>
                </>
              ),
              [refs[ref]]: (t) => <b>{t[ref]}</b>,
              Exceptions: (t) => (
                <>
                  {t.exceptions} / {t.population}
                  <br />
                  <small>{t.unit}</small>
                </>
              ),
              Readiness: (t) => chip(t.readiness),
              Action: (t) => (
                <div className="actions">
                  {admin && (
                    <button onClick={() => launch("Collect", t)}>
                      Collect
                    </button>
                  )}
                  {review &&
                    t.readiness === "Awaiting review" &&
                    ((
                      t.exceptions
                        ? t.affected.every((k) =>
                            open.some((f) => f.cid === k.cid),
                          )
                        : t.open_findings > 0
                    ) ? (
                      <button onClick={() => switchTo("Findings", "Open")}>
                        Review open findings
                      </button>
                    ) : (
                      <button
                        className="primary"
                        onClick={() => launch("Assess", t)}
                      >
                        Assess E{t.eid}
                      </button>
                    ))}
                  <button onClick={() => launch("Inspect", t)}>Inspect</button>
                </div>
              ),
            }}
          />
          <p className="auditnote">
            Each row tests one internal rule. The framework selector changes its
            reference. A missing population cannot be rated effective. Samples
            need retesting after 30 days or when their scope changes.
          </p>
        </>
      )}
      {view === "Evidence" && (
        <>
          <div className="row">
            <h3>Evidence library</h3>
            <Export kind="evidence" />
          </div>
          <Table
            rows={d.evidence}
            onPick={(t) => launch("Details", t)}
            cols={{
              Snapshot: (t) => "E" + t.eid + " · " + t.code,
              Reference: "reference",
              Collected: (t) => date(t.captured),
              Exceptions: (t) =>
                t.sample.exceptions + " / " + t.sample.population,
              Assessment: (t) => chip(t.verdict || "Unrated"),
            }}
          />
          <p className="auditnote">
            Open a snapshot to inspect the captured cases. Assess the latest
            eligible snapshot from Readiness.
          </p>
        </>
      )}
      {view === "Findings" && (
        <>
          <div className="row">
            <h3>Corrective actions</h3>
            <div className="actions">
              <Export kind="findings" />
              <Export kind="steps" />
            </div>
          </div>
          <Table
            rows={d.findings.filter(
              (t) =>
                filter === "All" ||
                (filter === "Overdue" ? t.overdue : t.progress !== "Closed"),
            )}
            cols={{
              Finding: (t) => (
                <>
                  <b>
                    F{t.fid} · {t.title}
                  </b>
                  <p>
                    {t.code} · E{t.eid} · G{t.cid}
                  </p>
                </>
              ),
              Owner: "owner",
              Due: (t) => (
                <span className={t.overdue ? "danger" : ""}>
                  {t.due}
                  {t.overdue ? " · overdue" : ""}
                </span>
              ),
              Status: (t) => chip(t.progress),
              Action: (t) => (
                <div className="actions">
                  <button onClick={() => launch("Timeline", t)}>History</button>
                  {admin && t.progress === "Open" && (
                    <button onClick={() => launch("Submit", t)}>
                      Submit fix
                    </button>
                  )}
                  {review && t.progress === "Submitted" && (
                    <>
                      <button onClick={() => launch("Return", t)}>
                        Return
                      </button>
                      <button onClick={() => launch("Close", t)}>Close</button>
                    </>
                  )}
                </div>
              ),
            }}
          />
        </>
      )}
      {modal && (
        <div className="overlay">
          <form
            className="caseform"
            role="dialog"
            aria-label={action}
            onSubmit={submit}
          >
            <div className="row">
              <small>
                {r.code} · {action}
              </small>
              <button type="button" disabled={busy} onClick={() => set(null)}>
                Dismiss
              </button>
            </div>
            <h2>{r.objective || r.title || r.reference}</h2>
            {(summary || action === "Inspect") && (
              <>
                {summary && (
                  <>
                    <p>
                      E{r.eid} · {r.collector} · {date(r.captured)}
                    </p>
                    <p>{r.notes}</p>
                    {r.reviewer && (
                      <p>
                        {r.verdict} · {r.reviewer} · {r.rationale}
                      </p>
                    )}
                  </>
                )}
                <p>{(r.sample || r).procedure_text}</p>
                <p>
                  {(r.sample || r).exceptions} exceptions in{" "}
                  {(r.sample || r).population} {(r.sample || r).unit}
                </p>
                {Object.keys(refs).map((k) => (
                  <span key={k} className="tag">
                    {refs[k]} · {(r.sample || r)[k]}
                  </span>
                ))}
                <h3>Linked cases</h3>
                {(r.sample || r).affected.map((t) => (
                  <p key={t.cid}>
                    G{t.cid} · {t.title}
                  </p>
                ))}
                <button type="button" onClick={() => go(9)}>
                  Open risk register
                </button>
              </>
            )}
            {capture && (
              <>
                <p>
                  Save the current {r.population} {r.unit} and {r.exceptions}{" "}
                  linked exceptions. A new snapshot replaces the previous one
                  for review. Earlier evidence stays available.
                </p>
                <label>
                  Evidence reference
                  <input
                    name="reference"
                    required
                    minLength={3}
                    maxLength={150}
                    placeholder="Example: HR reconciliation · Q4"
                  />
                </label>
              </>
            )}
            {assessment && (
              <>
                <p>
                  E{r.eid} · {sample.reference} · {sample.notes}
                </p>
                <p>
                  {r.exceptions} exceptions in {r.population} {r.unit} ·{" "}
                  {r.procedure_text}
                </p>
                {r.exceptions ? (
                  <>
                    <label>
                      Assessment
                      <select name="verdict">
                        <option>Partial</option>
                        <option>Ineffective</option>
                      </select>
                    </label>
                    <label>
                      Exception to investigate
                      <select required name="cid">
                        {r.affected
                          .filter((k) => !open.some((f) => f.cid === k.cid))
                          .map((k) => (
                            <option key={k.cid} value={k.cid}>
                              G{k.cid} · {k.title}
                            </option>
                          ))}
                      </select>
                    </label>
                    <div className="pair">
                      <label>
                        Owner
                        <input
                          name="owner"
                          required
                          minLength={2}
                          maxLength={80}
                        />
                      </label>
                      <label>
                        Due date
                        <input type="date" name="due" required min={d.today} />
                      </label>
                    </div>
                    <label>
                      Corrective action
                      <textarea
                        name="plan"
                        required
                        minLength={8}
                        maxLength={400}
                      />
                    </label>
                  </>
                ) : (
                  <>
                    <p>
                      Confirm the check operated effectively for this sample.
                    </p>
                    <input type="hidden" name="verdict" value="Effective" />
                  </>
                )}
              </>
            )}
            {!control && !summary && action !== "Inspect" && (
              <>
                <p>
                  F{r.fid} · G{r.cid} · {r.phase} ·{" "}
                  {r.present ? "Source exception is live" : "Source cleared"}
                </p>
                <p>{r.corrective_action}</p>
                {r.evidence && <p>Submitted evidence · {r.evidence}</p>}
                {action === "Timeline" && (
                  <>
                    {d.steps
                      .filter((t) => t.fid === r.fid)
                      .map((t) => (
                        <div className="entry" key={t.seq}>
                          <small>
                            {date(t.logged)} · {t.actor}
                          </small>
                          <p>
                            {t.action} · {t.note}
                          </p>
                        </div>
                      ))}
                    <button type="button" onClick={() => go(9)}>
                      Open risk register
                    </button>
                  </>
                )}
              </>
            )}
            {!["Inspect", "Details", "Timeline"].includes(action) && (
              <>
                <label>
                  {capture
                    ? "Collection notes"
                    : assessment
                      ? "Assessment rationale"
                      : action === "Submit"
                        ? "Remediation evidence"
                        : "Review notes"}
                  <input name="reason" required minLength={8} maxLength={200} />
                </label>
                <p role="alert" className="danger">
                  {error}
                </p>
                <button className="primary" disabled={busy}>
                  {capture
                    ? "Save snapshot"
                    : assessment
                      ? "Record assessment"
                      : "Confirm " + action.toLowerCase()}
                </button>
              </>
            )}
          </form>
        </div>
      )}
    </>
  );
}
