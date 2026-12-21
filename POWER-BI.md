# Build the AccessLens Power BI report

Extract this pack before opening Power BI Desktop. Use Get data → Text/CSV for each CSV. Keep the lower-case filename without the extension as the table name. Select Transform Data to check types before loading. Use UTF-8, comma delimiters and a locale that reads decimal points. Create each measure from measures.dax separately. Format High Risk Rate and Review Completion as percentages. CSV columns ending in _pct are already expressed on a 0–100 scale.

| Table | Grain | Key and field types |
|---|---|---|
| people | One current employee record, including departures | employee_id whole number, active boolean, score whole number |
| teams | One current department, ranked by high-risk rate | department text, high_pct and completion_pct decimal |
| reviews | One grant in the current quarterly workload | grant_id whole number, quarter date, reviewed timestamp |
| response | One alert, including unconfirmed alerts | alert_id whole number, durations decimal in minutes, timestamps with time zone |
| cases | One risk register case | risk_id whole number, deadline date, overdue boolean |
| daily | One recorded calendar day | day date, rolling_alerts decimal |
| summary | One workspace snapshot | as_of date, counts whole numbers, ratios and minutes decimal |
| practice | One illustrative day in an independent 90-day exercise | day date, rolling_alerts decimal |

## Model

Create three single-direction, one-to-many relationships from people[employee_id] to reviews[employee_id], response[employee_id] and cases[employee_id]. IDs are whole numbers. Leave teams, daily, summary and practice disconnected. Remove unwanted automatic relationships. Cases without employees belong to the blank group. Overall totals include these cases. Keep blank duration fields null, especially if Power BI infers text when all values are blank.

## Suggested pages

1. Executive overview. Use summary for snapshot cards, teams for departmental rates and daily for the trend. Do not sum daily open-risk balances over time.
2. Department review. Use people[department] as a slicer. Display High Risk Rate, Review Completion and a matrix of job versus decision. Current department is inferred from the employee's current job.
3. Security operations. Chart response[rule] by severity and show mean exercise detection and resolution times. Do not filter response to resolved incidents when calculating the overall detection sample.
4. Practice. Plot the isolated 90-day series to investigate alert spikes and the moving average. The practice series has no relationship to the workspace's people or incidents.

## Validation

Compare counts with summary.csv from the same export. High risk means score at least 70. The review scope counts this quarter's decisions, including revocations, plus pending live grants. MTTD uses the first linked sign-in through the triggering event for confirmed sign-in incidents. Missing approval alerts lack an observed onset and are excluded. MTTR uses alert opening through resolution for resolved incidents. Timestamps for these two measures come from different clocks. Do not add them together. A missing sample is different from zero minutes.

For each refresh, replace the CSVs from one complete export in the same folder. This pack contains data and measure definitions. Build and save the report locally as a PBIX file.
