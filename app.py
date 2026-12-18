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
    diagnosis,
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
    pct_change,
    market_share_table,
)

# Design tokens (SIP Checkup theme): deep green primary, burnt-orange
# secondary for warnings, mint-white background, white cards.
ACCENT = "#004532"          # primary green (new SIPs, main actions)
PRIMARY_CONTAINER = "#065F46"
SECONDARY = "#9B4500"       # burnt orange (stoppage line, warnings)
GREY_BAR = "#6F7973"        # closed SIP bars
BG = "#F5FAF8"
SURFACE_LOW = "#F0F5F3"
OUTLINE = "#BEC9C2"
TEXT = "#171D1C"
MUTED = "#3F4944"
SUCCESS = "#047857"
ALERT = SECONDARY
LIGHT_BLUE = GREY_BAR

st.set_page_config(
    page_title="SIP Checkup", layout="wide",
    initial_sidebar_state="collapsed")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Commissioner:wght@400;600&family=Space+Mono:wght@400;700&display=swap');
    .stApp { background-color: #F5FAF8; font-family: 'Commissioner', sans-serif; color: #171D1C; }
    .block-container { max-width: 1280px; padding-top: 1.2rem; padding-bottom: 2rem; }
    section[data-testid="stSidebar"] { display: none; }
    header[data-testid="stHeader"] { background: transparent; }
    h1, h2, h3, h4 { font-family: 'Space Grotesk', sans-serif !important; color: #171D1C !important; letter-spacing: -0.2px; }
    h2 { font-size: 22px !important; }
    h3 { font-size: 18px !important; }
    p, li, label, .stCaption, div[data-testid="stMarkdownContainer"] { font-family: 'Commissioner', sans-serif; }
    /* Top tab navigation */
    .st-key-topnav { background: #FFFFFF; border: 1px solid #BEC9C2; border-radius: 8px; padding: 2px 10px; margin-bottom: 14px; }
    div[data-testid="stRadio"] > div { gap: 2px; flex-wrap: wrap; }
    div[data-testid="stRadio"] label { padding: 8px 12px; border-bottom: 2px solid transparent; margin: 0; cursor: pointer; }
    div[data-testid="stRadio"] label > div:first-child { display: none; }
    div[data-testid="stRadio"] label p { font-family: 'Commissioner', sans-serif; font-weight: 600; font-size: 14px; color: #3F4944; }
    div[data-testid="stRadio"] label:has(input:checked) { border-bottom: 2px solid #004532; }
    div[data-testid="stRadio"] label:has(input:checked) p { color: #004532; }
    /* Buttons */
    .stButton > button, .stDownloadButton > button { border-radius: 6px; font-family: 'Commissioner', sans-serif; font-weight: 600; border: 1px solid #BEC9C2; }
    .st-key-dl_excel_header button { background: #004532 !important; color: #FFFFFF !important; border-color: #004532 !important; }
    .st-key-dl_excel_header button:hover { background: #065F46 !important; }
    .st-key-dl_text_header button { background: #FFFFFF !important; color: #171D1C !important; }
    .st-key-cta_crm button { background: #F0F5F3 !important; color: #004532 !important; border-color: #BEC9C2 !important; white-space: normal !important; height: auto !important; min-height: 38px; }
    /* Cards and metrics */
    div[data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #BEC9C2; border-radius: 8px; padding: 14px 16px; }
    div[data-testid="stMetricValue"] { font-family: 'Space Mono', monospace; font-size: 1.7rem; color: #171D1C; }
    div[data-testid="stMetricLabel"] p { font-family: 'Commissioner', sans-serif; font-weight: 600; color: #3F4944; }
    div[data-testid="stExpander"] { background: #FFFFFF; border: 1px solid #BEC9C2; border-radius: 8px; }
    .st-key-diag_banner, .st-key-chart_card, .st-key-insights_card, .st-key-contrib_card, .st-key-avg_card { background: #FFFFFF; border: 1px solid #BEC9C2 !important; border-radius: 8px; padding: 16px; }
    /* Header brand */
    .brand-row { display: flex; align-items: center; gap: 10px; }
    .brand-mark { width: 36px; height: 36px; border-radius: 6px; background: #004532; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
    .brand-name { font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 18px; color: #171D1C; }
    .brand-sub { font-size: 12px; color: #3F4944; margin-top: 1px; }
    .badge { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 9999px; font-size: 12px; font-weight: 600; font-family: 'Commissioner', sans-serif; }
    .badge-success { background: #D1FAE5; color: #064E3B; }
    .badge-warn { background: #FFDBCA; color: #682C00; }
    .badge-dot { width: 8px; height: 8px; border-radius: 9999px; display: inline-block; }
    .mono { font-family: 'Space Mono', monospace; font-size: 12px; color: #3F4944; }
    /* Diagnosis banner */
    .diag-headline { font-family: 'Space Grotesk', sans-serif; font-weight: 600; font-size: 22px; line-height: 28px; color: #171D1C; margin: 8px 0 6px 0; }
    .diag-para { font-size: 14px; line-height: 20px; color: #3F4944; margin: 0; }
    /* KPI cards */
    .kpi-grid { display: flex; flex-direction: column; gap: 12px; }
    .kpi-card { background: #FFFFFF; border: 1px solid #BEC9C2; border-radius: 8px; padding: 14px 16px; }
    .kpi-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .kpi-title { font-family: 'Commissioner', sans-serif; font-weight: 600; font-size: 13px; color: #3F4944; }
    .kpi-month { font-family: 'Space Mono', monospace; font-size: 12px; color: #3F4944; }
    .kpi-mid { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; margin: 4px 0; }
    .kpi-value { font-family: 'Space Mono', monospace; font-weight: 700; font-size: 28px; letter-spacing: -0.3px; }
    .kpi-delta { font-family: 'Commissioner', sans-serif; font-weight: 600; font-size: 12px; white-space: nowrap; }
    .kpi-desc { font-size: 12px; line-height: 17px; color: #3F4944; margin: 0 0 8px 0; }
    .kpi-foot { border-top: 1px solid #BEC9C2; padding-top: 6px; font-family: 'Space Mono', monospace; font-size: 11px; color: #3F4944; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .rs { font-family: 'Commissioner', sans-serif; }
    .c-orange { color: #9B4500; } .c-green { color: #004532; } .c-dark { color: #171D1C; } .c-muted { color: #3F4944; }
    /* Legend */
    .legend-row { display: flex; flex-wrap: wrap; gap: 16px; align-items: center; margin: 6px 0 2px 0; }
    .legend-item { display: flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; font-family: 'Commissioner', sans-serif; }
    .swatch { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
    .swatch-line { width: 16px; height: 3px; border-radius: 2px; display: inline-block; }
    /* Ledger table */
    .ledger-wrap { overflow-x: auto; background: #FFFFFF; border: 1px solid #BEC9C2; border-radius: 8px; }
    table.ledger { width: 100%; min-width: 720px; border-collapse: collapse; font-family: 'Commissioner', sans-serif; }
    table.ledger th { background: #F0F5F3; border-bottom: 1px solid #BEC9C2; padding: 10px 12px; font-size: 11px; font-weight: 600; color: #3F4944; text-align: right; white-space: nowrap; }
    table.ledger th:first-child { text-align: left; }
    table.ledger td { padding: 10px 12px; border-bottom: 1px solid #DEE4E2; font-family: 'Space Mono', monospace; font-size: 13px; text-align: right; white-space: nowrap; }
    table.ledger td:first-child { text-align: left; font-family: 'Commissioner', sans-serif; font-size: 14px; }
    table.ledger tr:last-child td { border-bottom: none; }
    table.ledger tr.prov td { background: #F0F5F3; color: #3F4944; font-size: 12px; }
    .footer-line { border-top: 1px solid #BEC9C2; margin-top: 28px; padding-top: 12px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 12px; color: #3F4944; }
    /* Mobile: KPI grid 2x2 above the chart */
    @media (max-width: 640px) {
      .kpi-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
      .kpi-value { font-size: 22px; }
      .kpi-desc { display: none; }
      .st-key-health_main div[data-testid="stHorizontalBlock"] { flex-direction: column-reverse; }
      .brand-sub { display: none; }
    }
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
        "Error": "background-color:#FFDAD6; color:#93000A; font-weight:600",
        "Warning": "background-color:#FFDBCA; color:#682C00; font-weight:600",
        "Info": "background-color:#F0F5F3; color:#004532",
        "Pass": "background-color:#D1FAE5; color:#064E3B",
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
    """Shared SIP Checkup chart layout: mint plot area, green titles."""
    fig.update_layout(
        title=dict(text=title,
                   font=dict(color=TEXT, size=15,
                             family="Space Grotesk, sans-serif")),
        plot_bgcolor=SURFACE_LOW,
        paper_bgcolor="white",
        font=dict(color=MUTED, size=12,
                  family="Commissioner, sans-serif"),
        height=height,
        margin=dict(l=60, r=60, t=60, b=60),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        hovermode="x unified",
    )
    fig.update_xaxes(showgrid=False, linecolor=OUTLINE)
    fig.update_yaxes(gridcolor="#DEE4E2", linecolor=OUTLINE)
    return fig


def chart_new_vs_closed(sip):
    """Chart 1: new vs closed SIPs (bars) with stoppage ratio (line)."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=sip["month_label"], y=sip["new_sip_lakh"],
               name="New SIPs (Lakh)", marker_color=ACCENT,
               marker=dict(cornerradius=3),
               text=[format_value(v) for v in sip["new_sip_lakh"]],
               textposition="outside",
               textfont=dict(family="Space Mono, monospace", size=10)),
        secondary_y=False)
    fig.add_trace(
        go.Bar(x=sip["month_label"], y=sip["closed_or_matured_lakh"],
               name="Closed SIPs (Lakh)", marker_color=GREY_BAR,
               marker=dict(cornerradius=3),
               text=[format_value(v) for v in sip["closed_or_matured_lakh"]],
               textposition="outside",
               textfont=dict(family="Space Mono, monospace", size=10)),
        secondary_y=False)
    fig.add_trace(
        go.Scatter(x=sip["month_label"], y=sip["stoppage_ratio_pct"],
                   name="Stoppage Ratio (%)", mode="lines+markers+text",
                   line=dict(color=SECONDARY, width=2.5),
                   marker=dict(color="white", size=9,
                               line=dict(color=SECONDARY, width=2.5)),
                   text=[(f"{v:.1f}%" if not pd.isna(v) else "")
                         for v in sip["stoppage_ratio_pct"]],
                   textposition="top center",
                   textfont=dict(family="Space Mono, monospace", size=10,
                                 color=SECONDARY),
                   connectgaps=False),
        secondary_y=True)
    fig.add_hline(y=100, line_dash="dash", line_color=SECONDARY,
                  annotation_text="100% Stoppage Threshold",
                  annotation_position="top right", secondary_y=True)
    fig.update_layout(barmode="group", showlegend=False)
    fig.update_yaxes(title_text="SIP accounts (lakh)", secondary_y=False)
    fig.update_yaxes(title_text="Stoppage ratio (%)", secondary_y=True,
                     showgrid=False, range=[40, 140])
    fig.update_xaxes(title_text="Month")
    return _chart_layout(
        fig, "New SIPs vs. Closed SIPs & Stoppage Ratio", height=380)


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
                   line=dict(color=ACCENT, width=2.5),
                   marker=dict(color="white", size=9,
                               line=dict(color=ACCENT, width=2.5)),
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


def _kpi_card(title, month_label, value, value_class, delta,
              delta_class, description, source_line):
    """One KPI card as HTML, in the SIP Checkup card style."""
    return f"""
    <div class="kpi-card">
      <div class="kpi-top"><span class="kpi-title">{title}</span>
      <span class="kpi-month">{month_label}</span></div>
      <div class="kpi-mid"><span class="kpi-value {value_class}">{value}</span>
      <span class="kpi-delta {delta_class}">{delta}</span></div>
      <p class="kpi-desc">{description}</p>
      <div class="kpi-foot">{source_line}</div>
    </div>
    """


def _source_short(row):
    """Short source line for a KPI card footer."""
    name = str(row.get("source_name", "") or "").strip()
    if "VERIFY" in name.upper():
        name = "AMFI · verification pending"
    elif not name:
        name = "Data not available"
    date = pd.to_datetime(row.get("date_checked"), errors="coerce")
    if pd.notna(date):
        return f"{name} · {date.strftime('%d %b %Y')}"
    return name


def _ledger_html(sip):
    """Monthly AMFI SIP ledger table (newest first), as HTML."""
    latest = sip.iloc[-1]
    # Next month after the latest loaded month is provisional.
    nxt = pd.Timestamp(latest["month"]) + pd.offsets.MonthBegin(1)
    prov_label = nxt.strftime("%b %Y") + " (Provisional)"
    rows = [
        f'<tr class="prov"><td>{prov_label}</td>'
        + "<td>Data not available</td>" * 6 + "</tr>"
    ]
    for _, r in sip.iloc[::-1].iterrows():
        ratio = r["stoppage_ratio_pct"]
        ratio_cls = "c-orange" if not pd.isna(ratio) and ratio > 100 \
            else "c-green"
        active_cr = (r["outstanding_accounts_lakh"] / 100
                     if not pd.isna(r["outstanding_accounts_lakh"])
                     else None)
        cells = [
            f"<td>{r['month_label']}</td>",
            f"<td>{format_value(r['new_sip_lakh'])}</td>",
            f"<td>{format_value(r['closed_or_matured_lakh'])}</td>",
            f'<td class="{ratio_cls}">'
            f"{format_value(ratio, suffix='%')}</td>",
            f"<td><span class=\"rs\">₹</span>{format_value(r['sip_contribution_cr'], decimals=0)}</td>"
            if not pd.isna(r["sip_contribution_cr"])
            else "<td>Data not available</td>",
            f"<td>{format_value(active_cr)}</td>"
            if active_cr is not None else "<td>Data not available</td>",
            f"<td><span class=\"rs\">₹</span>{format_value(r['avg_contribution_rs'], decimals=0)}</td>"
            if not pd.isna(r["avg_contribution_rs"])
            else "<td>Data not available</td>",
        ]
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"""
    <div class="ledger-wrap"><table class="ledger">
      <thead><tr>
        <th>Month</th><th>New SIPs (Lakh)</th><th>Closed SIPs (Lakh)</th>
        <th>Stoppage Ratio</th><th>Total SIP Inflow (₹ Cr)</th>
        <th>Active Accounts (Cr)</th><th>Avg. Ticket (₹)</th>
      </tr></thead>
      <tbody>{''.join(rows)}</tbody>
    </table></div>
    """


def page_sip_health(sip):
    """Page 1: SIP Health (SIP Checkup layout)."""
    if sip.empty:
        st.warning("Data not available. Add rows to data/sip_monthly.csv.")
        return

    first, latest = sip.iloc[0], sip.iloc[-1]
    diag = diagnosis(sip)
    source_line = _source_short(latest)

    # --- Diagnosis banner ---
    badge_cls = ("badge-warn" if diag["badge_level"] == "warning"
                 else "badge-success")
    badge_dot = SECONDARY if diag["badge_level"] == "warning" else SUCCESS
    with st.container(key="diag_banner"):
        bcol, ccol = st.columns([4.4, 1.6])
        with bcol:
            st.markdown(
                f"""
                <span class="badge {badge_cls}">
                  <span class="badge-dot"
                        style="background:{badge_dot}"></span>
                  {diag['badge']}
                </span>
                <div class="mono" style="margin-top:6px">
                  {diag['source_line']}</div>
                <div class="diag-headline">{diag['headline']}</div>
                <p class="diag-para">{diag['paragraph']}</p>
                """,
                unsafe_allow_html=True)
        with ccol:
            st.write("")
            st.button("Inspect 5 CRM Retention Ideas →",
                      key="cta_crm", on_click=_go_to_crm_page)

    # --- Chart + KPI stack ---
    with st.container(key="health_main"):
        chart_col, kpi_col = st.columns([8, 4], gap="medium")

        with chart_col:
            with st.container(key="chart_card"):
                tcol, pcol = st.columns([3, 1.4])
                with tcol:
                    st.markdown(
                        "<h3 style='margin:0'>New SIPs vs. Closed SIPs "
                        "&amp; Stoppage Ratio</h3>"
                        "<p style='font-size:12px;color:#3F4944;"
                        "margin:2px 0 0 0'>Monthly account registrations "
                        "vs. discontinuations (Lakh) and stoppage ratio "
                        "(%)</p>",
                        unsafe_allow_html=True)
                with pcol:
                    period = st.segmented_control(
                        "Time horizon", ["4M Focus", "1Y", "3Y"],
                        default="4M Focus", key="period_toggle",
                        label_visibility="collapsed")
                months_wanted = {"4M Focus": 4, "1Y": 12, "3Y": 36}[
                    period or "4M Focus"]
                view = sip.tail(months_wanted)
                range_note = (
                    f"{view.iloc[0]['month_label']} – "
                    f"{view.iloc[-1]['month_label']}")
                if len(sip) < months_wanted:
                    range_note += (
                        f" · only {len(sip)} months loaded — add "
                        "history for longer views")
                st.markdown(
                    f"""
                    <div class="legend-row">
                      <span class="legend-item">
                        <span class="swatch" style="background:#004532">
                        </span>New SIPs (Lakh)</span>
                      <span class="legend-item">
                        <span class="swatch" style="background:#6F7973">
                        </span>Closed SIPs (Lakh)</span>
                      <span class="legend-item" style="color:#9B4500">
                        <span class="swatch-line"
                              style="background:#9B4500"></span>
                        Stoppage Ratio (%)</span>
                      <span class="mono" style="margin-left:auto">
                        {range_note}</span>
                    </div>
                    """,
                    unsafe_allow_html=True)
                st.plotly_chart(chart_new_vs_closed(view),
                                width="stretch")
                st.markdown(
                    f"""
                    <div style="border-top:1px solid #BEC9C2;
                         padding-top:8px;display:flex;
                         justify-content:space-between;flex-wrap:wrap;
                         gap:8px">
                      <span class="mono">{diag['source_line']}</span>
                      <span style="font-size:12px;color:#3F4944">
                        Stoppage Ratio = Closed SIPs ÷ New SIPs
                        Registered</span>
                    </div>
                    """,
                    unsafe_allow_html=True)

        with kpi_col:
            points = latest["mom_stoppage_pct_points"]
            ratio = latest["stoppage_ratio_pct"]
            above_streak = 0
            for v in sip["stoppage_ratio_pct"].iloc[::-1]:
                if not pd.isna(v) and v > 100:
                    above_streak += 1
                else:
                    break
            prev = sip.iloc[-2] if len(sip) >= 2 else None
            if above_streak >= 2 and prev is not None:
                stop_desc = (
                    f"{above_streak} consecutive months above 100% "
                    f"({prev['month_label'][:3]}: "
                    f"{format_value(prev['stoppage_ratio_pct'], suffix='%')}).")
            elif above_streak == 1:
                stop_desc = "First month above 100% in the loaded data."
            else:
                stop_desc = ("At or below 100%: new SIPs are keeping "
                             "ahead of closures.")
            new_change = pct_change(latest["new_sip_lakh"],
                                    first["new_sip_lakh"])
            closed_change = pct_change(
                latest["closed_or_matured_lakh"],
                first["closed_or_matured_lakh"])
            available = sip.dropna(subset=["avg_contribution_rs"])
            if len(available) >= 2:
                avg_change = pct_change(
                    available.iloc[-1]["avg_contribution_rs"],
                    available.iloc[0]["avg_contribution_rs"])
                avg_desc = (
                    f"From Rs {format_value(available.iloc[0]['avg_contribution_rs'])} "
                    f"in {available.iloc[0]['month_label']} — "
                    + ("existing investors are holding ticket sizes "
                       "steady."
                       if avg_change is not None and abs(avg_change) < 2
                       else "ticket sizes moved over the loaded period."))
                avg_delta = (f"{avg_change:+.1f}%"
                             if avg_change is not None
                             else "Data not available")
                avg_delta += (" (Stable)" if avg_change is not None
                              and abs(avg_change) < 2 else "")
            else:
                avg_desc = ("Average contribution needs contributing-"
                            "accounts data in at least two months.")
                avg_delta = "Data not available"

            cards = "".join([
                _kpi_card(
                    "SIP Stoppage Ratio", latest["month_label"],
                    format_value(ratio, suffix="%"),
                    "c-orange" if not pd.isna(ratio) and ratio > 100
                    else "c-green",
                    (f"{float(points):+.1f} pp vs last month"
                     if not pd.isna(points) else "Data not available"),
                    "c-orange" if not pd.isna(ratio) and ratio > 100
                    else "c-green",
                    stop_desc, source_line),
                _kpi_card(
                    "New SIPs Registered", latest["month_label"],
                    (f"{format_value(latest['new_sip_lakh'])} L"
                     if not pd.isna(latest["new_sip_lakh"])
                     else "Data not available"),
                    "c-dark",
                    (f"{new_change:+.1f}% in {len(sip)}M"
                     if new_change is not None
                     else "Data not available"),
                    "c-orange" if new_change is not None
                    and new_change < 0 else "c-green",
                    (f"From {format_value(first['new_sip_lakh'])} lakh "
                     f"in {first['month_label']}. "
                     + ("Primary driver of the ratio spike."
                        if new_change is not None and new_change < 0
                        and not pd.isna(ratio) and ratio > 100
                        else "Latest month in the loaded data.")),
                    source_line),
                _kpi_card(
                    "Closed / Discontinued SIPs", latest["month_label"],
                    (f"{format_value(latest['closed_or_matured_lakh'])} L"
                     if not pd.isna(latest["closed_or_matured_lakh"])
                     else "Data not available"),
                    "c-dark",
                    (f"{closed_change:+.1f}% in {len(sip)}M"
                     if closed_change is not None
                     else "Data not available"),
                    "c-muted",
                    (f"Closures ranged "
                     f"{format_value(sip['closed_or_matured_lakh'].min())}–"
                     f"{format_value(sip['closed_or_matured_lakh'].max())} "
                     f"lakh across the loaded months."),
                    source_line),
                _kpi_card(
                    "Avg. Amount per SIP", latest["month_label"],
                    ('<span class="rs">₹</span>'
                     + format_value(latest["avg_contribution_rs"],
                                    decimals=0)
                     if not pd.isna(latest["avg_contribution_rs"])
                     else "Data not available"),
                    "c-green", avg_delta, "c-green",
                    avg_desc, source_line),
            ])
            cards_html = "".join(
                line.strip() for line in cards.splitlines())
            st.markdown(f'<div class="kpi-grid">{cards_html}</div>',
                        unsafe_allow_html=True)

    # --- What the data says ---
    with st.container(key="insights_card"):
        st.markdown("<h3 style='margin:0 0 6px 0'>What the data says</h3>",
                    unsafe_allow_html=True)
        for sentence in what_the_data_says(sip):
            st.write(f"- {sentence}")
        st.caption(
            "These sentences are written automatically from the loaded "
            "file only. They describe what changed; they do not claim "
            "why. Main question: Why are SIP closures rising in India, "
            "and what should an AMC do about it?")

    # --- Contribution + average charts ---
    ccol1, ccol2 = st.columns(2, gap="medium")
    with ccol1:
        with st.container(key="contrib_card"):
            st.plotly_chart(chart_contribution(sip), width="stretch")
            st.caption(
                "SIP contribution is the total money collected through "
                "SIPs in the month, in Rs crore, as reported in the "
                "source file.")
    with ccol2:
        with st.container(key="avg_card"):
            st.plotly_chart(chart_avg_contribution(sip), width="stretch")
            st.caption(HOW_CALCULATED["avg_contribution_rs"])
            missing_avg = sip[sip["avg_contribution_rs"].isna()]
            if not missing_avg.empty:
                months = ", ".join(missing_avg["month_label"])
                st.caption(
                    f"Data not available for {months}. The line breaks "
                    "there instead of joining across missing months.")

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

    # --- Monthly ledger ---
    lcol, rcol = st.columns([3, 1])
    with lcol:
        st.markdown(
            "<h3 style='margin:0'>Monthly AMFI SIP Ledger</h3>"
            "<p style='font-size:12px;color:#3F4944;margin:2px 0 0 0'>"
            "Monthly industry totals from the loaded file. Unreleased "
            "or missing disclosures are marked explicitly.</p>",
            unsafe_allow_html=True)
    with rcol:
        st.markdown(
            '<div class="mono" style="text-align:right">'
            "File: data/sip_monthly.csv</div>",
            unsafe_allow_html=True)
    st.markdown(_ledger_html(sip), unsafe_allow_html=True)
    st.caption(
        "Source for every row is on the Data Quality & Sources page. "
        "Avg. Ticket = total SIP contribution ÷ contributing accounts.")

    with st.expander("See month-on-month changes behind the charts"):
        table = sip[[
            "month_label", "net_sip_added_lakh",
            "mom_new_pct", "mom_closed_pct", "mom_contribution_pct",
            "mom_avg_contribution_pct", "yoy_new_pct",
        ]].copy()
        table.columns = [
            "Month", "Net added (lakh)", "New SIPs MoM (%)",
            "Closed SIPs MoM (%)", "Contribution MoM (%)",
            "Avg contribution MoM (%)", "New SIPs YoY (%)",
        ]
        st.dataframe(table, width="stretch", hide_index=True)
        st.caption("Blank cells mean Data not available in the source file.")

PEER_COLOURS = [ACCENT, SECONDARY, SUCCESS, GREY_BAR, "#B45309"]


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


def _go_to_crm_page():
    """Button callback: open the CRM page (runs before widgets)."""
    st.session_state["page_nav"] = "CRM Enhancement Ideas"


def render_header(data, sip, findings):
    """Top app shell: brand, honest data badge, export buttons."""
    verify_pending = False
    checked_label = ""
    if not sip.empty:
        names = sip["source_name"].astype(str)
        verify_pending = bool(names.str.upper().str.contains(
            "VERIFY").any())
        dates = pd.to_datetime(sip["date_checked"], errors="coerce")
        if dates.notna().any():
            checked_label = dates.max().strftime("%d %b %Y")
    if verify_pending:
        badge = ('<span class="badge badge-warn">'
                 '<span class="badge-dot" style="background:#9B4500">'
                 "</span>AMFI data · verification pending</span>")
    else:
        badge = ('<span class="badge badge-success">'
                 '<span class="badge-dot" style="background:#047857">'
                 f"</span>AMFI · Verified {checked_label}</span>")

    bcol, tcol, ecol = st.columns([3.2, 1, 1])
    with bcol:
        st.markdown(
            f"""
            <div class="brand-row">
              <div class="brand-mark">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none"
                     stroke="#FFFFFF" stroke-width="2.2"
                     stroke-linecap="round" stroke-linejoin="round">
                  <polyline points="3 12 8 12 11 5 14 19 17 12 21 12"/>
                </svg>
              </div>
              <div>
                <div style="display:flex;align-items:center;gap:8px;
                            flex-wrap:wrap">
                  <span class="brand-name">SIP Checkup</span>{badge}
                </div>
                <div class="brand-sub">India Mutual Fund SIP Diagnostic
                  for AMCs &amp; Financial Institutions</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True)
    with tcol:
        st.download_button(
            "Text Brief",
            data=build_summary_text(data, sip, findings),
            file_name="sip_checkup_summary.txt", mime="text/plain",
            key="dl_text_header")
    with ecol:
        st.download_button(
            "Export Excel",
            data=build_excel_bytes(data, sip, findings),
            file_name="sip_checkup_export.xlsx",
            mime=("application/vnd.openxmlformats-officedocument."
                  "spreadsheetml.sheet"),
            key="dl_excel_header")


def render_footer(sip):
    """Footer line with honest verification state."""
    checked_label = ""
    verify_pending = False
    if not sip.empty:
        dates = pd.to_datetime(sip["date_checked"], errors="coerce")
        if dates.notna().any():
            checked_label = dates.max().strftime("%d %b %Y")
        verify_pending = bool(
            sip["source_name"].astype(str).str.upper()
            .str.contains("VERIFY").any())
    right = f"Data checked: {checked_label}" if checked_label else ""
    if verify_pending:
        right += " · verification pending"
    st.markdown(
        f"""
        <div class="footer-line">
          <span>SIP Checkup · Built exclusively from public AMFI
            disclosures. No synthetic estimates. Not an official product
            of any AMC.</span>
          <span class="mono">{right}</span>
        </div>
        """,
        unsafe_allow_html=True)


def main():
    data, sip, findings = load_data()
    render_header(data, sip, findings)
    if "page_nav" not in st.session_state:
        st.session_state["page_nav"] = "SIP Health"
    with st.container(key="topnav"):
        page = st.radio("Pages", PAGES, horizontal=True, index=None,
                        key="page_nav", label_visibility="collapsed")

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

    render_footer(sip)


if __name__ == "__main__":
    main()
