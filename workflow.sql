-- Identity owners are assigned by role for this simulated company.
CREATE OR REPLACE VIEW reporting AS
SELECT id, name, job, active,
 CASE WHEN job IN ('Developer','Recruiter') THEN 'director' ELSE 'manager' END AS supervisor
FROM employees;

CREATE TABLE IF NOT EXISTS tickets (
 rid integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 employee integer NOT NULL REFERENCES employees, requested_by text NOT NULL,
 job text NOT NULL, supervisor text NOT NULL, app text NOT NULL REFERENCES apps,
 privilege text NOT NULL, minutes integer NOT NULL CHECK(minutes BETWEEN 1 AND 43200),
 reason text NOT NULL, created timestamptz NOT NULL DEFAULT now(),
 stage text NOT NULL DEFAULT 'Manager' CHECK(stage IN ('Manager','Security','Denied','Cancelled','Approved')),
 manager_note text, manager_at timestamptz, security_note text, security_at timestamptz,
 gid integer UNIQUE REFERENCES grants
);
CREATE UNIQUE INDEX IF NOT EXISTS open_request ON tickets(employee,app,privilege)
 WHERE stage IN ('Manager','Security');
CREATE OR REPLACE VIEW request_log AS
 SELECT t.*,e.name,g.expires,g.revoked,
 CASE WHEN stage <> 'Approved' THEN stage
      WHEN g.revoked IS NOT NULL AND g.revoked<g.expires THEN 'Revoked'
      WHEN g.expires<=now() THEN 'Expired' ELSE 'Active' END AS status
 FROM tickets t JOIN employees e ON e.id=t.employee LEFT JOIN grants g ON g.gid=t.gid;

-- An imported login can have an HR identifier that does not exist locally.
CREATE TABLE IF NOT EXISTS external_accounts (
 login text PRIMARY KEY, app text NOT NULL REFERENCES apps, hr_id integer, disabled timestamptz
);
INSERT INTO external_accounts(login,app,hr_id) VALUES
 ('build-old','Repository',90001),('vendor-exit','Directory',NULL),
 ('pay-contract','Payments',90002),('aditi.rao','Mail',1),('former-user','Mail',37)
 ON CONFLICT DO NOTHING;
CREATE OR REPLACE VIEW reconciliation AS
 SELECT a.*,e.name, CASE WHEN disabled IS NOT NULL THEN 'Disabled'
 WHEN e.id IS NULL THEN 'Orphan' WHEN NOT e.active THEN 'Departed' ELSE 'Matched' END AS status
 FROM external_accounts a LEFT JOIN employees e ON e.id=a.hr_id;

CREATE OR REPLACE VIEW controls AS
 SELECT 'AC-01' AS code,'Remove leaver access' AS objective,count(DISTINCT id) AS exceptions,
 'employees' AS unit FROM exposure WHERE leaver
 UNION ALL SELECT 'AC-02','Separate payment duties',count(DISTINCT id),'employees' FROM exposure WHERE conflict
 UNION ALL SELECT 'AC-03','Investigate inactivity',count(DISTINCT (id,app)),'accounts' FROM exposure WHERE dormant
 UNION ALL SELECT 'AC-04','Reconcile external accounts',count(*),'accounts' FROM reconciliation WHERE status IN ('Orphan','Departed')
 UNION ALL SELECT 'AC-05','Review off-policy access',count(*),'grants' FROM exposure WHERE excessive
 UNION ALL SELECT 'AC-06','Require two approvals for elevated requests',count(*),'requests'
 FROM request_log WHERE privilege='Admin' AND status='Active' AND (manager_at IS NULL OR security_at IS NULL);
