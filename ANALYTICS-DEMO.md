# Phase 6 | Executive analytics walkthrough

## Which team should receive the first access review?

On a clean seed, Finance has 39 of the company's 46 high-risk identities. Its high-risk rate is 19.5% (39 of 200 records). Human resources has 3 of 100, while Engineering and Sales each have 2 of 100. Prioritize Finance and investigate payment permissions. These differences reflect the deliberately seeded scenarios. They do not establish real-world risk rates.

1. Sign in as admin or auditor and open Analytics. Review the four cards. Select Finance to see high-risk identities, then open Aditi Rao's profile. Her current score is 95. The conflicting payment duties also exceed her role.
2. Sign in as reviewer. Keep Payments / Create, then revoke Payments / Approve. Enter the business reason for each decision. Return to Analytics. Finance now has 38 high-risk identities out of 200. Aditi still has a dormant Mail account, so she remains flagged.
3. Follow the first four steps in SOC-DEMO.md to confirm and resolve the successful sign-in after failures. Stop before verifying the linked risk. Switch back to the executive workspace, refresh and inspect the sample sizes.
4. Download the management report and Power BI data. Open the HTML locally or print to PDF. Compare the exports with the dashboard. Use POWER-BI.md to build a Power BI report.
5. Open Practice data and choose 90 days. Compare alerts opened with unclosed risks, then inspect the alert spike near the middle of the chart. The line averages up to seven days including dates before the selected display window. Switch back to Workspace history before presenting results.

## What changed in the bundled exercise?

| Measure | Fresh seed | After exercise |
|---|---:|---:|
| High-risk identities | 46 | 45 |
| Flagged identities | 157 | 157 |
| Finance high-risk rate | 19.5% | 19.0% |
| Quarterly decisions | 0 / 2,089 | 2 / 2,089 |
| Current open alerts | 59 | 58 |
| Unclosed cases | 212 | 213 |
| Critical residual cases | 47 | 48 |
| Exercise detection window | No sample | 5 minutes, one incident |

Aditi falls below the high-risk threshold of 70 but still scores 20. Two cleared payment findings require independent verification. The newly confirmed incident creates one critical risk that also awaits verification after resolution. That is why the register gains a case even though one identity and one alert have been remediated.

The sample export in evidence/phase6 contains the **after** snapshot. comparison.csv records both states. Incident actions were automated during this test. The resolution interval in the sample measures this exercise only.

## How the metrics work

- **Department exposure.** The demo lacks an HR department feed. Analyst and Controller map to Finance, Developer to Engineering, Recruiter to Human resources and Sales rep to Sales. Other roles fall under Other. Departed identities are included because they can retain access. Decisions are attributed to current roles. A later transfer can move historical decisions between departments.
- **Review completion.** Decisions for the current database quarter divided by those decisions plus remaining pending live grants. A reviewed revocation stays counted. Unreviewed grants that disappear through expiry or offboarding leave the scope. This is a rolling workload, not a fixed campaign.
- **Risk history.** Each recorded case version is compared with its previous status using LAG. Opening or reopening adds one, closing subtracts one and unchanged open states add zero. A cumulative sum reconstructs end-of-day balances. Today is partial. History starts at the earliest case record or alert creation. Earlier dates are not invented.
- **Security history.** Daily alerts use alert creation dates, not the backdated sign-in timestamps. The demo uses the database calendar. The SOC evidence display uses IST. Current-day buckets may differ at timezone boundaries.
- **Exercise MTTD.** Mean duration between the earliest linked sign-in and the triggering event of each confirmed sign-in incident. The seeded successful sign-in follows the first failure by five minutes. Single-event rules can contribute zero. Missing-approval alerts have no observed onset and are excluded. This measure describes a simulated detection window. It cannot establish actual time from compromise to discovery.
- **MTTR.** Mean duration from alert creation to resolution for resolved incidents only. Dismissals and open incidents are excluded. Empty samples display No sample. Do not add this duration to the detection window.
- **Data separation.** practice.csv is a standalone synthetic series that shifts with the database date. It never enters the executive totals, live chart or management report. The 7, 30 and 90 day selectors affect the trend chart only.

## SQL and interview preparation

Read insights.sql in dependency order. Look for aggregation before joins, NULLIF to avoid division by zero, DENSE_RANK for tied teams, LAG for state transitions, generate_series for gaps and moving averages with a bounded window. The dashboard, management report and Power BI extracts use the same views. The HTML and data exports query a fresh snapshot on each download. Refresh the browser after another user changes records.

A concise résumé bullet after reproducing the exercise:

> Built a PostgreSQL and React analytics dashboard across 500 synthetic identities and 2,089 grants, using window functions to track risk trends and exporting eight related datasets for Power BI.
