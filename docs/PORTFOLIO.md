# Presenting AccessLens

## A four-minute interview demo

1. Start with a clean synthetic workspace. Show 500 employees, 200 apps and 2,089 grants. Ask how a payment creator could approve their own payment.
2. Open Risk register and search for Aditi Rao. Explain why Payments / Approve violates both her role and the separation of payment duties. Show the unrelated dormant Mail account.
3. Follow the [risk walkthrough](../RISK-DEMO.md). Revoke Approve, retain Create and compare the employee score before and after. It moves from 95 to 20. Explain why the remaining Mail issue matters.
4. Switch to reviewer to verify the remediation, then auditor to export the history. Explain which evidence would still be needed from a real payment system.

For a security interview, use the [monitoring scenario](../SOC-DEMO.md) and [anomaly exercise](../ML-DEMO.md). Show one flagged login, its supporting signals and how an analyst decides whether to open an incident.

## Résumé options

Choose two bullets you can demonstrate. Label this an independent project with synthetic data and adapt the verbs to your actual contributions.

- **IAM** — Built a FastAPI and PostgreSQL lab for 500 synthetic employees and 200 applications, with role-based access, quarterly certification, lifecycle changes and time-limited approvals.
- **GRC** — Evaluated 2,089 simulated grants against four access rules, traced 212 risk cases to 157 affected employees and documented remediation with independent review.
- **Cybersecurity** — Integrated Keycloak MFA and seven operator roles, validated signed access tokens and combined rule-based monitoring with Isolation Forest for analyst triage.
- **Analytics** — Used SQL joins and window functions to identify 46 high-risk identities and produced an executive dashboard and Power BI export datasets.

## Questions worth practising

**Why keep two role systems?** A job determines what a simulated employee should have. An operator role governs who may change, approve or inspect the records. A reviewer cannot obtain admin rights by changing a simulated employee's job.

**Why did a single change remove two findings?** The same approval grant was outside Aditi's baseline and conflicted with her create permission. Removing it addresses both conditions. Mail usage has its own signal.

**What makes an unusual login suspicious?** The model compares behaviour with a synthetic baseline. Review the contributing features and nearby activity before escalating. A flag alone cannot establish compromise.

**What does the API trust?** Keycloak enforces MFA. The API checks the signed token, issuer, audience, client, expiry and role. A token issued under a misconfigured login flow could still pass these checks.

**What would change before using real employee data?** Add scoped assignments, protected evidence storage, external reconciliation, managed credentials, retention rules and privacy review. Verify removal directly with each application owner.

## GitHub checklist

Keep README.md at the repository root. Include the source, lockfile, compiled bundle, synthetic evidence and workflow. Review staged files with `git diff --cached --name-only`. Exclude generated credentials, OTP seeds, hosted configuration, database dumps and personal exports. Run the tests before recording your own demo. Describe the lab as a simulation and avoid claims about prevented incidents or compliance certification.
