[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)]([YOUR_ACTUAL_STREAMLIT_URL](https://mike-lan-marketing-growth-analytics.streamlit.app/))

# 04 — Executive Growth Dashboard

A Streamlit dashboard tying together three analytical layers of a synthetic B2B SaaS business:

- **Acquisition:** first-touch vs last-touch attribution, channel economics and acquisition quality.
- **Activation:** account funnel, seven-day first-value completion, time-to-value and collaboration indicators.
- **Lifecycle:** 180-day-mature paid accounts, logo retention, revenue loss and expansion, and **since-start** retained-revenue proxies.

## Run locally

From the repository root:

```bash
pip install -r requirements.txt
python src/generate_synthetic_growth_data.py
python src/clean_marketing_data.py
python src/build_growth_marts.py
streamlit run 04_executive_dashboard/app.py
```

If your data is already generated, you only need the final command.

## Files

- `app.py` — dashboard interface and charts.
- `metrics.py` — testable KPI definitions and transformations independent of Streamlit.
- `test_metrics.py` — sanity checks for key totals, date cutoffs, and accounting identities.

## Controls and analytical boundaries

The sidebar supports acquisition attribution, channel, industry and company-size filters. The app avoids presenting filtered CAC when the underlying marketing spend is not allocated by industry or company size. Acquisition comparisons use signups with **21 days of follow-up**, while mature retention uses accounts with **at least 180 days since payment**.

**Funnel interpretation:** Some accounts pay without completing the activation milestone. The sequential funnel ends in `Activated and paid`; the separate paid-conversion KPI counts all paying accounts.

**Important:** The source simulation has a small number of payment-start dates after the 2026-09-30 observation endpoint. The dashboard excludes them from as-of paid counts. It may therefore differ slightly from notebooks that used the original `paid_account` field without enforcing the observation cutoff.

The revenue retention measures compare original subscription MRR against the final observed MRR, with unequal elapsed lifetimes. They are labeled **since-start GRR/NRR proxies** rather than standard fixed-period SaaS GRR/NRR. The dashboard also displays logo survival through day 180, which can be estimated using the available cancellation dates.

This is a **portfolio simulation**, not a live business dashboard or proof of any real company's financial results. Last-touch attribution does not establish channel incrementality, and teammate invitation is an intentionally encoded expansion mechanism in the data-generating process.
