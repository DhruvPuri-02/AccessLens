# Phase 3 | From an access finding to a verified fix

## The case

Aditi Rao can both create and approve payments. Her job permits creation only. That one excess grant produces two risks. It breaks the rule separating payment duties and exceeds her role. Her inactive Mail account creates a third, independent risk.

Start from a clean database for the numbers below. The files in evidence/phase3 were generated through the API in a fresh demo. The Phase 2 evidence in the parent folder came from a separate run. Case and grant IDs may differ between installations.

## Run the demo

1. Sign in as admin and open **Risk register**. The top cards count unclosed cases across the company. Click the heatmap cell for likelihood 4 and impact 5. The 34 payment conflicts appear below. Search for Aditi Rao.
2. Open the conflict and choose **Assess risk**. Keep Finance as owner and choose Mitigate. Record a plan to remove approval and verify creation remains. Leave the residual score at 20 while the control is only planned. Save.
3. Search for Aditi again. Open the conflict and follow **Employee #1**. Revoke Payments / Approve with the reason “Separate payment creation and approval”. Check that Payments / Create remains. The employee score drops from 95 to 20.
4. Open **Risk register** and choose **To review**. Two cases now show Verify. Open each and inspect the employee's remaining permissions. Sign in as reviewer, check both findings independently and select **Verify and close** on each. Record what you verified.
5. Sign in as auditor, search for Aditi, and compare the unclosed and closed filters. Export risks and history. The inactive Mail account remains open.

| Checkpoint | Unclosed cases | Critical residual | Awaiting verification |
|---|---:|---:|---:|
| Initial import | 212 | 47 | 0 |
| Approval grant removed | 212 | 47 | 2 |
| Both closures verified | 210 | 46 | 0 |

The live control counts change as soon as the grant is removed. Unclosed cases retain their last assessed scores until the reviewer closes them. This explains why operations and governance totals can differ.

## Where the 212 cases come from

| Control | Unit | Initial cases | Likelihood × impact | Due in days |
|---|---|---:|---:|---:|
| AC-01 Leaver access | Employee | 13 | 5 × 5 | 1 |
| AC-02 Payment conflict | Employee | 34 | 4 × 5 | 3 |
| AC-03 Dormancy | Employee and app | 72 | 3 × 3 | 30 |
| AC-04 Reconciliation | External login | 4 | 4 × 4 | 7 |
| AC-05 Outside role | Grant ID | 89 | 3 × 4 | 14 |
| AC-06 Missing approvals | Active elevated ticket | 0 | 5 × 5 | 1 |

The 0–100 employee score combines rules per employee. The 1–25 register score ranks individual scenarios. Both are illustrative. A count of cases is not a count of affected people.

## Assessment guide

Use a common 12-month horizon. Rate likelihood from 1 (rare) through 3 (possible) to 5 (almost certain). Rate impact from 1 (minor disruption) through 3 (material team disruption) to 5 (severe financial or operational harm). Inherent risk describes the scenario before controls. Residual risk considers controls already operating. Record why the controls change either factor.

Multiply the two ratings. Low is 1–5, medium 6–11, high 12–19 and critical 20–25. This demo limits the residual score to the inherent score. Revise the inherent assessment if new evidence increases exposure. The heatmap counts cases at each pair of ratings. Changing the score selector affects the heatmap. The critical card always uses residual scores.

## Acceptance example

As admin, choose **New risk** and enter a temporary backup-console exception. Set an owner, deadline, both scores, safeguards and business reason. Choose Accept. As reviewer, find the case under To review. Return it with a reason or accept for 1–90 days. Acceptance leaves the risk visible. It changes the deadline to the acceptance end date. The next day the case becomes Expired and overdue. The admin can reassess it. No new access is provisioned by a risk decision.

## Operating limits

- The register reconciles at startup, after IAM writes, on full workspace refresh and risk exports. Overdue and expiry use the database date. Refresh to see time changes. No background notification service runs.
- Source-linked cases require the signal to clear before closure. The same control and subject returning reopens the case. A new grant ID creates a new AC-05 case. Manual cases in treatment rely on reviewer evidence for closure.
- Each case has one accountable owner label, one plan and one deadline. Owners are labels, not separate login accounts. The admin coordinates risk assessment. Reviewer handles acceptance and closure. Auditor is read-only. Manager, director and security logins remain scoped to request approvals.
- Database triggers capture case versions. The history CSV includes full snapshots as JSON. Version checks reject stale edits. Database administrators can still modify the data. This exercise demonstrates internal governance and does not establish compliance with an external framework.
