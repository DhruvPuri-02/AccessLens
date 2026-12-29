-- Program: AccessLens | Topic: accountability | Approach: preserve attribution across role changes.
CREATE TABLE IF NOT EXISTS operator_sessions (
    sid text PRIMARY KEY, principal text NOT NULL, started timestamptz NOT NULL DEFAULT now(),
    seen timestamptz NOT NULL DEFAULT now(), closed timestamptz
);
CREATE TABLE IF NOT EXISTS ticket_actors (
    rid integer REFERENCES tickets, step text CHECK(step IN ('request','team','security')),
    principal text NOT NULL, PRIMARY KEY(rid,step), UNIQUE(rid,principal)
);
CREATE TABLE IF NOT EXISTS evidence_actors (
    eid bigint PRIMARY KEY REFERENCES audit_evidence, principal text NOT NULL
);
-- Block routine edits even from direct SQL. A database owner can still change DDL.
CREATE OR REPLACE FUNCTION deny_history_edit() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'History is append-only' USING ERRCODE='42501';
END $$;
DO $$
DECLARE rel text;
BEGIN
    FOREACH rel IN ARRAY ARRAY['events','audit_steps','incident_steps','ticket_actors','evidence_actors']
    LOOP
        EXECUTE format('CREATE OR REPLACE TRIGGER preserve_history BEFORE UPDATE OR DELETE OR TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION deny_history_edit()',rel);
    END LOOP;
END $$;
