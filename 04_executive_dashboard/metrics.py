"""Auditable, Streamlit-independent metrics for a synthetic B2B SaaS growth dashboard.

All revenue ratios described as 'since-start' compare an account's initial MRR
at conversion to its MRR at the simulation observation endpoint. They are not
fixed-period SaaS GRR/NRR benchmarks.
"""

from pathlib import Path
import numpy as np
import pandas as pd

AS_OF = pd.Timestamp("2026-09-30")
MATURITY_DAYS = 180
PAID_WINDOW_DAYS = 21


def safe_divide(numerator, denominator):
    return float(numerator / denominator) if denominator is not None and denominator > 0 else np.nan


def load_tables(repo_root):
    repo_root = Path(repo_root)
    processed = repo_root / "data" / "processed"
    raw = repo_root / "data" / "raw"
    required = {
        "funnel": processed / "account_funnel_mart.csv",
        "spend": processed / "marketing_spend_clean.csv",
        "touchpoints": processed / "touchpoints_clean.csv",
        "raw_spend": raw / "marketing_spend.csv",
    }
    missing = [str(p) for p in required.values() if not p.exists()]
    if missing:
        raise FileNotFoundError("Missing tables: " + ", ".join(missing))
    return {name: pd.read_csv(path) for name, path in required.items()}


def prepare_funnel(raw_funnel, as_of=AS_OF):
    """One row per observed account; don't count conversions/events beyond as_of."""
    f = raw_funnel.copy()
    date_cols = [
        "created_at", "paid_start", "cancellation_date",
        "data_source_connected_time", "first_report_created_time",
        "teammate_invited_time",
    ]
    for col in date_cols:
        if col in f:
            f[col] = pd.to_datetime(f[col], errors="coerce")
    f = f.loc[f["created_at"] <= as_of].copy()
    if not f["account_id"].is_unique:
        raise ValueError("Account funnel mart is not unique on account_id")

    f["paid_asof"] = f["paid_start"].notna() & (f["paid_start"] <= as_of)
    f["churned_asof"] = (
        f["cancellation_date"].notna()
        & (f["cancellation_date"] <= as_of)
        & f["paid_asof"]
    )
    latest = f[["data_source_connected_time", "first_report_created_time"]].max(axis=1)
    f["activated_7d_asof"] = (
        f["data_source_connected_time"].notna()
        & f["first_report_created_time"].notna()
        & (f["data_source_connected_time"] >= f["created_at"])
        & (f["first_report_created_time"] >= f["created_at"])
        & (latest <= f["created_at"] + pd.Timedelta(days=7))
        & (latest <= as_of)
    )
    f["ttv_hours"] = np.where(
        f["activated_7d_asof"],
        (latest - f["created_at"]).dt.total_seconds() / 3600,
        np.nan,
    )
    f["invited_asof"] = (
        f["teammate_invited_time"].notna()
        & (f["teammate_invited_time"] <= as_of)
    )
    # Revenue measures in source simulation are as-of endpoint snapshots.
    f["start_mrr_asof"] = np.where(f["paid_asof"], f["starting_mrr"], 0.0)
    f["end_mrr_asof"] = np.where(f["paid_asof"], f["current_mrr"], 0.0)
    f["days_since_paid"] = (as_of - f["paid_start"]).dt.days
    f["signup_21d_mature"] = f["created_at"] <= as_of - pd.Timedelta(days=PAID_WINDOW_DAYS)
    f["signup_7d_mature"] = f["created_at"] <= as_of - pd.Timedelta(days=7)
    return f


def slice_accounts(funnel, attribution="first", channels=None, industries=None, size_bands=None):
    result = funnel.copy()
    col = "first_touch_channel" if attribution == "first" else "last_touch_channel"
    if channels:
        result = result.loc[result[col].isin(channels)]
    if industries:
        result = result.loc[result["industry"].isin(industries)]
    if size_bands:
        result = result.loc[result["company_size_band"].isin(size_bands)]
    return result.copy()


def funnel_summary(f):
    # A single 21d-mature signup cohort, so all stages are comparably observable.
    q = f.loc[f["signup_21d_mature"]].copy()
    denom = len(q)
    workspace = int((q["workspace_created"] > 0).sum())
    activated = int(q["activated_7d_asof"].sum())
    # Paid conversion may occur *without* activation in this synthetic DGP.
    # Only count the activated-and-paid subset in the sequential funnel.
    paid_after_activation = int((q["paid_asof"] & q["activated_7d_asof"]).sum())
    counts = [denom, workspace, activated, paid_after_activation]
    return pd.DataFrame({
        "stage": ["Signed up", "Workspace created", "Activated within 7d", "Activated and paid"],
        "accounts": counts,
        "share_of_signups": [safe_divide(n, denom) for n in counts],
        "conversion_from_prior": [1.0] + [safe_divide(counts[i], counts[i-1]) for i in range(1, 4)],
    })


def channel_quality(f, attribution="first"):
    col = "first_touch_channel" if attribution == "first" else "last_touch_channel"
    # Use 21d-mature signups; their conversions have had time to materialize.
    q = f.loc[f["signup_21d_mature"]].copy()
    result = q.groupby(col, dropna=False).agg(
        accounts=("account_id", "nunique"),
        activated_accounts=("activated_7d_asof", "sum"),
        paid_accounts=("paid_asof", "sum"),
        starting_mrr=("start_mrr_asof", "sum"),
        current_mrr=("end_mrr_asof", "sum"),
    ).reset_index().rename(columns={col: "channel"})
    result["activation_rate"] = result["activated_accounts"] / result["accounts"]
    result["paid_conversion"] = result["paid_accounts"] / result["accounts"]
    result["starting_mrr_per_account"] = result["starting_mrr"] / result["accounts"]
    result["starting_mrr_per_payer"] = result["starting_mrr"] / result["paid_accounts"].replace(0, np.nan)
    return result


def acquisition_economics(f, spend, attribution="first"):
    quality = channel_quality(f, attribution)
    costs = spend.groupby("channel", dropna=False).agg(
        spend=("spend", "sum"),
        impressions=("impressions", "sum"),
        clicks=("clicks", "sum"),
    ).reset_index()
    result = costs.merge(quality, on="channel", how="outer")
    result["ctr"] = result["clicks"] / result["impressions"].replace(0, np.nan)
    result["cpc"] = result["spend"] / result["clicks"].replace(0, np.nan)
    result["cost_per_signup"] = result["spend"] / result["accounts"].replace(0, np.nan)
    result["activated_cac"] = result["spend"] / result["activated_accounts"].replace(0, np.nan)
    result["cac"] = result["spend"] / result["paid_accounts"].replace(0, np.nan)
    result["new_mrr_per_spend"] = result["starting_mrr"] / result["spend"].replace(0, np.nan)
    result["simple_mrr_payback_months"] = result["cac"] / result["starting_mrr_per_payer"].replace(0, np.nan)
    return result


def attribution_comparison(f):
    first = channel_quality(f, "first")
    last = channel_quality(f, "last")
    merged = first[["channel", "accounts", "paid_accounts", "starting_mrr"]].merge(
        last[["channel", "accounts", "paid_accounts", "starting_mrr"]],
        on="channel", how="outer", suffixes=("_first", "_last")
    ).fillna(0)
    for prefix in ["accounts", "starting_mrr"]:
        merged[f"{prefix}_credit_shift"] = merged[f"{prefix}_last"] - merged[f"{prefix}_first"]
        merged[f"{prefix}_pct_change"] = merged[f"{prefix}_credit_shift"] / merged[f"{prefix}_first"].replace(0, np.nan)
    return merged


def mature_paid(f, as_of=AS_OF):
    return f.loc[f["paid_asof"] & (f["paid_start"] <= as_of - pd.Timedelta(days=MATURITY_DAYS))].copy()


def retention_summary(f):
    """Since-start-to-snapshot revenue ratios, not fixed-period GRR/NRR."""
    p = mature_paid(f)
    if p.empty:
        return {
            "accounts": 0, "logo_retention": np.nan, "logo_retention_day180": np.nan,
            "material_expansion_rate": np.nan, "gross_retention_proxy": np.nan,
            "net_retention_proxy": np.nan, "starting_mrr": 0., "current_mrr": 0.,
            "expansion_mrr": 0., "lost_mrr": 0.,
        }
    start = p["start_mrr_asof"].astype(float)
    end = p["end_mrr_asof"].astype(float)
    baseline = float(start.sum())
    # Day-180 logo retention identifiable from cancellation dates, even without monthly MRR history.
    survived_180 = p["cancellation_date"].isna() | (
        p["cancellation_date"] > p["paid_start"] + pd.Timedelta(days=MATURITY_DAYS)
    )
    return {
        "accounts": len(p),
        "logo_retention": float((end > 0).mean()),
        "logo_retention_day180": float(survived_180.mean()),
        "material_expansion_rate": float((end > 1.05 * start).mean()),
        "gross_retention_proxy": safe_divide(np.minimum(start, end).sum(), baseline),
        "net_retention_proxy": safe_divide(end.sum(), baseline),
        "starting_mrr": baseline,
        "current_mrr": float(end.sum()),
        "expansion_mrr": float(np.maximum(end - start, 0).sum()),
        "lost_mrr": float(np.maximum(start - end, 0).sum()),
    }


def retention_by(f, group_col):
    p = mature_paid(f)
    rows = []
    for name, g in p.groupby(group_col, dropna=False):
        rows.append({"segment": str(name), **retention_summary(g)})
    return pd.DataFrame(rows)


def activation_segments(f, col):
    q = f.loc[f["signup_21d_mature"]].copy()
    return q.groupby(col, dropna=False).agg(
        accounts=("account_id", "size"),
        activation_rate=("activated_7d_asof", "mean"),
        paid_conversion=("paid_asof", "mean"),
        median_ttv_hours=("ttv_hours", "median"),
        starting_mrr_per_account=("start_mrr_asof", "mean"),
    ).reset_index()


def diagnostics(tables):
    raw = tables["raw_spend"]
    clean = tables["spend"]
    t = tables["touchpoints"]
    dupcols = ["week_start", "raw_channel", "campaign_id", "campaign_name", "spend", "impressions", "clicks"]
    return {
        "raw_spend_rows": len(raw),
        "clean_spend_rows": len(clean),
        "duplicate_spend_rows": int(raw.duplicated(subset=dupcols).sum()),
        "raw_paid_social_aliases": raw.loc[raw["raw_channel"].isin(
            ["Paid Social", "Facebook Ads", "Meta Paid", "paid_social", "Instagram Ads"]
        ), "raw_channel"].value_counts().to_dict(),
        "touch_missing_utm_source": int(t["utm_source"].isna().sum()),
        "touch_missing_campaign": int(t["campaign"].isna().sum()),
    }
