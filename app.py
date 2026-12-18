"""
app.py — SIP Intelligence Platform (Streamlit main file).

A SIP analytics platform any AMC sales and business-intelligence
team can use. It uses public AMFI data only, from files in the
/data folder. This is not an official product of any AMC.

Pages (exactly 5):
1. SIP Health              (Phase 3 — built)
2. Peer AMC View           (Phase 4 — built)
3. CRM Enhancement Ideas   (Phase 4 — built)
4. Data Quality & Sources  (Phase 2 — built)
5. Summary & Download      (Phase 5 — built)

Run with:  streamlit run app.py
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from src.checks import (
    RECONCILIATION_TOLERANCE_LAKH,
    findings_to_frame,
    missing_values_table,
    reconciliation_table,
    run_all_checks,
    sources_table,
    summarise_findings,
)
from src.export import build_excel_bytes, build_summary_text
from src.insights import (
    MAIN_QUESTION,
    three_findings,
    three_recommendations,
    what_the_data_says,
)
from src.loader import load_all
from src.metrics import (
    HOW_CALCULATED,
    add_metrics,
    aum_trend_table,
    flows_by_category_table,
    flows_last_12m_by_category,
    format_pct_change,
    format_value,
    market_share_table,
)

# One dark blue accent colour on a white background.
ACCENT = "#0B2C4A"
LIGHT_BLUE = "#7FA8C9"
ALERT = "#C0392B"

st.set_page_config(page_title="SIP Intelligence Platform", layout="wide")

st.markdown(
    f"""
    <style>
    .stApp {{ background-color: #FFFFFF; }}
    h1, h2, h3 {{ color: {ACCENT}; }}
    div[data-testid="stMetricValue"] {{ font-size: 2rem; color: {ACCENT}; }}
    section[data-testid="stSidebar"] {{ background-color: #F2F6FA; }}
    </style>
    """,
    unsafe_allow_html=True,
)

PAGES = [
    "SIP Health",
    "Peer AMC View",
    "CRM Enhancement Ideas",
    "Data Quality & Sources",
    "Summary & Download",
]


@st.cache_data
def load_data():
    """Load all files once, add metrics, and run the quality checks."""
    data = load_all()
    sip = add_metrics(data["sip_monthly"])
    findings = run_all_checks(sip, data["amc_flows"], data["amc_aum"])
    return data, sip, findings


def style_findings(frame: pd.DataFrame):
    """Colour the Level column: red error, amber warning, grey info, green pass."""
    colours = {
        "Error": "background-color:#FDECEA; color:#7A1F1A; font-weight:600",
        "Warning": "background-color:#FFF4E0; color:#7A4A00; font-weight:600",
        "Info": "background-color:#EEF3F8; color:#0B2C4A",
        "Pass": "background-color:#EAF6EC; color:#1E5B2A",
    }

    def colour_level(value):
        return colours.get(value, "")

    try:
        return frame.style.map(colour_level, subset=["Level"])
    except Exception:
        # If styling is unavailable, show the plain table.
        # The Level text still makes each finding clear.
        return frame


def _chart_layout(fig, title, height=420):
    """Shared clean layout: white background, dark blue titles."""
    fig.update_layout(
        title=dict(text=title, font=dict(color=ACCENT, size=16)),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(color="#222222", size=12),
        height=height,
        margin=dict(l=60, r=60, t=60, b=60),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False, linecolor="#CCCCCC")
    fig.update_yaxes(gridcolor="#E8EEF3", linecolor="#CCCCCC")
    return fig


def chart_new_vs_closed(sip):
    """Chart 1: new vs closed SIPs (bars) with stoppage ratio (line)."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=sip["month_label"], y=sip["new_sip_lakh"],
               name="New SIPs", marker_color=ACCENT,
               text=[format_value(v) for v in sip["new_sip_lakh"]],
               textposition="outside"),
        secondary_y=False)
    fig.add_trace(
        go.Bar(x=sip["month_label"], y=sip["closed_or_matured_lakh"],
               name="Closed or matured SIPs", marker_color=LIGHT_BLUE,
               text=[format_value(v) for v in sip["closed_or_matured_lakh"]],
               textposition="outside"),
        secondary_y=False)
    fig.add_trace(
        go.Scatter(x=sip["month_label"], y=sip["stoppage_ratio_pct"],
                   name="Stoppage ratio (%)", mode="lines+markers",
                   line=dict(color=ALERT, width=3),
                   marker=dict(color=ALERT, size=8),
                   connectgaps=False),
        secondary_y=True)
    fig.add_hline(y=100, line_dash="dash", line_color=ALERT,
                  annotation_text="100% — closures equal new SIPs",
                  annotation_position="top left", secondary_y=True)
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="SIP accounts (lakh)", secondary_y=False)
    fig.update_yaxes(title_text="Stoppage ratio (%)", secondary_y=True,
                     showgrid=False)
    fig.update_xaxes(title_text="Month")
    return _chart_layout(
        fig, "New vs closed SIPs by month, with stoppage ratio")


def chart_contribution(sip):
    """Chart 2: total SIP contribution by month."""
    fig = go.Figure(
        go.Bar(x=sip["month_label"], y=sip["sip_contribution_cr"],
               name="SIP contribution", marker_color=ACCENT,
               text=[format_value(v, decimals=0)
                     for v in sip["sip_contribution_cr"]],
               textposition="outside"))
    fig.update_yaxes(title_text="SIP contribution (Rs crore)")
    fig.update_xaxes(title_text="Month")
    return _chart_layout(fig, "Total SIP contribution by month")


def chart_avg_contribution(sip):
    """Chart 3: average contribution per contributing account."""
    fig = go.Figure(
        go.Scatter(x=sip["month_label"], y=sip["avg_contribution_rs"],
                   name="Average contribution (Rs)",
                   mode="lines+markers",
                   line=dict(color=ACCENT, width=3),
                   marker=dict(color=ACCENT, size=9),
                   connectgaps=False,
                   text=[("Rs " + format_value(v))
                         if not pd.isna(v) else "Data not available"
                         for v in sip["avg_contribution_rs"]],
                   hovertemplate="%{x}<br>%{text}<extra></extra>"))
    fig.update_yaxes(title_text="Average contribution per account (Rs)")
    fig.update_xaxes(title_text="Month")
    valid = sip["avg_contribution_rs"].dropna()
    if not valid.empty:
        # Start the axis at zero so a small change is not exaggerated.
        fig.update_yaxes(range=[0, float(valid.max()) * 1.15])
    return _chart_layout(
        fig, "Average contribution per contributing account by month")


def _delta_pct(value):
    """Metric delta text for a % change, or None if unavailable."""
    if value is None or pd.isna(value):
        return None
    return f"{float(value):+.1f}% vs last month"


def page_sip_health(sip):
    """Page 1: SIP Health."""
    st.header("SIP Health")
    st.caption(
        "SIP Intelligence Platform — built for any AMC's sales and "
        "business-intelligence team, on public AMFI data.")
    st.write(
        "Main question: **Why are SIP closures rising in India, and what "
        "should an AMC do about it?** This page shows what the loaded "
        "public data says. Reasons are not claimed here; possible reasons "
        "to test are covered later in the project."
    )

    if sip.empty:
        st.warning("Data not available. Add rows to data/sip_monthly.csv.")
        return

    latest = sip.iloc[-1]
    st.subheader(f"Latest month: {latest['month_label']}")

    col1, col2, col3, col4 = st.columns(4)

    points = latest["mom_stoppage_pct_points"]
    col1.metric(
        "Stoppage ratio",
        format_value(latest["stoppage_ratio_pct"], suffix="%"),
        delta=(f"{float(points):+.1f} points vs last month"
               if not pd.isna(points) else None),
        delta_color="inverse",
        help=HOW_CALCULATED["stoppage_ratio_pct"])
    col1.caption("Above 100% means more SIPs closed than started.")

    col2.metric(
        "New SIPs (lakh)",
        format_value(latest["new_sip_lakh"]),
        delta=_delta_pct(latest["mom_new_pct"]),
        help=HOW_CALCULATED["mom_pct"])

    col3.metric(
        "Closed or matured SIPs (lakh)",
        format_value(latest["closed_or_matured_lakh"]),
        delta=_delta_pct(latest["mom_closed_pct"]),
        delta_color="inverse",
        help=HOW_CALCULATED["mom_pct"])

    col4.metric(
        "Average contribution per account",
        ("Rs " + format_value(latest["avg_contribution_rs"])
         if not pd.isna(latest["avg_contribution_rs"])
         else "Data not available"),
        delta=_delta_pct(latest["mom_avg_contribution_pct"]),
        help=HOW_CALCULATED["avg_contribution_rs"])
    if pd.isna(latest["mom_avg_contribution_pct"]):
        col4.caption(
            "Month-on-month change: Data not available, because the "
            "previous month has no contributing-accounts value.")

    with st.expander("How these headline numbers are calculated"):
        st.write(HOW_CALCULATED["stoppage_ratio_pct"])
        st.write(HOW_CALCULATED["net_sip_added_lakh"])
        st.write(HOW_CALCULATED["avg_contribution_rs"])
        st.write(HOW_CALCULATED["mom_pct"])
        st.write(HOW_CALCULATED["yoy_pct"])
        st.write(
            f"Net SIP accounts added in {latest['month_label']}: "
            f"**{format_value(latest['net_sip_added_lakh'])} lakh**. "
            f"Year-on-year change for new SIPs: "
            f"**{format_pct_change(latest['yoy_new_pct'])}** "
            "(year-on-year needs 13 months of data).")

    st.subheader("What the data says")
    for sentence in what_the_data_says(sip):
        st.write(f"- {sentence}")
    st.caption(
        "These sentences are written automatically from the loaded file "
        "only. They describe what changed; they do not claim why.")

    st.subheader("New and closed SIPs")
    st.plotly_chart(chart_new_vs_closed(sip), width="stretch")
    st.caption(HOW_CALCULATED["stoppage_ratio_pct"])

    st.subheader("Total contribution")
    st.plotly_chart(chart_contribution(sip), width="stretch")
    st.caption(
        "SIP contribution is the total money collected through SIPs "
        "in the month, in Rs crore, as reported in the source file.")

    st.subheader("Average contribution")
    st.plotly_chart(chart_avg_contribution(sip), width="stretch")
    st.caption(HOW_CALCULATED["avg_contribution_rs"])
    missing_avg = sip[sip["avg_contribution_rs"].isna()]
    if not missing_avg.empty:
        months = ", ".join(missing_avg["month_label"])
        st.caption(
            f"Data not available for {months}. The line breaks there "
            "instead of joining across missing months.")

    with st.expander("See the monthly numbers behind the charts"):
        table = sip[[
            "month_label", "new_sip_lakh", "closed_or_matured_lakh",
            "stoppage_ratio_pct", "net_sip_added_lakh",
            "sip_contribution_cr", "avg_contribution_rs",
            "mom_new_pct", "mom_closed_pct", "mom_contribution_pct",
        ]].copy()
        table.columns = [
            "Month", "New SIPs (lakh)", "Closed SIPs (lakh)",
            "Stoppage ratio (%)", "Net added (lakh)",
            "Contribution (Rs crore)", "Avg contribution (Rs)",
            "New SIPs MoM (%)", "Closed SIPs MoM (%)",
            "Contribution MoM (%)",
        ]
        st.dataframe(table, width="stretch", hide_index=True)
        st.caption(
            "Blank cells mean Data not available in the source file. "
            "Source for every row is on the Data Quality & Sources page.")


PEER_COLOURS = [ACCENT, LIGHT_BLUE, "#4A7CA5", "#9DB8CF", "#6B8CAE"]


def _line_chart(wide, amcs, title, y_title):
    """One line per AMC from a wide month table."""
    fig = go.Figure()
    for i, amc in enumerate(amcs):
        fig.add_trace(go.Scatter(
            x=wide["month_label"], y=wide[amc], name=amc,
            mode="lines+markers",
            line=dict(color=PEER_COLOURS[i % len(PEER_COLOURS)], width=3),
            marker=dict(size=7), connectgaps=False))
    fig.update_yaxes(title_text=y_title)
    fig.update_xaxes(title_text="Month")
    return _chart_layout(fig, title)


def _peer_download_steps():
    """Clear steps shown while the AMC files are still empty."""
    st.subheader("How to add peer AMC data")
    st.markdown(
        """
        **For `data/amc_aum.csv` (AUM trend and market share)**

        1. Go to the AMFI website, **amfiindia.com**, and open the
           AMFI portal report **Average AUM – Fund-wise**
           (portal.amfiindia.com). Choose the quarter you need.
        2. Use the column **Average AUM excluding Fund of Funds –
           Domestic**. AMFI reports these values in **Rs lakhs**,
           so divide by 100 to get Rs crore for `aum_cr`.
        3. Add one row per AMC per period: month (use the quarter-end
           month, for example 2026-09), amc_name, aum_cr,
           category = Total, source_name, source_url, date_checked.
        4. Also add the **Grand Total** row with amc_name =
           Industry Total. Without it, the share chart can only show
           share of the AUM in your file, not industry market share.
        5. For a monthly trend, repeat for each quarter, or use
           AMFI's monthly AUM reports where available. The chart
           shows the last 12 periods present in your file.

        **For `data/amc_flows.csv` (net flows by category)**

        1. Open AMFI's **monthly mutual fund industry update / monthly
           data** for the month you need on amfiindia.com. It reports
           category-wise net inflow or outflow for the industry.
        2. For industry category flows, add rows with
           amc_name = Industry, the category name (for example
           Flexi Cap), net_flow_cr, and the source columns.
           A negative value means net outflow and is kept as negative.
        3. For AMC-level category flows, use the AMC's published
           monthly factsheet figures where the AMC discloses them,
           with that factsheet as the source. Do not estimate an
           AMC's flows from its AUM change, because market movement
           also changes AUM.
        4. Save the file as `data/amc_flows.csv` (or .xlsx) and reload
           the app. No code change is needed.

        **Where files go:** keep the exact file names
        `data/amc_aum.csv` and `data/amc_flows.csv` inside the project
        folder. Every row must keep source_name, source_url and
        date_checked. Page 4 will check the new rows automatically.
        """
    )


def page_peer_amc(data):
    """Page 2: Peer AMC View. Uses only numbers from the AMC files."""
    st.header("Peer AMC View")
    st.write(
        "This page compares your AMC with up to 3 peer AMCs "
        "using **only** the numbers in `data/amc_aum.csv` and "
        "`data/amc_flows.csv`. If a number is not in those files, it is "
        "not shown."
    )

    aum = data["amc_aum"]
    flows = data["amc_flows"]

    if aum.empty and flows.empty:
        st.warning(
            "Data not available yet. Both AMC files have headers only, "
            "so no peer comparison can be shown. This is deliberate: "
            "the project never fills peer numbers from memory or news.")
        _peer_download_steps()
        with st.expander("See the exact file formats"):
            st.write("**amc_aum.csv** columns: month, amc_name, aum_cr, "
                     "category, source_name, source_url, date_checked")
            st.write("**amc_flows.csv** columns: month, amc_name, "
                     "net_flow_cr, category, source_name, source_url, "
                     "date_checked")
            st.write("Example shape only (not data): "
                     "2026-09, Your AMC Name, <aum_cr from AMFI>, "
                     "Total, AMFI Average AUM Fund-wise, "
                     "https://portal.amfiindia.com, <date you checked>")
        return

    amcs_in_file = sorted(
        set(aum["amc_name"].dropna()) | set(flows["amc_name"].dropna()))
    amcs_in_file = [a for a in amcs_in_file
                    if str(a).strip().lower() not in
                    {"industry total", "industry", "grand total",
                     "total industry"}]

    # Any AMC can be the base AMC. Default to the AMC with the
    # largest AUM in the latest month of the file, when AUM exists.
    default_base = 0
    if not aum.empty:
        latest_aum = aum[aum["month"] == aum["month"].max()]
        latest_aum = latest_aum[
            latest_aum["amc_name"].isin(amcs_in_file)]
        if not latest_aum.empty:
            largest = latest_aum.loc[latest_aum["aum_cr"].idxmax(),
                                     "amc_name"]
            if largest in amcs_in_file:
                default_base = amcs_in_file.index(largest)
    base_amc = st.selectbox(
        "Select your AMC (base AMC for comparison)", amcs_in_file,
        index=default_base)
    st.caption(
        "Any AMC can use this page: choose your AMC as the base, "
        "then compare it with up to 3 peers from your file.")

    peer_options = [a for a in amcs_in_file if a != base_amc]
    selected_peers = st.multiselect(
        "Select up to 3 peer AMCs", peer_options,
        default=peer_options[:3], max_selections=3)
    selected = [base_amc] + list(selected_peers)
    if not selected:
        st.info("Select at least one AMC to see the charts.")
        return

    categories = sorted(set(aum["category"].dropna())) if not aum.empty else []
    if categories:
        default_cat = ("Total" if "Total" in categories else categories[0])
        category = st.selectbox("AUM category", categories,
                                index=categories.index(default_cat))
    else:
        category = None

    # ---- AUM trend -------------------------------------------------------
    st.subheader("AUM trend (last 12 periods in your file)")
    if aum.empty or category is None:
        st.info("Data not available. Add rows to data/amc_aum.csv.")
    else:
        trend = aum_trend_table(aum, selected, category)
        if trend.empty:
            st.info(
                "Data not available for the selected AMCs and category. "
                "Check that amc_name and category match the file exactly.")
        else:
            st.plotly_chart(
                _line_chart(trend, selected,
                            f"AUM trend — {category}",
                            "AUM (Rs crore)"),
                width="stretch")
            st.caption(
                "How this is calculated: each point is the aum_cr value "
                "from your file for that AMC, month and category. "
                "Gaps mean Data not available for that month.")
            st.dataframe(trend.drop(columns=["month"]), width="stretch",
                         hide_index=True)

    # ---- Market share ------------------------------------------------------
    st.subheader("Market share trend")
    if aum.empty or category is None:
        st.info("Data not available. Market share needs data/amc_aum.csv.")
    else:
        share, basis = market_share_table(aum, selected, category)
        if share.empty:
            st.info("Data not available for the selected AMCs and category.")
        else:
            st.plotly_chart(
                _line_chart(share, selected,
                            f"Market share trend — {category}",
                            "Share (%)"),
                width="stretch")
            st.caption(basis)

    # ---- Net flows by category ---------------------------------------------
    st.subheader("Net flows by category")
    if flows.empty:
        st.info(
            "Data not available. Add rows to data/amc_flows.csv. "
            "AMFI monthly data gives industry category net flows; "
            "use amc_name = Industry for those rows.")
        _peer_download_steps()
    else:
        flow_amcs = [a for a in selected
                     if a in set(flows["amc_name"].dropna())]
        if "Industry" in set(flows["amc_name"].dropna()):
            flow_amcs = flow_amcs + ["Industry"]
        if not flow_amcs:
            st.info(
                "Data not available for the selected AMCs in "
                "amc_flows.csv. AMCs present in the flows file: "
                + ", ".join(sorted(set(flows["amc_name"].dropna()))))
        else:
            latest_month = flows["month"].max()
            latest_label = pd.Timestamp(latest_month).strftime("%b %Y")
            by_cat = flows_by_category_table(flows, flow_amcs)
            fig = go.Figure()
            for i, amc in enumerate(flow_amcs):
                fig.add_trace(go.Bar(
                    x=by_cat["category"], y=by_cat[amc], name=amc,
                    marker_color=PEER_COLOURS[i % len(PEER_COLOURS)]))
            fig.update_layout(barmode="group")
            fig.update_yaxes(title_text="Net flow (Rs crore)")
            fig.update_xaxes(title_text="Category")
            st.plotly_chart(
                _chart_layout(fig, f"Net flows by category — {latest_label}"),
                width="stretch")
            st.caption(
                "How this is calculated: each bar is the net_flow_cr "
                "value from your file. Negative bars are net outflows. "
                "Net flow = money in minus money out, as reported by "
                "the source; it is never estimated from AUM change.")
            st.write("**Total net flow, last 12 periods in your file**")
            st.dataframe(flows_last_12m_by_category(flows, flow_amcs),
                         width="stretch", hide_index=True)


def page_crm_ideas(data):
    """Page 3: CRM Enhancement Ideas (editable via data/crm_ideas.csv)."""
    st.header("CRM Enhancement Ideas")
    st.info(
        "These are ideas based on public data. They were not built "
        "from any AMC's internal CRM, so they are assumptions to be "
        "tested.")

    ideas = data["crm_ideas"]
    if ideas.empty:
        st.warning(
            "Data not available. Add 5 rows to data/crm_ideas.csv with "
            "columns: idea_name, data_signal, how_it_would_work, "
            "team_benefit.")
        return

    if len(ideas) != 5:
        st.warning(
            f"This page should show exactly 5 ideas. "
            f"data/crm_ideas.csv currently has {len(ideas)} row(s). "
            "Please edit the CSV so it has 5 rows.")

    table = ideas.copy()
    table.columns = ["Idea", "Data signal that supports it",
                     "How it would work", "Team that benefits"]
    st.dataframe(table, width="stretch", hide_index=True)

    st.caption(
        "To edit these ideas, change data/crm_ideas.csv and reload the "
        "app. No code change is needed. Numbers in the Data signal "
        "column refer to the Aug–Nov 2026 starter data on Page 1; "
        "update them after verifying the SIP data on amfiindia.com "
        "and adding more months.")

    st.subheader("How to test these ideas")
    st.markdown(
        """
        - Start with one idea and one distributor group, so the result
          can be compared with a similar group that did not get it.
        - Measure the outcome the idea targets: closure rate, new SIPs,
          save rate at stop request, renewal rate, or restarted SIPs.
        - Record reason codes for every closure, so the next version
          of this page can use tested reasons instead of assumptions.
        - Stop or change an idea if the measured outcome does not
          improve. An idea that cannot be measured should not be scaled.
        """
    )


def page_summary_download(data, sip, findings):
    """Page 5: Summary & Download."""
    st.header("Summary & Download")
    st.write(
        "One-page summary of the project. Every number below comes "
        "from the files in the data folder and can be traced on the "
        "Data Quality & Sources page.")

    st.subheader("Main question")
    st.info(MAIN_QUESTION)

    if not sip.empty:
        latest = sip.iloc[-1]
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Latest stoppage ratio",
                    format_value(latest["stoppage_ratio_pct"], suffix="%"))
        col2.metric("Latest new SIPs (lakh)",
                    format_value(latest["new_sip_lakh"]))
        col3.metric("Latest closed SIPs (lakh)",
                    format_value(latest["closed_or_matured_lakh"]))
        col4.metric(
            "Latest avg contribution",
            ("Rs " + format_value(latest["avg_contribution_rs"])
             if not pd.isna(latest["avg_contribution_rs"])
             else "Data not available"))
        st.caption(
            f"Latest month in the data: {latest['month_label']}. "
            "Full charts are on Page 1, SIP Health.")

    st.subheader("3 findings")
    for i, finding in enumerate(three_findings(sip), 1):
        st.write(f"**{i}.** {finding}")

    st.subheader("3 recommendations")
    for i, rec in enumerate(three_recommendations(sip), 1):
        st.write(f"**{i}.** {rec}")
    st.caption(
        "Recommendations are actions to test. Possible reasons for "
        "closures stay labelled as possible reasons to test until "
        "reason-code data proves them.")

    st.subheader("Download")
    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            label="Download Excel (data, metrics, sources)",
            data=build_excel_bytes(data, sip, findings),
            file_name="sip_intelligence_export.xlsx",
            mime=("application/vnd.openxmlformats-officedocument."
                  "spreadsheetml.sheet"),
            width="stretch")
        st.caption(
            "Sheets: Summary, SIP_Monthly_Clean, SIP_Metrics, Formulas, "
            "AMC_AUM, AMC_Flows, CRM_Ideas, Data_Quality, Sources.")
    with col2:
        st.download_button(
            label="Download summary (text file)",
            data=build_summary_text(data, sip, findings),
            file_name="sip_intelligence_summary.txt",
            mime="text/plain",
            width="stretch")
        st.caption(
            "Plain text: question, findings, recommendations, key "
            "numbers, data-quality warnings, sources and limits.")

    st.subheader("Before you present or deploy this")
    st.markdown(
        """
        1. Verify every row marked VERIFY on amfiindia.com and update
           source_name, source_url and date_checked in the CSV.
        2. Add more months to `data/sip_monthly.csv` so trends and
           year-on-year changes can be read.
        3. Fill `data/amc_aum.csv` and `data/amc_flows.csv` from AMFI
           downloads (steps are on Page 2) to unlock the peer view.
        4. Run the tests once yourself:
           `python -m unittest discover -s tests -v`
        5. Be ready to explain one formula, one data-quality check,
           and one CRM idea in your own words.
        """
    )


def page_data_quality(data, sip, findings):
    """Page 4: Data Quality & Sources."""
    st.header("Data Quality & Sources")
    st.write(
        "This page shows where every number came from and what the "
        "automatic checks found. If a value is missing, the app shows "
        "**Data not available**. No number is filled in or guessed."
    )

    summary = summarise_findings(findings)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Errors to fix", summary["error"])
    col2.metric("Warnings to check", summary["warning"])
    col3.metric("Information notes", summary["info"])
    col4.metric("Checks passed", summary["pass"])

    st.caption(
        "Errors must be fixed in the CSV files. Warnings should be checked "
        "against the source. Information notes explain empty or allowed values. "
        "Passed checks need no action."
    )

    # ---- Warnings ------------------------------------------------------
    st.subheader("What the checks found")
    frame = findings_to_frame(findings)
    if frame.empty:
        st.info("Data not available. No checks could run.")
    else:
        st.dataframe(style_findings(frame), width="stretch",
                     hide_index=True)

    # ---- Missing values -------------------------------------------------
    st.subheader("Missing values")
    st.write(
        "An empty cell stays empty. Charts and averages skip that month "
        "instead of inventing a value."
    )
    st.dataframe(missing_values_table(sip), width="stretch",
                 hide_index=True)

    # ---- Reconciliation -------------------------------------------------
    st.subheader("Reconciliation check")
    st.write(
        "For each month: **new SIPs − closed SIPs** should equal the "
        "**change in outstanding SIP accounts**. A difference up to "
        f"{RECONCILIATION_TOLERANCE_LAKH} lakh is allowed for rounding."
    )
    table = reconciliation_table(sip)
    if table.empty:
        st.info("Data not available. Reconciliation needs at least 2 months.")
    else:
        st.dataframe(table, width="stretch", hide_index=True)

    # ---- Sources ---------------------------------------------------------
    st.subheader("Sources")
    st.write(
        "Every row in every file carries its own source name, link and "
        "date checked. The table below groups rows by source."
    )
    all_sources = pd.concat(
        [
            sources_table(sip, "sip_monthly"),
            sources_table(data["amc_flows"], "amc_flows"),
            sources_table(data["amc_aum"], "amc_aum"),
        ],
        ignore_index=True,
    )
    if all_sources.empty:
        st.info("Data not available. No source rows were loaded.")
    else:
        st.dataframe(
            all_sources,
            width="stretch",
            hide_index=True,
            column_config={
                "Link": st.column_config.LinkColumn(
                    "Link", display_text="Open source"),
            },
        )

    for label, frame_part in [
        ("sip_monthly", sip),
        ("amc_flows", data["amc_flows"]),
        ("amc_aum", data["amc_aum"]),
    ]:
        if frame_part.empty:
            st.write(
                f"**{label}** — Data not available yet. "
                "The file has headers only."
            )

    # ---- Limits ----------------------------------------------------------
    st.subheader("Limits of this project")
    st.markdown(
        """
        - **Public data only.** Every number comes from files downloaded
          from public sources and placed in the `data` folder.
        - **SIP counts are plans, not unique investors.** One investor can
          hold many SIPs, so account counts must not be read as people.
        - **Media-report numbers need verification.** Starter rows marked
          VERIFY came from news reports of AMFI data and must be checked
          on amfiindia.com before presenting or deploying this.
        - **No access to company internal data.** This project has not seen
          any AMC's CRM or internal sales data. CRM ideas are
          assumptions to be tested, not descriptions of their systems.
        - **No confident claims about why investors stop SIPs.** The data
          shows what changed. Possible reasons are labelled as possible
          reasons to test.
        """
    )


def main():
    st.sidebar.title("SIP Intelligence Platform")
    st.sidebar.caption(
        "Built on public AMFI data only. "
        "Not an official product of any AMC."
    )
    page = st.sidebar.radio("Pages", PAGES, index=0)
    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Main question: Why are SIP closures rising in India, "
        "and what should an AMC do about it?"
    )

    data, sip, findings = load_data()

    if page == "SIP Health":
        page_sip_health(sip)
    elif page == "Peer AMC View":
        page_peer_amc(data)
    elif page == "CRM Enhancement Ideas":
        page_crm_ideas(data)
    elif page == "Data Quality & Sources":
        page_data_quality(data, sip, findings)
    elif page == "Summary & Download":
        page_summary_download(data, sip, findings)


if __name__ == "__main__":
    main()
