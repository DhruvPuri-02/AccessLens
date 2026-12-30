"""Program: AccessLens | Topic: staging credentials | Approach: private directory and read-only Compose mounts."""

import argparse
import secrets
from pathlib import Path

if __name__ == "__main__":
    folder = Path(__file__).resolve().parent.parent / ".secrets"
    parser = argparse.ArgumentParser()
    parser.add_argument("--upgrade", action="store_true")
    upgrade = parser.parse_args().upgrade
    if upgrade:
        if (
            folder.is_symlink()
            or folder.stat().st_mode & 0o077
            or not all((folder / name).is_file() for name in ("db_app", "db_root"))
        ):
            raise SystemExit("Expected a private Phase 9 secret directory")
    elif folder.exists():
        raise SystemExit(
            "Existing secret directory left untouched. See docs/DEPLOYMENT.md."
        )
    else:
        folder.mkdir(mode=0o700)
    for name in ("db_runtime",) if upgrade else ("db_root", "db_app", "db_runtime"):
        file = folder / name
        with file.open("x", encoding="ascii") as out:
            out.write(secrets.token_hex(32))
        # Only the owner can traverse the parent. Containers use separate UIDs.
        file.chmod(0o444)
    print("Staging credentials created. Keep .secrets private and out of Git.")
