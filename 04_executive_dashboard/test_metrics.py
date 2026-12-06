"""Run: python 04_executive_dashboard/test_metrics.py"""
from pathlib import Path
import math
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrics import (
    AS_OF, load_tables, prepare_funnel, mature_paid,
    retention_summary, attribution_comparison, channel_quality,
    funnel_summary, diagnostics,
)


def main():
    t = load_tables(ROOT)
    f = prepare_funnel(t["funnel"])
    assert len(f) == 5000
    assert f["account_id"].is_unique
    assert not ((f["paid_start"] > AS_OF) & f["paid_asof"]).any()
    assert not ((f["created_at"] > AS_OF)).any()
    assert not ((f["activation_within_7d"] == 0) & (f["activated_7d_asof"] == 1)).any()

    p = mature_paid(f)
    r = retention_summary(f)
    assert len(p) == 1220
    assert math.isclose(r["starting_mrr"], 520314.52, abs_tol=.02)
    assert math.isclose(r["current_mrr"], 464061.60, abs_tol=.02)
    assert math.isclose(r["expansion_mrr"], 30143.16, abs_tol=.02)
    assert math.isclose(r["starting_mrr"] - r["lost_mrr"] + r["expansion_mrr"], r["current_mrr"], abs_tol=.02)
    assert r["gross_retention_proxy"] <= r["net_retention_proxy"]
    assert 0 <= r["logo_retention_day180"] <= 1

    c = attribution_comparison(f)
    assert int(c["accounts_credit_shift"].sum()) == 0
    assert math.isclose(float(c["starting_mrr_credit_shift"].sum()), 0, abs_tol=.01)
    assert int(channel_quality(f, "first")["accounts"].sum()) == int(f["signup_21d_mature"].sum())
    fs = funnel_summary(f)
    assert fs["accounts"].is_monotonic_decreasing
    d = diagnostics(t)
    assert d["duplicate_spend_rows"] >= 0

    future_paid = int((f["paid_start"] > AS_OF).sum())
    print("PASS — account-grain checks, cutoff checks, revenue accounting, attribution conservation, and funnel ordering")
    print(f"Mature paid: {len(p):,} | start MRR: ${r['starting_mrr']:,.2f} | current MRR: ${r['current_mrr']:,.2f}")
    print(f"Post-cutoff paid starts excluded from as-of paid counts: {future_paid}")
    print(f"Duplicate raw spend records flagged: {d['duplicate_spend_rows']}")

if __name__ == "__main__":
    main()
