-- Program: AccessLens | Topic: Internal control testing
-- Approach: use the same six controls and risk identifiers as the register.
CREATE TABLE IF NOT EXISTS audit_evidence (
 eid bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, captured timestamptz DEFAULT now(),
 code text NOT NULL, collector text NOT NULL, reference text NOT NULL, notes text NOT NULL,
 sample jsonb NOT NULL, verdict text CHECK(verdict IN ('Effective','Partial','Ineffective')),
 reviewer text, rationale text, reviewed timestamptz
);
CREATE TABLE IF NOT EXISTS findings (
 fid bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, eid bigint UNIQUE REFERENCES audit_evidence NOT NULL,
 cid bigint REFERENCES cases NOT NULL, owner text NOT NULL, due date NOT NULL,
 corrective_action text NOT NULL, progress text NOT NULL DEFAULT 'Open',
 revision integer NOT NULL DEFAULT 1, evidence text, verification text, closed_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS pending_finding ON findings(cid) WHERE progress<>'Closed';
CREATE TABLE IF NOT EXISTS audit_steps (
 seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, logged timestamptz DEFAULT now(),
 fid bigint NOT NULL REFERENCES findings, actor text NOT NULL, action text NOT NULL, note text NOT NULL
);

CREATE OR REPLACE VIEW control_scope AS
WITH x AS MATERIALIZED (SELECT * FROM exposure),
s(code,iso,nist,soc,population,procedure_text) AS (VALUES
('AC-01','A.5.18','PR.AA-05','CC6.2',(SELECT count(*) FROM employees WHERE NOT active),'Check departed identities for remaining grants.'),
('AC-02','A.5.3','PR.AA-05','CC6.3',(SELECT count(DISTINCT id) FROM x WHERE app='Payments'),'Test whether one identity can create and approve payments.'),
('AC-03','A.5.18','PR.AA-05','CC6.3',(SELECT count(DISTINCT (id,app)) FROM x),'Review accounts with no use in at least 90 days.'),
('AC-04','A.5.16','PR.AA-01','CC6.2',(SELECT count(*) FROM reconciliation WHERE disabled IS NULL),'Match enabled logins to active HR identities.'),
('AC-05','A.5.18','PR.AA-05','CC6.3',(SELECT count(*) FROM x),'Compare each live permission with the role policy.'),
('AC-06','A.8.2','PR.AA-05','CC6.3',(SELECT count(*) FROM request_log WHERE privilege='Admin' AND status='Active'),'Inspect both approval times on active elevated tickets.'))
SELECT c.*,s.iso,s.nist,s.soc,s.population,s.procedure_text,
 coalesce((SELECT jsonb_agg(jsonb_build_object('cid',cid,'title',title,'subject',subject,'version',version) ORDER BY cid)
 FROM cases k WHERE k.code=c.code AND k.present),'[]'::jsonb) AS affected,
 CASE s.code
 WHEN 'AC-01' THEN (SELECT array_agg(id::text ORDER BY id) FROM employees WHERE NOT active)
 WHEN 'AC-02' THEN (SELECT array_agg(gid::text ORDER BY gid) FROM x WHERE app='Payments')
 WHEN 'AC-03' THEN (SELECT array_agg(DISTINCT id||'/'||app ORDER BY id||'/'||app) FROM x)
 WHEN 'AC-04' THEN (SELECT array_agg(login ORDER BY login) FROM reconciliation WHERE disabled IS NULL)
 WHEN 'AC-05' THEN (SELECT array_agg(gid::text ORDER BY gid) FROM x)
 WHEN 'AC-06' THEN (SELECT array_agg(rid::text ORDER BY rid) FROM request_log WHERE privilege='Admin' AND status='Active')
 END AS tested_keys
FROM controls c JOIN s USING(code);

CREATE OR REPLACE VIEW compliance AS
SELECT s.code,s.objective,s.exceptions,s.unit,s.iso,s.nist,s.soc,s.population,s.procedure_text,s.affected, e.eid,e.captured,e.verdict,e.reviewed,
 CASE WHEN s.population=0 THEN 'No population'
 WHEN e.eid IS NULL THEN 'No evidence'
 WHEN e.captured < now()-interval '30 days' OR e.sample<>to_jsonb(s) THEN 'Retest'
 WHEN e.verdict IS NULL THEN 'Awaiting review'
 ELSE e.verdict END AS readiness,
 (SELECT count(*) FROM findings f JOIN audit_evidence a ON a.eid=f.eid
 WHERE a.code=s.code AND f.progress<>'Closed') AS open_findings
FROM control_scope s LEFT JOIN LATERAL
 (SELECT * FROM audit_evidence a WHERE a.code=s.code ORDER BY eid DESC LIMIT 1) e ON true;

CREATE OR REPLACE VIEW audit_findings AS
SELECT f.*,a.code,a.rationale,k.title,k.present,k.phase,k.employee,
 f.progress<>'Closed' AND f.due<current_date AS overdue
FROM findings f JOIN audit_evidence a USING(eid) JOIN cases k USING(cid);
