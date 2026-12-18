"""
build_static.py — build the static (no-Streamlit) SIP Checkup site.

Generates a complete static website into docs/ from the same data
files and the same src modules the Streamlit app uses (loader,
metrics, checks, insights, export, chart_component,
peer_chart_component). Every number on the static site therefore
comes from the same tested code and the same /data files.

Run with:  python build_static.py            (writes ./docs)
           python build_static.py --out DIR  (writes DIR)

The GitHub Actions workflow in .github/workflows/pages.yml runs
this on every push to main and deploys docs/ to GitHub Pages.
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from src.checks import (
    RECONCILIATION_TOLERANCE_LAKH,
    findings_to_frame,
    missing_values_table,
    reconciliation_table,
    run_all_checks,
    sources_table,
    summarise_findings,
)
from src.chart_component import build_chart_data, render_chart_html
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
    market_share_table,
    pct_change,
)
from src.peer_chart_component import PEER_COLOURS

# Design tokens: same palette as the Streamlit app.
ACCENT = "#004532"
SECONDARY = "#9B4500"
SUCCESS = "#047857"

PAGES = [
    ("health", "SIP Health"),
    ("peer", "Peer AMC View"),
    ("crm", "CRM Enhancement Ideas"),
    ("quality", "Data Quality & Sources"),
    ("summary", "Summary & Download"),
]

INDUSTRY_NAMES = {"industry total", "industry", "grand total",
                  "total industry"}


def esc(value):
    """Escape a value for safe HTML text."""
    return html.escape("" if value is None else str(value))


def _num_or_none(value):
    if value is None or pd.isna(value):
        return None
    return float(value)


def _strip_streamlit_height(html_text):
    """Remove the Streamlit iframe-height postMessage from a chart.

    The static site sizes chart iframes itself, so the component's
    streamlit:setFrameHeight message is replaced with a no-op.
    """
    return re.sub(
        r'function setFrameHeight\(\) \{.*?"\*"\);\s*\}',
        "function setFrameHeight() {}",
        html_text, flags=re.DOTALL)


def _js_json(obj):
    """JSON safe to embed inside an HTML <script> block."""
    return json.dumps(obj).replace("</", "<\\/")


# ----------------------------------------------------------------------
# Shared pieces (mirroring app.py so both sites read identically)
# ----------------------------------------------------------------------

def _source_short(row):
    """Short source line for a KPI card footer (same as app.py)."""
    name = str(row.get("source_name", "") or "").strip()
    if "VERIFY" in name.upper():
        name = "AMFI · verification pending"
    elif not name:
        name = "Data not available"
    date = pd.to_datetime(row.get("date_checked"), errors="coerce")
    if pd.notna(date):
        return f"{name} · {date.strftime('%d %b %Y')}"
    return name


def _kpi_card(title, month_label, value, value_class, delta,
              delta_class, description, source_line):
    """One KPI card as HTML, in the SIP Checkup card style."""
    return f"""
    <div class="kpi-card">
      <div class="kpi-top"><span class="kpi-title">{esc(title)}</span>
      <span class="kpi-month">{esc(month_label)}</span></div>
      <div class="kpi-mid"><span class="kpi-value {value_class}">{value}</span>
      <span class="kpi-delta {delta_class}">{esc(delta)}</span></div>
      <p class="kpi-desc">{esc(description)}</p>
      <div class="kpi-foot">{esc(source_line)}</div>
    </div>
    """


def _ledger_html(sip):
    """Monthly AMFI SIP ledger table (newest first), as HTML."""
    latest = sip.iloc[-1]
    nxt = pd.Timestamp(latest["month"]) + pd.offsets.MonthBegin(1)
    prov_label = nxt.strftime("%b %Y") + " (Provisional)"
    rows = [
        f'<tr class="prov"><td>{esc(prov_label)}</td>'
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
            f"<td>{esc(r['month_label'])}</td>",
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


def _table_html(frame, link_column=None, level_column=None):
    """Render a DataFrame as a styled HTML table.

    Missing values show "Data not available". If link_column is
    given, that column's URLs become "Open source" links. If
    level_column is given, its values get coloured pills.
    """
    if frame is None or frame.empty:
        return '<p class="note">Data not available.</p>'
    head = "".join(f"<th>{esc(c)}</th>" for c in frame.columns)
    body_rows = []
    for _, row in frame.iterrows():
        cells = []
        for col in frame.columns:
            value = row[col]
            if link_column and col == link_column:
                url = str(value or "").strip()
                if url.startswith("http"):
                    cells.append(
                        f'<td><a href="{esc(url)}" target="_blank" '
                        f'rel="noopener">Open source</a></td>')
                else:
                    cells.append("<td>Data not available</td>")
            elif level_column and col == level_column:
                level = str(value or "")
                cells.append(
                    f'<td><span class="lvl lvl-{esc(level.lower())}">'
                    f"{esc(level)}</span></td>")
            elif value is None or (isinstance(value, float)
                                   and pd.isna(value)):
                cells.append("<td>Data not available</td>")
            elif isinstance(value, float):
                cells.append(f"<td>{format_value(value)}</td>")
            else:
                cells.append(f"<td>{esc(value)}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return (f'<div class="table-wrap"><table class="data-table">'
            f"<thead><tr>{head}</tr></thead>"
            f"<tbody>{''.join(body_rows)}</tbody></table></div>")


def _metric_cards(cards):
    """Row of simple metric cards: list of (label, value)."""
    items = "".join(
        f'<div class="metric-card"><div class="metric-label">'
        f'{esc(label)}</div><div class="metric-value">{esc(value)}'
        f"</div></div>"
        for label, value in cards)
    return f'<div class="metric-row">{items}</div>'


def _badge_html(sip):
    """Header badge: honest verification state (same logic as app.py)."""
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
        return ('<span class="badge badge-warn">'
                '<span class="badge-dot" style="background:#9B4500">'
                "</span>AMFI data · verification pending</span>"), \
            checked_label, True
    return ('<span class="badge badge-success">'
            '<span class="badge-dot" style="background:#047857">'
            f"</span>AMFI · Verified {esc(checked_label)}</span>"), \
        checked_label, False


def _amc_source_line(frame):
    """Source line for peer charts, from the latest file row."""
    if frame is None or frame.empty:
        return ""
    latest = frame.sort_values("month").iloc[-1]
    name = str(latest.get("source_name", "") or "").strip()
    date = str(latest.get("date_checked", "") or "").strip()
    if not name:
        return ""
    return f"Source: {name}" + (f" · Checked {date}" if date else "")


# ----------------------------------------------------------------------
# Page 1: SIP Health
# ----------------------------------------------------------------------

def _kpi_cards_html(sip):
    """The 4 headline KPI cards (same maths and wording as app.py)."""
    first, latest = sip.iloc[0], sip.iloc[-1]
    source_line = _source_short(latest)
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
            + ("existing investors are holding ticket sizes steady."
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
             if new_change is not None else "Data not available"),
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
             if closed_change is not None else "Data not available"),
            "c-muted",
            (f"Closures ranged "
             f"{format_value(sip['closed_or_matured_lakh'].min())}–"
             f"{format_value(sip['closed_or_matured_lakh'].max())} "
             f"lakh across the loaded months."),
            source_line),
        _kpi_card(
            "Avg. Amount per SIP", latest["month_label"],
            ('<span class="rs">₹</span>'
             + format_value(latest["avg_contribution_rs"], decimals=0)
             if not pd.isna(latest["avg_contribution_rs"])
             else "Data not available"),
            "c-green", avg_delta, "c-green",
            avg_desc, source_line),
    ])
    return f'<div class="kpi-grid">{cards}</div>'


def _page_health(sip):
    if sip.empty:
        return ('<div class="alert alert-warn">Data not available. '
                'Add rows to data/sip_monthly.csv and rebuild.</div>')
    latest = sip.iloc[-1]
    diag = diagnosis(sip)
    badge_cls = ("badge-warn" if diag["badge_level"] == "warning"
                 else "badge-success")
    badge_dot = SECONDARY if diag["badge_level"] == "warning" else SUCCESS

    sentences = "".join(
        f"<li>{esc(s)}</li>" for s in what_the_data_says(sip))

    mom = sip[[
        "month_label", "net_sip_added_lakh",
        "mom_new_pct", "mom_closed_pct", "mom_contribution_pct",
        "mom_avg_contribution_pct", "yoy_new_pct",
    ]].copy()
    mom.columns = [
        "Month", "Net added (lakh)", "New SIPs MoM (%)",
        "Closed SIPs MoM (%)", "Contribution MoM (%)",
        "Avg contribution MoM (%)", "New SIPs YoY (%)",
    ]

    return f"""
    <div class="card diag-card">
      <div class="diag-flex">
        <div class="diag-main">
          <span class="badge {badge_cls}">
            <span class="badge-dot" style="background:{badge_dot}"></span>
            {esc(diag['badge'])}
          </span>
          <div class="mono diag-source">{esc(diag['source_line'])}</div>
          <div class="diag-headline">{esc(diag['headline'])}</div>
          <p class="diag-para">{esc(diag['paragraph'])}</p>
        </div>
        <div class="diag-cta">
          <button type="button" class="btn btn-soft" data-goto="crm">
            Inspect 5 CRM Retention Ideas →</button>
        </div>
      </div>
    </div>

    <div class="health-grid">
      <div class="health-chart">
        <iframe class="chart-frame" src="chart-sip-health.html"
                title="Interactive SIP chart" loading="lazy"></iframe>
        <p class="caption">Interactive chart: switch between New vs.
          Closed, Contribution and Avg. Ticket; view the data Monthly,
          Quarterly or Yearly (aggregated from loaded months only);
          click legend items to isolate a series; and hover a period
          for its breakdown. Every value comes from the loaded file;
          missing data shows no bar.</p>
      </div>
      <div class="health-kpis">{_kpi_cards_html(sip)}</div>
    </div>

    <div class="card">
      <h3>What the data says</h3>
      <ul class="sentences">{sentences}</ul>
      <p class="caption">These sentences are written automatically from
        the loaded file only. They describe what changed; they do not
        claim why. Main question: Why are SIP closures rising in India,
        and what should an AMC do about it?</p>
    </div>

    <details class="card details-card">
      <summary>How these headline numbers are calculated</summary>
      <p>{esc(HOW_CALCULATED["stoppage_ratio_pct"])}</p>
      <p>{esc(HOW_CALCULATED["net_sip_added_lakh"])}</p>
      <p>{esc(HOW_CALCULATED["avg_contribution_rs"])}</p>
      <p>{esc(HOW_CALCULATED["mom_pct"])}</p>
      <p>{esc(HOW_CALCULATED["yoy_pct"])}</p>
      <p>Net SIP accounts added in {esc(latest['month_label'])}:
        <strong>{format_value(latest['net_sip_added_lakh'])} lakh</strong>.
        Year-on-year change for new SIPs:
        <strong>{format_pct_change(latest['yoy_new_pct'])}</strong>
        (year-on-year needs 13 months of data).</p>
    </details>

    <div class="ledger-head">
      <div>
        <h3>Monthly AMFI SIP Ledger</h3>
        <p class="caption">Monthly industry totals from the loaded
          file. Unreleased or missing disclosures are marked
          explicitly.</p>
      </div>
      <div class="mono">File: data/sip_monthly.csv</div>
    </div>
    {_ledger_html(sip)}
    <p class="caption">Source for every row is on the Data Quality
      &amp; Sources page. Avg. Ticket = total SIP contribution ÷
      contributing accounts.</p>

    <details class="card details-card">
      <summary>See month-on-month changes behind the charts</summary>
      {_table_html(mom)}
      <p class="caption">Cells marked Data not available mean the
        source file has no value for that month.</p>
    </details>
    """


# ----------------------------------------------------------------------
# Page 2: Peer AMC View
# ----------------------------------------------------------------------

_PEER_STEPS_HTML = """
    <h3>How to add peer AMC data</h3>
    <p><strong>For <code>data/amc_aum.csv</code> (AUM trend and market
      share)</strong></p>
    <ol class="steps">
      <li>Go to the AMFI website, <strong>amfiindia.com</strong>, and
        open the AMFI portal report <strong>Average AUM –
        Fund-wise</strong> (portal.amfiindia.com). Choose the quarter
        you need.</li>
      <li>Use the column <strong>Average AUM excluding Fund of Funds –
        Domestic</strong>. AMFI reports these values in
        <strong>Rs lakhs</strong>, so divide by 100 to get Rs crore
        for <code>aum_cr</code>.</li>
      <li>Add one row per AMC per period: month (use the quarter-end
        month, for example 2026-09), amc_name, aum_cr, category =
        Total, source_name, source_url, date_checked.</li>
      <li>Also add the <strong>Grand Total</strong> row with amc_name =
        Industry Total. Without it, the share chart can only show
        share of the AUM in your file, not industry market share.</li>
      <li>For a monthly trend, repeat for each quarter, or use AMFI's
        monthly AUM reports where available. The chart shows the last
        12 periods present in your file.</li>
    </ol>
    <p><strong>For <code>data/amc_flows.csv</code> (net flows by
      category)</strong></p>
    <ol class="steps">
      <li>Open AMFI's <strong>monthly mutual fund industry update /
        monthly data</strong> for the month you need on amfiindia.com.
        It reports category-wise net inflow or outflow for the
        industry.</li>
      <li>For industry category flows, add rows with amc_name =
        Industry, the category name (for example Flexi Cap),
        net_flow_cr, and the source columns. A negative value means
        net outflow and is kept as negative.</li>
      <li>For AMC-level category flows, use the AMC's published monthly
        factsheet figures where the AMC discloses them, with that
        factsheet as the source. Do not estimate an AMC's flows from
        its AUM change, because market movement also changes AUM.</li>
      <li>Save the file as <code>data/amc_flows.csv</code> (or .xlsx),
        then rebuild the site with
        <code>python build_static.py</code>. No code change is
        needed.</li>
    </ol>
    <p><strong>Where files go:</strong> keep the exact file names
      <code>data/amc_aum.csv</code> and <code>data/amc_flows.csv</code>
      inside the project folder. Every row must keep source_name,
      source_url and date_checked. Page 4 will check the new rows
      automatically.</p>
"""


def _peer_payload(data):
    """All peer data the static page needs, as one JSON-ready dict.

    Tables are computed for every AMC in the files with the same
    metrics functions the Streamlit app uses; the page's JavaScript
    then slices them for the selected base AMC and peers.
    """
    aum = data["amc_aum"]
    flows = data["amc_flows"]
    if aum.empty and flows.empty:
        return None

    amcs = sorted(
        set(aum["amc_name"].dropna()) | set(flows["amc_name"].dropna()))
    amcs = [a for a in amcs
            if str(a).strip().lower() not in INDUSTRY_NAMES]

    default_base = amcs[0] if amcs else ""
    if not aum.empty and amcs:
        latest_aum = aum[aum["month"] == aum["month"].max()]
        latest_aum = latest_aum[latest_aum["amc_name"].isin(amcs)]
        if not latest_aum.empty:
            default_base = str(latest_aum.loc[
                latest_aum["aum_cr"].idxmax(), "amc_name"])

    categories = (sorted(set(aum["category"].dropna()))
                  if not aum.empty else [])
    default_category = ("Total" if "Total" in categories
                        else (categories[0] if categories else ""))

    by_category = {}
    for category in categories:
        trend = aum_trend_table(aum, amcs, category)
        share, basis = market_share_table(aum, amcs, category)
        labels = ([str(x) for x in trend["month_label"]]
                  if not trend.empty else [])
        by_category[category] = {
            "labels": labels,
            "aum": {amc: [_num_or_none(v) for v in trend[amc]]
                    if not trend.empty and amc in trend.columns else []
                    for amc in amcs},
            "share": {amc: [_num_or_none(v) for v in share[amc]]
                      if not share.empty and amc in share.columns else []
                      for amc in amcs},
            "basis": basis,
        }

    flows_payload = None
    if not flows.empty:
        flow_amcs = sorted(set(flows["amc_name"].dropna()))
        latest_month = flows["month"].max()
        latest_label = pd.Timestamp(latest_month).strftime("%b %Y")
        by_cat = flows_by_category_table(flows, flow_amcs)
        totals = flows_last_12m_by_category(flows, flow_amcs)
        flows_payload = {
            "amcs": [str(a) for a in flow_amcs],
            "monthLabel": latest_label,
            "categories": ([str(x) for x in by_cat["category"]]
                           if not by_cat.empty else []),
            "values": {str(amc): [_num_or_none(v) for v in by_cat[amc]]
                       if not by_cat.empty and amc in by_cat.columns
                       else [] for amc in flow_amcs},
            "totalsCategories": ([str(x) for x in totals["category"]]
                                 if not totals.empty else []),
            "totals": {str(amc): [_num_or_none(v) for v in totals[amc]]
                       if not totals.empty and amc in totals.columns
                       else [] for amc in flow_amcs},
            "sourceLine": _amc_source_line(flows),
        }

    return {
        "amcs": [str(a) for a in amcs],
        "defaultBase": default_base,
        "categories": [str(c) for c in categories],
        "defaultCategory": str(default_category),
        "byCategory": by_category,
        "aumSourceLine": _amc_source_line(aum),
        "flows": flows_payload,
        "colours": PEER_COLOURS,
    }


def _page_peer(data, peer):
    intro = """
    <h2>Peer AMC View</h2>
    <p>This page compares your AMC with up to 3 peer AMCs using
      <strong>only</strong> the numbers in <code>data/amc_aum.csv</code>
      and <code>data/amc_flows.csv</code>. If a number is not in those
      files, it is not shown.</p>
    """
    if peer is None:
        return intro + f"""
    <div class="alert alert-warn">Data not available yet. Both AMC
      files have headers only, so no peer comparison can be shown.
      This is deliberate: the project never fills peer numbers from
      memory or news.</div>
    {_PEER_STEPS_HTML}
    <details class="card details-card">
      <summary>See the exact file formats</summary>
      <p><strong>amc_aum.csv</strong> columns: month, amc_name, aum_cr,
        category, source_name, source_url, date_checked</p>
      <p><strong>amc_flows.csv</strong> columns: month, amc_name,
        net_flow_cr, category, source_name, source_url, date_checked</p>
      <p>Example shape only (not data): 2026-09, Your AMC Name,
        &lt;aum_cr from AMFI&gt;, Total, AMFI Average AUM Fund-wise,
        https://portal.amfiindia.com, &lt;date you checked&gt;</p>
    </details>
    """

    return intro + """
    <div class="peer-controls card">
      <div class="control">
        <label for="peerBase">Select your AMC (base AMC for
          comparison)</label>
        <select id="peerBase"></select>
        <p class="caption">Any AMC can use this page: choose your AMC
          as the base, then compare it with up to 3 peers from your
          file.</p>
      </div>
      <div class="control">
        <label>Select up to 3 peer AMCs</label>
        <div id="peerPeers" class="peer-checks"></div>
      </div>
      <div class="control" id="peerCategoryWrap">
        <label for="peerCategory">AUM category</label>
        <select id="peerCategory"></select>
      </div>
    </div>

    <h3>AUM trend and market share (last 12 periods in your file)</h3>
    <div id="peerLineArea"></div>
    <p class="caption">Interactive chart: switch between AUM Trend and
      Market Share, click an AMC in the legend to isolate it, and hover
      a month to compare all shown AMCs. Each AUM point is the aum_cr
      value from your file for that AMC, month and category; gaps mean
      Data not available for that month.</p>
    <p class="caption" id="peerBasis"></p>
    <div id="peerTrendTable"></div>

    <h3>Net flows by category</h3>
    <div id="peerFlowsArea"></div>
    <p class="caption">Interactive chart: click an AMC in the legend to
      isolate it, and hover a category for its breakdown. How this is
      calculated: each bar is the net_flow_cr value from your file.
      Negative bars are net outflows. Net flow = money in minus money
      out, as reported by the source; it is never estimated from AUM
      change.</p>
    <div id="peerFlowsTable"></div>
    """


# ----------------------------------------------------------------------
# Page 3: CRM Enhancement Ideas
# ----------------------------------------------------------------------

def _page_crm(data):
    ideas = data["crm_ideas"]
    parts = ["""
    <h2>CRM Enhancement Ideas</h2>
    <div class="alert alert-info">These are ideas based on public data.
      They were not built from any AMC's internal CRM, so they are
      assumptions to be tested.</div>
    """]
    if ideas.empty:
        parts.append(
            '<div class="alert alert-warn">Data not available. Add 5 '
            'rows to data/crm_ideas.csv with columns: idea_name, '
            'data_signal, how_it_would_work, team_benefit.</div>')
        return "".join(parts)
    if len(ideas) != 5:
        parts.append(
            f'<div class="alert alert-warn">This page should show '
            f'exactly 5 ideas. data/crm_ideas.csv currently has '
            f'{len(ideas)} row(s). Please edit the CSV so it has 5 '
            f'rows.</div>')
    table = ideas.copy()
    table.columns = ["Idea", "Data signal that supports it",
                     "How it would work", "Team that benefits"]
    parts.append(_table_html(table))
    parts.append("""
    <p class="caption">To edit these ideas, change data/crm_ideas.csv
      and rebuild the site with <code>python build_static.py</code>.
      No code change is needed. Numbers in the Data signal column
      refer to the Aug–Nov 2026 data on Page 1; update them after
      verifying the SIP data on amfiindia.com and adding more
      months.</p>
    <h3>How to test these ideas</h3>
    <ul class="sentences">
      <li>Start with one idea and one distributor group, so the result
        can be compared with a similar group that did not get it.</li>
      <li>Measure the outcome the idea targets: closure rate, new
        SIPs, save rate at stop request, renewal rate, or restarted
        SIPs.</li>
      <li>Record reason codes for every closure, so the next version
        of this page can use tested reasons instead of
        assumptions.</li>
      <li>Stop or change an idea if the measured outcome does not
        improve. An idea that cannot be measured should not be
        scaled.</li>
    </ul>
    """)
    return "".join(parts)


# ----------------------------------------------------------------------
# Page 4: Data Quality & Sources
# ----------------------------------------------------------------------

def _page_quality(data, sip, findings):
    summary = summarise_findings(findings)
    frame = findings_to_frame(findings)
    all_sources = pd.concat(
        [
            sources_table(sip, "sip_monthly"),
            sources_table(data["amc_flows"], "amc_flows"),
            sources_table(data["amc_aum"], "amc_aum"),
        ],
        ignore_index=True,
    )
    empty_notes = "".join(
        f"<p><strong>{esc(label)}</strong> — Data not available yet. "
        f"The file has headers only.</p>"
        for label, part in [("sip_monthly", sip),
                            ("amc_flows", data["amc_flows"]),
                            ("amc_aum", data["amc_aum"])]
        if part.empty)
    recon = reconciliation_table(sip)
    return f"""
    <h2>Data Quality &amp; Sources</h2>
    <p>This page shows where every number came from and what the
      automatic checks found. If a value is missing, the site shows
      <strong>Data not available</strong>. No number is filled in or
      guessed.</p>
    {_metric_cards([
        ("Errors to fix", summary["error"]),
        ("Warnings to check", summary["warning"]),
        ("Information notes", summary["info"]),
        ("Checks passed", summary["pass"]),
    ])}
    <p class="caption">Errors must be fixed in the CSV files. Warnings
      should be checked against the source. Information notes explain
      empty or allowed values. Passed checks need no action.</p>

    <h3>What the checks found</h3>
    {_table_html(frame, level_column="Level")}

    <h3>Missing values</h3>
    <p>An empty cell stays empty. Charts and averages skip that month
      instead of inventing a value.</p>
    {_table_html(missing_values_table(sip))}

    <h3>Reconciliation check</h3>
    <p>For each month: <strong>new SIPs − closed SIPs</strong> should
      equal the <strong>change in outstanding SIP accounts</strong>. A
      difference up to {RECONCILIATION_TOLERANCE_LAKH} lakh is allowed
      for rounding.</p>
    {_table_html(recon) if not recon.empty else
     '<p class="note">Data not available. Reconciliation needs at '
     'least 2 months.</p>'}

    <h3>Sources</h3>
    <p>Every row in every file carries its own source name, link and
      date checked. The table below groups rows by source.</p>
    {_table_html(all_sources, link_column="Link")
     if not all_sources.empty else
     '<p class="note">Data not available. No source rows were '
     'loaded.</p>'}
    {empty_notes}

    <h3>Limits of this project</h3>
    <ul class="sentences">
      <li><strong>Public data only.</strong> Every number comes from
        files downloaded from public sources and placed in the
        <code>data</code> folder.</li>
      <li><strong>SIP counts are plans, not unique investors.</strong>
        One investor can hold many SIPs, so account counts must not
        be read as people.</li>
      <li><strong>Every number is only as good as its source.</strong>
        The loaded Aug–Nov 2026 rows were verified against AMFI's SIP
        page and monthly notes; check any new row on amfiindia.com
        the same way before presenting it.</li>
      <li><strong>No access to company internal data.</strong> This
        project has not seen any AMC's CRM or internal sales data.
        CRM ideas are assumptions to be tested, not descriptions of
        their systems.</li>
      <li><strong>No confident claims about why investors stop
        SIPs.</strong> The data shows what changed. Possible reasons
        are labelled as possible reasons to test.</li>
    </ul>
    """


# ----------------------------------------------------------------------
# Page 5: Summary & Download
# ----------------------------------------------------------------------

def _page_summary(sip):
    parts = ["""
    <h2>Summary &amp; Download</h2>
    <p>One-page summary of the project. Every number below comes from
      the files in the data folder and can be traced on the Data
      Quality &amp; Sources page.</p>
    <h3>Main question</h3>
    """]
    parts.append(
        f'<div class="alert alert-info">{esc(MAIN_QUESTION)}</div>')
    if not sip.empty:
        latest = sip.iloc[-1]
        parts.append(_metric_cards([
            ("Latest stoppage ratio",
             format_value(latest["stoppage_ratio_pct"], suffix="%")),
            ("Latest new SIPs (lakh)",
             format_value(latest["new_sip_lakh"])),
            ("Latest closed SIPs (lakh)",
             format_value(latest["closed_or_matured_lakh"])),
            ("Latest avg contribution",
             ("Rs " + format_value(latest["avg_contribution_rs"])
              if not pd.isna(latest["avg_contribution_rs"])
              else "Data not available")),
        ]))
        parts.append(
            f'<p class="caption">Latest month in the data: '
            f"{esc(latest['month_label'])}. Full charts are on Page 1, "
            f"SIP Health.</p>")
    findings = "".join(
        f"<li><strong>{i}.</strong> {esc(f)}</li>"
        for i, f in enumerate(three_findings(sip), 1))
    recommendations = "".join(
        f"<li><strong>{i}.</strong> {esc(r)}</li>"
        for i, r in enumerate(three_recommendations(sip), 1))
    parts.append(f"""
    <h3>3 findings</h3>
    <ol class="numbered">{findings}</ol>
    <h3>3 recommendations</h3>
    <ol class="numbered">{recommendations}</ol>
    <p class="caption">Recommendations are actions to test. Possible
      reasons for closures stay labelled as possible reasons to test
      until reason-code data proves them.</p>

    <h3>Download</h3>
    <div class="download-row">
      <div class="download-box">
        <a class="btn btn-primary" href="downloads/sip_intelligence_export.xlsx"
           download>Download Excel (data, metrics, sources)</a>
        <p class="caption">Sheets: Summary, SIP_Monthly_Clean,
          SIP_Metrics, Formulas, AMC_AUM, AMC_Flows, CRM_Ideas,
          Data_Quality, Sources.</p>
      </div>
      <div class="download-box">
        <a class="btn" href="downloads/sip_intelligence_summary.txt"
           download>Download summary (text file)</a>
        <p class="caption">Plain text: question, findings,
          recommendations, key numbers, data-quality warnings, sources
          and limits.</p>
      </div>
    </div>

    <h3>Before you present or deploy this</h3>
    <ol class="numbered">
      <li>Verify every new row on amfiindia.com and update source_name,
        source_url and date_checked in the CSV.</li>
      <li>Add more months to <code>data/sip_monthly.csv</code> so
        trends and year-on-year changes can be read.</li>
      <li>Fill <code>data/amc_aum.csv</code> and
        <code>data/amc_flows.csv</code> from AMFI downloads (steps are
        on Page 2) to unlock the peer view.</li>
      <li>Run the tests once yourself:
        <code>python -m unittest discover -s tests -v</code></li>
      <li>Be ready to explain one formula, one data-quality check, and
        one CRM idea in your own words.</li>
    </ol>
    """)
    return "".join(parts)


# ----------------------------------------------------------------------
# Styles and page script
# ----------------------------------------------------------------------

_CSS = """
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body { margin: 0; background: #F5FAF8; color: #171D1C;
         font-family: 'Commissioner', sans-serif; font-size: 15px;
         line-height: 1.5; }
  .wrap { max-width: 1280px; margin: 0 auto; padding: 18px 16px 8px; }
  h2 { font-family: 'Space Grotesk', sans-serif; font-size: 22px;
       letter-spacing: -0.2px; margin: 6px 0 8px; }
  h3 { font-family: 'Space Grotesk', sans-serif; font-size: 18px;
       letter-spacing: -0.2px; margin: 20px 0 8px; }
  p { margin: 6px 0; }
  code { font-family: 'Space Mono', monospace; font-size: 0.92em;
         background: #F0F5F3; padding: 1px 5px; border-radius: 4px; }
  a { color: #004532; font-weight: 600; }
  .card { background: #FFFFFF; border: 1px solid #BEC9C2;
          border-radius: 8px; padding: 16px; margin: 14px 0; }
  .card h3 { margin-top: 0; }
  .caption { font-size: 12px; color: #3F4944; margin: 6px 0; }
  .note { color: #3F4944; }
  .mono { font-family: 'Space Mono', monospace; font-size: 12px;
          color: #3F4944; }
  .rs { font-family: 'Commissioner', sans-serif; }
  .c-orange { color: #9B4500; } .c-green { color: #004532; }
  .c-dark { color: #171D1C; } .c-muted { color: #3F4944; }

  /* Header */
  .app-header { display: flex; align-items: center; gap: 12px;
    flex-wrap: wrap; justify-content: space-between;
    margin-bottom: 12px; }
  .brand-row { display: flex; align-items: center; gap: 10px; }
  .brand-mark { width: 36px; height: 36px; border-radius: 6px;
    background: #004532; display: flex; align-items: center;
    justify-content: center; flex-shrink: 0; }
  .brand-name { font-family: 'Space Grotesk', sans-serif;
    font-weight: 700; font-size: 18px; }
  .brand-sub { font-size: 12px; color: #3F4944; margin-top: 1px; }
  .header-actions { display: flex; gap: 8px; flex-wrap: wrap; }
  .badge { display: inline-flex; align-items: center; gap: 6px;
    padding: 3px 10px; border-radius: 9999px; font-size: 12px;
    font-weight: 600; }
  .badge-success { background: #D1FAE5; color: #064E3B; }
  .badge-warn { background: #FFDBCA; color: #682C00; }
  .badge-dot { width: 8px; height: 8px; border-radius: 9999px;
    display: inline-block; }
  .btn { display: inline-block; padding: 8px 16px; border-radius: 6px;
    border: 1px solid #BEC9C2; background: #FFFFFF; color: #171D1C;
    font-family: 'Commissioner', sans-serif; font-weight: 600;
    font-size: 14px; text-decoration: none; cursor: pointer;
    text-align: center; }
  .btn:hover { background: #F0F5F3; }
  .btn-primary { background: #004532; color: #FFFFFF;
    border-color: #004532; }
  .btn-primary:hover { background: #065F46; }
  .btn-soft { background: #F0F5F3; color: #004532; white-space: normal; }

  /* Top tab navigation */
  .topnav { background: #FFFFFF; border: 1px solid #BEC9C2;
    border-radius: 8px; padding: 2px 10px; margin-bottom: 14px;
    display: flex; flex-wrap: wrap; gap: 2px; }
  .topnav button { background: none; border: none; cursor: pointer;
    padding: 10px 12px; font-family: 'Commissioner', sans-serif;
    font-weight: 600; font-size: 14px; color: #3F4944;
    border-bottom: 2px solid transparent; }
  .topnav button:hover { color: #004532; }
  .topnav button.active { color: #004532;
    border-bottom: 2px solid #004532; }
  .page-section { display: none; }
  .page-section.active { display: block; }

  /* Alerts */
  .alert { border-radius: 8px; padding: 12px 16px; margin: 12px 0;
    border: 1px solid #BEC9C2; background: #FFFFFF; }
  .alert-warn { background: #FFF4EC; border-color: #E8C39A;
    color: #682C00; }
  .alert-info { background: #EFF6F2; border-color: #BEC9C2;
    color: #004532; }

  /* Diagnosis banner */
  .diag-flex { display: flex; gap: 16px; flex-wrap: wrap; }
  .diag-main { flex: 1 1 480px; min-width: 0; }
  .diag-cta { flex: 0 1 240px; display: flex; align-items: center; }
  .diag-source { margin-top: 6px; }
  .diag-headline { font-family: 'Space Grotesk', sans-serif;
    font-weight: 600; font-size: 22px; line-height: 28px;
    margin: 8px 0 6px; }
  .diag-para { font-size: 14px; line-height: 20px; color: #3F4944;
    margin: 0; }

  /* Health layout: chart + KPI stack */
  .health-grid { display: grid; grid-template-columns: 8fr 4fr;
    gap: 16px; align-items: start; margin: 14px 0; }
  .chart-frame { width: 100%; border: none; display: block;
    min-height: 480px; }
  .kpi-grid { display: flex; flex-direction: column; gap: 12px; }
  .kpi-card { background: #FFFFFF; border: 1px solid #BEC9C2;
    border-radius: 8px; padding: 14px 16px; }
  .kpi-top { display: flex; justify-content: space-between;
    align-items: center; gap: 8px; }
  .kpi-title { font-weight: 600; font-size: 13px; color: #3F4944; }
  .kpi-month { font-family: 'Space Mono', monospace; font-size: 12px;
    color: #3F4944; }
  .kpi-mid { display: flex; justify-content: space-between;
    align-items: baseline; gap: 8px; margin: 4px 0; }
  .kpi-value { font-family: 'Space Mono', monospace; font-weight: 700;
    font-size: 28px; letter-spacing: -0.3px; }
  .kpi-delta { font-weight: 600; font-size: 12px; white-space: nowrap; }
  .kpi-desc { font-size: 12px; line-height: 17px; color: #3F4944;
    margin: 0 0 8px; }
  .kpi-foot { border-top: 1px solid #BEC9C2; padding-top: 6px;
    font-family: 'Space Mono', monospace; font-size: 11px;
    color: #3F4944; white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }

  /* Lists, details, metrics */
  .sentences { margin: 6px 0; padding-left: 20px; }
  .sentences li { margin: 4px 0; }
  .numbered { margin: 6px 0; padding-left: 22px; }
  .numbered li { margin: 6px 0; }
  .steps li { margin: 6px 0; }
  details.details-card summary { cursor: pointer; font-weight: 600;
    font-family: 'Space Grotesk', sans-serif; font-size: 16px; }
  .metric-row { display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px; margin: 12px 0; }
  .metric-card { background: #FFFFFF; border: 1px solid #BEC9C2;
    border-radius: 8px; padding: 14px 16px; }
  .metric-label { font-weight: 600; font-size: 13px; color: #3F4944; }
  .metric-value { font-family: 'Space Mono', monospace;
    font-size: 1.7rem; margin-top: 4px; }

  /* Tables */
  .table-wrap { overflow-x: auto; background: #FFFFFF;
    border: 1px solid #BEC9C2; border-radius: 8px; margin: 10px 0; }
  table.data-table { width: 100%; border-collapse: collapse;
    font-size: 13px; }
  table.data-table th { background: #F0F5F3;
    border-bottom: 1px solid #BEC9C2; padding: 10px 12px;
    font-size: 11px; font-weight: 600; color: #3F4944;
    text-align: left; white-space: nowrap; }
  table.data-table td { padding: 10px 12px;
    border-bottom: 1px solid #DEE4E2; vertical-align: top; }
  table.data-table tr:last-child td { border-bottom: none; }
  .lvl { display: inline-block; padding: 2px 8px; border-radius: 9999px;
    font-size: 11px; font-weight: 600; }
  .lvl-error { background: #FFDAD6; color: #93000A; }
  .lvl-warning { background: #FFDBCA; color: #682C00; }
  .lvl-info { background: #F0F5F3; color: #004532; }
  .lvl-pass { background: #D1FAE5; color: #064E3B; }

  /* Ledger */
  .ledger-head { display: flex; justify-content: space-between;
    align-items: flex-start; gap: 12px; flex-wrap: wrap; }
  .ledger-wrap { overflow-x: auto; background: #FFFFFF;
    border: 1px solid #BEC9C2; border-radius: 8px; }
  table.ledger { width: 100%; min-width: 720px;
    border-collapse: collapse; }
  table.ledger th { background: #F0F5F3;
    border-bottom: 1px solid #BEC9C2; padding: 10px 12px;
    font-size: 11px; font-weight: 600; color: #3F4944;
    text-align: right; white-space: nowrap; }
  table.ledger th:first-child { text-align: left; }
  table.ledger td { padding: 10px 12px;
    border-bottom: 1px solid #DEE4E2;
    font-family: 'Space Mono', monospace; font-size: 13px;
    text-align: right; white-space: nowrap; }
  table.ledger td:first-child { text-align: left;
    font-family: 'Commissioner', sans-serif; font-size: 14px; }
  table.ledger tr:last-child td { border-bottom: none; }
  table.ledger tr.prov td { background: #F0F5F3; color: #3F4944;
    font-size: 12px; }

  /* Peer controls */
  .peer-controls { display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 16px; }
  .peer-controls label { font-weight: 600; font-size: 13px;
    color: #3F4944; display: block; margin-bottom: 6px; }
  .peer-controls select { width: 100%; padding: 8px 10px;
    border: 1px solid #BEC9C2; border-radius: 6px;
    font-family: 'Commissioner', sans-serif; font-size: 14px;
    background: #FFFFFF; }
  .peer-checks { display: flex; flex-direction: column; gap: 6px; }
  .peer-checks label { font-weight: 400; color: #171D1C;
    display: flex; align-items: center; gap: 8px; margin: 0;
    cursor: pointer; }

  /* Downloads + footer */
  .download-row { display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 16px; margin: 12px 0; }
  .footer-line { border-top: 1px solid #BEC9C2; margin-top: 28px;
    padding: 12px 0 20px; display: flex; justify-content: space-between;
    flex-wrap: wrap; gap: 8px; font-size: 12px; color: #3F4944; }

  /* Mobile: KPI grid 2x2 above the chart */
  @media (max-width: 900px) {
    .health-grid { grid-template-columns: 1fr; }
    .health-kpis { order: -1; }
    .kpi-grid { display: grid; grid-template-columns: 1fr 1fr;
      gap: 8px; }
    .kpi-value { font-size: 22px; }
    .kpi-desc { display: none; }
  }
  @media (max-width: 640px) {
    .brand-sub { display: none; }
    .diag-headline { font-size: 19px; line-height: 25px; }
  }
"""

_PAGE_JS = """
(function () {
  var PAGES = ["health", "peer", "crm", "quality", "summary"];
  function showPage(name) {
    if (PAGES.indexOf(name) === -1) name = "health";
    PAGES.forEach(function (p) {
      var section = document.getElementById("page-" + p);
      if (section) section.classList.toggle("active", p === name);
    });
    document.querySelectorAll(".topnav button").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-page") === name);
    });
    if (window.location.hash !== "#" + name) {
      history.replaceState(null, "", "#" + name);
    }
    fitAllFrames();
  }
  document.querySelectorAll(".topnav button").forEach(function (b) {
    b.addEventListener("click", function () {
      showPage(b.getAttribute("data-page"));
    });
  });
  document.querySelectorAll("[data-goto]").forEach(function (b) {
    b.addEventListener("click", function () {
      showPage(b.getAttribute("data-goto"));
      window.scrollTo({ top: 0, behavior: "smooth" });
    });
  });
  window.addEventListener("hashchange", function () {
    showPage(window.location.hash.replace("#", ""));
  });

  function fitFrame(frame) {
    try {
      var doc = frame.contentDocument;
      if (!doc) return;
      var h = Math.max(doc.documentElement.scrollHeight,
                       doc.body ? doc.body.scrollHeight : 0);
      if (h > 0) frame.style.height = h + "px";
    } catch (e) { /* same-origin frames only; ignore failures */ }
  }
  function fitAllFrames() {
    document.querySelectorAll("iframe.chart-frame").forEach(fitFrame);
  }
  document.querySelectorAll("iframe.chart-frame").forEach(function (f) {
    f.addEventListener("load", function () {
      fitFrame(f);
      [150, 400, 900].forEach(function (ms) {
        setTimeout(function () { fitFrame(f); }, ms);
      });
    });
  });
  var resizeTimer;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(fitAllFrames, 120);
  });

  showPage(window.location.hash.replace("#", "") || "health");
})();
"""

_PEER_JS = """
(function () {
  var PEER = window.__PEER_DATA__;
  if (!PEER) return;
  var LINE_TEMPLATE = window.__PEER_LINE_TEMPLATE__;
  var FLOWS_TEMPLATE = window.__PEER_FLOWS_TEMPLATE__;

  var baseSel = document.getElementById("peerBase");
  var peersBox = document.getElementById("peerPeers");
  var catWrap = document.getElementById("peerCategoryWrap");
  var catSel = document.getElementById("peerCategory");
  var lineArea = document.getElementById("peerLineArea");
  var basisEl = document.getElementById("peerBasis");
  var trendTableEl = document.getElementById("peerTrendTable");
  var flowsArea = document.getElementById("peerFlowsArea");
  var flowsTableEl = document.getElementById("peerFlowsTable");

  function fmt(v) {
    if (v === null || v === undefined) return "Data not available";
    return Number(v).toLocaleString("en-IN", {
      minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function escHtml(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function makeFrame(htmlText, title) {
    var f = document.createElement("iframe");
    f.className = "chart-frame";
    f.title = title;
    f.setAttribute("loading", "lazy");
    f.srcdoc = htmlText;
    f.addEventListener("load", function () {
      function fit() {
        try {
          var d = f.contentDocument;
          if (d) f.style.height = Math.max(
            d.documentElement.scrollHeight,
            d.body ? d.body.scrollHeight : 0) + "px";
        } catch (e) {}
      }
      fit(); [150, 400, 900].forEach(function (ms) {
        setTimeout(fit, ms); });
    });
    return f;
  }
  function tableHtml(headers, rows) {
    var head = headers.map(function (h) {
      return "<th>" + escHtml(h) + "</th>"; }).join("");
    var body = rows.map(function (r) {
      return "<tr>" + r.map(function (c) {
        return "<td>" + escHtml(c) + "</td>"; }).join("") + "</tr>";
    }).join("");
    return '<div class="table-wrap"><table class="data-table">' +
      "<thead><tr>" + head + "</tr></thead><tbody>" + body +
      "</tbody></table></div>";
  }

  PEER.amcs.forEach(function (amc) {
    var o = document.createElement("option");
    o.value = amc; o.textContent = amc;
    if (amc === PEER.defaultBase) o.selected = true;
    baseSel.appendChild(o);
  });
  if (PEER.categories.length) {
    PEER.categories.forEach(function (cat) {
      var o = document.createElement("option");
      o.value = cat; o.textContent = cat;
      if (cat === PEER.defaultCategory) o.selected = true;
      catSel.appendChild(o);
    });
  } else {
    catWrap.style.display = "none";
  }

  function rebuildPeerChecks() {
    var base = baseSel.value;
    var previously = {};
    peersBox.querySelectorAll("input").forEach(function (cb) {
      previously[cb.value] = cb.checked; });
    peersBox.innerHTML = "";
    var options = PEER.amcs.filter(function (a) { return a !== base; });
    options.forEach(function (amc, i) {
      var label = document.createElement("label");
      var cb = document.createElement("input");
      cb.type = "checkbox"; cb.value = amc;
      cb.checked = (amc in previously) ? previously[amc] : i < 3;
      cb.addEventListener("change", function () {
        var checked = peersBox.querySelectorAll("input:checked");
        if (checked.length > 3) { cb.checked = false; return; }
        render();
      });
      label.appendChild(cb);
      label.appendChild(document.createTextNode(amc));
      peersBox.appendChild(label);
    });
  }
  function selectedAmcs() {
    var peers = [];
    peersBox.querySelectorAll("input:checked").forEach(function (cb) {
      peers.push(cb.value); });
    return [baseSel.value].concat(peers.slice(0, 3));
  }

  function renderLine(selected) {
    lineArea.innerHTML = "";
    trendTableEl.innerHTML = "";
    basisEl.textContent = "";
    if (!PEER.categories.length) {
      lineArea.innerHTML = '<div class="alert alert-info">Data not ' +
        'available. Add rows to data/amc_aum.csv.</div>';
      return;
    }
    var cat = catSel.value;
    var data = PEER.byCategory[cat];
    if (!data || !data.labels.length) {
      lineArea.innerHTML = '<div class="alert alert-info">Data not ' +
        'available for the selected AMCs and category. Check that ' +
        'amc_name and category match the file exactly.</div>';
      return;
    }
    var series = selected.map(function (amc, i) {
      return { name: amc,
               color: PEER.colours[i % PEER.colours.length],
               aum: data.aum[amc] || [],
               share: data.share[amc] || [] };
    });
    var payload = { labels: data.labels, series: series,
                    category: cat, basis: data.basis,
                    sourceLine: PEER.aumSourceLine,
                    baseAmc: selected[0] };
    lineArea.appendChild(makeFrame(
      LINE_TEMPLATE.replace("__PEER_LINE_JSON__",
                            JSON.stringify(payload)),
      "Peer AUM trend and market share chart"));
    basisEl.textContent = data.basis;
    var rows = data.labels.map(function (label, i) {
      return [label].concat(selected.map(function (amc) {
        return fmt((data.aum[amc] || [])[i]); }));
    });
    trendTableEl.innerHTML = tableHtml(
      ["Month"].concat(selected), rows);
  }

  function renderFlows(selected) {
    flowsArea.innerHTML = "";
    flowsTableEl.innerHTML = "";
    var F = PEER.flows;
    if (!F) {
      flowsArea.innerHTML = '<div class="alert alert-info">Data not ' +
        'available. Add rows to data/amc_flows.csv. AMFI monthly ' +
        'data gives industry category net flows; use amc_name = ' +
        'Industry for those rows.</div>';
      return;
    }
    var flowAmcs = selected.filter(function (a) {
      return F.amcs.indexOf(a) !== -1; });
    if (F.amcs.indexOf("Industry") !== -1) flowAmcs.push("Industry");
    if (!flowAmcs.length) {
      flowsArea.innerHTML = '<div class="alert alert-info">Data not ' +
        'available for the selected AMCs in amc_flows.csv. AMCs ' +
        'present in the flows file: ' + escHtml(F.amcs.join(", ")) +
        '</div>';
      return;
    }
    var keepIdx = [];
    F.categories.forEach(function (cat, i) {
      var any = flowAmcs.some(function (a) {
        var v = (F.values[a] || [])[i];
        return v !== null && v !== undefined; });
      if (any) keepIdx.push(i);
    });
    var categories = keepIdx.map(function (i) { return F.categories[i]; });
    var series = flowAmcs.map(function (amc, i) {
      return { name: amc,
               color: PEER.colours[i % PEER.colours.length],
               values: keepIdx.map(function (idx) {
                 var v = (F.values[amc] || [])[idx];
                 return (v === undefined ? null : v); }) };
    });
    var payload = { categories: categories, series: series,
                    monthLabel: F.monthLabel,
                    sourceLine: F.sourceLine };
    flowsArea.appendChild(makeFrame(
      FLOWS_TEMPLATE.replace("__PEER_FLOWS_JSON__",
                             JSON.stringify(payload)),
      "Net flows by category chart"));
    var rows = F.totalsCategories.map(function (cat, i) {
      return [cat].concat(flowAmcs.map(function (amc) {
        return fmt((F.totals[amc] || [])[i]); }));
    });
    flowsTableEl.innerHTML =
      "<p><strong>Total net flow, last 12 periods in your file" +
      "</strong></p>" + tableHtml(["Category"].concat(flowAmcs), rows);
  }

  function render() {
    var selected = selectedAmcs();
    renderLine(selected);
    renderFlows(selected);
  }
  baseSel.addEventListener("change", function () {
    rebuildPeerChecks(); render();
  });
  catSel.addEventListener("change", render);
  rebuildPeerChecks();
  render();
})();
"""


# ----------------------------------------------------------------------
# Assemble and build
# ----------------------------------------------------------------------

def _index_html(data, sip, findings, peer):
    badge, checked_label, verify_pending = _badge_html(sip)
    nav = "".join(
        f'<button type="button" data-page="{key}">{esc(label)}</button>'
        for key, label in PAGES)
    sections = {
        "health": _page_health(sip),
        "peer": _page_peer(data, peer),
        "crm": _page_crm(data),
        "quality": _page_quality(data, sip, findings),
        "summary": _page_summary(sip),
    }
    sections_html = "".join(
        f'<section class="page-section" id="page-{key}">'
        f"{sections[key]}</section>"
        for key, _ in PAGES)
    right = f"Data checked: {checked_label}" if checked_label else ""
    if verify_pending:
        right += " · verification pending"

    peer_script = ""
    if peer is not None:
        from src.peer_chart_component import (
            _FLOWS_TEMPLATE, _LINE_TEMPLATE)
        peer_script = f"""
  <script>
    window.__PEER_DATA__ = {_js_json(peer)};
    window.__PEER_LINE_TEMPLATE__ = {_js_json(_strip_streamlit_height(_LINE_TEMPLATE))};
    window.__PEER_FLOWS_TEMPLATE__ = {_js_json(_strip_streamlit_height(_FLOWS_TEMPLATE))};
  </script>
  <script>{_PEER_JS}</script>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SIP Checkup — India Mutual Fund SIP Diagnostic</title>
<meta name="description" content="SIP Checkup reads public AMFI data and answers, in simple English, whether India's SIPs are growing or shrinking, what the data says, and what a fund company should do about it.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Commissioner:wght@400;500;600&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>{_CSS}</style>
</head>
<body>
<div class="wrap">
  <header class="app-header">
    <div class="brand-row">
      <div class="brand-mark">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none"
             stroke="#FFFFFF" stroke-width="2.2"
             stroke-linecap="round" stroke-linejoin="round">
          <polyline points="3 12 8 12 11 5 14 19 17 12 21 12"/>
        </svg>
      </div>
      <div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
          <span class="brand-name">SIP Checkup</span>{badge}
        </div>
        <div class="brand-sub">India Mutual Fund SIP Diagnostic
          for AMCs &amp; Financial Institutions</div>
      </div>
    </div>
    <div class="header-actions">
      <a class="btn" href="downloads/sip_intelligence_summary.txt"
         download>Text Brief</a>
      <a class="btn btn-primary"
         href="downloads/sip_intelligence_export.xlsx"
         download>Export Excel</a>
    </div>
  </header>

  <nav class="topnav" aria-label="Pages">{nav}</nav>

  {sections_html}

  <footer class="footer-line">
    <span>SIP Checkup · Built exclusively from public AMFI
      disclosures. No synthetic estimates. Not an official product
      of any AMC.</span>
    <span class="mono">{esc(right)}</span>
  </footer>
</div>
<script>{_PAGE_JS}</script>{peer_script}
</body>
</html>
"""


def build_site(out_dir):
    """Build the complete static site into out_dir.

    Returns a dict of the written file paths (as strings).
    """
    out = Path(out_dir)
    downloads = out / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)

    data = load_all()
    sip = add_metrics(data["sip_monthly"])
    findings = run_all_checks(sip, data["amc_flows"], data["amc_aum"])
    peer = _peer_payload(data)

    written = {}

    chart_path = out / "chart-sip-health.html"
    chart_path.write_text(
        _strip_streamlit_height(
            render_chart_html(build_chart_data(sip))),
        encoding="utf-8")
    written["chart"] = str(chart_path)

    excel_path = downloads / "sip_intelligence_export.xlsx"
    excel_path.write_bytes(build_excel_bytes(data, sip, findings))
    written["excel"] = str(excel_path)

    text_path = downloads / "sip_intelligence_summary.txt"
    text_path.write_text(
        build_summary_text(data, sip, findings), encoding="utf-8")
    written["summary_text"] = str(text_path)

    index_path = out / "index.html"
    index_path.write_text(
        _index_html(data, sip, findings, peer), encoding="utf-8")
    written["index"] = str(index_path)

    return written


def main():
    parser = argparse.ArgumentParser(
        description="Build the static SIP Checkup site.")
    parser.add_argument(
        "--out", default=str(PROJECT_ROOT / "docs"),
        help="Output folder (default: ./docs)")
    args = parser.parse_args()
    written = build_site(args.out)
    for label, path in written.items():
        print(f"Wrote {label}: {path}")


if __name__ == "__main__":
    main()
