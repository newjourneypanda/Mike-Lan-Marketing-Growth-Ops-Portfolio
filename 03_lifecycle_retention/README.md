# 03 — Customer Lifecycle & Revenue Retention

## Business objective

Evaluate whether paying B2B SaaS accounts retain and expand recurring revenue, and whether the quality of acquired customers differs by channel, company size, industry, activation, and teammate-invitation behavior.

## Analytical approach

- Restrict primary comparisons to accounts with at least **180 days since paid conversion** ("mature accounts") by the **2026-09-30** simulation endpoint.
- Measure logo retention, revenue loss, positive expansion MRR, and **material revenue expansion** (>5% increase in MRR).
- Compare **since-start revenue retention proxies** based on each account's original MRR and the final observed MRR. These are **not fixed-horizon annual GRR/NRR benchmarks**, because accounts have unequal follow-up durations.
- Segment outcomes by acquisition channel, company size, industry, paid quarter-cohort, activation, and teammate invitation.
- Diagnose the difference between broadly distributed retention losses and localized segment performance.

## Key findings in this synthetic realization

Among 1,220 mature paid accounts:

- **81.6%** retain positive recurring revenue at the final snapshot.
- Starting total MRR is **$520,314.52**; current total MRR is **$464,061.60**.
- Revenue lost to churn is **$86,396.08**, offset by **$30,143.16** in expansion.
- The **since-start gross revenue retention proxy** is **83.4%**; the **net proxy** is **89.2%**.
- Material expansion occurs in approximately **24.8%** of mature paid accounts.

These are sample-specific simulated outcomes, not measured real-business benchmarks.

## Interpretation boundaries & details

- The 5% material-expansion threshold is an analytical choice. The expansion-dollar measure includes *all* positive MRR growth, even below 5%.
- Strong FinTech or 2026Q1 retention does **not** establish industry or period effects; those mechanisms were not explicitly programmed into the DGP.
- The simulation only permits revenue expansion among retained, paying accounts that activated within 7 days and invited a teammate, so invitation-associated expansion should not be framed as independently identified causality.
- With only initial and current MRR, the data cannot support a monthly MRR waterfall chart, standardized periodic NRR, or fully comparable cohort revenue-retention curves.
