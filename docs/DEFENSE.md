# Phase 10 • Defense in depth

An operator who can sign in still needs the right role. An analyst with the right role still needs to own the alert. If a programming error lets a request reach PostgreSQL, the hosted web account has a separate set of limits.

## Hosted architecture

```mermaid
flowchart TD
  B[Browser] -->|HTTPS| E[Caddy]
  B -->|Password and OTP| I[External Keycloak]
  E -->|Private proxy network| W[FastAPI]
  W -->|HTTPS signing keys| I
  W -->|Restricted role| D[(PostgreSQL)]
  M[One-time migration job] -->|Schema owner| D
  W --> L[JSON security events]
  D -->|Operator runs backup| A[Encrypted archive]
  A -->|Separate test host| R[(Disposable restore)]
```

Only Caddy publishes hosted ports. PostgreSQL joins an internal Docker network shared with web and migration. Caddy has no direct database network. Web has outbound connectivity for Keycloak. Internal proxy and database connections use the Docker network without TLS. Protect the host and Docker administrator accounts.

| Layer | Example check | Remaining limit |
|---|---|---|
| Request | Caddy timeouts and a 65,536-byte body limit, repeated in FastAPI for streamed input | Use upstream traffic controls for public traffic |
| Identity | Hosted API checks the signed token for both pwd and otp | Trust depends on the issuer and accurate mapping |
| Session | First 300 API calls per Keycloak session per 60-second window, then HTTP 429. Logout stays available | Separate sessions have separate counters. This does not limit anonymous traffic |
| Investigation | Alex claims an alert. Jo has the same analyst role but receives HTTP 403 on a valid attempt to close it | Other analysts can still read the queue |
| Data | Only the migration job gets owner and bootstrap credentials alongside the runtime secret. Web gets only db_runtime | The role reads the application tables and can change workflow data. A database administrator remains trusted |
| Detection | Failed requests and writes produce JSON with request ID, route template, method, role and status | A log flag needs an external collector to notify a person |
| Recovery | A public recipient encrypts a dump. A separate private key opens it for a test restore | Protect the backup location and private key separately |

## Windows demo

Use PowerShell in the repository. Save any important lab data first. Retain the project name and volume.

```powershell
docker compose up --build -d --wait
docker compose exec -T web python -m unittest -v
docker compose logs --tail 30 web
```

Open http://127.0.0.1:8000/ and sign in with the existing demo account. The demo still uses shared passwords and a database administrator for local setup and tests. Keep it on loopback. The optional local MFA lab retains its existing realm. Neither profile demonstrates hosted database separation.

The API returns a request ID in X-Request-ID. Match it to the JSON log when investigating an error. HTTP 403, 413, 429 and server errors set alert to true. For example, a denied action should have a role and a route template instead of the employee's name. Read successful business changes in Audit log. Keep log access restricted and configure retention and external alert delivery separately.

## Existing hosted installations

1. Schedule a maintenance window. Save the old release, secrets and realm configuration securely. Stop writes, back up the database and test recovery. Keep the database service available during backup.
2. On the existing Linux instance run `python deploy/create_secrets.py --upgrade` once with the private Phase 9 .secrets directory. This adds db_runtime without changing db_root or db_app. Keep the same Compose project and use a new RELEASE value. If the runtime role already exists, coordinate its password with the database administrator.
3. In an empty working directory generate the reference realm with the absolute path to deploy/hosted_realm.py and your application DNS name. Compare the generated JSON with the existing realm. Preserve users, roles and subject IDs. Set the authentication reference values on the required password and OTP executions to pwd and otp respectively, with max age 28800 seconds. Add the generated oidc-amr-mapper to accesslens-ui for access tokens. Do not use a constant claim. Keep the required browser flow and disable alternate login paths.
4. Verify a fresh sign-in with an enrolled staging account. First-time enrolment may require signing out and signing in again. Verify the signed access token has both methods in amr before rollout. Never paste real tokens into online decoders or logs. Missing methods cause HTTP 403.
5. Follow [hosted deployment](DEPLOYMENT.md) and run `sh deploy/release.sh`. The one-time job creates the runtime role if missing, verifies its password and applies the schema and grants. Expect migrate to exit successfully. Web refuses an owner account. Verify readiness, login, sign-out, ownership and log delivery before resuming writes.
6. Existing open alerts inherit the operator only when one recorded SOC Claim identifies that operator. Missing or ambiguous claims remain locked. Review the original audit history and have a database administrator record an approved assignment in incident_owners using the verified subject. Preserve the decision externally. No reassignment screen is included.

## Encrypted recovery

Use a trusted Linux host with Bash, age and Docker Compose. The verification host also needs OpenSSL and PostgreSQL 16 tools including initdb, pg_ctl, pg_restore and psql on PATH. Use a non-root account. Run verification on a separate disposable machine with encrypted storage. Only restore archives from trusted sources.

Generate the key once on the recovery host. Save a separate protected copy. Losing this key makes the backups unusable.

```bash
umask 077
age-keygen -o "$HOME/lens.agekey"
age-keygen -y "$HOME/lens.agekey"
```

Copy only the printed public recipient to the staging host. From the release directory, with .env.hosted configured and db running, replace the placeholder and run the following.

```bash
mkdir -m 700 -p "$HOME/lens-backups"
export LENS_BACKUP_RECIPIENT='age1_REPLACE_WITH_PUBLIC_RECIPIENT'
bash deploy/recovery.sh backup "$HOME/lens-backups"
```

Transfer the printed .dump.age archive to protected off-host storage and a trusted copy to the recovery machine. On that machine, from the project directory, use the actual archive path.

```bash
export LENS_BACKUP_KEY="$HOME/lens.agekey"
bash deploy/recovery.sh verify "$HOME/lens-backups/REPLACE.dump.age"
```

The script creates a fresh password-protected loopback cluster on port 55479. A busy port stops the test. It restores the dump in one transaction, reports employee, control and event counts, stops the test server and removes the temporary files. Compare counts with the source snapshot. Record the result and elapsed time. Verify before each upgrade and regularly after scheduled backups. Scheduling and off-host copying are operator tasks.

This drill skips ownership and privileges. A real recovery needs a separate replacement database, the correct roles, a trusted realm, source configuration, secrets and a reviewed cutover. The database archive excludes Keycloak, TLS certificates and machine settings. Keep the original database intact until checks pass.

## Verification evidence

Run the integration suite in the ordinary demo. Test 52 covers signed factor claims, test 59 covers redaction and size limits, test 60 covers throttling and logout, and test 61 covers two analysts and upgrade attribution. The hosted CI step uses a separate database to check actual SQL permissions. The local test run cannot verify a public certificate, external issuer configuration, production capacity or compliance certification.
