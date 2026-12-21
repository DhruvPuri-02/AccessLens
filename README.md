# AccessLens | Identity governance and access intelligence

A local portfolio lab for investigating access across a fictional company. React calls FastAPI, which reads PostgreSQL views and writes lifecycle events and review decisions in transactions. All names, accounts and activity are synthetic.

**v1.0.0** · 500 employees · 200 applications · 2,089 synthetic grants · 52 backend tests

[Architecture and data flow](docs/ARCHITECTURE.md) · [MFA and deployment](docs/DEPLOYMENT.md) · [Interview demo and résumé](docs/PORTFOLIO.md)

## Start on Windows

Install Docker Desktop with Linux containers and start it. Extract the ZIP, open the folder containing compose.yaml in VS Code and run in PowerShell:

```powershell
docker compose up --build
```

Open http://127.0.0.1:8000 and enter the credentials in the sign-in form. The first build downloads packages. The compiled React app is included.

| User | Local password | Permissions |
|---|---|---|
| admin | demo-admin | IAM administration, risk assessment, evidence collection and remediation |
| reviewer | demo-review | Read, export, certify grants, decide acceptance, assess controls and verify closure |
| auditor | demo-read | Read and export |
| manager | demo-manager | Analyst, Controller and Sales rep approvals |
| director | demo-director | Developer and Recruiter approvals |
| security | demo-security | Second approval on elevated requests |
| analyst | demo-analyst | Investigate alerts, record incident actions and export monitoring evidence |

Use Sign out to switch users. The React interface holds Basic credentials in memory until reload. These are public demo credentials. Keep the service on localhost and use only synthetic data.

From another terminal in the same folder:

```powershell
docker compose exec web python -m unittest -v
Get-Content analytics.sql | docker compose exec -T db psql -U postgres -d lens
docker compose down
```

The database volume survives shutdown. Tests create and remove their own randomly named schema. To start a separate clean demo after shutdown, use `docker compose -p lensfresh up --build`. Use the same project flag for subsequent commands on that copy.

## Phase 8 | Sign-in, interface and delivery

The overview highlights urgent access reviews. Grouped navigation and a mobile menu connect identity workflows, monitoring, compliance and analytics. Start with [Aditi's payment conflict](RISK-DEMO.md) to follow one finding from detection through independent review.

For the optional Keycloak lab, stop the ordinary demo first. Run the first command only once.

```powershell
python deploy/setup.py
docker compose -p lensmfa -f compose.yaml -f compose.mfa.yaml up --build
```

Wait for Keycloak, open http://127.0.0.1:8000/ and use admin with the generated LENS_ADMIN password from .env.mfa. Enrol an authenticator. This profile accepts bearer tokens only. The [deployment guide](docs/DEPLOYMENT.md) covers shutdown, hosted configuration, test results and limits.

## Phase 7 | Behaviour analysis and anomaly detection

Open Monitoring → Behaviour analysis as admin, reviewer or auditor. The analyst account opens Monitoring directly and is the only role allowed to promote flags. Both Isolation Forest models are trained locally on first use and cached in memory. The first load may take a few seconds.

- [Run the ML interview demo](ML-DEMO.md) using the Unfamiliar sign-in scenario. Compare rules, model and combined performance on two independent synthetic test sets.
- [Model card](MODEL-CARD.md) describes training, calibration, feature explanations, evaluation and limits. Profiles are synthetic. Workspace login and grant records are scored on demand.
- The [evaluation archive](evidence/phase7/AccessLens-evaluation.zip) and [sample review](evidence/phase7/review.json) document the exercise.
- Use docker compose up --build after upgrading so the new dependencies are installed. Reuse the same project name and database volume to retain earlier work.

## Phase 6 | Executive analytics

Use the **Analytics** tab as admin, reviewer or auditor. Follow the [analytics walkthrough](ANALYTICS-DEMO.md) to prioritize departments, trace a high-risk identity, measure the effect of remediation and explain the response metrics.

- The [sample management report](evidence/phase6/AccessLens-management.html) and [Power BI pack](evidence/phase6/AccessLens-PowerBI.zip) come from one simulated exercise. The [comparison](evidence/phase6/comparison.csv) shows both checkpoints.
- The dashboard starts with recorded history. Use Practice data to explore a separate 90-day series. Production incident timing cannot be inferred from a replay.
- insights.sql defines the views. reporting.py builds the executive HTML and ZIP exports. ui/insights.jsx contains the chart and drill-down. See [Power BI setup](POWER-BI.md) for the eight CSV datasets and DAX measures.
- The Power BI deliverable is an import pack. It does not include a PBIX file.

## Phase 5 | Security monitoring

Sign in as analyst to review the priority queue. Use [the SOC walkthrough](SOC-DEMO.md) to investigate six correlated sign-ins and follow the confirmed incident into the risk register. Open [the example incident report](evidence/phase5/Incident-I2.html) locally in a browser.

- A fresh seed produces 183 event records and 59 alerts. Two are critical. Imported admin grants account for 55 missing-approval alerts. The previous data and decisions remain in place when upgrading the same database volume.
- Monitoring is a local simulation. Only the admin can generate scenarios. Refresh to load changes from another session. Use the analyst role to record response actions.
- monitoring.sql, ui/monitor.jsx and the /api/monitor endpoints implement the workflow. The incident report renderer is in audit_report.py. Tests 29–35 cover SOC permissions, time windows, incident transitions, escalation, grant checks and report escaping.

## Phase 4 | Compliance and internal audit

Start with [the audit walkthrough](AUDIT-DEMO.md). Open Compliance as admin to capture a control sample, then sign in as reviewer to assess it. The dashboard links six IAM checks to selected ISO, NIST and SOC 2 references. These are internal readiness checks.

- [Sample audit report](evidence/phase4/AccessLens-audit.html) and supporting CSVs come from a synthetic run. Download the HTML file and open it locally.
- Run the test command above to exercise all 52 tests. The Docker build includes the Python modules and the bundled React interface.
- Existing data is preserved when you reuse the previous Compose project name and volume. Back up any important data before upgrading. New evidence and findings start empty.

## Phase 3 | Risk management

Open **Risk register** as admin. Follow [the risk walkthrough](RISK-DEMO.md) to investigate a payment conflict, verify remediation and export evidence. The fresh seed generates 212 cases, including 47 critical cases. Existing installations reflect their actual remaining findings.

- register.sql maps control exceptions to cases, reconciles changes and records snapshots. ui/risks.jsx contains the interactive 5×5 heatmap and treatment forms.
- evidence/phase3 contains a fresh register and selected history from the walkthrough. analytics.sql includes owner workload, heatmap counts and reconciliation checks.
- The risk register uses the existing PostgreSQL volume when the Compose project name is unchanged. Back up any data you want to keep before upgrading.

## Phase 2 | Access requests and controls

Start with [the interview walkthrough](DEMO.md) and the sample CSVs in evidence/. The original inventory demo follows below.

- All requests are time-bound. The assigned manager can approve role-allowed access for 1 minute to 30 days. The UI offers preset durations. Developer elevation to Repository Admin needs a second approval by security and lasts at most 60 minutes.
- Moves cancel pending requests, close temporary access and reconcile the new role. Departures also disable matched external accounts. Imported leavers and orphan accounts provide examples of missed cleanup.
- workflow.sql defines approval history, external accounts and six internal controls. analytics.sql includes approval latency and duration checks. Report timestamps are database timestamps. The monitoring screen uses IST. Other screens use browser-local times.
- Tests cover privileges, duplicate approval, expiry, out-of-scope access, role changes, account cleanup and conflicting payments. A GitHub Actions workflow runs the tests with Docker Compose. Run the commands above locally before publishing.
- Existing Phase 1 databases receive additive schema changes at startup. For a separate demo use a new Compose project name. Keep the original database for your own work.

## Five-minute inventory demo

1. Start on Overview. The fresh seed has 500 employee records, including 13 departures, 200 applications and 2,089 active grants. 157 people (31.4%) have findings and 46 meet the high-risk threshold. Categories overlap.
2. In Employees, search for Aditi Rao (#1). Her Analyst role permits creating payments. She can also approve them. This breaks the payment rule and exceeds her role. Mail has been inactive for 120 days.
3. Revoke Payments / Approve. Enter “Separate payment creation and approval” and confirm. The score falls from 95 to 20. The two payment findings clear together. Mail still needs investigation. Export Audit log and locate the decision.
4. In Employees, add a joiner as Developer. Move them to Recruiter. Repository access disappears, People access appears and common permissions remain. Offboard the employee and verify zero grants. Inspect the activity history.
5. Filter Employees by Leaver access to find imported exceptions. Use Remove residual access. Compare this with the immediate removal on normal offboarding.
6. In Certification, keep a justified grant. It leaves the pending queue and appears as Keep on the profile. Export reviews for the decision history. Open Role policy to compare the access with the employee’s role.

## How the rules work

| Condition | Points |
|---|---:|
| Departed employee retains any live grant | 70 |
| Same person can create and approve payments | 45 |
| Grant missing from allowed role policy | 30 |
| Most recent activity across live grants for an employee and app is at least 90 days old | 20 |

Each rule contributes once per employee, capped at 100. High risk starts at 70. These are illustrative weights. The score ranks cases for human review and is not a probability. New grants start their inactivity clock at provisioning. Workspace grants are allowed on request in the synthetic model and excluded from automatic provisioning.

A quarter is based on the database calendar. Each live grant without a decision in the current quarter is pending. Each grant accepts one decision per quarter. Keep does not suppress findings. Revoke closes the grant in the simulation. A kept grant can still be removed through offboarding or an incompatible move. Admins can also withdraw an active ticket from Requests, or use POST /api/grants/{gid}/revoke with a reason for any live grant. A new quarter opens reviews automatically on the next data load. Refresh to see changes from other sessions.

## Code tour

- schema.sql defines employees, apps, policy, grants, reviews and events. Read exposure first, then risk. The policy left join flags unmatched grants. EXISTS checks the opposite payment privilege. A window function calculates account inactivity.
- seed.sql generates the dataset. analytics.sql shows distinct-person counts, role comparisons and reviewer activity.
- main.py serves /api/state, /api/change, /api/report/{kind} and the React bundle. In demo mode, see /docs for interactive endpoints. CSV exports cover the entire selected dataset regardless of UI filters.
- test_project.py covers seeded counts, role checks, risk remediation, JML, leavers, review rollover, inactivity boundaries and CSV escaping.
- ui/app.jsx, ui/workflow.jsx and static/style.css contain the interface. After changing JSX, run `cd ui`, `npm ci`, `npm run build`, then return to the project root and rebuild Docker. The bundle includes third-party software listed in THIRD_PARTY.txt.

## Scope and portfolio use

This single-company simulation changes database records only. It has no live HR or application connectors. Its seven shared local accounts, editable database audit history, single global write lock and full inventory responses are demo simplifications. Production work would require individual identities, scoped reviewer assignments, protected audit storage, secret management, TLS, pagination and independent verification of external revocations.

For a first extension, add a second conflict pair using a table of incompatible permissions. Test both directions and show that counts use distinct people. Explain why role compliance alone cannot guarantee separation of duties.

After running and understanding the project, adapt these résumé bullets to reflect your contribution:

- Built a Python, FastAPI, PostgreSQL and React governance dashboard analyzing 2,089 simulated grants across 500 employee records and 200 applications.
- Used SQL joins, window functions and rule-based scoring to flag 157 synthetic identities and prioritize 46 high-risk identities.
- Implemented quarterly access reviews, role transitions and audit exports with 52 automated tests.
