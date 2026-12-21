-- Program: AccessLens portfolio queries
-- Topic: Governance KPIs
-- Approach: Count employees separately from grants to prevent duplicate findings.

SELECT count(*) AS identities, count(*) FILTER (WHERE score > 0) AS flagged,
       count(*) FILTER (WHERE score >= 70) AS high_risk,
       round(100.0 * count(*) FILTER (WHERE score > 0) / nullif(count(*),0),1) AS flagged_pct
FROM risk;

SELECT job, count(*) AS employees, sum(permissions) AS live_grants,
       round(avg(score),1) AS avg_score,
       round(100.0*count(*) FILTER (WHERE score>=70)/count(*),1) AS high_risk_pct
FROM risk GROUP BY job ORDER BY high_risk_pct DESC;

SELECT count(DISTINCT id) FILTER (WHERE leaver) AS departed,
       count(DISTINCT id) FILTER (WHERE excessive) AS outside_role,
       count(DISTINCT id) FILTER (WHERE dormant) AS inactive_account,
       count(DISTINCT id) FILTER (WHERE conflict) AS payment_conflict
FROM exposure;

SELECT quarter, reviewer, count(*) AS decisions,
       count(*) FILTER (WHERE decision='Revoke') AS revoked
FROM reviews GROUP BY quarter,reviewer ORDER BY quarter DESC;

-- How long does it take to obtain a grant? Exclude denied and pending tickets.
SELECT supervisor, count(*) AS grants_issued,
 round((percentile_cont(0.5) WITHIN GROUP
 (ORDER BY extract(epoch FROM (coalesce(security_at,manager_at)-created))/60))::numeric,2) AS median_minutes
FROM tickets WHERE gid IS NOT NULL GROUP BY supervisor;

-- Verify that no current grant outlives its approved period.
SELECT t.rid, x.gid, x.name, x.app, t.minutes, x.expires FROM tickets t
JOIN exposure x USING(gid)
WHERE x.expires IS NULL OR x.expires >
 coalesce(t.security_at,t.manager_at)+t.minutes*interval '1 minute';

SELECT * FROM controls ORDER BY code;

-- Compare open workload and urgency across assigned teams.
SELECT owner, count(*) AS unclosed,
 count(*) FILTER (WHERE residual>=20) AS critical,
 count(*) FILTER (WHERE overdue) AS past_deadline,
 count(*) FILTER (WHERE status='Verify') AS awaiting_verification
FROM register WHERE status<>'Closed'
GROUP BY owner ORDER BY critical DESC,unclosed DESC;

-- Sparse heatmap for the residual view. Empty combinations have zero cases.
SELECT rl AS likelihood, ri AS impact, rl*ri AS score, count(*) AS cases
FROM register WHERE status<>'Closed' GROUP BY rl,ri ORDER BY score DESC;

-- Compare control exceptions with active source findings, excluding manual cases.
SELECT c.code,c.exceptions,count(r.cid) AS linked_findings
FROM controls c LEFT JOIN register r ON c.code=r.code AND r.present
GROUP BY c.code,c.exceptions ORDER BY c.code;

-- Evidence coverage and exceptions measure separate things.
SELECT code, objective, population, exceptions, readiness, open_findings,
       round(100.0*exceptions/nullif(population,0),1) AS exception_pct
FROM compliance ORDER BY code;

-- Findings remain linked to their original sample after live data changes.
SELECT f.fid, f.cid, f.eid, f.code, f.owner, f.due, f.overdue, f.progress,
       a.captured, a.reviewer, a.verdict, f.closed_at
FROM audit_findings f JOIN audit_evidence a USING(eid)
ORDER BY f.overdue DESC, f.due;

-- Security operations: count alerts, not distinct employees or incidents.
SELECT rule,severity,count(*) AS alerts,
 count(*) FILTER(WHERE finished IS NULL) AS pending,
 count(*) FILTER(WHERE confirmed IS NOT NULL) AS incidents,
 count(*) FILTER(WHERE status='Dismissed') AS dismissed
FROM alert_queue GROUP BY rule,severity ORDER BY alerts DESC;

-- Correlate source events with the investigation and linked risk.
SELECT a.incident,a.aid,a.rule,a.status,a.employee,a.cid,a.risk_phase,
 t.sid,t.observed AT TIME ZONE 'Asia/Kolkata' AS observed_ist,t.kind,t.source
FROM alert_queue a JOIN telemetry t ON t.sid=ANY(a.evidence)
WHERE a.confirmed IS NOT NULL ORDER BY a.aid,t.observed,t.sid;

-- Measure workflow time from alert creation. Sign-in event times are simulated.
SELECT severity,count(*) AS resolved,
 round(avg(extract(epoch FROM finished-opened))/60,2) AS mean_minutes_to_resolution
FROM alert_queue WHERE status='Resolved' GROUP BY severity;
