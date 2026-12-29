# Deployment and verification

## Choose a profile

| Profile | Sign-in | Intended use |
|---|---|---|
| compose.yaml | Shared demo passwords | Offline exercises after installation |
| compose.yaml with compose.mfa.yaml | Local Keycloak and authenticator | MFA demonstration |
| compose.hosted.yaml by itself | External HTTPS Keycloak | Controlled staging with synthetic data |

Local profiles publish ports on 127.0.0.1. Keep the demo credentials and the development Keycloak instance local. The hosted profile requires separate infrastructure. Use a separate Compose project for each environment.

## Local MFA lab on Windows

Stop the ordinary demo with `docker compose down` if it occupies port 8000. Use Docker Desktop, Linux containers and Python 3.12. In PowerShell, from the folder containing compose.yaml, run the setup once.

```powershell
python deploy/setup.py
docker compose -p lensmfa -f compose.yaml -f compose.mfa.yaml up --build
```

Wait for the Keycloak startup message. Open http://127.0.0.1:8000/ using this exact host. Select Continue with Keycloak. Sign in as admin using the value after LENS_ADMIN= in the private .env.mfa file. Enrol the displayed QR code in an authenticator app and submit the current code. Sign out, start a fresh login and confirm that the password alone cannot open the workspace. Use auditor to check read-only access. Each account enrols separately.

The development realm imports only at first startup. Existing identity volumes retain credentials. Regenerating the file will not change imported passwords. Keep the file and authenticator private. For another clean exercise, stop the existing project and choose a new project name. To stop without removing volumes, run the following command.

```powershell
docker compose -p lensmfa -f compose.yaml -f compose.mfa.yaml down
```

## Hosted staging on Linux

1. Prepare a restricted Linux host with Docker Compose v2 and a DNS name. Point the application hostname to the host and plan access to ports 80 and 443 for Caddy. Only the proxy publishes ports. Use an external Keycloak service with a trusted HTTPS certificate.
2. Run `python deploy/hosted_realm.py lens.yourdomain.com` with the actual app hostname. Import the generated hosted-realm.json into a fresh Keycloak instance as the accesslens realm. The generator removes the local users, restricts redirects and origins, and requires HTTPS. Never import the local lab realm directly into staging. For an existing realm, review and apply changes individually.
3. Create individual test operators. Assign exactly one accesslens-ui client role per operator and require Configure OTP. Verify the required password and OTP browser flow, S256 PKCE, disabled direct grants and the accesslens-api audience. Verify no alternate flow bypasses MFA. The API trusts the issuer to enforce MFA and does not check an individual MFA claim. Keep the standard sid claim and five-minute access token lifetime. See [session rules](../SECURITY.md).
4. Copy deploy/hosted.env.example to .env.hosted and restrict file permissions with `chmod 600 .env.hosted`. Set APP_DOMAIN to the app hostname, OIDC_ISSUER to the identity origin plus /realms/accesslens, and RELEASE to a unique image tag. For a new staging database, run `python deploy/create_secrets.py` on the Linux host. It writes distinct random passwords to .secrets/db_root and .secrets/db_app inside an owner-only directory. The files must be readable by the mounted service users. Store a protected backup outside the repository. For existing staging volumes, migrate the existing password values into the matching files instead of generating replacements. Remove the old password entries from .env.hosted after checking connectivity. Do not commit the files. Rotating PostgreSQL passwords requires coordinated role updates. On a new volume, the database initializer creates lens_app with schema creation rights for startup migrations. Existing volumes require coordinated database password rotation.
5. Run `sh deploy/release.sh` from the release directory. The script validates configuration, builds the image and waits for services. Check https://your-app-domain/health/ready and verify HTTPS, the OTP challenge, sign-out, role boundaries and audit attribution from another device. A readiness check covers the database only. Verify Keycloak separately.

Before upgrading, save the previous release, configuration and a restricted database backup. From the current release directory run the following on Linux.

```sh
umask 077
docker compose --env-file .env.hosted -f compose.hosted.yaml exec -T db pg_dump -U postgres -Fc lens > ../lens-preupgrade.dump
```

Use a unique backup filename each time. Test restore in an isolated database. To roll back, stop writes, restore the previous source and configuration, and redeploy the previous image tag with `docker compose --env-file .env.hosted -f compose.hosted.yaml up -d --no-build --wait`. If the schema changed incompatibly, restore the matching backup into an isolated replacement database first and reconcile changes since the backup. Preserve the old volume.

## Verification and limits

GitHub Actions rebuilds the React bundle and compares it with the committed file. It validates Compose, starts the demo, runs the database suite and checks Chromium at two widths. A manual workflow run also packages the tracked source. Deployment remains an explicit operator action.

To run browser checks against a running ordinary demo, use a Python virtual environment.

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser.py
python tests/browser_idle.py
```

Version 1.0 checks performed locally included 52 passing Python tests, browser navigation through all 12 admin sections at 1440 and 390 pixels, enrollment and repeat OTP login with Keycloak 26.8.3, and PostgreSQL startup under lens_app. The frontend rebuilt identically. Compose v2.39.4 validated all profiles. Services ran directly in the test environment. Docker image startup, the remote workflow, hosted realm import and public TLS remain unverified.

The local demo throttles failed credentials per process and client. In staging, configure upstream traffic limits, monitoring and protected backups. The current single-tenant app still has broad review permissions, owner-controlled audit storage, synthetic connectors, a shared write lock and startup schema privileges. Keep it on fictional data.

Reference links include the [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter), [server administration guide](https://www.keycloak.org/docs/latest/server_admin/) and [Compose CLI](https://docs.docker.com/reference/cli/docker/compose/).

See [Phase 9](../SECURITY.md) for upgrade notes, new controls and the expanded test suite.
