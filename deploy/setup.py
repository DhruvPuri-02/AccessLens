"""Program: AccessLens | Topic: local identity lab | Approach: generate private demo credentials once."""

import secrets
from pathlib import Path

roles = ["admin", "reviewer", "auditor", "manager", "director", "security", "analyst"]
path = Path(__file__).resolve().parent.parent / ".env.mfa"
if __name__ == "__main__":
    if path.exists():
        raise SystemExit(
            "Existing .env.mfa left unchanged. Keycloak imports accounts only on first startup."
        )
    with path.open("x", encoding="utf8") as f:
        path.chmod(0o600)
        for role in roles:
            f.write(f"LENS_{role.upper()}={secrets.token_urlsafe(24)}\n")
    print(
        "Created .env.mfa. Keep this file private. Use the password matching your account."
    )
