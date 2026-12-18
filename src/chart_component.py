"""
Interactive SIP chart component (inline SVG, no chart library).

Builds a self-contained HTML/JS chart in the executive-analytics
style: gradient rounded bars with grow-in animation, dashed
gridlines, segment hover focus with a floating tooltip, clickable
legend toggles, dataset tabs, timeframe pills, and a KPI summary
row that updates with the selected view.

All numbers come from the loaded SIP dataframe. Missing values stay
null in the data and are shown as "Data not available" in tooltips;
nothing is estimated or filled in.
"""

import json

import pandas as pd


def _num_or_none(value):
    """Float value, or None when the source value is missing."""
    if value is None or pd.isna(value):
        return None
    return float(value)


def _period_row(label, short, rows):
    """Aggregate loaded month rows into one chart period.

    Sums use only months present in the file. The stoppage ratio is
    recomputed from the summed closures and new SIPs. The average
    ticket is weighted by contributing accounts over the months
    that have both contribution and contributing-accounts data.
    Nothing is estimated for months that are not loaded.
    """
    def total(key):
        vals = [r[key] for r in rows if r[key] is not None]
        return float(sum(vals)) if vals else None

    new = total("new")
    closed = total("closed")
    ratio = (closed / new * 100) if new and closed is not None else None
    net = (new - closed) if new is not None and closed is not None else None
    avg_rows = [r for r in rows
                if r["contribution"] is not None
                and r["contributing"] is not None]
    if avg_rows:
        avg = (sum(r["contribution"] for r in avg_rows) * 100
               / sum(r["contributing"] for r in avg_rows))
    else:
        avg = None
    return {
        "label": label,
        "short": short,
        "new": new,
        "closed": closed,
        "ratio": ratio,
        "net": net,
        "contribution": total("contribution"),
        "avg": avg,
        "momContribution": None,
        "monthsIncluded": len(rows),
        "avgMonths": len(avg_rows),
    }


def build_chart_data(sip: pd.DataFrame) -> dict:
    """Chart-ready data with Monthly, Quarterly and Yearly views."""
    months = []
    for _, row in sip.iterrows():
        ts = pd.Timestamp(row["month"])
        months.append({
            "label": str(row["month_label"]),
            "short": str(row["month_label"])[:3],
            "key": ts.strftime("%Y-%m"),
            "year": int(ts.year),
            "quarter": int((ts.month - 1) // 3 + 1),
            "new": _num_or_none(row["new_sip_lakh"]),
            "closed": _num_or_none(row["closed_or_matured_lakh"]),
            "ratio": _num_or_none(row["stoppage_ratio_pct"]),
            "net": _num_or_none(row["net_sip_added_lakh"]),
            "contribution": _num_or_none(row["sip_contribution_cr"]),
            "contributing": _num_or_none(
                row["contributing_accounts_lakh"]),
            "avg": _num_or_none(row["avg_contribution_rs"]),
            "momContribution": _num_or_none(row["mom_contribution_pct"]),
            "monthsIncluded": 1,
            "avgMonths": 1 if not pd.isna(
                row["avg_contribution_rs"]) else 0,
        })

    quarterly = []
    seen_q = []
    for m in months:
        qk = (m["year"], m["quarter"])
        if qk not in seen_q:
            seen_q.append(qk)
    for year, quarter in seen_q:
        rows = [m for m in months
                if m["year"] == year and m["quarter"] == quarter]
        quarterly.append(_period_row(
            f"Q{quarter} {year}", f"Q{quarter}", rows))

    yearly = []
    for year in sorted({m["year"] for m in months}):
        rows = [m for m in months if m["year"] == year]
        yearly.append(_period_row(str(year), str(year), rows))

    source_name = ""
    date_checked = ""
    if not sip.empty:
        latest = sip.iloc[-1]
        source_name = str(latest.get("source_name", "") or "").strip()
        date_checked = str(latest.get("date_checked", "") or "").strip()
    return {
        "months": months,
        "views": {
            "monthly": months,
            "quarterly": quarterly,
            "yearly": yearly,
        },
        "sourceName": source_name,
        "dateChecked": date_checked,
    }


def render_chart_html(data: dict) -> str:
    """Full HTML for the interactive chart component."""
    payload = json.dumps(data)
    return _TEMPLATE.replace("__CHART_DATA_JSON__", payload)


_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Commissioner:wght@400;500;600&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Commissioner', sans-serif; color: #171D1C;
         background: transparent; }
  .card { background: #FFFFFF; border: 1px solid #BEC9C2;
          border-radius: 12px; overflow: hidden;
          box-shadow: 0 20px 45px -15px rgba(0,69,50,0.10),
                      0 6px 16px -6px rgba(0,69,50,0.05); }
  .head { padding: 18px 20px 14px; border-bottom: 1px solid #EAEFED; }
  .title-row { display: flex; align-items: center; gap: 10px;
               flex-wrap: wrap; }
  h1 { font-family: 'Space Grotesk', sans-serif; font-size: 20px;
       font-weight: 700; letter-spacing: -0.3px; }
  .live-badge { display: inline-flex; align-items: center; gap: 6px;
    padding: 3px 10px; border-radius: 9999px; font-size: 12px;
    font-weight: 600; background: #D1FAE5; color: #064E3B; }
  .live-dot { width: 7px; height: 7px; border-radius: 9999px;
    background: #047857; animation: pulse 1.6s ease-in-out infinite; }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }
  .subtitle { margin-top: 4px; font-size: 13px; color: #3F4944; }
  .controls { margin-top: 14px; display: flex; flex-wrap: wrap;
    gap: 10px; justify-content: space-between; }
  .pill-group { display: inline-flex; gap: 4px; padding: 4px;
    border-radius: 12px; background: #F0F5F3;
    border: 1px solid #DAE5DE; max-width: 100%; overflow-x: auto;
    scrollbar-width: none; }
  .pill-group::-webkit-scrollbar { display: none; }
  .pill { white-space: nowrap; padding: 6px 12px; border-radius: 8px;
    border: none; background: transparent; font-family: inherit;
    font-size: 13px; font-weight: 500; color: #3F4944;
    cursor: pointer; transition: all 0.2s ease; }
  .pill:hover { color: #004532; }
  .pill.active { background: #004532; color: #FFFFFF;
    box-shadow: 0 2px 6px rgba(0,69,50,0.25); font-weight: 600; }
  .kpi-row { margin-top: 14px; display: grid;
    grid-template-columns: repeat(3, 1fr); gap: 12px; }
  .kpi { padding: 14px; border-radius: 12px; background: #F5FAF8;
    border: 1px solid #DAE5DE; transition: border-color 0.2s ease; }
  .kpi:hover { border-color: #8BD6B7; }
  .kpi-top { display: flex; justify-content: space-between;
    align-items: center; gap: 8px; }
  .kpi-label { display: flex; align-items: center; gap: 7px;
    font-size: 10px; font-weight: 600; letter-spacing: 0.4px;
    text-transform: uppercase; color: #3F4944; white-space: nowrap; }
  .kpi-dot { width: 8px; height: 8px; border-radius: 9999px; }
  .kpi-badge { padding: 2px 8px; border-radius: 9999px;
    font-size: 11px; font-weight: 600;
    font-family: 'Space Mono', monospace; white-space: nowrap; }
  .badge-green { background: #D1FAE5; color: #064E3B; }
  .badge-orange { background: #FFDBCA; color: #682C00; }
  .badge-grey { background: #EAEFED; color: #3F4944; }
  .kpi-value { margin-top: 6px; font-family: 'Space Mono', monospace;
    font-size: 20px; font-weight: 700; letter-spacing: -0.3px;
    white-space: nowrap; }
  .kpi-sub { display: block; font-size: 11px; color: #6F7973;
    margin-top: 2px; font-family: 'Commissioner', sans-serif;
    font-weight: 400; white-space: nowrap; }
  .chart-section { padding: 16px 20px 8px; }
  .legend-row { display: flex; flex-wrap: wrap; gap: 8px;
    align-items: center; justify-content: space-between;
    margin-bottom: 10px; }
  .legend-btns { display: flex; gap: 8px; flex-wrap: wrap; }
  .legend-btn { display: inline-flex; align-items: center; gap: 8px;
    padding: 6px 12px; border-radius: 8px; font-size: 13px;
    font-weight: 500; font-family: inherit; border: 1px solid #BEC9C2;
    background: #FFFFFF; color: #171D1C; cursor: pointer;
    transition: all 0.2s ease; user-select: none; }
  .legend-btn:hover { background: #F0F5F3; }
  .legend-btn.off { opacity: 0.45; }
  .legend-btn.off .legend-name { text-decoration: line-through; }
  .swatch { width: 11px; height: 11px; border-radius: 3px; }
  .swatch-line { width: 16px; height: 3px; border-radius: 2px; }
  .hint { font-size: 12px; color: #6F7973; }
  .switch-wrap { display: inline-flex; align-items: center; gap: 9px;
    font-size: 13px; font-weight: 500; color: #3F4944; cursor: pointer;
    user-select: none; background: none; border: none;
    font-family: inherit; }
  .switch-track { position: relative; display: inline-flex; height: 20px;
    width: 36px; align-items: center; border-radius: 9999px;
    background: #004532; transition: background 0.2s ease; }
  .switch-thumb { display: inline-block; height: 14px; width: 14px;
    border-radius: 9999px; background: #FFFFFF;
    box-shadow: 0 1px 3px rgba(0,0,0,0.25);
    transition: transform 0.2s ease; transform: translateX(19px); }
  .switch-wrap.off .switch-track { background: #BEC9C2; }
  .switch-wrap.off .switch-thumb { transform: translateX(3px); }
  .bar-value-label { transition: opacity 0.25s ease; }
  .bar-highlight { transition: d 0.5s cubic-bezier(0.22,1,0.36,1),
                   opacity 0.25s ease; }
  .view-meta { font-size: 12px; color: #3F4944;
    font-family: 'Space Mono', monospace; white-space: nowrap; }
  #chartWrapper { position: relative; width: 100%; height: 340px;
    user-select: none; }
  #chartSvg { width: 100%; height: 100%; overflow: visible; }
  .bar-path { transition: d 0.5s cubic-bezier(0.22,1,0.36,1),
              opacity 0.25s ease; }
  .segment-group { transition: opacity 0.22s ease; cursor: pointer; }
  .segment-highlight { transition: opacity 0.18s ease; }
  .ratio-line { transition: opacity 0.25s ease; }
  #tooltip { pointer-events: none; position: absolute; top: 0; left: 0;
    z-index: 30; opacity: 0; transition: opacity 0.15s ease-out;
    min-width: 220px; border-radius: 12px;
    background: rgba(255,255,255,0.96); backdrop-filter: blur(6px);
    border: 1px solid #BEC9C2; padding: 13px 14px; font-size: 12px;
    box-shadow: 0 16px 32px -8px rgba(0,69,50,0.22),
                0 4px 12px -4px rgba(0,69,50,0.10); }
  .tip-head { padding-bottom: 8px; margin-bottom: 8px;
    border-bottom: 1px solid #EAEFED; display: flex;
    justify-content: space-between; gap: 12px; }
  .tip-month { font-weight: 600; font-size: 13px; }
  .tip-period { font-size: 10px; font-weight: 600;
    letter-spacing: 0.6px; text-transform: uppercase; color: #6F7973; }
  .tip-row { display: flex; justify-content: space-between; gap: 16px;
    padding: 2px 0; }
  .tip-name { display: flex; align-items: center; gap: 7px;
    color: #3F4944; }
  .tip-val { font-family: 'Space Mono', monospace; font-weight: 700; }
  .tip-diff { margin-top: 8px; padding-top: 8px;
    border-top: 1px solid #EAEFED; display: flex;
    justify-content: space-between; align-items: center; gap: 12px; }
  .foot { padding: 10px 20px; background: #F5FAF8;
    border-top: 1px solid #EAEFED; display: flex; flex-wrap: wrap;
    justify-content: space-between; gap: 8px; font-size: 12px;
    color: #3F4944; }
  .foot .mono { font-family: 'Space Mono', monospace; font-size: 11px; }
  @media (max-width: 560px) {
    .kpi-row { grid-template-columns: 1fr; }
    #chartWrapper { height: 300px; }
    h1 { font-size: 18px; }
    .hint { display: none; }
  }
</style>
</head>
<body>
<main class="card">
  <header class="head">
    <div class="title-row">
      <h1 id="chartTitle">New SIPs vs. Closed SIPs</h1>
      <span class="live-badge"><span class="live-dot"></span>AMFI Data</span>
    </div>
    <p class="subtitle" id="chartSubtitle"></p>
    <div class="controls">
      <div class="pill-group" role="tablist" aria-label="Dataset">
        <button type="button" class="pill dataset-pill" data-dataset="flows">New vs. Closed</button>
        <button type="button" class="pill dataset-pill" data-dataset="contribution">Contribution</button>
        <button type="button" class="pill dataset-pill" data-dataset="avg">Avg. Ticket</button>
      </div>
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <div class="pill-group" role="tablist" aria-label="Period view">
          <button type="button" class="pill view-pill" data-view="monthly">Monthly</button>
          <button type="button" class="pill view-pill" data-view="quarterly">Quarterly</button>
          <button type="button" class="pill view-pill" data-view="yearly">Yearly</button>
        </div>
        <span class="view-meta" id="viewMeta"></span>
      </div>
    </div>
    <div class="kpi-row">
      <div class="kpi">
        <div class="kpi-top">
          <span class="kpi-label"><span class="kpi-dot" style="background:#004532"></span><span id="kpi1Label"></span></span>
          <span class="kpi-badge" id="kpi1Badge"></span>
        </div>
        <div><span class="kpi-value" id="kpi1Value"></span><span class="kpi-sub" id="kpi1Sub"></span></div>
      </div>
      <div class="kpi">
        <div class="kpi-top">
          <span class="kpi-label"><span class="kpi-dot" style="background:#6F7973"></span><span id="kpi2Label"></span></span>
          <span class="kpi-badge" id="kpi2Badge"></span>
        </div>
        <div><span class="kpi-value" id="kpi2Value"></span><span class="kpi-sub" id="kpi2Sub"></span></div>
      </div>
      <div class="kpi">
        <div class="kpi-top">
          <span class="kpi-label"><span class="kpi-dot" style="background:#9B4500"></span><span id="kpi3Label"></span></span>
          <span class="kpi-badge" id="kpi3Badge"></span>
        </div>
        <div><span class="kpi-value" id="kpi3Value"></span><span class="kpi-sub" id="kpi3Sub"></span></div>
      </div>
    </div>
  </header>
  <section class="chart-section">
    <div class="legend-row">
      <div class="legend-btns">
        <button type="button" class="legend-btn" id="legendBtn1">
          <span class="swatch" style="background:linear-gradient(to bottom,#065F46,#004532)"></span>
          <span class="legend-name" id="legendLabel1"></span>
        </button>
        <button type="button" class="legend-btn" id="legendBtn2">
          <span class="swatch" style="background:linear-gradient(to bottom,#9AA69E,#6F7973)"></span>
          <span class="legend-name" id="legendLabel2"></span>
        </button>
        <button type="button" class="legend-btn" id="legendBtn3">
          <span class="swatch-line" style="background:#9B4500"></span>
          <span class="legend-name">Stoppage Ratio</span>
        </button>
      </div>
      <span style="display:inline-flex;align-items:center;gap:14px;flex-wrap:wrap">
        <span class="hint">Click legend to isolate &middot; Hover a period for breakdown</span>
        <button type="button" class="switch-wrap" id="showValuesToggle"
                role="switch" aria-checked="true">
          <span>Show Values</span>
          <span class="switch-track"><span class="switch-thumb"></span></span>
        </button>
      </span>
    </div>
    <div id="chartWrapper">
      <svg id="chartSvg" role="img" aria-label="Interactive SIP chart">
        <defs>
          <linearGradient id="gradNew" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#065F46"></stop>
            <stop offset="100%" stop-color="#004532" stop-opacity="0.92"></stop>
          </linearGradient>
          <linearGradient id="gradClosed" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#9AA69E"></stop>
            <stop offset="100%" stop-color="#6F7973" stop-opacity="0.92"></stop>
          </linearGradient>
        </defs>
        <g id="gridLayer"></g>
        <g id="barsLayer"></g>
        <g id="lineLayer"></g>
        <g id="axisLayer"></g>
      </svg>
      <div id="tooltip"></div>
    </div>
  </section>
  <footer class="foot">
    <span id="footNote"></span>
    <span class="mono" id="footSource"></span>
  </footer>
</main>
<script>
(function () {
  var DATA = __CHART_DATA_JSON__;
  var MONTHS = DATA.months || [];

  var DATASETS = {
    flows: {
      title: "New SIPs vs. Closed SIPs & Stoppage Ratio",
      subtitle: "Monthly SIP registrations against closures (lakh), with the stoppage ratio line. Above 100%, more SIPs closed than started.",
      s1Name: "New SIPs", s2Name: "Closed SIPs", grouped: true, line: true,
      foot: "Stoppage Ratio = Closed SIPs \u00f7 New SIPs Registered"
    },
    contribution: {
      title: "Total SIP Contribution",
      subtitle: "Money collected through SIPs each month, in Rs crore.",
      s1Name: "Contribution", s2Name: "", grouped: false, line: false,
      foot: "SIP contribution as reported in the source file (Rs crore)"
    },
    avg: {
      title: "Average Amount per SIP",
      subtitle: "Average monthly contribution per contributing account, in Rs. Months without contributing-accounts data show no bar.",
      s1Name: "Avg. Amount", s2Name: "", grouped: false, line: false,
      foot: "Avg. Amount = SIP contribution \u00f7 contributing accounts"
    }
  };

  var state = { dataset: "flows", view: "monthly",
                showS1: true, showS2: true, showLine: true,
                showValues: true, hovered: null };

  var svg = document.getElementById("chartSvg");
  var gridLayer = document.getElementById("gridLayer");
  var barsLayer = document.getElementById("barsLayer");
  var lineLayer = document.getElementById("lineLayer");
  var axisLayer = document.getElementById("axisLayer");
  var wrapper = document.getElementById("chartWrapper");
  var tooltip = document.getElementById("tooltip");

  function $(id) { return document.getElementById(id); }

  function fmt(v, dec) {
    if (v === null || v === undefined) return "Data not available";
    return v.toLocaleString("en-IN", {
      minimumFractionDigits: dec, maximumFractionDigits: dec });
  }
  function fmtCompact(v, kind) {
    if (v === null || v === undefined) return "—";
    var a = Math.abs(v), s = v < 0 ? "-" : "";
    if (kind === "lakh") return s + a.toFixed(0) + "L";
    if (kind === "crore") return s + (a >= 1000 ? (a / 1000).toFixed(0) + "k" : a.toFixed(0));
    if (kind === "rs") return s + (a >= 1000 ? (a / 1000).toFixed(1) + "k" : a.toFixed(0));
    return s + a.toFixed(0);
  }
  function pctChange(now, before) {
    if (now === null || before === null || before === 0) return null;
    return (now - before) / before * 100;
  }
  function signed(v, dec) {
    if (v === null || v === undefined) return "Data not available";
    return (v >= 0 ? "+" : "") + v.toFixed(dec) + "%";
  }

  function viewMonths() {
    return (DATA.views && DATA.views[state.view]) || MONTHS;
  }
  function viewMetaText(view) {
    if (!view.length) return "";
    var range = view[0].label + " \u2013 " + view[view.length - 1].label;
    if (state.view === "monthly") {
      return range + " \u00b7 " + MONTHS.length + " months loaded";
    }
    var loaded = view.reduce(function (a, m) {
      return a + (m.monthsIncluded || 1); }, 0);
    return range + " \u00b7 from " + loaded + " loaded months";
  }
  function seriesValues(view, key) {
    return view.map(function (m) { return m[key]; });
  }
  function sumOf(vals) {
    var ok = vals.filter(function (v) { return v !== null; });
    if (!ok.length) return null;
    return ok.reduce(function (a, b) { return a + b; }, 0);
  }
  function firstLast(vals) {
    var ok = vals.filter(function (v) { return v !== null; });
    if (ok.length < 2) return null;
    return pctChange(ok[ok.length - 1], ok[0]);
  }

  function setBadge(el, text, cls) {
    el.textContent = text;
    el.className = "kpi-badge " + cls;
  }

  function updateKPIs(view) {
    var ds = DATASETS[state.dataset];
    $("chartTitle").textContent = ds.title;
    $("chartSubtitle").textContent = ds.subtitle;
    $("legendLabel1").textContent = ds.s1Name;
    $("legendLabel2").textContent = ds.s2Name;
    $("legendBtn2").style.display = ds.grouped ? "" : "none";
    $("legendBtn3").style.display = ds.line ? "" : "none";
    $("footNote").textContent = ds.foot;
    $("viewMeta").textContent = viewMetaText(view);
    var src = DATA.sourceName || "Data not available";
    $("footSource").textContent = "Source: " + src +
      (DATA.dateChecked ? " \u00b7 Checked " + DATA.dateChecked : "");

    if (state.dataset === "flows") {
      var sNew = sumOf(seriesValues(view, "new"));
      var sClosed = sumOf(seriesValues(view, "closed"));
      var net = (sNew !== null && sClosed !== null) ? sNew - sClosed : null;
      var latest = view[view.length - 1] || {};
      $("kpi1Label").textContent = "Total New SIPs";
      $("kpi1Value").textContent = fmt(sNew, 1) + (sNew !== null ? " L" : "");
      $("kpi1Sub").textContent = "period total";
      setBadge($("kpi1Badge"), signed(firstLast(seriesValues(view, "new")), 1),
        (firstLast(seriesValues(view, "new")) || 0) < 0 ? "badge-orange" : "badge-green");
      $("kpi2Label").textContent = "Total Closed SIPs";
      $("kpi2Value").textContent = fmt(sClosed, 1) + (sClosed !== null ? " L" : "");
      $("kpi2Sub").textContent = "period total";
      setBadge($("kpi2Badge"), signed(firstLast(seriesValues(view, "closed")), 1), "badge-grey");
      $("kpi3Label").textContent = "Net SIPs Added";
      $("kpi3Value").textContent = net === null ? "Data not available"
        : (net >= 0 ? "+" : "") + fmt(net, 1) + " L";
      $("kpi3Sub").textContent = "new minus closed";
      setBadge($("kpi3Badge"),
        latest.ratio === null || latest.ratio === undefined ? "Data not available"
          : fmt(latest.ratio, 1) + "% stoppage",
        (latest.ratio || 0) > 100 ? "badge-orange" : "badge-green");
    } else if (state.dataset === "contribution") {
      var sC = sumOf(seriesValues(view, "contribution"));
      var latestC = view[view.length - 1] || {};
      $("kpi1Label").textContent = "Total Contribution";
      $("kpi1Value").textContent = sC === null ? "Data not available" : "\u20B9" + fmt(sC, 0) + " Cr";
      $("kpi1Sub").textContent = "period total";
      setBadge($("kpi1Badge"), signed(firstLast(seriesValues(view, "contribution")), 1),
        (firstLast(seriesValues(view, "contribution")) || 0) < 0 ? "badge-orange" : "badge-green");
      $("kpi2Label").textContent = "Latest Month";
      $("kpi2Value").textContent = latestC.contribution === null || latestC.contribution === undefined
        ? "Data not available" : "\u20B9" + fmt(latestC.contribution, 0) + " Cr";
      $("kpi2Sub").textContent = latestC.label || "";
      setBadge($("kpi2Badge"), signed(latestC.momContribution, 1) + " MoM", "badge-grey");
      $("kpi3Label").textContent = "Monthly Average";
      $("kpi3Value").textContent = sC === null ? "Data not available"
        : "\u20B9" + fmt(sC / view.length, 0) + " Cr";
      $("kpi3Sub").textContent = "per month";
      setBadge($("kpi3Badge"), view.length + " months", "badge-green");
    } else {
      var avgs = seriesValues(view, "avg");
      var okAvgs = avgs.filter(function (v) { return v !== null; });
      var latestA = okAvgs.length ? okAvgs[okAvgs.length - 1] : null;
      var chg = firstLast(avgs);
      $("kpi1Label").textContent = "Latest Avg. Amount";
      $("kpi1Value").textContent = latestA === null ? "Data not available" : "\u20B9" + fmt(latestA, 0);
      $("kpi1Sub").textContent = "per account";
      setBadge($("kpi1Badge"), signed(chg, 1),
        chg !== null && Math.abs(chg) < 2 ? "badge-green" : "badge-grey");
      $("kpi2Label").textContent = "Period Change";
      $("kpi2Value").textContent = chg === null ? "Data not available" : signed(chg, 1);
      $("kpi2Sub").textContent = "first to latest";
      setBadge($("kpi2Badge"), chg !== null && Math.abs(chg) < 2 ? "Stable" : "Moved",
        chg !== null && Math.abs(chg) < 2 ? "badge-green" : "badge-orange");
      var avgMonthsTotal = view.reduce(function (a, m) {
        return a + (m.avgMonths || 0); }, 0);
      $("kpi3Label").textContent = "Months With Data";
      $("kpi3Value").textContent = avgMonthsTotal + " of " + MONTHS.length;
      $("kpi3Sub").textContent = "contributing accounts known";
      setBadge($("kpi3Badge"), okAvgs.length === view.length ? "Complete" : "Gaps shown",
        okAvgs.length === view.length ? "badge-green" : "badge-orange");
    }
  }

  function roundedTopBarPath(x, y, width, height, radius) {
    if (height <= 0.5) {
      return "M " + x + " " + y + " L " + (x + width) + " " + y + " Z";
    }
    var r = Math.min(radius, width / 2, height);
    var bottom = y + height;
    return ["M " + x + " " + bottom,
            "L " + x + " " + (y + r),
            "Q " + x + " " + y + " " + (x + r) + " " + y,
            "L " + (x + width - r) + " " + y,
            "Q " + (x + width) + " " + y + " " + (x + width) + " " + (y + r),
            "L " + (x + width) + " " + bottom, "Z"].join(" ");
  }

  function getNiceMax(maxVal, tickCount) {
    if (maxVal <= 0) return 100;
    var rough = maxVal / tickCount;
    var mag = Math.pow(10, Math.floor(Math.log10(rough)));
    var res = rough / mag, nice = 1;
    if (res > 5) nice = 10; else if (res > 2.5) nice = 5;
    else if (res > 2) nice = 2.5; else if (res > 1) nice = 2;
    return nice * mag * tickCount;
  }

  function el(tag, attrs) {
    var e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }

  var RATIO_MIN = 40, RATIO_MAX = 140;

  function renderChart(animate) {
    var view = viewMonths();
    var ds = DATASETS[state.dataset];
    var rect = wrapper.getBoundingClientRect();
    var width = Math.max(320, Math.floor(rect.width));
    var height = Math.max(260, Math.floor(rect.height));
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);

    var narrow = width < 480;
    var pad = { top: 18, right: ds.line ? 46 : 16, bottom: 36,
                left: narrow ? 46 : 56 };
    var plotW = width - pad.left - pad.right;
    var plotH = height - pad.top - pad.bottom;
    var baselineY = pad.top + plotH;

    var key1 = state.dataset === "flows" ? "new"
      : state.dataset === "contribution" ? "contribution" : "avg";
    var kind = state.dataset === "flows" ? "lakh"
      : state.dataset === "contribution" ? "crore" : "rs";
    var vals = [];
    if (state.showS1) vals = vals.concat(seriesValues(view, key1));
    if (ds.grouped && state.showS2) vals = vals.concat(seriesValues(view, "closed"));
    vals = vals.filter(function (v) { return v !== null; });
    var yMax = getNiceMax(Math.max.apply(null, vals.concat([10])) * 1.08, 4);

    gridLayer.innerHTML = ""; barsLayer.innerHTML = "";
    lineLayer.innerHTML = ""; axisLayer.innerHTML = "";

    var i, ratio, y;
    for (i = 0; i <= 4; i++) {
      ratio = i / 4; y = baselineY - plotH * ratio;
      gridLayer.appendChild(el("line", {
        x1: pad.left, y1: y, x2: width - pad.right, y2: y,
        stroke: "rgba(111,121,115,0.28)", "stroke-width": 1,
        "stroke-dasharray": i === 0 ? "none" : "4 4" }));
      var lab = el("text", { x: pad.left - 10, y: y + 4,
        "text-anchor": "end", fill: "#3F4944",
        "font-size": narrow ? "10" : "11", "font-weight": "500",
        "font-family": "Space Mono, monospace" });
      lab.textContent = fmtCompact(yMax * ratio, kind);
      axisLayer.appendChild(lab);
    }

    function ratioY(r) {
      return baselineY - ((r - RATIO_MIN) / (RATIO_MAX - RATIO_MIN)) * plotH;
    }
    if (ds.line && state.showLine) {
      var ty = ratioY(100);
      lineLayer.appendChild(el("line", {
        x1: pad.left, y1: ty, x2: width - pad.right, y2: ty,
        stroke: "#9B4500", "stroke-width": 1,
        "stroke-dasharray": "4 4", "class": "ratio-line" }));
      var tLab = el("text", { x: width - pad.right + 4, y: ty + 3,
        fill: "#9B4500", "font-size": "9",
        "font-family": "Space Mono, monospace" });
      tLab.textContent = "100%";
      lineLayer.appendChild(tLab);
      [40, 90, 140].forEach(function (r) {
        var rl = el("text", { x: width - pad.right + 4, y: ratioY(r) + 3,
          fill: "#9B4500", "font-size": "9",
          "font-family": "Space Mono, monospace" });
        rl.textContent = r + "%";
        lineLayer.appendChild(rl);
      });
    }

    var count = view.length;
    var segmentW = plotW / Math.max(count, 1);
    var bothVisible = ds.grouped && state.showS1 && state.showS2;
    var groupMaxW = Math.min(segmentW * 0.68, 76);
    var innerGap = Math.max(4, Math.min(8, groupMaxW * 0.12));
    var barW = bothVisible ? (groupMaxW - innerGap) / 2
      : Math.min(groupMaxW * 0.62, 36);
    var radius = Math.min(6, barW * 0.35);
    var pending = [];
    var linePts = [];

    view.forEach(function (m, idx) {
      var segX = pad.left + idx * segmentW;
      var cx = segX + segmentW / 2;
      var g = el("g", { "class": "segment-group", "data-index": idx });
      var hp = Math.max(4, segmentW * 0.08);
      g.appendChild(el("rect", {
        x: segX + hp, y: pad.top - 4, width: segmentW - hp * 2,
        height: plotH + 4, rx: 10, fill: "rgba(0,69,50,0.06)",
        opacity: "0", "class": "segment-highlight" }));

      function topEdgePath(x, y, w, h, r) {
        if (h <= 2) return "M " + x + " " + y + " L " + (x + w) + " " + y;
        var rad = Math.min(r, w / 2, h), inset = 0.75;
        return ["M " + (x + inset) + " " + (y + rad),
                "Q " + (x + inset) + " " + (y + inset) + " " + (x + rad) + " " + (y + inset),
                "L " + (x + w - rad) + " " + (y + inset),
                "Q " + (x + w - inset) + " " + (y + inset) + " " + (x + w - inset) + " " + (y + rad)
               ].join(" ");
      }
      function addBar(x, v, grad, labelText) {
        if (v === null || v === undefined) return;
        var h = (v / yMax) * plotH;
        var target = roundedTopBarPath(x, baselineY - h, barW, h, radius);
        var start = animate
          ? roundedTopBarPath(x, baselineY, barW, 0, radius) : target;
        var bar = el("path", { d: start, fill: grad, "class": "bar-path" });
        g.appendChild(bar);
        var hlTarget = topEdgePath(x, baselineY - h, barW, h, radius);
        var hlStart = animate
          ? topEdgePath(x, baselineY, barW, 0, radius) : hlTarget;
        var hl = el("path", { d: hlStart, fill: "none",
          stroke: "rgba(255,255,255,0.35)", "stroke-width": 1.25,
          "class": "bar-highlight" });
        g.appendChild(hl);
        if (animate) {
          pending.push({ el: bar, d: target });
          pending.push({ el: hl, d: hlTarget });
        }
        if (state.showValues && labelText) {
          var vl = el("text", { x: x + barW / 2, y: baselineY - h - 7,
            "text-anchor": "middle", fill: "#171D1C",
            "font-size": narrow ? "9" : "10.5", "font-weight": "600",
            "font-family": "Space Mono, monospace",
            "class": "bar-value-label" });
          vl.textContent = labelText;
          g.appendChild(vl);
        }
      }
      var bar1X = bothVisible ? cx - innerGap / 2 - barW : cx - barW / 2;
      var bar2X = bothVisible ? cx + innerGap / 2 : cx - barW / 2;
      if (state.showS1) addBar(bar1X, m[key1], "url(#gradNew)",
        m[key1] === null || m[key1] === undefined ? "" : fmtCompact(m[key1], kind));
      if (ds.grouped && state.showS2) addBar(bar2X, m.closed, "url(#gradClosed)",
        m.closed === null || m.closed === undefined ? "" : fmtCompact(m.closed, kind));

      if (state.dataset === "avg" && (m.avg === null || m.avg === undefined)) {
        var pillW = Math.min(Math.max(92, segmentW * 0.8), 150);
        g.appendChild(el("rect", { x: cx - pillW / 2, y: baselineY - 42,
          width: pillW, height: 24, rx: 12, fill: "rgba(0,69,50,0.03)",
          stroke: "#BEC9C2", "stroke-width": 1,
          "stroke-dasharray": "3 3" }));
        var na = el("text", { x: cx, y: baselineY - 26,
          "text-anchor": "middle", fill: "#3F4944", "font-size": "10",
          "font-weight": "500", "font-family": "Commissioner, sans-serif" });
        na.textContent = "No data loaded";
        g.appendChild(na);
        g.appendChild(el("rect", { x: cx - barW / 2, y: baselineY - 3,
          width: barW, height: 3, rx: 1.5, fill: "rgba(111,121,115,0.4)" }));
      }

      g.appendChild(el("rect", { x: segX, y: pad.top,
        width: segmentW, height: plotH + 24, fill: "transparent" }));
      g.addEventListener("mouseenter", function () { hover(idx, cx); });
      g.addEventListener("click", function () { hover(idx, cx); });
      barsLayer.appendChild(g);

      var xl = el("text", { x: cx, y: baselineY + 22,
        "text-anchor": "middle", fill: "#3F4944",
        "font-size": narrow && count > 8 ? "10" : "12",
        "font-weight": "500" });
      xl.textContent = count > 8 ? m.short : m.label;
      axisLayer.appendChild(xl);

      if (ds.line && m.ratio !== null && m.ratio !== undefined) {
        linePts.push({ x: cx, y: ratioY(m.ratio), v: m.ratio });
      }
    });

    if (ds.line && state.showLine && linePts.length) {
      var d = linePts.map(function (p, j) {
        return (j === 0 ? "M " : "L ") + p.x + " " + p.y;
      }).join(" ");
      var path = el("path", { d: d, fill: "none", stroke: "#9B4500",
        "stroke-width": 2.5, "stroke-linecap": "round",
        "stroke-linejoin": "round", "class": "ratio-line" });
      lineLayer.appendChild(path);
      linePts.forEach(function (p) {
        lineLayer.appendChild(el("circle", { cx: p.x, cy: p.y, r: 4.5,
          fill: "#FFFFFF", stroke: "#9B4500", "stroke-width": 2.5,
          "class": "ratio-line" }));
        if (count <= 8) {
          var vl = el("text", { x: p.x, y: p.y - 10,
            "text-anchor": "middle", fill: "#9B4500",
            "font-size": "10", "font-weight": "700",
            "font-family": "Space Mono, monospace",
            stroke: "#F5FAF8", "stroke-width": "3.5",
            "paint-order": "stroke", "stroke-linejoin": "round" });
          vl.textContent = p.v.toFixed(1) + "%";
          lineLayer.appendChild(vl);
        }
      });
    }

    if (pending.length) {
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          pending.forEach(function (p) { p.el.setAttribute("d", p.d); });
        });
      });
    }
  }

  function tipRow(dotColor, name, valueHtml) {
    return '<div class="tip-row"><span class="tip-name">' +
      '<span style="width:8px;height:8px;border-radius:9999px;background:' +
      dotColor + ';display:inline-block"></span>' + name +
      '</span><span class="tip-val">' + valueHtml + "</span></div>";
  }

  function hover(idx, anchorX) {
    state.hovered = idx;
    var view = viewMonths();
    var m = view[idx];
    barsLayer.querySelectorAll(".segment-group").forEach(function (g) {
      var active = Number(g.getAttribute("data-index")) === idx;
      g.style.opacity = active ? "1" : "0.45";
      var hl = g.querySelector(".segment-highlight");
      if (hl) hl.setAttribute("opacity", active ? "1" : "0");
    });
    var periodTag = state.view === "monthly" ? "Monthly"
      : state.view === "quarterly" ? "Quarterly" : "Yearly";
    var html = '<div class="tip-head"><span class="tip-month">' +
      m.label + '</span><span class="tip-period">' + periodTag +
      "</span></div>";
    if (state.view !== "monthly") {
      html += '<div style="color:#6F7973;margin-bottom:6px">From ' +
        (m.monthsIncluded || 1) + " loaded month" +
        ((m.monthsIncluded || 1) === 1 ? "" : "s") +
        " in this period</div>";
    }
    if (state.dataset === "flows") {
      if (state.showS1) html += tipRow("#004532", "New SIPs", fmt(m.new, 2) + (m.new !== null ? " L" : ""));
      if (state.showS2) html += tipRow("#6F7973", "Closed SIPs", fmt(m.closed, 2) + (m.closed !== null ? " L" : ""));
      if (state.showS1 && state.showS2) {
        var netOk = m.net !== null && m.net !== undefined;
        var ratioOk = m.ratio !== null && m.ratio !== undefined;
        html += '<div class="tip-diff"><span style="color:#3F4944">Net Added</span>' +
          '<span><span class="tip-val">' + (netOk ? (m.net >= 0 ? "+" : "") + fmt(m.net, 2) + " L" : "Data not available") + "</span> " +
          (ratioOk ? '<span class="kpi-badge ' + (m.ratio > 100 ? "badge-orange" : "badge-green") + '">' + fmt(m.ratio, 1) + "% stoppage</span>" : "") +
          "</span></div>";
      }
    } else if (state.dataset === "contribution") {
      html += tipRow("#004532", "Contribution",
        m.contribution === null || m.contribution === undefined
          ? "Data not available" : "\u20B9" + fmt(m.contribution, 0) + " Cr");
      if (state.view === "monthly") {
        html += '<div class="tip-diff"><span style="color:#3F4944">vs last month</span>' +
          '<span class="tip-val">' + signed(m.momContribution, 1) + "</span></div>";
      }
    } else {
      html += tipRow("#004532", "Avg. Amount",
        m.avg === null || m.avg === undefined
          ? "Data not available" : "\u20B9" + fmt(m.avg, 2));
      if (m.avg === null || m.avg === undefined) {
        html += '<div class="tip-diff"><span style="color:#3F4944">Contributing accounts not in file for this period</span></div>';
      } else if (state.view !== "monthly") {
        html += '<div class="tip-diff"><span style="color:#3F4944">Weighted by contributing accounts (' +
          (m.avgMonths || 0) + " months with data)</span></div>";
      }
    }
    tooltip.innerHTML = html;
    var tipW = tooltip.offsetWidth || 220;
    var left = anchorX + 18;
    if (left + tipW > wrapper.clientWidth - 8) left = anchorX - tipW - 18;
    left = Math.max(8, left);
    tooltip.style.opacity = "1";
    tooltip.style.transform = "translate3d(" + left + "px, 18px, 0)";
  }

  function clearHover() {
    state.hovered = null;
    barsLayer.querySelectorAll(".segment-group").forEach(function (g) {
      g.style.opacity = "1";
      var hl = g.querySelector(".segment-highlight");
      if (hl) hl.setAttribute("opacity", "0");
    });
    tooltip.style.opacity = "0";
  }
  wrapper.addEventListener("mouseleave", clearHover);

  function syncControls() {
    document.querySelectorAll(".dataset-pill").forEach(function (b) {
      b.classList.toggle("active", b.dataset.dataset === state.dataset);
    });
    document.querySelectorAll(".view-pill").forEach(function (b) {
      b.classList.toggle("active", b.dataset.view === state.view);
    });
    var sw = $("showValuesToggle");
    sw.classList.toggle("off", !state.showValues);
    sw.setAttribute("aria-checked", state.showValues);
    $("legendBtn1").classList.toggle("off", !state.showS1);
    $("legendBtn2").classList.toggle("off", !state.showS2);
    $("legendBtn3").classList.toggle("off", !state.showLine);
  }

  function refresh(animate) {
    clearHover();
    syncControls();
    updateKPIs(viewMonths());
    renderChart(animate);
    setFrameHeight();
  }

  document.querySelectorAll(".dataset-pill").forEach(function (b) {
    b.addEventListener("click", function () {
      if (state.dataset === b.dataset.dataset) return;
      state.dataset = b.dataset.dataset;
      state.showS1 = true; state.showS2 = true; state.showLine = true;
      refresh(true);
    });
  });
  document.querySelectorAll(".view-pill").forEach(function (b) {
    b.addEventListener("click", function () {
      if (state.view === b.dataset.view) return;
      state.view = b.dataset.view;
      refresh(true);
    });
  });
  $("showValuesToggle").addEventListener("click", function () {
    state.showValues = !state.showValues;
    refresh(false);
  });
  $("legendBtn1").addEventListener("click", function () {
    if (state.showS1 && !state.showS2) return;
    state.showS1 = !state.showS1; refresh(true);
  });
  $("legendBtn2").addEventListener("click", function () {
    if (state.showS2 && !state.showS1) return;
    state.showS2 = !state.showS2; refresh(true);
  });
  $("legendBtn3").addEventListener("click", function () {
    state.showLine = !state.showLine; refresh(false);
  });

  function setFrameHeight() {
    var h = document.documentElement.scrollHeight;
    window.parent.postMessage(
      { isStreamlitMessage: true, type: "streamlit:setFrameHeight",
        height: h }, "*");
  }

  var resizeTimer;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () { renderChart(false); setFrameHeight(); }, 80);
  });

  refresh(true);
  setTimeout(setFrameHeight, 300);
})();
</script>
</body>
</html>
"""
