# AccessLens security guide • Phase 10

AccessLens is a single-company learning environment. Use fictional data. The default profile exposes the application on the local computer at 127.0.0.1. Its seven passwords are public and shared. Never put this profile behind a public proxy. Do not use real employee data or passwords in this lab.

## Defense in depth

Read the [Phase 10 architecture and recovery guide](docs/DEFENSE.md) before a hosted upgrade. It explains incident ownership, request limits, MFA evidence, network boundaries, restricted database roles and recovery tests.

## Phase 9 baseline

- The UI signs out after roughly 20 minutes without a key press, pointer press or wheel movement. Browser timer delays can affect this. Local Basic credentials remain valid across reloads. The demo throttle applies per process and client.
- Keycloak tokens must include a session ID and have an issued lifetime of at most five minutes. The API tracks sessions in PostgreSQL across workers. Authenticated requests extend a 20-minute idle window. After eight hours from first use, a fresh session is required. A still-open browser with no API traffic may be asked to sign in again. The default Keycloak realm also limits sessions to eight hours.
- Sign out requests API session closure before leaving Keycloak. A successful closure rejects that session ID on later API calls. If the identity service or network fails during logout, revocation may be incomplete. Expired tracking rows are cleaned after 24 hours without activity. Do not extend the identity provider session beyond that period. A request already underway may complete.
- Tickets record who submitted, reviewed and approved them. AccessLens checks both role and operator identity. It also separates evidence collection from assessment. Keep one realm per database and assign individual accounts. Demo identities represent roles, so the local demo cannot prove two different humans were involved.
- PostgreSQL rejects ordinary updates, deletes and truncation on events, incident_steps, audit_steps, ticket_actors and evidence_actors. A database owner can change triggers. Use external protected log storage before considering real workloads.
- Hosted Compose reads the database passwords from separate files. The web service receives only its own password. The dependency workflow checks Python and JavaScript packages on pushes, pull requests, manual runs and Mondays.

## Upgrade and verification

1. Keep a backup of any lab data you need. Use the same project folder and Compose project name. Startup adds new tables and triggers. Existing employee records and historical decisions remain in place.
2. Run `docker compose up --build -d --wait`, then `docker compose exec -T web python -m unittest -v`. Tests use a separate PostgreSQL schema.
3. Older pending tickets have no trustworthy individual requester ID. An admin must cancel and resubmit them. Capture new evidence before assessing a legacy unreviewed sample. Existing completed decisions need no conversion.
4. For the optional MFA lab follow [the deployment guide](docs/DEPLOYMENT.md). Check enrolment, a second login, session expiry and sign-out in the target environment. The ordinary demo bypasses this profile by design.

## Threat model

| What could go wrong | Safeguard | Remaining work |
|---|---|---|
| A session outlasts a shared device login | Idle sign-out, short tokens, server session closure | Verify logout across tabs and identity provider outages |
| A user changes roles to authorize their own request | Per-ticket operator history and server checks | Bind separate accounts to a real person and review delegation |
| A reviewer signs off their own evidence | Collector ID checked during assessment | Restrict reviewers to assigned evidence and employee groups |
| Someone edits prior activity | Transactional event writes and history triggers | Send copies to an independently administered log store |
| Secrets appear in tracked files | Local generation, ignored directories and scoped file mounts | Protect the host, backup credentials and practise rotation |
| An unpatched library enters a build | Scheduled advisory checks and locked frontend packages | Review new advisories, base images and indirect dependencies |

## Verification checklist

This is a project checklist inspired by the [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/). It covers selected topics only. No formal ASVS level or certification is claimed.

| Topic | Evidence or next check | Coverage |
|---|---|---|
| Authentication | Tests 49–52 cover throttling, hosted HTTPS requirements, authentication modes and signed claims | Automated with a test key |
| Session management | Tests 53–54 cover sign-out, identity binding and idle and absolute timeouts | Automated API and database checks |
| Authorization | Tests 2, 9, 13, 29, 36, 43, 56–58 cover roles, separation of duties and older tickets | Selected paths |
| Logging | Test 55 checks protected tables. Test 52 checks attribution | Database protections only |
| Encoding | Tests 8, 28 and 35 exercise CSV and HTML exports | Selected exports |
| Configuration | Inspect hosted mounts and validate Compose before release | Requires host verification |
| Dependencies | pip-audit and npm audit in .github/workflows/test.yml | Known advisories only |
| Recovery and capacity | Restore backups in isolation and measure performance under load | Pending |
| Independent assurance | Arrange an authorized independent review before any public use | Pending |

## Reporting an issue

Use a private repository security report if enabled, or contact the maintainer privately. Include the version, profile, expected behaviour and actual result. Remove passwords, one-time codes, QR codes, tokens and employee details from any evidence.

## Phase 9 local test record

The 58 Python tests passed with PyJWT 2.15.1. The previous 2.13.0 pin had 15 advisory entries. After upgrading, pip-audit reported no known advisories across 22 resolved Python packages and npm audit reported none in the frontend dependency tree. These results reflect the advisories available at the time of the run.

Chromium opened all 12 admin sections at 1440 and 390 pixels. An accelerated clock check verified idle logout. Keycloak 26.8.3 completed authenticator enrolment, a second sign-in and both sign-outs. PostgreSQL recorded two closed sessions. A v1.0.0 schema upgraded under lens_app and restarted with 500 employees. Compose configuration checks passed for all three profiles. Tests ran directly on local services. The updated Docker image, hosted TLS, remote CI and independent penetration testing remain unverified.
