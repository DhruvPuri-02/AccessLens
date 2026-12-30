-- Program: AccessLens | Topic: hosted database | Approach: explicit write permissions.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM lens_runtime;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM lens_runtime;
GRANT USAGE ON SCHEMA public TO lens_runtime;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO lens_runtime;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO lens_runtime;
GRANT INSERT ON employees, grants, reviews, events, tickets, ticket_actors,
    telemetry, alerts, incident_steps, incident_owners, anomaly_reviews,
    cases, case_log, audit_evidence, evidence_actors, findings, audit_steps,
    operator_sessions TO lens_runtime;
GRANT UPDATE ON employees, grants, tickets, external_accounts, alerts, cases,
    audit_evidence, findings, operator_sessions TO lens_runtime;
GRANT DELETE ON operator_sessions TO lens_runtime;
