-- Program: AccessLens | Topic: analytical views
-- Approach: Aggregate each grain first. Never join multiple detail tables on employee alone.
CREATE OR REPLACE VIEW bi_people AS
SELECT r.id AS employee_id,r.job,CASE r.job WHEN 'Analyst' THEN 'Finance'
 WHEN 'Controller' THEN 'Finance' WHEN 'Developer' THEN 'Engineering'
 WHEN 'Recruiter' THEN 'Human resources' WHEN 'Sales rep' THEN 'Sales' ELSE 'Other' END AS department,
 r.active,r.score,r.permissions,r.pending FROM risk r;

-- A revoked quarterly decision remains in the numerator after its grant disappears.
CREATE OR REPLACE VIEW bi_reviews AS
SELECT r.gid AS grant_id,g.employee AS employee_id,r.quarter,r.decision,r.reviewed
FROM reviews r JOIN grants g USING(gid) WHERE r.quarter=date_trunc('quarter',current_date)::date
UNION ALL
SELECT gid,id,date_trunc('quarter',current_date)::date,'Pending',NULL FROM exposure WHERE review='Pending';

CREATE OR REPLACE VIEW bi_teams AS
WITH workload AS (
 SELECT employee_id,count(*) AS scope,count(*) FILTER(WHERE decision<>'Pending') AS done
 FROM bi_reviews GROUP BY employee_id),
rollup AS (
 SELECT department,count(*) AS identities,count(*) FILTER(WHERE NOT active) AS departed,
 count(*) FILTER(WHERE score>0) AS flagged,count(*) FILTER(WHERE score>=70) AS high_risk,
 round(100.0*count(*) FILTER(WHERE score>=70)/count(*),1) AS high_pct,
 sum(permissions)::int AS grants,coalesce(sum(scope),0)::int AS review_scope,coalesce(sum(done),0)::int AS reviewed
 FROM bi_people LEFT JOIN workload USING(employee_id) GROUP BY department)
SELECT *, round(100.0*reviewed/nullif(review_scope,0),1) AS completion_pct,
 dense_rank() OVER(ORDER BY high_pct DESC) AS exposure_rank FROM rollup;

CREATE OR REPLACE VIEW bi_response AS
SELECT a.aid AS alert_id,a.employee AS employee_id,a.severity,a.rule,a.status,
 a.opened,a.confirmed,a.finished,a.cid AS risk_id,
 CASE WHEN a.confirmed IS NOT NULL AND a.gid IS NULL
 THEN extract(epoch FROM a.observed-z.first_event)/60.0 END AS exercise_detection_min,
 CASE WHEN a.status='Resolved' THEN extract(epoch FROM a.finished-a.opened)/60.0 END AS resolution_min
FROM alert_queue a CROSS JOIN LATERAL
 (SELECT min(observed) AS first_event FROM telemetry WHERE sid=any(a.evidence)) z;

CREATE OR REPLACE VIEW bi_daily AS
WITH changes AS (
 SELECT cid,at_time::date AS day,
 (snapshot->>'phase'<>'Closed')::int AS active,
 lag((snapshot->>'phase'<>'Closed')::int,1,0) OVER(PARTITION BY cid ORDER BY seq) AS prior
 FROM case_log),
movement AS (SELECT day,sum(active-prior) AS delta FROM changes GROUP BY day),
security AS (SELECT opened::date AS day,count(*) AS alerts_opened FROM alerts GROUP BY 1),
days AS (SELECT generate_series(least((SELECT min(day) FROM movement),
 (SELECT min(day) FROM security)),current_date,interval '1 day')::date AS day)
SELECT d.day,sum(coalesce(m.delta,0)) OVER(ORDER BY d.day)::int AS open_risks,
 coalesce(s.alerts_opened,0) AS alerts_opened,
 round(avg(coalesce(s.alerts_opened,0)) OVER(ORDER BY d.day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW),2) AS rolling_alerts
FROM days d LEFT JOIN movement m USING(day) LEFT JOIN security s USING(day);

-- This isolated training series never feeds the live dashboard totals.
CREATE OR REPLACE VIEW bi_practice AS
WITH demo AS (
 SELECT current_date-90+i AS day,
  95+(i*7%13)+round(13*sin(i/8.0))::int-i/4 AS open_risks,
  3+(i*3%7)+CASE WHEN i BETWEEN 45 AND 48 THEN 18 ELSE 0 END AS alerts_opened
 FROM generate_series(0,89) i)
SELECT *,round(avg(alerts_opened) OVER(ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW),2) AS rolling_alerts
FROM demo;

CREATE OR REPLACE VIEW bi_summary AS
WITH r AS (SELECT count(*) AS open_risks,count(*) FILTER(WHERE residual>=20) AS critical_risks,
 count(*) FILTER(WHERE overdue) AS overdue FROM register WHERE status<>'Closed'),
s AS (SELECT count(*) FILTER(WHERE finished IS NULL) AS open_alerts,
 count(*) FILTER(WHERE confirmed IS NOT NULL AND finished IS NULL) AS incidents,
 count(exercise_detection_min) AS detected_n, round(avg(exercise_detection_min),2) AS mttd,
 count(resolution_min) AS resolved_n,round(avg(resolution_min),2) AS mttr FROM bi_response),
q AS (SELECT count(*) AS review_scope,count(*) FILTER(WHERE decision<>'Pending') AS reviewed,
 count(*) FILTER(WHERE decision='Revoke') AS revoked FROM bi_reviews),
p AS (SELECT count(*) AS identities,count(*) FILTER(WHERE score>=70) AS high_risk,
 count(*) FILTER(WHERE score>0) AS flagged FROM bi_people)
SELECT current_date AS as_of,to_char(current_date,'YYYY-"Q"Q') AS quarter,
 r.*,s.*,q.*,p.*,round(100.0*reviewed/nullif(review_scope,0),1) AS completion_pct
 FROM r CROSS JOIN s CROSS JOIN q CROSS JOIN p;

CREATE OR REPLACE VIEW bi_cases AS
SELECT cid AS risk_id,employee AS employee_id,code,status,created_at,deadline,overdue,
 inherent,residual FROM register;
