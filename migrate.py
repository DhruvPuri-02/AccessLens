"""Program: AccessLens | Topic: hosted installation | Approach: one-shot role and schema setup."""

import os
from pathlib import Path

import psycopg
from psycopg import sql

import main


def provision():
    runtime = Path("/run/secrets/db_runtime").read_text().strip()
    root = Path("/run/secrets/db_root").read_text().strip()
    if not root or len(runtime) < 32:
        raise RuntimeError("Missing or short database credentials")
    with psycopg.connect(
        os.environ["DATABASE_URL"], user="postgres", password=root
    ) as db:
        db.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        if not db.execute(
            "SELECT 1 FROM pg_roles WHERE rolname='lens_runtime'"
        ).fetchone():
            db.execute(
                sql.SQL("CREATE ROLE lens_runtime LOGIN PASSWORD {}").format(
                    sql.Literal(runtime)
                )
            )
    # Verify the runtime secret before modifying a pre-existing schema.
    with psycopg.connect(
        os.environ["DATABASE_URL"], user="lens_runtime", password=runtime
    ):
        pass
    main.migrate()
    with main.connect() as db:
        db.execute(Path("roles.sql").read_text())


if __name__ == "__main__":
    provision()
