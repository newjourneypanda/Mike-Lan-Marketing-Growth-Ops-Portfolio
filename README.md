# B2B SaaS Growth & Marketing Operations Portfolio — Mike Lan

A synthetic, reproducible B2B SaaS environment demonstrating how marketing, product, and lifecycle data can be transformed into decision support for growth.
Click the badge below to jump straight into the dashboard
[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://mike-lan-marketing-growth-analytics.streamlit.app)

## Projects

| Project | Core question | Main skills |
|---|---|---|
| [01 — Channel Performance](01_channel_performance/) | Which channels produce valuable customers efficiently? | channel economics, attribution, CAC, ROAS |
| [02 — Funnel & Activation](02_growth_funnel_activation/) | Which early behaviors predict value realization and paid conversion? | funnel analytics, time-to-value, activation |
| [03 — Lifecycle & Retention](03_lifecycle_retention/) | Where do customers retain, expand, or churn? | cohort retention, GRR/NRR, lifecycle segmentation |
| [04 — Executive Dashboard](04_executive_dashboard/) | How should leaders monitor growth health? | KPI design, Streamlit, decision support |

## Shared funnel

**Touch → Signup → Workspace Created → Activated → Paid → Retained / Expanded**

Activation is defined as **data source connected + first report created within 7 days of signup**.

## Data design

The synthetic world intentionally includes small amounts of realistic messiness:

- inconsistent naming concentrated in Paid Social;
- a few duplicate spend rows;
- occasional missing UTM / campaign fields;
- first-touch vs last-touch attribution differences;
- channel-specific differences in intent, activation, conversion, account size, and retention.

No proprietary employer or client data are used.

## Reproduce

```bash
pip install -r requirements.txt
python src/generate_synthetic_growth_data.py
python src/clean_marketing_data.py
python src/build_growth_marts.py
```
