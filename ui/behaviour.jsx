import React, { useEffect, useState } from "react";
import { ArrowLeft, Download, ArrowUpRight } from "lucide-react";
import { call } from "./workflow.jsx";
const percent = (n) => (100 * n).toFixed(1) + "%";
const fixed = (n) => n.toFixed(4);
const clock = (t) =>
  new Date(t).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" });
function Evaluation({ model }) {
  const scores = Object.entries(model.measures);
  return (
    <>
      <div className="row">
        <h3>Held-out evaluation</h3>
        <span className="tag">Synthetic · {model.testing} observations</span>
      </div>
      <div className="modelgrid">
        <section>
          <h3>F1 by detector</h3>
          {scores.map(([label, v]) => (
            <div key={label} className="modelbar">
              {label}
              <span>
                <i style={{ width: percent(v.f1) }} />
              </span>
              <b>{v.f1.toFixed(3)}</b>
            </div>
          ))}
          <p>Either flags a record if at least one detector flagged it.</p>
        </section>
        <section className="modelimpact">
          <h3>Added by the model</h3>
          <div className="row">
            <div>
              <strong>+{model.extra_true}</strong>True positives
            </div>
            <div>
              <strong>+{model.extra_false}</strong>False positives
            </div>
          </div>
          <p>
            {model.extra_true
              ? "Review the extra false positives before expanding alert coverage."
              : "The model found no additional labeled anomalies beyond the rules in this sample."}
          </p>
        </section>
      </div>
      <section className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Detector",
                "Precision",
                "Recall",
                "F1",
                "TP",
                "FP",
                "FN",
                "TN",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {scores.map(([label, v]) => (
              <tr key={label}>
                <td>
                  <b>{label}</b>
                </td>
                <td>{percent(v.precision)}</td>
                <td>{percent(v.recall)}</td>
                <td>{v.f1.toFixed(3)}</td>
                {["tp", "fp", "fn", "tn"].map((k) => (
                  <td key={k}>{v[k]}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <h3>How this run was built</h3>
      <p>
        Each detector uses 20,000 synthetic history records for profiles. The
        forest fits {model.training} additional examples. A separate set of{" "}
        {model.calibration} determines the 98th percentile threshold.{" "}
        {model.calibration_flags} calibration records exceeded it.
      </p>
      <p>
        The held-out sample contains {model.positives} injected examples.{" "}
        {model.kind === "Login"
          ? "The rule baseline checks time of day and prior failures for active users."
          : "The rule baseline checks the role catalog."}{" "}
        Labels describe the scenario generator. They cannot establish malicious
        intent or predict real-world accuracy.
      </p>
      <details>
        <summary>Reading the results</summary>Precision measures how often a
        flag matches an injected example. Recall measures the fraction of
        injected examples found. F1 balances both. TP and TN are correct
        positive and negative classifications. FP counts false alarms and FN
        counts missed positives.
      </details>
    </>
  );
}
export default function Behaviour({ d, Table, refresh, back }) {
  const [data, load] = useState(null),
    [kind, choose] = useState("Login"),
    [view, show] = useState("Candidates"),
    [q, search] = useState(""),
    [focus, filter] = useState("All flags"),
    [selected, select] = useState(null),
    [error, warn] = useState(""),
    [busy, lock] = useState(false);
  useEffect(() => {
    let mounted = true;
    load(null);
    select(null);
    warn("");
    call("ml")
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((x) => {
        if (mounted) load(x);
      })
      .catch(() => {
        if (mounted) warn("Scores unavailable. Refresh to retry.");
      });
    return () => {
      mounted = false;
    };
  }, [d]);
  async function download() {
    try {
      const response = await call("ml/export");
      if (!response.ok) throw Error();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(await response.blob());
      a.download = "AccessLens-evaluation.zip";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    } catch {
      warn("Evaluation export unavailable.");
    }
  }
  async function promote(e) {
    e.preventDefault();
    lock(true);
    warn("");
    try {
      const res = await call("ml/" + kind + "/" + selected.record_id, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          reason: new FormData(e.currentTarget).get("reason"),
        }),
      });
      const out = await res.json();
      if (!res.ok)
        throw Error(
          typeof out.detail === "string"
            ? out.detail
            : "Enter a review note of at least eight characters.",
        );
      await refresh().catch(() => {
        throw Error("Saved. Refresh to see the new alert.");
      });
      back(out.aid);
    } catch (e) {
      warn(e.message);
    } finally {
      lock(false);
    }
  }
  const group = data?.[kind],
    login = kind === "Login",
    r = selected;
  const rows = group?.flags.filter(
    (a) =>
      (focus === "All flags" ||
        (focus === "Model only" ? !a.rule_hit : a.rule_hit)) &&
      [a.name, a.employee, a.app, a.privilege, a.source, a.batch, a.record_id]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  return (
    <>
      <div className="row">
        <button disabled={busy} onClick={() => back()}>
          <ArrowLeft size={15} />
          Monitoring
        </button>
        <button onClick={download} disabled={!data}>
          <Download size={15} />
          Evaluation data
        </button>
      </div>
      <div className="row">
        <h2>Behaviour analysis</h2>
        <span className="tag">Isolation Forest · Synthetic profiles</span>
      </div>
      {!r && error && <p role="alert">{error}</p>}
      {!group ? (
        <p role="status">
          {!error && "Preparing both models and scoring the workspace…"}
        </p>
      ) : (
        <>
          <div className="row">
            <div className="filters">
              {["Login", "Permission"].map((k) => (
                <button
                  key={k}
                  onClick={() => {
                    choose(k);
                    filter("All flags");
                    search("");
                  }}
                  className={kind === k ? "primary" : ""}
                >
                  {k === "Login" ? "Sign-ins" : "Permissions"}
                </button>
              ))}
            </div>
            <div className="filters">
              {["Candidates", "Evaluation"].map((k) => (
                <button
                  key={k}
                  className={k === view ? "activeModel" : ""}
                  onClick={() => show(k)}
                >
                  {k}
                </button>
              ))}
            </div>
          </div>
          {view === "Evaluation" ? (
            <Evaluation model={group.report} />
          ) : (
            <>
              <div className="metrics executive">
                {[
                  ["Scored", group.total, "All flags"],
                  ["Model flags", group.flags.length, "All flags"],
                  ["Also flagged by rules", group.overlap, "Both"],
                  [
                    "Model only",
                    group.flags.length - group.overlap,
                    "Model only",
                  ],
                ].map(([label, n, f]) => (
                  <button key={label} onClick={() => filter(f)}>
                    {label}
                    <strong>{n.toLocaleString()}</strong>
                  </button>
                ))}
              </div>
              <p>
                Review scores above {fixed(group.report.threshold)}. Higher
                scores mean more unusual patterns.{" "}
                {login
                  ? "Each record is a successful sign-in."
                  : "Each record is a live grant. The rule checks role eligibility."}{" "}
                Select a row to inspect the inputs.
              </p>
              <div className="tools">
                <input
                  placeholder="Search flags"
                  value={q}
                  onChange={(e) => search(e.target.value)}
                />
                <select
                  aria-label="Detection overlap"
                  value={focus}
                  onChange={(e) => filter(e.target.value)}
                >
                  {["All flags", "Both", "Model only"].map((k) => (
                    <option key={k}>{k}</option>
                  ))}
                </select>
              </div>
              <Table
                key={kind + focus + q}
                rows={rows}
                onPick={(t) => {
                  select(t);
                  warn("");
                }}
                cols={{
                  Identity: (t) => (
                    <>
                      <b>{t.name}</b>
                      <br />
                      <small>
                        #{t.employee} · {t.job}
                      </small>
                    </>
                  ),
                  Record: (t) => (
                    <>
                      {t.app}
                      <br />
                      <small>{login ? t.source : t.privilege}</small>
                    </>
                  ),
                  Score: (t) => <b>{fixed(t.score)}</b>,
                  Detection: (t) => (
                    <span className={"tag " + (t.rule_hit ? "" : "gold")}>
                      {t.rule_hit ? "Both" : "Model only"}
                    </span>
                  ),
                  Alert: (t) => (t.alert_id ? "A" + t.alert_id : "—"),
                  " ": () => <ArrowUpRight size={15} />,
                }}
              />
              {login && !group.flags.some((t) => !t.rule_hit) && (
                <p className="route">
                  For an ML-only example, an admin can run the Unfamiliar
                  sign-in scenario for employee #1 under Monitoring.
                </p>
              )}
            </>
          )}
        </>
      )}
      {r && (
        <div className="overlay">
          <form className="caseform" role="dialog" onSubmit={promote}>
            <div className="row">
              <small>
                {r.profile} · {group.report.version}
              </small>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  select(null);
                  warn("");
                }}
              >
                Dismiss
              </button>
            </div>
            <h2>
              {r.name} · {r.app}
            </h2>
            <p>
              {login
                ? "E" +
                  r.record_id +
                  " · " +
                  clock(r.observed) +
                  " IST · " +
                  r.source
                : "Grant #" + r.record_id + " · " + r.privilege + " · " + r.job}
            </p>
            <p className="route">
              Score {fixed(r.score)} · Threshold {fixed(r.threshold)} ·{" "}
              {r.rule_hit ? "Also flagged by rules" : "Model only"}
            </p>
            <p>
              {login
                ? "Usual hour " +
                  Math.floor(r.usual_hour) +
                  ":" +
                  String(Math.floor((r.usual_hour % 1) * 60)).padStart(2, "0") +
                  " IST · " +
                  r.failures.length +
                  " preceding failures. Unfamiliar source equals 1 for an uncommon address."
                : "Higher rarity means a less common pattern among role peers. Personal novelty equals 1 for a permission missing from the profile."}
            </p>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Feature</th>
                    <th>Value</th>
                    <th>Median</th>
                    <th>Δ score</th>
                  </tr>
                </thead>
                <tbody>
                  {r.details.map((f) => (
                    <tr key={f.feature}>
                      <td>{f.feature}</td>
                      <td>{f.value}</td>
                      <td>{f.median}</td>
                      <td>
                        {f.delta > 0 ? "+" : ""}
                        {f.delta}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p>
              Positive Δ means that replacing this value with its training
              median lowered the score. The effects can overlap.
            </p>
            {r.alert_id ? (
              <button type="button" onClick={() => back(r.alert_id)}>
                Open alert A{r.alert_id}
              </button>
            ) : d.user === "analyst" ? (
              <>
                <label>
                  Why should this be investigated?
                  <textarea
                    name="reason"
                    minLength={8}
                    maxLength={200}
                    required
                  />
                </label>
                <button disabled={busy} className="primary">
                  Create monitoring alert
                </button>
              </>
            ) : (
              <p>An analyst can send this record to the investigation queue.</p>
            )}
            <p role="alert" className="danger">
              {error}
            </p>
          </form>
        </div>
      )}
    </>
  );
}
