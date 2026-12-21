# Interview walkthrough | A temporary production-support permission

**Business problem**  
Tara Rao, a developer, needs temporary administrator access to the simulated repository. Her normal Write permission is insufficient for the release task. The company wants a record of who authorized the exception and when it ended.

## Run the scenario

Use the demo passwords in README.md. Sign out between roles or use separate tabs. Refresh the queue after changes in another tab.

1. As **admin**, open Requests → New request. Choose #3 Tara Rao, Repository · Admin, 15 minutes. Enter “Emergency repository fix” and confirm. Note the request ID. The admin submits on behalf of employees. There is no employee self-service login.
2. Sign in as **manager**. The developer request is outside this account's team. Switch to **director** and approve with a reason. Check that the status is Security. The permission has not been provisioned yet.
3. As **security**, inspect Decision history and approve. Return to **admin**, open Employees and search for Tara Rao. Find the time limit under Repository · Admin. The outside-role warning remains visible because an approved exception still exceeds the baseline.
4. Open Requests → Active and choose Withdraw. Enter “Work completed” and confirm. Check that Write is retained and Admin is removed. Alternatively let the window expire and refresh. The database excludes expired access immediately. The expiry event is recorded on the next successful write and includes the effective end time.
5. Open Controls. AC-04 initially shows four external account exceptions. Disable build-old with the reason “Missing HR identity”. The count falls to three. The external feed is simulated separately from the employee grant inventory.
6. As **auditor**, export Requests, Audit log, Controls and Accounts. Join the request ID in the event details to the request row, then follow its grant ID to the withdrawal. Review the exact reason and time of both decisions.

For a standard request use #1 Aditi Rao and Workspace 002 Read on a fresh seed. Only the manager is needed. For a negative test try denying the request, or moving the employee before approval. A fresh request is required after the role changes.

## Evidence from the automated demo

The evidence folder contains CSVs from a simulated React interaction against FastAPI and PostgreSQL. Import events are omitted from events.csv. Automated clicks happen much faster than human reviews. Do not use these timings as operational benchmarks.

| Evidence | What to verify |
|---|---|
| requests.csv | Request R1 was approved by two roles. Grant 2090 was revoked before its 15-minute limit. |
| events.csv | Events 501 through 504 cover request, two decisions and withdrawal. Event 505 covers disabling build-old. |
| accounts.csv | Two unmatched accounts and one departed owner remain open. |
| controls.csv | AC-04 reports three unresolved accounts. AC-06 only tests active elevated tickets. Its zero count after withdrawal cannot establish historical approval quality. |

## Questions to prepare for

**Why check role policy again at approval?** The employee's role, current access or work status could have changed while a ticket was queued. Recheck in the same database transaction as provisioning.

**How do you prevent duplicate grants?** A partial unique index blocks duplicate live grants. A second index blocks duplicate pending tickets. The demo serializes writes with a PostgreSQL advisory lock. At larger scale, consider per-identity locking and concurrency tests.

**How is an orphan different from a leaver?** An orphan lacks a matching HR identity. A leaver has an identifiable owner whose employment ended. Investigate the owner and purpose before disabling a real account.

**What would production require?** Individual authenticated identities, approval delegation rules, a managed entitlement catalog, independent application-side verification and protected audit storage. A database grant here represents simulated access. The privileged workflow does not manage passwords, rotate secrets or record sessions.

**How would you report this to a risk owner?** State the affected accounts, potential impact, owner, remediation and remaining exceptions. The six checks are internal examples. No external certification or regulatory compliance assessment is implied.
