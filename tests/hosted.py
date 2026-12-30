"""Program: AccessLens | Topic: hosted database | Approach: test the actual runtime role."""

import os

import psycopg
from fastapi.testclient import TestClient

import main

if os.environ.get("DEPLOYMENT") != "hosted":
    raise SystemExit("Run in an isolated hosted test environment")
with TestClient(main.api) as client:
    assert client.get("/health/ready").status_code == 200
    assert client.get("/api/state").status_code == 401

with main.connect() as c:
    for statement in (
        "CREATE TABLE public.invalid_operation (id int)",
        "DELETE FROM events WHERE false",
        "UPDATE policy SET job=job WHERE false",
        "DELETE FROM incident_owners WHERE false",
        "SET ROLE lens_app",
    ):
        try:
            with c.transaction():
                c.execute(statement)
                raise AssertionError("Unexpected privilege: " + statement)
        except psycopg.errors.InsufficientPrivilege:
            pass
    c.execute("SELECT reconcile_cases()")
    c.execute("SELECT demo_signins('Night',1,'Role check')")
    c.execute("SELECT * FROM alert_queue LIMIT 1")
    c.execute("SELECT * FROM compliance LIMIT 1")
    c.rollback()
print("Hosted database permissions OK")
