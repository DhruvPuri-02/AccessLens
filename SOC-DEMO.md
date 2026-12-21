# Phase 5 | Investigate a suspicious sign-in

## What to demonstrate

Aditi Rao's Mail account has five failed sign-ins followed by a success. The platform creates two alerts from the same six events. A success after failures deserves investigation, but a user remembering a password could produce the same pattern.

For this exercise, assume that Aditi said she did not recognize the successful sign-in. This is a fictional interview prompt. The system cannot establish compromise from log data alone.

1. Start a fresh demo. Sign in with **analyst** and **demo-analyst**. In Open alerts by rule, choose Success after failures. Select the row to inspect its source records.
2. Compare the account, app, source, timestamps and run. In this seed the failures are one minute apart. All six events fall within five minutes.
3. Choose Claim and save a note explaining your scope. Choose Confirm and record the simulated employee response. A high or critical incident creates a SEC-01 risk in the same transaction.
4. Record simulated session revocation under Contain. Under Resolve, document the simulated recovery checks. Open Incidents and select the resolved case to download its HTML report. For an alternate path, investigate the separate after-hours alert and dismiss it if the exercise assumes an approved shift.
5. Sign in as reviewer. In Risk register → To review, inspect the SEC-01 case. Verify the resolution before closing the risk. Resolving the incident moves its risk to Verify automatically.
6. As admin, use Monitoring → Run scenario to generate a new synthetic run. Try a daytime success for an active employee and then a departed employee. Refresh the analyst workspace to compare the results.

## Detection logic on a fresh seed

| Rule | Severity | Alerts | Logic |
|---|---|---:|---|
| Repeated failures | High | 1 | Fifth failure in an inclusive 10-minute window |
| Success after failures | Critical | 1 | Success with at least five failures in the preceding 10 minutes |
| After-hours login | Medium | 1 | Success before 06:00 or from 22:00 IST |
| Departed user login | Critical | 1 | Success for an identity marked inactive at processing time |
| Missing approval | High | 55 | Admin grant observed without matching approval evidence |

The initial 183 records consist of 120 baseline sign-ins, eight scenario sign-ins and 55 grant observations. They produce 59 alerts, including two critical alerts. A single sign-in can trigger more than one rule. Alerts are independent, so confirming or dismissing one does not close another. These thresholds and severities are demo choices.

## Follow a grant through the system

The imported Directory Admin permissions predate the approval workflow. An unmatched ticket is an evidence gap. Investigate the source before treating it as unauthorized. If a missing-approval alert becomes an incident, Contain and Resolve require the flagged grant to be inactive. An admin can inspect the employee and revoke the grant from the profile if the quarterly decision is still pending. A reviewer can revoke a pending grant through certification. A previously kept grant can be withdrawn using the admin endpoint described in README.md.

For the positive comparison, run the two-approval scenario in DEMO.md. Filter Telemetry for the grant ID. A matching approved ticket produces an observation without a missing-approval alert.

## Evidence and interpretation

See evidence/phase5/Incident-I2.html for the worked case. The CSVs show a run after the analyst resolved I2 and the admin added one night scenario. This extra event and alert explain the difference from the fresh counts. In the sample, A2 links events 121–126 to incident I2 and risk G213. The investigation timeline contains four decisions. The sample ends before independent risk closure. IDs can differ across installations.

- alerts.csv contains all alert and incident states, including the triggering event IDs and linked risk IDs.
- telemetry.csv contains event timestamps and sources. For sign-ins, correlate within the same employee, app, source and run. Each run is independent and inserted in chronological order. The trigger does not replay out-of-order imports.
- timeline.csv records the analyst's decisions. The monitoring UI and report use IST. CSV time fields include their UTC offset.
- analytics.sql adds alert counts by rule, event reconstruction and simulated resolution times. Automated demo durations should not be presented as performance improvements.

## Implementation and limits

PostgreSQL inserts sign-in alerts with a trigger in monitoring.sql. Admin grants are checked at startup, after IAM writes and on monitoring refresh or export. A grant is observed once per grant ID. Repeated scans do not create another alert for that ID. The approval check compares employee, app, privilege, decision order and duration. It does not continuously revalidate an already observed ticket.

The analyst has access only to monitoring records and reports. The security login remains the second approver for temporary access. Administrators run scenarios, while analysts record response decisions. High and critical incidents enter the register automatically. Medium incidents remain in monitoring. Reviewers verify risk closure. Each transition requires a reason and a matching revision.

All events are local and synthetic. The app has no external identity-provider connection, live session revocation, real sign-in collection or background polling. The sign-in actions and recovery checks are exercise notes. Only simulated grant state is checked by the application. No external authentication attempt takes place.
