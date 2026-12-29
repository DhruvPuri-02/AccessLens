"""Program: AccessLens | Topic: staging credentials | Approach: private directory and read-only Compose mounts."""

import secrets
from pathlib import Path

if __name__ == "__main__":
    folder = Path(__file__).resolve().parent.parent / ".secrets"
    if folder.exists():
        raise SystemExit(
            "Existing secret directory left untouched. See docs/DEPLOYMENT.md."
        )
    folder.mkdir(mode=0o700)
    for name in ("db_root", "db_app"):
        file = folder / name
        with file.open("x", encoding="ascii") as out:
            out.write(secrets.token_hex(32))
        # Only the owner can traverse the parent. Containers use separate UIDs.
        file.chmod(0o444)
    print("Staging credentials created. Keep .secrets private and out of Git.")
