-- Program: AccessLens | Topic: Analyst-reviewed ML signals
-- Approach: preserve evidence on promotion and link existing alerts instead of duplicating them.
ALTER TABLE telemetry DROP CONSTRAINT IF EXISTS telemetry_kind_check;
ALTER TABLE telemetry ADD CONSTRAINT telemetry_kind_check
 CHECK(kind IN ('Success','Failure','Admin grant','Permission review'));

CREATE TABLE IF NOT EXISTS anomaly_reviews (
 aid bigint PRIMARY KEY REFERENCES alerts,
 kind text NOT NULL, record_id bigint NOT NULL, version text NOT NULL,
 score double precision NOT NULL, cutoff double precision NOT NULL,
 explanation jsonb NOT NULL, rationale text NOT NULL, reviewed_by text NOT NULL,
 created_at timestamptz DEFAULT now(), UNIQUE(kind,record_id)
);
CREATE OR REPLACE VIEW login_features AS
SELECT t.sid AS record_id,t.employee,e.name,e.job,t.app,t.source,t.observed,t.batch,
 extract(epoch FROM (t.observed AT TIME ZONE 'Asia/Kolkata')::time)/3600 AS hour_ist,
 ARRAY(SELECT f.sid FROM telemetry f WHERE f.kind='Failure'
 AND (f.employee,f.app,f.source,f.batch)=(t.employee,t.app,t.source,t.batch)
 AND f.observed BETWEEN t.observed-interval '10 minutes' AND t.observed AND f.sid<=t.sid
 ORDER BY f.observed,f.sid) AS failures,
 (SELECT min(a.aid) FROM alerts a WHERE a.sid=t.sid) AS alert_id,
 EXISTS(SELECT FROM alerts a WHERE a.sid=t.sid AND a.rule<>'ML sign-in') AS rule_hit
FROM telemetry t JOIN employees e ON e.id=t.employee WHERE t.kind='Success';

CREATE OR REPLACE VIEW permission_features AS
SELECT g.gid AS record_id,g.id AS employee,g.name,g.job,g.app,g.privilege,
 g.excessive AS rule_hit,t.sid,
 (SELECT min(a.aid) FROM alerts a WHERE a.sid=t.sid) AS alert_id
FROM exposure g LEFT JOIN telemetry t USING(gid);
