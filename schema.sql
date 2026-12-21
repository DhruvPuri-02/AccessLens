CREATE TABLE IF NOT EXISTS employees (
 id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 name text NOT NULL, job text NOT NULL, active boolean DEFAULT true NOT NULL
);
CREATE TABLE IF NOT EXISTS apps (app text PRIMARY KEY, owner text NOT NULL);
CREATE TABLE IF NOT EXISTS policy (
 job text, app text REFERENCES apps, privilege text, PRIMARY KEY(job,app,privilege)
);
CREATE TABLE IF NOT EXISTS grants (
 gid integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 employee integer REFERENCES employees NOT NULL, app text REFERENCES apps NOT NULL,
 privilege text NOT NULL, last_used date NOT NULL, revoked timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS live_access ON grants(employee,app,privilege) WHERE revoked IS NULL;
CREATE TABLE IF NOT EXISTS reviews (
 quarter date, gid integer REFERENCES grants, decision text CHECK(decision IN ('Keep','Revoke')),
 reviewer text NOT NULL, reason text NOT NULL, reviewed timestamptz DEFAULT now(),
 PRIMARY KEY(quarter,gid)
);
CREATE TABLE IF NOT EXISTS events (
 seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, happened timestamptz DEFAULT now(),
 actor text NOT NULL, action text NOT NULL, employee integer REFERENCES employees,
 details text NOT NULL
);
ALTER TABLE grants ADD COLUMN IF NOT EXISTS expires timestamptz;
CREATE OR REPLACE VIEW exposure AS
SELECT g.gid,e.id,e.name,e.job,g.app,g.privilege,g.last_used,
 current_date-max(g.last_used) OVER (PARTITION BY g.employee,g.app) AS idle_days,
 NOT e.active AS leaver, p.job IS NULL AS excessive,
 current_date-max(g.last_used) OVER (PARTITION BY g.employee,g.app) >= 90 AS dormant,
 g.app='Payments' AND g.privilege IN ('Create','Approve') AND EXISTS (
 SELECT FROM grants x WHERE x.employee=g.employee AND x.app=g.app AND x.revoked IS NULL AND (x.expires IS NULL OR x.expires>now())
 AND x.privilege IN ('Create','Approve') AND x.privilege<>g.privilege
 ) AS conflict, coalesce(r.decision,'Pending') AS review, g.expires
FROM grants g JOIN employees e ON e.id=g.employee
LEFT JOIN policy p ON (p.job,p.app,p.privilege)=(e.job,g.app,g.privilege)
LEFT JOIN reviews r ON r.gid=g.gid AND r.quarter=date_trunc('quarter',current_date)::date
WHERE g.revoked IS NULL AND (g.expires IS NULL OR g.expires>now());

CREATE OR REPLACE VIEW risk AS
SELECT e.id,e.name,e.job,e.active,count(x.gid) AS permissions,
 count(*) FILTER(WHERE x.review='Pending') AS pending,
 least(100,coalesce(max(x.leaver::int)*70+max(x.conflict::int)*45+
 max(x.excessive::int)*30+max(x.dormant::int)*20,0)) AS score
FROM employees e LEFT JOIN exposure x ON x.id=e.id GROUP BY e.id;
ALTER TABLE events ADD COLUMN IF NOT EXISTS principal text;
