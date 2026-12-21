# Phase 7 | Does the model add value?

## A five-minute walkthrough

1. Start the app using README.md. As **admin**, open Monitoring → Run scenario. Choose #1 Aditi Rao and Unfamiliar sign-in · ML demo. The new run contains two failures followed by a success at 20:40 IST. The source address belongs to the synthetic exercise. No network login is attempted.
2. Check the result. The existing detector generates zero alerts for this run. There are fewer than five failures and the successful sign-in is inside the demo's allowed hours.
3. Sign out. Use **analyst** and **demo-analyst**. Open Behaviour analysis. The first request generates the frozen synthetic profiles and fits both models. Choose Sign-ins → Model only and select Aditi's record.
4. Read the three inputs. The sign-in occurred about 9.57 hours away from the profile's median, came from an unfamiliar address and followed two failures. The score is about 0.794, above the 0.706 threshold. This is a ranking signal. It does not imply a 79.4% chance of compromise.
5. Enter a reason such as “Check the unusual source and sign-in time against the employee's schedule.” Choose Create monitoring alert. The alert opens with its three source records and initial note. A repeat submission is blocked. If a rule already generated a monitoring alert, open that alert directly.
6. Follow the SOC walkthrough to investigate. The initial review creates an alert only. Confirmation opens an incident and linked high-severity risk. An approved schedule change could instead justify dismissal.
7. Return to Behaviour analysis → Evaluation. Compare Sign-ins with Permissions. Download Evaluation data for per-observation predictions and the model card.

## Benchmark results

The held-out evaluation has 2,500 examples per task. Each detector also has its own separate background training and threshold calibration data.

| Task | Detector | Precision | Recall | F1 | TP | FP | FN | TN |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sign-in | Rules | 82.40% | 72.03% | 0.7687 | 206 | 44 | 80 | 2170 |
| Sign-in | Isolation Forest | 86.07% | 97.20% | 0.9130 | 278 | 45 | 8 | 2169 |
| Sign-in | Either | 82.40% | 98.25% | 0.8963 | 281 | 60 | 5 | 2154 |
| Permission | Rules | 84.76% | 76.39% | 0.8036 | 178 | 32 | 55 | 2235 |
| Permission | Isolation Forest | 84.76% | 76.39% | 0.8036 | 178 | 32 | 55 | 2235 |
| Permission | Either | 84.76% | 76.39% | 0.8036 | 178 | 32 | 55 | 2235 |

**Interpretation.** Adding model-only candidates to the sign-in rules would send 91 extra observations for review. Of those, 75 are injected scenarios and 16 are background examples. The union gives the highest recall. The model alone has the best F1. The decision depends on the cost of missed incidents and the time available for triage. Retain policy checks regardless of benchmark scores.

The permission model matches the demo policy baseline on this sample. The small permission catalog and fixed synthetic roles offer limited extra information. Keep the permission model exploratory until it is evaluated against more varied role histories, approved exceptions and independent human decisions.

## What to say in an interview

- **Why Isolation Forest?** Unusual feature combinations tend to be isolated with fewer random splits. Training needs no incident labels. Synthetic labels are reserved for scoring the experiment.
- **Where could leakage occur?** If a new sign-in updated its own baseline before scoring, it could appear more typical. The frozen profiles avoid that issue. Reusing the same users across splits still limits generalization claims.
- **What explains a flag?** Each feature is replaced separately by its training median and the model is rescored. The difference shows score sensitivity. It does not establish causation.
- **What would change before deployment?** Obtain permission to use appropriate historical logs, build time-ordered baselines, evaluate on later independent labels, inspect subgroup error rates and track drift. Avoid automatic enforcement based solely on anomaly scores.

## Evidence and code

The evaluation ZIP in evidence/phase7 contains two prediction CSVs, two metric JSON files and MODEL-CARD.md. review.json captures a real execution of the simulated workflow. Its identifiers and timestamps can differ in your run.

Follow models.py for data generation, feature construction, fitting and evaluation. Read anomaly.sql and anomaly.py for live workspace scoring and evidence linking. main.py restricts the ML endpoints. ui/behaviour.jsx displays comparisons and supports analyst decisions. Tests 43–47 verify access, score explanations, duplicate prevention, permission handling and metric reconciliation.
