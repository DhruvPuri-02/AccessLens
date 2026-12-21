-- Program: AccessLens | Topic: Defensive monitoring
-- Approach: Preserve source events, correlate sign-ins and track one alert per rule and trigger.
CREATE TABLE IF NOT EXISTS telemetry (
 sid bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 observed timestamptz NOT NULL, employee integer NOT NULL REFERENCES employees,
 app text NOT NULL REFERENCES apps, kind text NOT NULL CHECK(kind IN ('Failure','Success','Admin grant')),
 source text NOT NULL, batch text NOT NULL, gid integer UNIQUE REFERENCES grants,
 rid integer REFERENCES tickets, approved boolean
);
CREATE INDEX IF NOT EXISTS telemetry_window ON telemetry(employee,app,source,batch,observed);
CREATE TABLE IF NOT EXISTS alerts (
 aid bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 sid bigint NOT NULL REFERENCES telemetry, rule text NOT NULL, severity text NOT NULL,
 evidence bigint[] NOT NULL, status text NOT NULL DEFAULT 'New',
 owner text, revision integer NOT NULL DEFAULT 1, opened timestamptz NOT NULL DEFAULT now(),
 confirmed timestamptz, finished timestamptz, UNIQUE(sid,rule)
);
CREATE TABLE IF NOT EXISTS incident_steps (
 step bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 aid bigint NOT NULL REFERENCES alerts, logged timestamptz NOT NULL DEFAULT now(),
 actor text NOT NULL, action text NOT NULL, note text NOT NULL
);

CREATE OR REPLACE FUNCTION detect_event() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE failures bigint[]; local_hour int;
BEGIN
 IF NEW.kind='Permission review' THEN RETURN NEW; END IF;
 IF NEW.kind='Admin grant' THEN
  IF NEW.approved IS NOT TRUE THEN
   INSERT INTO alerts(sid,rule,severity,evidence) VALUES(NEW.sid,'Missing approval','High',ARRAY[NEW.sid]);
  END IF;
  RETURN NEW;
 END IF;
 SELECT array_agg(sid ORDER BY observed,sid) INTO failures FROM telemetry
 WHERE (employee,app,source,batch)=(NEW.employee,NEW.app,NEW.source,NEW.batch)
 AND kind='Failure' AND observed BETWEEN NEW.observed-interval '10 minutes' AND NEW.observed
 AND sid<=NEW.sid;
 IF NEW.kind='Failure' AND cardinality(failures)=5 THEN
  INSERT INTO alerts(sid,rule,severity,evidence) VALUES(NEW.sid,'Repeated failures','High',failures);
 ELSIF NEW.kind='Success' THEN
  IF cardinality(failures)>=5 THEN
   INSERT INTO alerts(sid,rule,severity,evidence) VALUES(NEW.sid,'Success after failures','Critical',array_append(failures,NEW.sid));
  END IF;
  local_hour:=extract(hour from NEW.observed AT TIME ZONE 'Asia/Kolkata');
  IF local_hour<6 OR local_hour>=22 THEN
   INSERT INTO alerts(sid,rule,severity,evidence) VALUES(NEW.sid,'After-hours login','Medium',ARRAY[NEW.sid]);
  END IF;
  IF EXISTS (SELECT FROM employees WHERE id=NEW.employee AND NOT active) THEN
   INSERT INTO alerts(sid,rule,severity,evidence) VALUES(NEW.sid,'Departed user login','Critical',ARRAY[NEW.sid]);
  END IF;
 END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS screen_event ON telemetry;
CREATE TRIGGER screen_event AFTER INSERT ON telemetry FOR EACH ROW EXECUTE FUNCTION detect_event();

CREATE OR REPLACE FUNCTION monitor_grants() RETURNS void LANGUAGE sql AS $$
 INSERT INTO telemetry(observed,employee,app,kind,source,batch,gid,rid,approved)
 SELECT now(),g.employee,g.app,'Admin grant','AccessLens','IAM',g.gid,t.rid,
 coalesce(t.stage='Approved' AND t.employee=g.employee AND t.app=g.app AND t.privilege=g.privilege
 AND t.manager_at IS NOT NULL AND t.security_at IS NOT NULL AND t.manager_at<=t.security_at
 AND t.security_at<=now() AND g.expires IS NOT NULL AND g.expires<=t.security_at+t.minutes*interval '1 minute',false)
 FROM grants g LEFT JOIN tickets t USING(gid)
 WHERE g.privilege='Admin' AND g.revoked IS NULL AND (g.expires IS NULL OR g.expires>now())
 AND NOT EXISTS(SELECT FROM telemetry z WHERE z.gid=g.gid)
 ORDER BY g.gid ON CONFLICT(gid) DO NOTHING;
$$;

-- The clock is fixed to the previous local day for repeatable demo scenarios.
CREATE OR REPLACE FUNCTION demo_signins(scenario text,target integer,run_id text) RETURNS void LANGUAGE plpgsql AS $$
DECLARE start_at timestamptz;
BEGIN
 start_at:=((now() AT TIME ZONE 'Asia/Kolkata')::date-1+
 CASE WHEN scenario='Night' THEN time '02:10' ELSE time '11:00' END) AT TIME ZONE 'Asia/Kolkata';
 IF scenario='Unfamiliar' THEN
  INSERT INTO telemetry(observed,employee,app,kind,source,batch)
  SELECT start_at+interval '9 hours 38 minutes'+i*interval '1 minute',target,'Mail',
   CASE WHEN i<2 THEN 'Failure' ELSE 'Success' END,'203.0.113.11',run_id
  FROM generate_series(0,2) i ORDER BY i;
  RETURN;
 END IF;
 IF scenario IN ('Failures','Recovery') THEN
  INSERT INTO telemetry(observed,employee,app,kind,source,batch)
  SELECT start_at+i*interval '1 minute',target,'Mail','Failure','192.0.2.42',run_id
  FROM generate_series(0,4) i ORDER BY i;
 END IF;
 IF scenario<>'Failures' THEN
  INSERT INTO telemetry(observed,employee,app,kind,source,batch)
  VALUES(start_at+interval '5 minutes',target,'Mail','Success','192.0.2.42',run_id);
 END IF;
END $$;
DO $$
BEGIN
 IF NOT EXISTS(SELECT FROM telemetry WHERE batch='Seed baseline') THEN
  INSERT INTO telemetry(observed,employee,app,kind,source,batch)
  SELECT (((now() AT TIME ZONE 'Asia/Kolkata')::date-1+time '09:00') AT TIME ZONE 'Asia/Kolkata')
   +row_number() OVER(ORDER BY id)*interval '1 minute',id,'Mail','Success','198.51.100.8','Seed baseline'
   FROM employees WHERE active ORDER BY id LIMIT 120;
  IF EXISTS(SELECT FROM employees WHERE active) THEN
  PERFORM demo_signins('Recovery',(SELECT min(id) FROM employees WHERE active),'Seed recovery');
  PERFORM demo_signins('Night',(SELECT max(id) FROM employees WHERE active),'Seed night');
  END IF;
  IF EXISTS(SELECT FROM employees WHERE NOT active) THEN
   PERFORM demo_signins('Normal',(SELECT min(id) FROM employees WHERE NOT active),'Seed departure');
  END IF;
 END IF;
END $$;
SELECT monitor_grants();
