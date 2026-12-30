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

-- Phase 10. Existing sessions start a new counter on upgrade.
ALTER TABLE operator_sessions ADD COLUMN IF NOT EXISTS window_start timestamptz NOT NULL DEFAULT now();
ALTER TABLE operator_sessions ADD COLUMN IF NOT EXISTS hits integer NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS incident_owners (
    aid bigint PRIMARY KEY REFERENCES alerts(aid), principal text NOT NULL
);

-- Only carry forward claims with one unambiguous recorded operator.
INSERT INTO incident_owners(aid,principal)
SELECT a.aid,min(e.principal)
FROM alerts a JOIN events e ON split_part(e.details,' ',1)='A'||a.aid::text
WHERE a.status IN ('Investigating','Confirmed','Contained')
  AND e.action='SOC Claim' AND e.actor='analyst'
GROUP BY a.aid
HAVING count(*)=1 AND min(e.principal) IS NOT NULL
ON CONFLICT(aid) DO NOTHING;
