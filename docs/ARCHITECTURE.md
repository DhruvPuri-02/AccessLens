# AccessLens architecture

One fictional company has 500 employees. Seven operator roles govern the simulation. An employee record does not automatically create a sign-in account.

```mermaid
flowchart TD
  Browser["React workspace"] -->|Sign in| KC["Keycloak password and TOTP"]
  KC -->|Authorization code| Browser
  Browser -->|Bearer token| API["FastAPI"]
  API -->|Fetch signing keys| KC
  API --> Check{"Role allowed?"}
  Check -->|No| Deny["Reject request"]
  Check -->|Yes| Service["Governance workflows"]
  Service --> SQL["PostgreSQL transactions and views"]
  Service --> Model["Isolation Forest scoring"]
  SQL --> Reports["Reports and evidence"]
  Model --> Review["Analyst review"]
  Review --> SQL
```

In local demo mode the browser sends Basic credentials directly to the API. The hosted template places Caddy in front of FastAPI. Browser and API share an origin. The browser exchanges the authorization code using PKCE. Keycloak enforces the second factor. FastAPI verifies the access token and applies permissions again for each operation.

See [Defense in depth](DEFENSE.md) for the hosted network diagram, migration job and runtime privilege boundaries.

## From access to evidence

```mermaid
flowchart TD
  Employee["Employee and job"] --> Grant["Active application grant"]
  Policy["Allowed role permissions"] --> Rules["SQL checks"]
  Grant --> Rules
  Activity["Last activity"] --> Rules
  Rules --> Score["Employee score out of 100"]
  Rules --> Case["Risk case with owner"]
  Case --> Choice{"Treatment?"}
  Choice -->|Mitigate| Change["Remediate grant"]
  Choice -->|Accept| Acceptance["Review exception and expiry"]
  Change --> Verify["Independent review"]
  Verify -->|Confirmed| Closed["Close case and retain evidence"]
  Verify -->|Still present| Case
```

A single grant can trigger more than one finding. The dashboard counts distinct employees per rule. The register tracks the underlying cases. For a clean seed, 157 people have findings and there are 212 cases. The 46 high-risk people and 47 critical cases use separate scales.

## Code map

| Responsibility | Source |
|---|---|
| Login and token verification | ui/workflow.jsx and identity.py |
| Permission checks and transactions | main.py |
| Employee, application, policy, grant and review data | schema.sql and seed.sql |
| Request routing and temporary access | workflow.sql |
| Risk treatment, evidence and audit | register.sql, compliance.sql and audit_report.py |
| Monitoring and scoring | monitoring.sql, anomaly.sql, anomaly.py and models.py |
| Executive analytics and export | insights.sql, reporting.py and measures.dax |

The central event log captures the operator role and subject for new actions recorded through the event helper. Older entries can lack a subject. The subject is visible on hover in the audit log and in event exports. A database administrator can modify this history. Evidence exports alone cannot establish tamper resistance.
