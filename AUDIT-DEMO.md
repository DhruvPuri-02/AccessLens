# Phase 4 | Internal audit walkthrough

**Interview question**  
If an auditor closes one corrective action, can the organization mark the whole control effective?

In this example, five imported logins produce four exceptions. Disabling one orphan leaves three exceptions among four enabled logins. The original sample remains available, the linked finding is closed, and the current control needs a retest.

## Reproduce the example

Start on a fresh seed. Use the demo credentials in README.md. Switch roles with Sign out or use separate tabs and refresh between decisions.

1. **Admin** — Open Compliance → Readiness. Inspect AC-04 and choose Collect. Use “External directory reconciliation” as the reference. Record how the five logins were matched against the active HR directory. The server captures tested identifiers and the linked exceptions automatically.
2. **Reviewer** — Open Compliance and choose Assess for AC-04. Select Partial, then choose build-old. Assign Security, set a deadline a week ahead and specify the corrective action. Explain the four exceptions and why this sample needs investigation. A finding now links the evidence ID to a risk case ID.
3. **Admin** — Go to Controls. Disable build-old after confirming it was retired in the scenario. Return to Compliance → Findings and select Submit fix. Record the disablement and the result of rerunning reconciliation.
4. **Reviewer** — Verify that build-old is disabled under Controls. In Risk register → To review, open its case and verify closure. Go to Compliance → Findings and close the finding with your evidence. Use Return to request more work if the submitted evidence is insufficient.
5. **Auditor** — Download the HTML audit report and the four CSVs from Readiness, Evidence and Findings. Review the original sample, the decision and the action timeline. AC-04 now shows Retest. Three unresolved logins remain.
6. **Positive test** — Follow the first three steps in DEMO.md to obtain temporary Repository Admin access. While it is active, collect AC-06 and review the two approval times. If satisfied, the reviewer can record Effective for this sample. After the last active grant ends, refresh. No population replaces Effective on the live dashboard. The historical decision remains available.

Open evidence/phase4/AccessLens-audit.html in a browser to inspect the completed sample. Use Print to save a PDF. The CSVs are from the same run. Earlier phases used separate demo runs. IDs and dates can differ. The sample report captures the moment before the temporary grant expired.

## How to read the dashboard

- Exceptions come directly from the six IAM checks. A gap can exist before anyone records audit evidence. Findings are formal records opened by a reviewer.
- The framework selector changes the reference column only. The six tests are shared across all three views. The cards count internal checks and findings. They do not measure a percentage of framework compliance.
- Only the latest snapshot is eligible for assessment. A missing population cannot pass. Snapshots older than 30 days or with changed tested keys, exception versions or scope require retesting. These are local demo choices.
- An effective rating requires a nonempty sample, zero exceptions, no open finding for that control and reviewer confirmation. Partial or Ineffective requires one linked live exception, an owner, a deadline, an action plan and rationale. A new snapshot is required to open another finding. A case can have one open finding.
- Effective tests only the stated check. For example, AC-06 checks for both timestamps on currently active elevated tickets. The reviewer must examine the request history for ordering and authorization. The report does not independently test historical activity over a full audit period.
- Evidence consists of captured database facts, notes and a text reference. No external documents are uploaded or verified. The system uses shared role accounts. The history is stored in PostgreSQL and is editable by database administrators. No external assurance or certification is implied.

## Illustrative crosswalk

| Internal check | ISO/IEC 27001:2022 Annex A | NIST CSF 2.0 | SOC 2 criteria | Reason for selection |
|---|---|---|---|---|
| AC-01 | A.5.18 | PR.AA-05 | CC6.2 | Remove access when employment ends |
| AC-02 | A.5.3 | PR.AA-05 | CC6.3 | Keep payment creation and approval separate |
| AC-03 | A.5.18 | PR.AA-05 | CC6.3 | Investigate continued access after inactivity |
| AC-04 | A.5.16 | PR.AA-01 | CC6.2 | Identify logins with no active owner |
| AC-05 | A.5.18 | PR.AA-05 | CC6.3 | Identify permissions outside assigned roles |
| AC-06 | A.8.2 | PR.AA-05 | CC6.3 | Review authorization of temporary administrator privileges |

These are project mappings to selected concepts. The 90-day inactivity threshold, two-person approvals and sampling rules are project assumptions. Consult the original publications for scope and full criteria.

- [ISO/IEC 27001:2022, Annex A via Bureau of Indian Standards](https://www.services.bis.gov.in/tmp/LITD23420436_29122022_1.pdf)
- [NIST Cybersecurity Framework 2.0, Appendix A](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf)
- [AICPA Trust Services Criteria, CC6.2 and CC6.3](https://assets.ctfassets.net/rb9cdnjh59cm/5jT1narHNQNzt4JGlkd1gr/248661d08e42531329d147782a6f8854/Trust-services-criteria.pdf)

## Code tour

Start with compliance.sql for scope, case linkage and readiness. Follow the /api/audit routes in main.py for role checks, verdicts and transitions. The React interface lives in ui/audit.jsx. The report renderer lives in audit_report.py. Tests 23–28 in test_project.py cover authorization, empty samples, positive evidence, stale reviews, corrective actions and safe HTML export.
