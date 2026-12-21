# AccessLens IF-1.0 | Model card

## Intended use

Rank simulated sign-ins and permissions for human investigation. Only an analyst can promote a candidate to a High alert. There is no automatic restriction, revocation, incident confirmation or risk decision. Existing alerts are linked, including closed alerts. The score is the negative of scikit-learn IsolationForest.score_samples. Larger values are more unusual. This is not a probability or a measure of business impact.

## Data and split

All data is synthetic. Two separate Isolation Forests use 120 trees, 256 samples per tree and random state 710. For each model, generate the following independent draws in models.py.

1. Seed 710 builds 40 historical observations for each of 500 simulated users. These frozen profiles do not incorporate the workspace under investigation.
2. Seed 711 fits a forest to 6,000 mostly ordinary examples, without target labels. Occasional rare but legitimate events are included.
3. Seed 712 provides 2,000 background observations. The threshold is the 98th percentile of these scores. Flag strictly greater values. Ties may give a different rate from 2%.
4. Seed 713 evaluates 2,500 held-out observations, each with a 10% chance of a scenario injection. The label indicates which generator produced the observation. No labels, employee IDs, prior alerts or policy results enter the model matrix. The dashboard always uses the same fitted model and threshold to score workspace records.

This is an event split with the same synthetic population and behavior generator across splits. Some feature combinations repeat, especially for categorical permissions. Injected events can resemble ordinary activity. The benchmark does not test unseen organizations, new populations, temporal drift or real malicious intent. Training profiles for IDs 1–500 are based on their original simulated roles. A transfer can therefore create a legitimate deviation. New employees use a noon sign-in reference, one common source and no individual grant history. These fallback scores deserve extra scrutiny.

## Features

- Successful sign-ins use circular distance in hours from the user's historical median in IST, whether a source appeared fewer than twice in history, and failures from the same employee, source, app and run in the prior ten minutes. The synthetic schedule is centered on daytime shifts. An overnight workforce would need a different reference.
- Live permissions use three smoothed negative log frequencies within the current role for the app-permission pair, app and privilege. The fourth input indicates whether the pair is absent in the user's historical profile. Numbered workspaces are pooled. The role and application catalog is fixed to the demo seed.
- Explanations replace one feature at a time with the training median. A positive delta means the score fell after replacement. These are local sensitivity checks, not additive contributions or causal explanations. Correlated inputs can make a replacement unrealistic.

## Comparison

For benchmark sign-ins the rule flags successes outside 06:00–22:00 IST or following at least five failures. The test generator represents active employees. In the workspace, existing sign-in alerts also include departures. For permissions the baseline checks the role catalog. Outside-role access is a separate IAM finding even when no SOC alert exists. The union counts a record once if either method flags it. Precision = TP / (TP + FP), recall = TP / (TP + FN), F1 = 2TP / (2TP + FP + FN). The displayed extra counts refer to records flagged only by the forest.

The evaluation ZIP contains a prediction CSV and a metrics JSON for each detector. Recalculate the confusion matrix by comparing label with rule, model or their logical OR. Scores use synthetic data only. The comparison is descriptive. The permission benchmark has a small, repetitive catalog and does not demonstrate incremental value over policy checks.

## Operational limits

Profiles are generated in memory on first use per process. Scores refresh when opening or refreshing the ML view. No live identity feed, retraining service or drift monitor is included. Rules remain authoritative for access governance. Low-scoring records can still violate policy. Use the existing authorization controls and independent review process for any action.
