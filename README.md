# AccessLens

**Identity governance, access reviews and security monitoring**

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![FastAPI](https://img.shields.io/badge/API-FastAPI-008577) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791) ![React](https://img.shields.io/badge/UI-React-176B87) ![Docker](https://img.shields.io/badge/Docker-Compose-2563EB)

Who can still sign in after leaving the company? Who can both create and approve a payment? AccessLens connects employee records, application permissions and sign-in activity so teams can investigate these questions, remove unnecessary access and verify the outcome.

[Run locally](#run-locally) · [Investigate a payment conflict](#investigate-a-payment-conflict) · [Dashboard gallery](#dashboard-gallery) · [Architecture](docs/ARCHITECTURE.md) · [Model card](MODEL-CARD.md)

![Access overview showing 46 high-risk identities and a breakdown of access findings](docs/screenshots/overview.png)

## What the demo uncovers

The fictional Northstar workspace starts with **500 employees, 200 applications and 2,089 access grants**. All names, events and permissions are synthetic.

| Question | Initial result | Where to investigate |
|---|---|---|
| Who needs an access review first? | 157 people flagged, including 46 at high risk | Overview → Employees |
| Who retained access after leaving? | 13 departed employees | Employees → Leaver access |
| Who can create and approve payments? | 34 employees | Certification → Conflicting duties |
| How many risks remain open? | 212 open cases, including 47 critical cases | Risk register → Risk ownership |
| Which alerts need immediate attention? | 2 critical alerts among 59 open alerts | Monitoring → Priority queue |

A person can have several findings. The overview counts people, while the risk register counts individual cases. The numbers change as reviewers make decisions.

## Investigate a payment conflict

1. Sign in as **admin**. Find **Aditi Rao (#1)** in Employees. Her initial score is **95/100**.
2. Check her Payments grants. Her role allows **Create**. The additional **Approve** grant exceeds her role and lets her approve a payment she created.
3. In Certification, revoke **Payments → Approve** and record a reason. Keep **Create**. The score falls to **20/100** because her dormant Mail account still needs attention.
4. Switch to **reviewer** to verify the two resolved findings. Use **auditor** to export the risk history and inspect the decision trail.

[Follow the complete remediation walkthrough](RISK-DEMO.md)

![Quarterly access review showing Aditi Rao's conflicting payment duties and dormant Mail account](docs/screenshots/certification.png)

## Run locally

Start Docker Desktop with Linux containers. For a new checkout, run the first two commands. If you already have the repository open, start with the third.

```powershell
git clone https://github.com/DhruvPuri-02/AccessLens.git
cd AccessLens
docker compose up --build -d --wait
docker compose ps
```

Open [AccessLens](http://127.0.0.1:8000/) and choose **admin** with password **demo-admin**. The first startup loads the synthetic dataset. The React bundle is included.

<details>
<summary>All seven local demo accounts</summary>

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

</details>

Stop the application with `docker compose down`. The database volume retains your decisions. Restart with `docker compose up -d`. For an independent exercise, stop the first instance and use `docker compose -p lensfresh up --build -d --wait`.

### Optional MFA lab

Stop the ordinary demo first. Run the setup command once with Python 3.12. Keep the generated credentials private.

```powershell
python deploy/setup.py
docker compose -p lensmfa -f compose.yaml -f compose.mfa.yaml up --build
```

Wait for Keycloak to start. Open [the app](http://127.0.0.1:8000/) using this exact host. Choose **Continue with Keycloak** and use **admin** with the generated `LENS_ADMIN` password from `.env.mfa`. Enrol an authenticator and verify the next sign-in with a one-time code. See the [deployment guide](docs/DEPLOYMENT.md) for setup, shutdown and staging limits.

## Dashboard gallery

Expand a section to view the corresponding screenshot and walkthrough.

<details>
<summary>Employee access and lifecycle changes</summary>

Inspect active and departed employees, their grants and pending decisions. Joiner, mover and leaver workflows update simulated permissions. [Explore temporary access and approval routing](DEMO.md).

![Employee access and lifecycle changes](docs/screenshots/employees.png)

</details>

<details>
<summary>Risk register and treatment</summary>

Use the 5 × 5 heatmap to filter cases by likelihood and impact. Review the assigned team, residual risk and deadline. [Trace a case to closure](RISK-DEMO.md).

![Risk register and treatment](docs/screenshots/risk-register.png)

</details>

<details>
<summary>Control testing and audit evidence</summary>

Collect evidence for six IAM checks and record reviewer assessments. The ISO 27001, NIST and SOC 2 mappings illustrate internal readiness. They do not establish compliance. [Run an audit exercise](AUDIT-DEMO.md).

![Control testing and audit evidence](docs/screenshots/compliance.png)

</details>

<details>
<summary>Security monitoring and incident response</summary>

Investigate a departed user login or a successful login after several failures. The analyst can link events, document actions and escalate an incident. [Run the analyst exercise](SOC-DEMO.md).

![Security monitoring and incident response](docs/screenshots/monitoring.png)

</details>

<details>
<summary>Behaviour analysis with Isolation Forest</summary>

In this sample, the model flagged two of 123 successful sign-ins. Both were also detected by rules. Separate models score sign-ins and permissions for human review. [Compare model and rule performance](ML-DEMO.md).

![Behaviour analysis with Isolation Forest](docs/screenshots/anomaly-detection.png)

</details>

<details>
<summary>Analytics and reporting</summary>

The chart shows 30 days of generated practice data with a seven-day moving average. Practice data is excluded from workspace metrics. Incident timings show “No sample” until qualifying incidents exist. [Explore analytics](ANALYTICS-DEMO.md) or [import the Power BI datasets](POWER-BI.md).

![Analytics and reporting](docs/screenshots/analytics.png)

</details>

## How risk is scored

| Employee finding | Points |
|---|---:|
| Departed employee with at least one live grant | 70 |
| Can both create and approve payments | 45 |
| Permission outside the employee's role policy | 30 |
| No activity on an application account for at least 90 days | 20 |

Each rule contributes once per employee. Scores are capped at 100 and high risk starts at 70. The register separately scores each case using likelihood × impact, with critical scores from 20 to 25. The [anomaly model](MODEL-CARD.md) ranks unusual behaviour independently. It cannot revoke access automatically.

## Architecture

```mermaid
flowchart TD
  UI["React dashboard"] -->|Local credentials or bearer token| API["FastAPI"]
  UI -->|Optional MFA| IDP["Keycloak"]
  API -->|Verify signing keys| IDP
  API --> Guard{"Role permitted?"}
  Guard -->|No| Deny["Deny request"]
  Guard -->|Yes| Work["Governance and monitoring"]
  Work --> DB["PostgreSQL policies, grants and events"]
  Work --> ML["Isolation Forest scoring"]
  ML --> Review["Analyst review"]
  Review --> DB
  DB --> Output["Audit evidence and management reports"]
```

[Architecture guide](docs/ARCHITECTURE.md) · [Access rules](schema.sql) · [API permissions](main.py) · [Token verification](identity.py) · [Risk register](register.sql) · [Model implementation](models.py)

## Testing and evidence

Run the 52 backend tests against the running local demo. They create and remove an isolated PostgreSQL schema.

```powershell
docker compose exec -T web python -m unittest -v
```

The [browser checks](tests/browser.py) cover all 12 admin sections at desktop and phone widths. The [verification workflow](.github/workflows/test.yml) also rebuilds the React bundle. See [test instructions](docs/DEPLOYMENT.md) for prerequisites.

| Sample output | What to inspect |
|---|---|
| [Audit report](evidence/phase4/AccessLens-audit.html) | Control testing and supporting evidence |
| [Incident report](evidence/phase5/Incident-I2.html) | Investigation timeline and response |
| [Power BI import pack](evidence/phase6/AccessLens-PowerBI.zip) | Eight CSV datasets and DAX measures |
| [Model evaluation](evidence/phase7/AccessLens-evaluation.zip) | Results on synthetic test sets |

Download HTML reports and open them locally. Each sample comes from a separate exercise.

## Scope and next steps

AccessLens is a single-company simulation. Revoking a grant updates PostgreSQL only. The lab has no live HR or application connectors. Database administrators can modify audit history. Priorities for further development include application-side confirmation of revocations, reviewer assignments by department and protected evidence storage.

To rebuild the UI after editing JSX, run `npm ci` and `npm run build` inside `ui`, then rebuild the web container from the project root. See [third-party notices](THIRD_PARTY.txt).
