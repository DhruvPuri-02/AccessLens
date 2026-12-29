import React, { useState } from "react";
import {
  Fingerprint,
  Download,
  RefreshCw,
  LogOut,
  KeyRound,
} from "lucide-react";

import Keycloak from "keycloak-js";
let token = "",
  provider = null,
  init = null;
async function initialize() {
  const r = await fetch("/api/auth/config", { cache: "no-store" });
  if (!r.ok) throw Error("Configuration unavailable");
  const config = await r.json();
  if (config.mode === "demo") return "demo";
  provider = new Keycloak({
    url: config.server,
    realm: config.realm,
    clientId: config.clientId,
  });
  const signed = await provider.init({
    pkceMethod: "S256",
    checkLoginIframe: false,
    flow: "standard",
    redirectUri: location.origin + "/",
  });
  return signed ? "signed" : "keycloak";
}
let leaving = false;
async function signout() {
  if (leaving) return;
  leaving = true;
  token = "";
  if (provider?.authenticated) {
    try {
      await provider.updateToken(10);
      await fetch("/api/auth/logout", {
        method: "POST",
        credentials: "omit",
        headers: { Authorization: "Bearer " + provider.token },
        signal: AbortSignal.timeout(5000),
      });
    } catch {
      /* Still end the identity-provider session when the API is unavailable. */
    }
    try {
      await provider.logout({ redirectUri: location.origin + "/" });
      return;
    } catch {
      provider.clearToken();
    }
  }
  location.replace(location.origin + "/");
}
export async function call(path, opts = {}) {
  let authorization = "Basic " + token;
  if (provider) {
    try {
      await provider.updateToken(30);
    } catch {
      provider.clearToken();
      location.replace("/");
      throw Error("Sign in again");
    }
    authorization = "Bearer " + provider.token;
  }
  const response = await fetch("/api/" + path, {
    ...opts,
    credentials: "omit",
    cache: "no-store",
    headers: { ...opts.headers, Authorization: authorization },
  });
  if (provider && response.status === 401) await signout();
  return response;
}
const roles = {
  admin: "Manage identities, access and remediation.",
  reviewer: "Review access, evidence and risk decisions.",
  auditor: "Inspect records and download reports.",
  analyst: "Investigate alerts and unusual behaviour.",
  manager: "Review requests for Finance and Sales.",
  director: "Review Engineering and HR requests.",
  security: "Review elevated permissions.",
};
export function Login({ refresh }) {
  const [warning, set] = useState(""),
    [mode, switchMode] = useState("loading"),
    [role, choose] = useState("admin"),
    [busy, wait] = useState(false);
  React.useEffect(() => {
    init ??= initialize();
    init
      .then(async (state) => {
        if (state === "signed") {
          await refresh();
        } else switchMode(state);
      })
      .catch(() => {
        switchMode("failed");
        set(
          "Unable to start this session. Check the identity service and role assignment.",
        );
      });
  }, []);
  async function login(e) {
    e.preventDefault();
    wait(true);
    set("");
    try {
      if (mode === "keycloak") {
        await provider.login({ redirectUri: location.origin + "/" });
        return;
      }
      if (mode === "failed") {
        await signout();
        return;
      }
      const f = new FormData(e.currentTarget);
      token = btoa(role + ":" + f.get("password"));
      await refresh();
    } catch {
      token = "";
      set("Sign-in failed. Check your account and password, then try again.");
    } finally {
      wait(false);
    }
  }
  return (
    <div className="signin">
      <div className="brandpanel">
        <div className="wordmark">
          <Fingerprint size={36} />
          AccessLens
        </div>
        <div>
          <div className="eyebrow">
            NORTHSTAR &nbsp; / &nbsp; IDENTITY GOVERNANCE
          </div>
          <h1>
            Who has access,
            <br />
            and why?
          </h1>
          <p>
            Review permissions, investigate alerts and track risk decisions in
            one workspace.
          </p>
        </div>
        <div className="loginfoot">
          <span />
          Synthetic training environment
        </div>
      </div>
      <div className="entrypanel">
        <form onSubmit={login}>
          <small>WORKSPACE SIGN-IN</small>
          <h2>Welcome back</h2>
          {mode === "demo" ? (
            <>
              <label>
                Demo account
                <select
                  name="user"
                  value={role}
                  onChange={(e) => choose(e.target.value)}
                >
                  {Object.keys(roles).map((u) => (
                    <option key={u}>{u}</option>
                  ))}
                </select>
              </label>
              <p className="rolehint">{roles[role]}</p>
              <label>
                Password
                <input
                  type="password"
                  placeholder="Enter your password"
                  name="password"
                  required
                  autoComplete="current-password"
                />
              </label>
            </>
          ) : (
            <p>
              {mode === "keycloak"
                ? "Use your Keycloak account and authenticator app."
                : mode === "loading"
                  ? "Connecting…"
                  : ""}
            </p>
          )}
          <p role="alert" className="danger">
            {warning}
          </p>
          <button className="primary" disabled={busy || mode === "loading"}>
            {busy
              ? "Signing in…"
              : mode === "keycloak"
                ? "Continue with Keycloak"
                : mode === "failed"
                  ? "Start over"
                  : "Open workspace"}
          </button>
          <p className="hint">
            {mode === "demo"
              ? "Local demo · Account details are in README.md."
              : "AccessLens · Organization sign-in"}
          </p>
        </form>
      </div>
    </div>
  );
}
export function Session({ d, refresh }) {
  React.useEffect(() => {
    const limit = 20 * 60 * 1000;
    let last = Date.now();
    const check = () => {
      if (Date.now() - last >= limit) void signout();
    };
    const activity = () => {
      check();
      last = Date.now();
    };
    const timer = setInterval(check, 10000);
    const events = ["keydown", "pointerdown", "wheel"];
    events.forEach((e) => window.addEventListener(e, activity));
    document.addEventListener("visibilitychange", check);
    return () => {
      clearInterval(timer);
      events.forEach((e) => window.removeEventListener(e, activity));
      document.removeEventListener("visibilitychange", check);
    };
  }, []);

  return (
    <div className="actions">
      <span className="tag">{d.user}</span>
      <button onClick={() => refresh().catch(() => alert("Refresh failed"))}>
        <RefreshCw size={14} />
        Refresh
      </button>
      <button onClick={signout}>
        <LogOut size={14} />
        Sign out
      </button>
    </div>
  );
}
export function Export({ kind }) {
  return (
    <button
      onClick={async () => {
        const r = await call("report/" + kind);
        if (!r.ok) return alert("Export unavailable");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(await r.blob());
        a.download = kind + ".csv";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 3000);
      }}
    >
      <Download size={15} />
      Export {kind}
    </button>
  );
}
const stamp = (t) => (t ? new Date(t).toLocaleString() : "—");
function TicketForm({ d }) {
  const list = d.people.filter((r) => r.active).sort((a, b) => a.id - b.id);
  const [id, pick] = useState(list[0]?.id),
    [choice, choose] = useState(0);
  const person = list.find((r) => r.id === id);
  if (!person) return <p>No active employees</p>;
  const allowed = d.policy.filter((r) => r.job === person.job);
  if (person.job === "Developer")
    allowed.unshift({ app: "Repository", privilege: "Admin" });
  const options = allowed.filter(
    (r) =>
      !d.access.some(
        (g) => g.id === id && g.app === r.app && g.privilege === r.privilege,
      ),
  );
  const selected = options[choice],
    elevated = selected?.privilege === "Admin";
  return (
    <>
      <label>
        Employee
        <select
          name="employee"
          value={id}
          onChange={(e) => {
            pick(+e.target.value);
            choose(0);
          }}
        >
          {list.map((p) => (
            <option key={p.id} value={p.id}>
              #{p.id} · {p.name} · {p.job}
            </option>
          ))}
        </select>
      </label>
      <label>
        Available access
        <select
          required
          value={choice}
          onChange={(e) => choose(+e.target.value)}
        >
          {options.map((r, i) => (
            <option key={i} value={i}>
              {r.app} · {r.privilege}
            </option>
          ))}
        </select>
      </label>
      {selected && (
        <>
          <input type="hidden" name="app" value={selected.app} />
          <input type="hidden" name="privilege" value={selected.privilege} />
        </>
      )}
      <label>
        Duration
        <select name="minutes" key={String(elevated)}>
          {[
            [15, "15 minutes"],
            [60, "1 hour"],
            [1440, "1 day"],
            [10080, "7 days"],
            [43200, "30 days"],
          ]
            .filter(([v]) => !elevated || v <= 60)
            .map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
        </select>
      </label>
      <p className="route">
        Admin →{" "}
        {["Developer", "Recruiter"].includes(person.job)
          ? "Director"
          : "Manager"}{" "}
        {elevated ? "→ Security" : ""} → Temporary grant
      </p>
    </>
  );
}
export function Workflow({ d, refresh, page = 7, Table }) {
  const [modal, open] = useState(null),
    [msg, note] = useState(""),
    [error, warn] = useState(""),
    [busy, lock] = useState(false),
    [filter, set] = useState("All");
  const admin = d.user === "admin";
  function button(label, path, title, style = "") {
    return (
      <button
        className={style}
        onClick={() => {
          warn("");
          open({ label, path, title });
        }}
      >
        {label}
      </button>
    );
  }
  async function submit(e) {
    e.preventDefault();
    lock(true);
    try {
      const res = await call(modal.path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(e.currentTarget))),
      });
      const out = await res.json();
      if (!res.ok)
        throw Error(
          typeof out.detail === "string"
            ? out.detail
            : "Enter a valid reason of at least eight characters.",
        );
      open(null);
      note(
        out.rid
          ? "R" + out.rid + " sent for manager review."
          : "Saved · " + modal.title,
      );
      await refresh().catch(() => note("Saved. Refresh to update the queue."));
    } catch (e) {
      warn(e.message);
    } finally {
      lock(false);
    }
  }
  function actions(r) {
    const path = "requests/" + r.rid + "/",
      title = "R" + r.rid + " · " + r.name + " · " + r.app + " " + r.privilege;
    if (r.status === "Active" && admin)
      return button("Withdraw", "grants/" + r.gid + "/revoke", title, "danger");
    if (!["Manager", "Security"].includes(r.status)) return "—";
    if (admin) return button("Cancel request", path + "Cancel", title);
    if ((r.status === "Security" ? "security" : r.supervisor) !== d.user)
      return (
        "Awaiting " + (r.status === "Security" ? "security" : r.supervisor)
      );
    return (
      <div className="actions">
        {button("Approve", path + "Approve", title, "primary")}
        {button("Deny", path + "Deny", title, "danger")}
      </div>
    );
  }
  const tickets = d.requests;
  return (
    <>
      {msg && (
        <p role="status" className="notice">
          {msg}
        </p>
      )}
      {page === 7 && (
        <>
          <div className="row">
            <div className="filters">
              {["All", "Manager", "Security", "Active", "Closed"].map((f) => (
                <button
                  key={f}
                  className={filter === f ? "primary" : ""}
                  onClick={() => set(f)}
                >
                  {f} · {tickets.filter((r) => match(r, f)).length}
                </button>
              ))}
            </div>
            {admin &&
              button("New request", "requests", "Request access", "primary")}
          </div>
          <Table
            key={filter}
            rows={tickets.filter((r) => match(r, filter))}
            cols={{
              Request: (r) => (
                <>
                  <b>
                    R{r.rid} · {r.name}
                  </b>
                  <p>
                    {r.job} · #{r.employee}
                  </p>
                  {r.app} / {r.privilege} · {r.minutes} min
                </>
              ),
              Evidence: (r) => (
                <div className="evidence">
                  {r.reason}
                  <details>
                    <summary>Decision history</summary>Submitted by{" "}
                    {r.requested_by} · {stamp(r.created)}
                    <p>
                      {r.supervisor} · {r.manager_note || "No decision"} ·{" "}
                      {stamp(r.manager_at)}
                    </p>
                    {r.privilege === "Admin" && (
                      <p>
                        security · {r.security_note || "No decision"} ·{" "}
                        {stamp(r.security_at)}
                      </p>
                    )}
                    Grant {r.gid || "—"} · Ends {stamp(r.expires)}
                    <p>Closed {stamp(r.revoked)}</p>
                  </details>
                </div>
              ),
              Status: (r) => (
                <span
                  className={
                    "tag " +
                    (r.status === "Active"
                      ? "green"
                      : r.status === "Denied"
                        ? "red"
                        : "gold")
                  }
                >
                  {r.status}
                </span>
              ),
              Action: actions,
            }}
          />
          {!tickets.length && (
            <section className="empty">
              <KeyRound />
              <h3>No requests yet</h3>
              {admin
                ? "Try employee #3 and Repository Admin for a two-step approval."
                : "Requests assigned to your role will appear here."}
            </section>
          )}
        </>
      )}
      {page === 8 && (
        <>
          <h3>Control checks</h3>
          <Table
            rows={d.controls}
            cols={{
              ID: "code",
              Objective: "objective",
              Exceptions: (r) => (
                <span className={"tag " + (r.exceptions ? "gold" : "green")}>
                  {r.exceptions} {r.unit}
                </span>
              ),
            }}
          />
          <div className="row">
            <h3>External account reconciliation</h3>
            <Export kind="accounts" />
          </div>
          <Table
            rows={d.accounts}
            cols={{
              Login: "login",
              Application: "app",
              "HR match": (r) => r.name || "No match",
              Status: "status",
              Action: (r) =>
                admin && ["Departed", "Orphan"].includes(r.status)
                  ? button(
                      "Disable",
                      "accounts/" + r.login + "/disable",
                      r.login + " · " + r.app,
                      "danger",
                    )
                  : "—",
            }}
          />
        </>
      )}
      {modal && (
        <div className="overlay">
          <form onSubmit={submit}>
            <h2>{modal.label}</h2>
            <p>{modal.title}</p>
            {modal.path === "requests" && <TicketForm d={d} />}
            <label>
              Business reason
              <input
                name="reason"
                minLength={8}
                maxLength={200}
                required
                placeholder="Explain this action"
              />
            </label>
            <p role="alert" className="danger">
              {error}
            </p>
            <div className="actions">
              <button type="button" disabled={busy} onClick={() => open(null)}>
                Back
              </button>
              <button className="primary" disabled={busy}>
                Confirm
              </button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
function match(r, f) {
  return (
    f === "All" ||
    (f === "Closed"
      ? !["Manager", "Security", "Active"].includes(r.status)
      : r.status === f)
  );
}
