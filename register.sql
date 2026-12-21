-- Program: AccessLens | Topic: Risk register
-- Approach: stable keys link each control exception to an auditable case.
CREATE OR REPLACE VIEW signals AS
WITH x AS MATERIALIZED (SELECT * FROM exposure)
SELECT DISTINCT 'AC-01' AS code, id::text AS subject, id AS employee,
 'Leaver still has access · '||name AS title,'Identity operations' AS owner,5 AS likelihood,5 AS impact,1 AS days FROM x WHERE leaver
UNION ALL SELECT DISTINCT 'AC-02',id::text,id,'Payment duties conflict · '||name,'Finance',4,5,3 FROM x WHERE conflict
UNION ALL SELECT DISTINCT 'AC-03',id||'/'||app,id,'Dormant account · '||name||' / '||app,'Identity operations',3,3,30 FROM x WHERE dormant
UNION ALL SELECT 'AC-04',login,NULL,'Unreconciled login · '||login||' / '||app,'Security',4,4,7 FROM reconciliation WHERE status IN ('Orphan','Departed')
UNION ALL SELECT 'AC-05',gid::text,id,'Outside role · '||name||' / '||app||' '||privilege,'Application owners',3,4,14 FROM x WHERE excessive
UNION ALL SELECT 'AC-06',rid::text,employee,'Missing approval · R'||rid,'Security',5,5,1 FROM request_log
 WHERE privilege='Admin' AND status='Active' AND (manager_at IS NULL OR security_at IS NULL)
UNION ALL SELECT 'SEC-01',a.aid::text,t.employee,'Incident I'||a.aid||' · '||a.rule||' · '||e.name,
 'Security operations',CASE WHEN a.severity='Critical' THEN 5 ELSE 4 END,5,1
 FROM alerts a JOIN telemetry t USING(sid) JOIN employees e ON e.id=t.employee
 WHERE a.status IN ('Confirmed','Contained') AND a.severity IN ('Critical','High');

CREATE TABLE IF NOT EXISTS cases (
 cid bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 code text NOT NULL, subject text, employee integer REFERENCES employees, title text NOT NULL,
 owner text NOT NULL, due date NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 il int NOT NULL CHECK(il BETWEEN 1 AND 5), ii int NOT NULL CHECK(ii BETWEEN 1 AND 5),
 rl int NOT NULL CHECK(rl BETWEEN 1 AND 5), ri int NOT NULL CHECK(ri BETWEEN 1 AND 5),
 treatment text NOT NULL DEFAULT 'Assess', plan text NOT NULL DEFAULT '',
 phase text NOT NULL DEFAULT 'Open', until_date date,
 present boolean NOT NULL DEFAULT true, version int NOT NULL DEFAULT 1,
 actor text NOT NULL DEFAULT 'system', note text NOT NULL DEFAULT 'Detected by IAM control',
 UNIQUE(code,subject)
);
CREATE TABLE IF NOT EXISTS case_log (
 seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, cid bigint REFERENCES cases,
 at_time timestamptz DEFAULT now(), snapshot jsonb NOT NULL
);
CREATE OR REPLACE FUNCTION save_case() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 INSERT INTO case_log(cid,snapshot) VALUES(NEW.cid,to_jsonb(NEW));
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS case_snapshot ON cases;
CREATE TRIGGER case_snapshot AFTER INSERT OR UPDATE ON cases FOR EACH ROW EXECUTE FUNCTION save_case();

CREATE OR REPLACE FUNCTION reconcile_cases() RETURNS void LANGUAGE sql AS $$
WITH live AS MATERIALIZED (SELECT * FROM signals),
changed AS (
 UPDATE cases c SET present=false,phase='Verify',until_date=NULL,version=version+1,
 actor='system',note='Source cleared. Verify before closure.'
 WHERE subject IS NOT NULL AND present AND NOT EXISTS
 (SELECT FROM live s WHERE (s.code,s.subject)=(c.code,c.subject)))
INSERT INTO cases(code,subject,employee,title,owner,due,il,ii,rl,ri)
SELECT s.code,s.subject,s.employee,s.title,s.owner,current_date+s.days,s.likelihood,s.impact,s.likelihood,s.impact
 FROM live s LEFT JOIN cases c USING(code,subject) WHERE c.cid IS NULL OR NOT c.present
ON CONFLICT(code,subject) DO UPDATE SET present=true,phase='Open',until_date=NULL,
 version=cases.version+1,actor='system',note='Finding returned. Reassess controls.',
 due=excluded.due,rl=cases.il,ri=cases.ii,treatment='Assess',plan='';
$$;

CREATE OR REPLACE VIEW register AS
SELECT c.*,il*ii AS inherent,rl*ri AS residual,
 CASE WHEN phase='Accepted' AND until_date<current_date THEN 'Expired' ELSE phase END AS status,
 CASE WHEN phase='Accepted' THEN until_date ELSE due END AS deadline,
 phase<>'Closed' AND (CASE WHEN phase='Accepted' THEN until_date ELSE due END)<current_date AS overdue
FROM cases c;

CREATE OR REPLACE VIEW alert_queue AS
SELECT a.*,t.employee,e.name,t.observed,t.app,t.source,t.gid,t.batch,
 g.gid IS NOT NULL AND g.revoked IS NULL AND (g.expires IS NULL OR g.expires>now()) AS grant_live,
 c.cid,c.phase AS risk_phase,
 CASE WHEN a.confirmed IS NOT NULL THEN 'I'||a.aid END AS incident
FROM alerts a JOIN telemetry t USING(sid) JOIN employees e ON e.id=t.employee
LEFT JOIN grants g ON g.gid=t.gid LEFT JOIN cases c ON c.code='SEC-01' AND c.subject=a.aid::text;
