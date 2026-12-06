"""Executive Growth Dashboard | Synthetic B2B SaaS portfolio.

Launch from repo root:
    streamlit run 04_executive_dashboard/app.py

Requires the synthetic data generation and cleaning/mart scripts to have run.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from metrics import (
    AS_OF, MATURITY_DAYS, PAID_WINDOW_DAYS,
    load_tables, prepare_funnel, slice_accounts, funnel_summary,
    acquisition_economics, attribution_comparison,
    activation_segments, mature_paid, retention_summary, retention_by,
    diagnostics,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
st.set_page_config(
    page_title="Growth Operating Dashboard | Synthetic SaaS",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

@st.cache_data(show_spinner=False)
def data():
    tables = load_tables(REPO_ROOT)
    tables["funnel_prepared"] = prepare_funnel(tables["funnel"])
    tables["spend"]["week_start"] = pd.to_datetime(tables["spend"]["week_start"])
    return tables


def money(x, digits=0):
    if pd.isna(x):
        return "—"
    return f"${x:,.{digits}f}"


def pct(x, digits=1):
    if pd.isna(x):
        return "—"
    return f"{x:.{digits}%}"


def ratio(x, digits=2):
    if pd.isna(x):
        return "—"
    return f"{x:.{digits}f}x"


def table(df, formatters=None):
    if df.empty:
        st.info("No records are available for this selection.")
        return
    formats = formatters or {}
    st.dataframe(df.style.format(formats, na_rep="—"), use_container_width=True, hide_index=True)


def grouped_bars(frame, x, y, title, labels=None, barmode="group"):
    chart = px.bar(frame, x=x, y=y, barmode=barmode, title=title, labels=labels or {})
    chart.update_layout(legend_title_text="", margin=dict(l=10, r=10, t=65, b=10))
    return chart


try:
    t = data()
except Exception as exc:
    st.error("Couldn't load the synthetic portfolio datasets.")
    st.code(str(exc))
    st.markdown(
        "From the repository root run:\n"
        "```bash\n"
        "python src/generate_synthetic_growth_data.py\n"
        "python src/clean_marketing_data.py\n"
        "python src/build_growth_marts.py\n"
        "```"
    )
    st.stop()

f_all = t["funnel_prepared"]
channel_choices = sorted(
    set(f_all["first_touch_channel"].dropna().astype(str))
    | set(f_all["last_touch_channel"].dropna().astype(str))
)
industry_choices = sorted(f_all["industry"].dropna().unique())
size_choices = [v for v in ["1-20", "21-100", "101-500", "501+"] if v in set(f_all["company_size_band"])]

st.sidebar.title("Portfolio controls")
selected_attribution = st.sidebar.radio("Acquisition attribution", ["First touch", "Last touch"], index=0)
attribution = "first" if selected_attribution == "First touch" else "last"
selected_channels = st.sidebar.multiselect("Channels", channel_choices, default=channel_choices)
selected_industries = st.sidebar.multiselect("Industries", industry_choices, default=industry_choices)
selected_sizes = st.sidebar.multiselect("Company size", size_choices, default=size_choices)
st.sidebar.divider()
st.sidebar.caption(f"**Observation end:** {AS_OF.date()}")
st.sidebar.caption("**Data:** Entirely synthetic; not a real business")
st.sidebar.caption("**Revenue:** Snapshot-based, not a monthly ledger")

if not (selected_channels and selected_industries and selected_sizes):
    st.warning("Select at least one value in each filter.")
    st.stop()

f = slice_accounts(f_all, attribution, selected_channels, selected_industries, selected_sizes)
segment_filtered = (set(selected_industries) != set(industry_choices) or set(selected_sizes) != set(size_choices))
if f.empty:
    st.warning("No accounts match these filters.")
    st.stop()

st.title("B2B SaaS Growth | Executive Operating Dashboard")
st.caption("Synthetic marketing + product + subscription data · account-level measurement · reproducible portfolio example")
st.info(
    "**Interpretation guardrail:** Historical channel credit is not causal incrementality. "
    "Revenue retention below compares each account's original MRR to its final snapshot, "
    "not a common annual reporting window."
)

overview_tab, acquisition_tab, activation_tab, lifecycle_tab, quality_tab = st.tabs(
    ["Executive overview", "Acquisition", "Activation", "Lifecycle", "Data quality & definitions"]
)

with overview_tab:
    st.subheader("Growth snapshot")
    eligible = f.loc[f["signup_21d_mature"]].copy()
    accounts_n = len(eligible)
    activated_n = int(eligible["activated_7d_asof"].sum())
    paid_n = int(eligible["paid_asof"].sum())
    new_mrr = float(eligible["start_mrr_asof"].sum())
    ret = retention_summary(f)

    row = st.columns(4)
    row[0].metric("Eligible acquired accounts", f"{accounts_n:,}")
    row[1].metric("7-day activation", pct(activated_n / accounts_n if accounts_n else np.nan))
    row[2].metric("Paid conversion", pct(paid_n / accounts_n if accounts_n else np.nan))
    row[3].metric("Starting MRR from eligible accounts", money(new_mrr))
    row2 = st.columns(4)
    row2[0].metric("180d-mature paid accounts", f"{ret['accounts']:,}")
    row2[1].metric("Logo retained at snapshot", pct(ret["logo_retention"]))
    row2[2].metric("Since-start gross revenue ratio", pct(ret["gross_retention_proxy"]))
    row2[3].metric("Since-start net revenue ratio", pct(ret["net_retention_proxy"]))

    st.caption(
        "Signup/activation/paid KPIs use accounts with at least 21 days of follow-up. "
        "Retention KPIs use paid accounts with ≥180 days of follow-up. "
        "These are not fixed-period cohort-comparable NRR benchmarks."
    )

    a, b = st.columns([1, 1])
    with a:
        stage = funnel_summary(f)
        fig = px.bar(stage, x="accounts", y="stage", orientation="h", title="Account funnel (21-day-mature signups)")
        fig.update_layout(yaxis=dict(autorange="reversed"), margin=dict(t=60, b=20))
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            "Sequential path counts only accounts that both activated and paid. "
            "Some accounts can pay without activating; the Paid conversion KPI above includes them."
        )
    with b:
        q = activation_segments(f, "first_touch_channel" if attribution == "first" else "last_touch_channel")
        if not q.empty:
            fig = px.bar(q.sort_values("activation_rate"), x="activation_rate", y=q.columns[0],
                         orientation="h", title="Activation rate by attributed channel",
                         labels={"activation_rate": "7-day activation rate"})
            fig.update_xaxes(tickformat=".0%")
            fig.update_layout(margin=dict(t=60, b=20))
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Executive interpretation")
    st.markdown(
        "**What is working:** Some channels acquire accounts with stronger activation and paid conversion, "
        "while teammate invitation is associated with stronger downstream monetization.\n\n"
        "**What is not yet working well:** Across the mature paid population, churned revenue "
        "is larger than expansion revenue. These are simulated outcomes, not evidence of a real company's performance.\n\n"
        "**Priority:** Investigate retention losses and acquisition quality before treating historical CAC "
        "as a scalable budget-allocation rule."
    )

with acquisition_tab:
    st.subheader("Acquisition efficiency and attribution")
    st.caption(
        f"Acquisition economics use signups with ≥{PAID_WINDOW_DAYS} days of follow-up. "
        "Spend is limited to the same eligible acquisition horizon, rather than charging "
        "late-period spend against incomplete conversion cohorts."
    )
    cut = AS_OF - pd.Timedelta(days=PAID_WINDOW_DAYS)
    spend_eligible = t["spend"].loc[t["spend"]["week_start"] <= cut].copy()

    if segment_filtered:
        st.warning(
            "CAC is not shown under industry or company-size filters because source marketing "
            "spend is not reliably allocated to those segments. Showing segment-specific CAC "
            "with whole-channel spend would create a misleading denominator."
        )
        qa = activation_segments(f, "first_touch_channel" if attribution == "first" else "last_touch_channel")
        table(qa, {"activation_rate": "{:.1%}", "paid_conversion": "{:.1%}",
                   "starting_mrr_per_account": "${:,.0f}", "median_ttv_hours": "{:.1f}"})
    else:
        econ = acquisition_economics(f, spend_eligible, attribution)
        econ = econ.loc[econ["channel"].isin(selected_channels)].copy()
        visible = ["channel", "spend", "accounts", "activated_accounts", "paid_accounts",
                   "activation_rate", "paid_conversion", "cac", "starting_mrr_per_payer",
                   "new_mrr_per_spend", "simple_mrr_payback_months"]
        table(econ[visible].sort_values("cac"), {
            "spend": "${:,.0f}", "cac": "${:,.0f}",
            "activation_rate": "{:.1%}", "paid_conversion": "{:.1%}",
            "starting_mrr_per_payer": "${:,.0f}", "new_mrr_per_spend": "{:.2f}",
            "simple_mrr_payback_months": "{:.2f}",
        })
        st.caption(
            "Simple MRR payback = CAC / average starting MRR among paying accounts. "
            "It excludes gross margin and is not true fully-loaded CAC payback. "
            "Organic, partner, event and executive-network 'spend' are simulated program costs, "
            "not necessarily complete labor/overhead."
        )
        st.plotly_chart(
            grouped_bars(econ.sort_values("cac"), "channel", "cac", "Acquisition cost by channel", {
                "cac": "Cost per paying account ($)", "channel": "Attributed channel"
            }), use_container_width=True
        )

    st.markdown("#### Attribution sensitivity")
    shift = attribution_comparison(f_all if not segment_filtered else f)
    shift = shift.loc[shift["channel"].isin(selected_channels)].copy()
    tab = shift[["channel", "accounts_first", "accounts_last", "accounts_credit_shift",
                 "accounts_pct_change", "starting_mrr_first", "starting_mrr_last",
                 "starting_mrr_credit_shift", "starting_mrr_pct_change"]].sort_values("accounts_credit_shift", ascending=False)
    table(tab, {
        "accounts_pct_change": "{:+.1%}", "starting_mrr_pct_change": "{:+.1%}",
        "starting_mrr_first": "${:,.0f}", "starting_mrr_last": "${:,.0f}",
        "starting_mrr_credit_shift": "${:+,.0f}",
    })
    compare = shift[["channel", "accounts_first", "accounts_last"]].melt(
        id_vars="channel", var_name="attribution", value_name="accounts"
    )
    fig = px.bar(compare, x="channel", y="accounts", color="attribution", barmode="group",
                 title="Account credit under first versus last touch")
    fig.update_layout(margin=dict(t=60, b=20))
    st.plotly_chart(fig, use_container_width=True)
    st.caption(
        "The simulation deliberately makes Paid Search capture final touches on some journeys "
        "that originated elsewhere. Reallocation of credit is not incremental customer creation."
    )

with activation_tab:
    st.subheader("Activation, monetization and time to value")
    eligible = f.loc[f["signup_21d_mature"]].copy()
    q = eligible.groupby("activated_7d_asof", dropna=False).agg(
        accounts=("account_id", "size"),
        paid_conversion=("paid_asof", "mean"),
        starting_mrr_per_account=("start_mrr_asof", "mean"),
        median_ttv_hours=("ttv_hours", "median"),
    ).reset_index()
    q["activated_7d_asof"] = q["activated_7d_asof"].map({True: "Activated ≤7d", False: "Not activated ≤7d"})
    table(q, {"paid_conversion": "{:.1%}", "starting_mrr_per_account": "${:,.0f}",
              "median_ttv_hours": "{:.1f}"})
    st.caption("Starting MRR per account includes zero-MRR non-paying accounts.")

    left, right = st.columns(2)
    with left:
        fig = px.bar(q, x="activated_7d_asof", y="paid_conversion", title="Paid conversion by activation status")
        fig.update_yaxes(tickformat=".0%")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        activated = eligible.loc[eligible["activated_7d_asof"]]
        if not activated.empty:
            fig = px.histogram(activated, x="ttv_hours", nbins=25,
                               title="Time to first value among activated accounts")
            fig.update_xaxes(title="Hours to complete both activation actions")
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("#### Segment view")
    segment_name = st.selectbox("Group activation metrics by", ["Channel", "Company size", "Industry"])
    col = {
        "Channel": "first_touch_channel" if attribution == "first" else "last_touch_channel",
        "Company size": "company_size_band", "Industry": "industry"
    }[segment_name]
    sg = activation_segments(eligible, col)
    table(sg.sort_values("activation_rate", ascending=False), {
        "activation_rate": "{:.1%}", "paid_conversion": "{:.1%}",
        "median_ttv_hours": "{:.1f}", "starting_mrr_per_account": "${:,.0f}",
    })
    activated = eligible.loc[eligible["activated_7d_asof"]].copy()
    if not activated.empty:
        st.markdown("#### Teammate invitation within activated accounts")
        invited = activated.groupby("invited_asof").agg(
            accounts=("account_id", "size"),
            paid_conversion=("paid_asof", "mean"),
            starting_mrr_per_account=("start_mrr_asof", "mean"),
        ).reset_index()
        invited["invited_asof"] = invited["invited_asof"].map({True: "Invited", False: "Did not invite"})
        table(invited, {"paid_conversion": "{:.1%}",
                        "starting_mrr_per_account": "${:,.0f}"})
    st.info(
        "Activation and invitation are observational signals. In this DGP, a strong expansion "
        "mechanism is explicitly tied to teammate invitation. Do not interpret those differences "
        "as independently identified treatment effects."
    )

with lifecycle_tab:
    st.subheader("Lifecycle and retained revenue")
    r = retention_summary(f)
    if not r["accounts"]:
        st.info("No paid accounts with 180 days of follow-up in the selected population.")
    else:
        cols = st.columns(4)
        cols[0].metric("Mature paid cohort", f"{r['accounts']:,}")
        cols[1].metric("Logo retained at snapshot", pct(r["logo_retention"]))
        cols[2].metric("Since-start GRR proxy", pct(r["gross_retention_proxy"]))
        cols[3].metric("Since-start NRR proxy", pct(r["net_retention_proxy"]))
        st.caption(
            f"Maturity means ≥{MATURITY_DAYS} days since payment began, not equal-length revenue "
            "exposure. The 180-day logo-retention metric can be standardized using cancellation "
            "dates; revenue ratios cannot be standardized without a monthly MRR ledger."
        )
        c = st.columns(4)
        c[0].metric("Logo retained through day 180", pct(r["logo_retention_day180"]))
        c[1].metric("Material expansion rate (>5%)", pct(r["material_expansion_rate"]))
        c[2].metric("MRR lost", money(r["lost_mrr"]))
        c[3].metric("MRR expansion", money(r["expansion_mrr"]))

        waterfall = go.Figure(go.Waterfall(
            x=["Starting MRR", "Loss", "Expansion", "Current MRR"],
            measure=["absolute", "relative", "relative", "total"],
            y=[r["starting_mrr"], -r["lost_mrr"], r["expansion_mrr"], 0],
            text=[money(r["starting_mrr"]), money(-r["lost_mrr"]),
                  money(r["expansion_mrr"]), money(r["current_mrr"])],
            textposition="outside"
        ))
        waterfall.update_layout(title="MRR movement: initial account value → observation snapshot",
                                yaxis_title="MRR ($)", margin=dict(t=65, b=15))
        st.plotly_chart(waterfall, use_container_width=True)

        st.markdown("#### Retention by segment")
        segment_name = st.selectbox("Group retained revenue by", ["Primary channel", "Company size", "Industry", "Paid quarter"])
        p = mature_paid(f).copy()
        if segment_name == "Paid quarter":
            p["paid_quarter"] = p["paid_start"].dt.to_period("Q").astype(str)
            by = "paid_quarter"
        else:
            by = {"Primary channel": "first_touch_channel", "Company size": "company_size_band", "Industry": "industry"}[segment_name]
        rseg = retention_by(p, by).sort_values("net_retention_proxy", ascending=False)
        rseg["small_sample"] = np.where(rseg["accounts"] < 30, "Small n", "")
        table(rseg[["segment", "accounts", "logo_retention", "material_expansion_rate",
                    "gross_retention_proxy", "net_retention_proxy", "expansion_mrr", "small_sample"]], {
            "logo_retention": "{:.1%}", "material_expansion_rate": "{:.1%}",
            "gross_retention_proxy": "{:.1%}", "net_retention_proxy": "{:.1%}",
            "expansion_mrr": "${:,.0f}",
        })
        long = rseg[["segment", "gross_retention_proxy", "net_retention_proxy"]].melt(
            id_vars="segment", var_name="measure", value_name="rate"
        )
        fig = px.scatter(long, x="segment", y="rate", color="measure", title="Retained MRR ratios by segment")
        fig.add_hline(y=1.0, line_dash="dash", annotation_text="100%")
        fig.update_yaxes(range=[0.6, max(1.12, float(long["rate"].max()) + 0.04)], tickformat=".0%")
        fig.update_layout(margin=dict(t=60, b=10))
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Truncated vertical axis (starts at 60%) makes close segment differences easier to inspect.")
        st.info(
            "Segment differences are descriptive, not controlled causal effects. "
            "Industry/time-specific performance changes were not programmed as standalone "
            "causes in the DGP. Expansion is only possible for invited, retained accounts in V1."
        )

with quality_tab:
    st.subheader("Measurement definitions and data quality")
    d = diagnostics(t)
    qc = st.columns(4)
    qc[0].metric("Raw spend rows", f"{d['raw_spend_rows']:,}")
    qc[1].metric("Clean spend rows", f"{d['clean_spend_rows']:,}")
    qc[2].metric("Duplicate spend rows", f"{d['duplicate_spend_rows']:,}")
    qc[3].metric("Missing touchpoint UTM source", f"{d['touch_missing_utm_source']:,}")
    st.markdown("#### Paid Social raw-channel aliases")
    st.dataframe(pd.DataFrame(list(d["raw_paid_social_aliases"].items()), columns=["raw label", "rows"]),
                 hide_index=True, use_container_width=True)
    st.markdown("#### Selected metric definitions")
    definitions = pd.DataFrame([
        ("Activation (7d)", "Connected a data source AND created a first report within 7 days of signup."),
        ("Paid conversion", "Paid by observation cutoff, within 21-day-mature signup population for funnel comparisons."),
        ("Starting MRR per account", "Sum of starting MRR, including zeros for non-paying accounts, / eligible acquired accounts."),
        ("CAC (channel)", "Simulated channel program spend / attributed paying accounts, under selected attribution rule."),
        ("Simple MRR payback", "CAC / starting MRR per paying account; omits gross margin and full overhead."),
        ("Logo retention at snapshot", "Share of mature paid accounts with positive MRR at Sep 30, 2026; unequal follow-up durations."),
        ("180-day logo retention", "Share of mature paid accounts not canceled by day 180; uses known cancellation dates."),
        ("Since-start GRR proxy", "Sum(min(initial MRR, snapshot MRR)) / sum(initial MRR) for 180-day-mature paid accounts."),
        ("Since-start NRR proxy", "Sum(snapshot MRR) / sum(initial MRR) for 180-day-mature paid accounts."),
        ("Material expansion", "Snapshot MRR > 1.05 × initial MRR; 5% is an analytical convention, not a standard."),
        ("Expansion MRR", "Sum(max(snapshot MRR − initial MRR, 0)) across mature paid accounts."),
    ], columns=["Metric", "Operational definition"])
    st.dataframe(definitions, use_container_width=True, hide_index=True)
    st.caption(
        "The simulated subscription table has some paid_start dates after the observation "
        "cutoff. This dashboard excludes them from as-of paid counts. "
        "This correction can cause minor differences from exploratory notebooks that use "
        "the original paid_account flag without date filtering."
    )

st.divider()
st.caption(
    "Synthetic demonstration only · Source data and KPI logic are inspectable in the repository. "
    "No real company performance is represented."
)
