"""
Interactive Peer AMC chart components (inline SVG, no chart library).

Two components in the same executive-analytics style as the SIP
Health chart:

- render_peer_line_html: multi-series line chart with AUM Trend /
  Market Share dataset tabs, per-AMC legend toggles, hover guide
  with a multi-AMC tooltip, end labels, and a KPI mini-row.
- render_peer_flows_html: grouped bars of net flows by category
  with negative (outflow) support, legend toggles, Show Values
  switch, and hover tooltips.

Every value comes from the wide tables built by src/metrics.py from
the user's AMC files. Missing AMC-months stay null and render as
gaps / "Data not available" — never estimated.
"""

import json

import pandas as pd

PEER_COLOURS = ["#004532", "#9B4500", "#047857", "#6F7973", "#B45309"]


def _num_or_none(value):
    if value is None or pd.isna(value):
        return None
    return float(value)


def build_peer_line_data(trend: pd.DataFrame, share: pd.DataFrame,
                         amcs: list, category: str,
                         basis: str, source_line: str = "") -> dict:
    """Data for the AUM trend / market share line component."""
    labels = []
    if trend is not None and not trend.empty:
        labels = [str(x) for x in trend["month_label"]]
    series = []
    for i, amc in enumerate(amcs):
        aum_vals = []
        share_vals = []
        if trend is not None and not trend.empty and amc in trend.columns:
            aum_vals = [_num_or_none(v) for v in trend[amc]]
        if share is not None and not share.empty and amc in share.columns:
            share_vals = [_num_or_none(v) for v in share[amc]]
        series.append({
            "name": str(amc),
            "color": PEER_COLOURS[i % len(PEER_COLOURS)],
            "aum": aum_vals,
            "share": share_vals,
        })
    return {
        "labels": labels,
        "series": series,
        "category": str(category or ""),
        "basis": str(basis or ""),
        "sourceLine": str(source_line or ""),
        "baseAmc": str(amcs[0]) if amcs else "",
    }


def build_peer_flows_data(by_category: pd.DataFrame, amcs: list,
                          month_label: str,
                          source_line: str = "") -> dict:
    """Data for the net-flows-by-category grouped bar component."""
    categories = []
    if by_category is not None and not by_category.empty:
        categories = [str(x) for x in by_category["category"]]
    series = []
    for i, amc in enumerate(amcs):
        vals = []
        if (by_category is not None and not by_category.empty
                and amc in by_category.columns):
            vals = [_num_or_none(v) for v in by_category[amc]]
        series.append({
            "name": str(amc),
            "color": PEER_COLOURS[i % len(PEER_COLOURS)],
            "values": vals,
        })
    return {
        "categories": categories,
        "series": series,
        "monthLabel": str(month_label or ""),
        "sourceLine": str(source_line or ""),
    }


def render_peer_line_html(data: dict) -> str:
    return _LINE_TEMPLATE.replace(
        "__PEER_LINE_JSON__", json.dumps(data))


def render_peer_flows_html(data: dict) -> str:
    return _FLOWS_TEMPLATE.replace(
        "__PEER_FLOWS_JSON__", json.dumps(data))


_SHARED_CSS = r"""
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
    gap: 10px; justify-content: space-between; align-items: center; }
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
  .view-meta { font-size: 12px; color: #3F4944;
    font-family: 'Space Mono', monospace; white-space: nowrap; }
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
    margin-top: 2px; white-space: nowrap; }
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
  #chartWrapper { position: relative; width: 100%; height: 340px;
    user-select: none; }
  #chartSvg { width: 100%; height: 100%; overflow: visible; }
  .bar-path { transition: d 0.52s cubic-bezier(0.22,1,0.36,1),
              opacity 0.25s ease; }
  .bar-highlight { transition: d 0.52s cubic-bezier(0.22,1,0.36,1),
                   opacity 0.25s ease; }
  .bar-value-label { transition: opacity 0.25s ease; }
  .segment-group { transition: opacity 0.22s ease; cursor: pointer; }
  .segment-highlight { transition: opacity 0.18s ease; }
  .series-line { transition: opacity 0.25s ease; }
  .series-dot { transition: opacity 0.25s ease; }
  #tooltip { pointer-events: none; position: absolute; top: 0; left: 0;
    z-index: 30; opacity: 0; transition: opacity 0.15s ease-out;
    min-width: 230px; border-radius: 12px;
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
"""

_HEAD = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Commissioner:wght@400;500;600&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>__CSS__</style>
</head>
<body>
""".replace("__CSS__", _SHARED_CSS)

_LINE_TEMPLATE = _HEAD + r"""
<main class="card">
  <header class="head">
    <div class="title-row">
      <h1 id="chartTitle">AUM Trend</h1>
      <span class="live-badge"><span class="live-dot"></span>AMC File Data</span>
    </div>
    <p class="subtitle" id="chartSubtitle"></p>
    <div class="controls">
      <div class="pill-group" role="tablist" aria-label="Dataset">
        <button type="button" class="pill dataset-pill" data-dataset="aum">AUM Trend</button>
        <button type="button" class="pill dataset-pill" data-dataset="share">Market Share</button>
      </div>
      <span class="view-meta" id="viewMeta"></span>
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
          <span class="kpi-label"><span class="kpi-dot" style="background:#9B4500"></span><span id="kpi2Label"></span></span>
          <span class="kpi-badge" id="kpi2Badge"></span>
        </div>
        <div><span class="kpi-value" id="kpi2Value"></span><span class="kpi-sub" id="kpi2Sub"></span></div>
      </div>
      <div class="kpi">
        <div class="kpi-top">
          <span class="kpi-label"><span class="kpi-dot" style="background:#047857"></span><span id="kpi3Label"></span></span>
          <span class="kpi-badge" id="kpi3Badge"></span>
        </div>
        <div><span class="kpi-value" id="kpi3Value"></span><span class="kpi-sub" id="kpi3Sub"></span></div>
      </div>
    </div>
  </header>
  <section class="chart-section">
    <div class="legend-row">
      <div class="legend-btns" id="legendBtns"></div>
      <span style="display:inline-flex;align-items:center;gap:14px;flex-wrap:wrap">
        <span class="hint">Click legend to isolate &middot; Hover a month for all AMCs</span>
        <button type="button" class="switch-wrap" id="showValuesToggle"
                role="switch" aria-checked="true">
          <span>Show Values</span>
          <span class="switch-track"><span class="switch-thumb"></span></span>
        </button>
      </span>
    </div>
    <div id="chartWrapper">
      <svg id="chartSvg" role="img" aria-label="Interactive peer AMC line chart">
        <defs>
          <linearGradient id="gradArea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#004532" stop-opacity="0.20"></stop>
            <stop offset="100%" stop-color="#004532" stop-opacity="0.02"></stop>
          </linearGradient>
        </defs>
        <g id="gridLayer"></g>
        <g id="areaLayer"></g>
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
  var DATA = __PEER_LINE_JSON__;
  var LABELS = DATA.labels || [];
  var SERIES = DATA.series || [];

  var DATASETS = {
    aum: { title: "AUM Trend — " + DATA.category,
      subtitle: "Assets under management by AMC (Rs crore), from your file. Gaps mean Data not available for that month.",
      unit: "Rs Cr", kind: "crore",
      foot: "Each point is the aum_cr value from your file for that AMC, month and category." },
    share: { title: "Market Share Trend — " + DATA.category,
      subtitle: "Share of AUM by AMC (%). " + DATA.basis,
      unit: "%", kind: "pct",
      foot: DATA.basis }
  };

  var state = { dataset: "aum", showValues: true, hovered: null,
                visible: SERIES.map(function () { return true; }) };

  var svg = document.getElementById("chartSvg");
  var gridLayer = document.getElementById("gridLayer");
  var areaLayer = document.getElementById("areaLayer");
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
  function fmtVal(v) {
    if (v === null || v === undefined) return "Data not available";
    return state.dataset === "aum" ? "\u20B9" + fmt(v, 0) + " Cr"
                                  : fmt(v, 2) + "%";
  }
  function fmtAxis(v) {
    if (state.dataset === "share") return v.toFixed(v % 1 === 0 ? 0 : 1) + "%";
    var a = Math.abs(v);
    if (a >= 100000) return (v / 100000).toFixed(1) + "L Cr";
    if (a >= 1000) return (v / 1000).toFixed(0) + "k";
    return v.toFixed(0);
  }
  function pctChange(now, before) {
    if (now === null || before === null || before === 0) return null;
    return (now - before) / before * 100;
  }
  function signed(v) {
    if (v === null || v === undefined) return "Data not available";
    return (v >= 0 ? "+" : "") + v.toFixed(1) + "%";
  }
  function setBadge(el, text, cls) { el.textContent = text; el.className = "kpi-badge " + cls; }
  function vals(s) { return s[state.dataset]; }
  function firstLast(arr) {
    var ok = arr.filter(function (v) { return v !== null && v !== undefined; });
    if (ok.length < 2) return null;
    return pctChange(ok[ok.length - 1], ok[0]);
  }
  function lastVal(arr) {
    for (var i = arr.length - 1; i >= 0; i--) {
      if (arr[i] !== null && arr[i] !== undefined) return arr[i];
    }
    return null;
  }

  function buildLegend() {
    var box = $("legendBtns");
    box.innerHTML = "";
    SERIES.forEach(function (s, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "legend-btn";
      b.innerHTML = '<span class="swatch-line" style="background:' +
        s.color + '"></span><span class="legend-name">' + s.name + "</span>";
      b.addEventListener("click", function () {
        var shown = state.visible.filter(Boolean).length;
        if (state.visible[i] && shown === 1) return;
        state.visible[i] = !state.visible[i];
        refresh(false);
      });
      box.appendChild(b);
    });
  }

  function updateKPIs() {
    var ds = DATASETS[state.dataset];
    $("chartTitle").textContent = ds.title;
    $("chartSubtitle").textContent = ds.subtitle;
    $("footNote").textContent = ds.foot;
    $("footSource").textContent = DATA.sourceLine || "";
    $("viewMeta").textContent = LABELS.length
      ? LABELS[0] + " \u2013 " + LABELS[LABELS.length - 1] +
        " \u00b7 " + LABELS.length + " periods"
      : "Data not available";

    var base = SERIES[0] || { name: "", aum: [], share: [] };
    var baseLast = lastVal(vals(base));
    var baseChg = firstLast(vals(base));
    $("kpi1Label").textContent = base.name + " Latest";
    $("kpi1Value").textContent = fmtVal(baseLast);
    $("kpi1Sub").textContent = LABELS[LABELS.length - 1] || "";
    setBadge($("kpi1Badge"), signed(baseChg),
      (baseChg || 0) < 0 ? "badge-orange" : "badge-green");

    var leader = null, leaderVal = null;
    SERIES.forEach(function (s, i) {
      if (!state.visible[i]) return;
      var v = lastVal(vals(s));
      if (v !== null && (leaderVal === null || v > leaderVal)) {
        leaderVal = v; leader = s;
      }
    });
    $("kpi2Label").textContent = "Leader (Latest)";
    $("kpi2Value").textContent = leader ? leader.name : "Data not available";
    $("kpi2Sub").textContent = leader ? fmtVal(leaderVal) : "";
    setBadge($("kpi2Badge"),
      leader && base.name === leader.name ? "Your AMC leads" : "Peer leads",
      leader && base.name === leader.name ? "badge-green" : "badge-orange");

    var gap = (leaderVal !== null && baseLast !== null)
      ? leaderVal - baseLast : null;
    $("kpi3Label").textContent = state.dataset === "aum"
      ? "Gap to Leader" : "Share Gap to Leader";
    $("kpi3Value").textContent = gap === null ? "Data not available"
      : state.dataset === "aum" ? "\u20B9" + fmt(gap, 0) + " Cr"
                                : fmt(gap, 2) + " pts";
    $("kpi3Sub").textContent = "leader minus your AMC";
    setBadge($("kpi3Badge"), gap === 0 ? "Leading" : "Chasing",
      gap === 0 ? "badge-green" : "badge-grey");
  }

  function el(tag, attrs) {
    var e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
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

  function renderChart(animate) {
    var rect = wrapper.getBoundingClientRect();
    var width = Math.max(320, Math.floor(rect.width));
    var height = Math.max(260, Math.floor(rect.height));
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    var narrow = width < 480;
    var pad = { top: 18, right: state.showValues ? 86 : 18,
                bottom: 36, left: narrow ? 48 : 60 };
    var plotW = width - pad.left - pad.right;
    var plotH = height - pad.top - pad.bottom;
    var baselineY = pad.top + plotH;
    var count = LABELS.length;

    var all = [];
    SERIES.forEach(function (s, i) {
      if (state.visible[i]) all = all.concat(vals(s));
    });
    all = all.filter(function (v) { return v !== null && v !== undefined; });
    var yMax = getNiceMax(Math.max.apply(null, all.concat([10])) * 1.08, 4);

    gridLayer.innerHTML = ""; areaLayer.innerHTML = "";
    lineLayer.innerHTML = ""; axisLayer.innerHTML = "";

    for (var t = 0; t <= 4; t++) {
      var ratio = t / 4, y = baselineY - plotH * ratio;
      gridLayer.appendChild(el("line", { x1: pad.left, y1: y,
        x2: width - pad.right, y2: y,
        stroke: "rgba(111,121,115,0.28)", "stroke-width": 1,
        "stroke-dasharray": t === 0 ? "none" : "4 4" }));
      var lab = el("text", { x: pad.left - 10, y: y + 4,
        "text-anchor": "end", fill: "#3F4944",
        "font-size": narrow ? "10" : "11", "font-weight": "500",
        "font-family": "Space Mono, monospace" });
      lab.textContent = fmtAxis(yMax * ratio);
      axisLayer.appendChild(lab);
    }

    function xAt(i) {
      return count <= 1 ? pad.left + plotW / 2
        : pad.left + (i / (count - 1)) * plotW;
    }
    function yAt(v) { return baselineY - (v / yMax) * plotH; }

    // Hover guide + hit areas
    var guide = el("line", { y1: pad.top, y2: baselineY,
      stroke: "#BEC9C2", "stroke-width": 1,
      "stroke-dasharray": "3 3", opacity: "0", id: "hoverGuide" });
    lineLayer.appendChild(guide);

    SERIES.forEach(function (s, si) {
      if (!state.visible[si]) return;
      var arr = vals(s);
      // segments split at nulls so gaps stay honest
      var segments = [], cur = [];
      arr.forEach(function (v, i) {
        if (v === null || v === undefined) {
          if (cur.length) segments.push(cur);
          cur = [];
        } else { cur.push({ x: xAt(i), y: yAt(v), v: v, i: i }); }
      });
      if (cur.length) segments.push(cur);

      if (si === 0) {
        segments.forEach(function (seg) {
          if (seg.length < 2) return;
          var dArea = seg.map(function (p, j) {
            return (j === 0 ? "M " : "L ") + p.x + " " + p.y;
          }).join(" ") + " L " + seg[seg.length - 1].x + " " + baselineY +
            " L " + seg[0].x + " " + baselineY + " Z";
          areaLayer.appendChild(el("path", { d: dArea,
            fill: "url(#gradArea)", "class": "series-line" }));
        });
      }

      segments.forEach(function (seg) {
        if (seg.length >= 2) {
          var d = seg.map(function (p, j) {
            return (j === 0 ? "M " : "L ") + p.x + " " + p.y;
          }).join(" ");
          var path = el("path", { d: d, fill: "none", stroke: s.color,
            "stroke-width": si === 0 ? 3 : 2.5,
            "stroke-linecap": "round", "stroke-linejoin": "round",
            "class": "series-line" });
          lineLayer.appendChild(path);
          if (animate) {
            var len = 1200;
            path.style.strokeDasharray = len;
            path.style.strokeDashoffset = len;
            path.getBoundingClientRect();
            path.style.transition = "stroke-dashoffset 0.9s ease";
            path.style.strokeDashoffset = "0";
          }
        }
        seg.forEach(function (p) {
          lineLayer.appendChild(el("circle", { cx: p.x, cy: p.y,
            r: si === 0 ? 4.5 : 4, fill: "#FFFFFF", stroke: s.color,
            "stroke-width": 2.5, "class": "series-dot",
            "data-series": si, "data-index": p.i }));
        });
      });

      if (state.showValues) {
        var lv = lastVal(arr);
        if (lv !== null) {
          var li = arr.lastIndexOf(lv);
          var lbl = el("text", { x: xAt(li) + 10, y: yAt(lv) + 4,
            fill: s.color, "font-size": "11", "font-weight": "700",
            "font-family": "Space Mono, monospace",
            stroke: "#F5FAF8", "stroke-width": "3.5",
            "paint-order": "stroke", "stroke-linejoin": "round" });
          lbl.textContent = state.dataset === "aum"
            ? fmtAxis(lv) : fmt(lv, 1) + "%";
          lineLayer.appendChild(lbl);
        }
      }
    });

    LABELS.forEach(function (lbl, i) {
      var xl = el("text", { x: xAt(i), y: baselineY + 22,
        "text-anchor": "middle", fill: "#3F4944",
        "font-size": narrow && count > 6 ? "9" : "11",
        "font-weight": "500" });
      xl.textContent = count > 6 ? lbl.slice(0, 3) : lbl;
      axisLayer.appendChild(xl);
      var segW = count <= 1 ? plotW : plotW / (count - 1);
      var hit = el("rect", { x: xAt(i) - segW / 2, y: pad.top,
        width: segW, height: plotH + 24, fill: "transparent",
        "class": "segment-group", "data-index": i });
      hit.addEventListener("mouseenter", function () { hover(i); });
      hit.addEventListener("click", function () { hover(i); });
      lineLayer.appendChild(hit);
    });
  }

  function hover(idx) {
    state.hovered = idx;
    var guide = document.getElementById("hoverGuide");
    if (guide) {
      var rect = wrapper.getBoundingClientRect();
      var count = LABELS.length;
      var padL = rect.width < 480 ? 48 : 60;
      var padR = state.showValues ? 86 : 18;
      var plotW = rect.width - padL - padR;
      var x = count <= 1 ? padL + plotW / 2
        : padL + (idx / (count - 1)) * plotW;
      guide.setAttribute("x1", x); guide.setAttribute("x2", x);
      guide.setAttribute("opacity", "1");
      var html = '<div class="tip-head"><span class="tip-month">' +
        LABELS[idx] + '</span><span class="tip-period">' +
        (state.dataset === "aum" ? "AUM" : "Share") + "</span></div>";
      SERIES.forEach(function (s, i) {
        if (!state.visible[i]) return;
        html += '<div class="tip-row"><span class="tip-name">' +
          '<span style="width:8px;height:8px;border-radius:9999px;background:' +
          s.color + ';display:inline-block"></span>' + s.name +
          '</span><span class="tip-val">' + fmtVal(vals(s)[idx]) +
          "</span></div>";
      });
      tooltip.innerHTML = html;
      var tipW = tooltip.offsetWidth || 230;
      var left = x + 18;
      if (left + tipW > wrapper.clientWidth - 8) left = x - tipW - 18;
      tooltip.style.opacity = "1";
      tooltip.style.transform = "translate3d(" + Math.max(8, left) +
        "px, 18px, 0)";
    }
  }
  function clearHover() {
    state.hovered = null;
    var guide = document.getElementById("hoverGuide");
    if (guide) guide.setAttribute("opacity", "0");
    tooltip.style.opacity = "0";
  }
  wrapper.addEventListener("mouseleave", clearHover);

  function syncControls() {
    document.querySelectorAll(".dataset-pill").forEach(function (b) {
      b.classList.toggle("active", b.dataset.dataset === state.dataset);
    });
    var sw = $("showValuesToggle");
    sw.classList.toggle("off", !state.showValues);
    sw.setAttribute("aria-checked", state.showValues);
    var btns = $("legendBtns").children;
    for (var i = 0; i < btns.length; i++) {
      btns[i].classList.toggle("off", !state.visible[i]);
    }
  }
  function refresh(animate) {
    clearHover(); syncControls(); updateKPIs();
    renderChart(animate); setFrameHeight();
  }
  document.querySelectorAll(".dataset-pill").forEach(function (b) {
    b.addEventListener("click", function () {
      if (state.dataset === b.dataset.dataset) return;
      state.dataset = b.dataset.dataset;
      refresh(true);
    });
  });
  $("showValuesToggle").addEventListener("click", function () {
    state.showValues = !state.showValues;
    refresh(false);
  });
  function setFrameHeight() {
    window.parent.postMessage(
      { isStreamlitMessage: true, type: "streamlit:setFrameHeight",
        height: document.documentElement.scrollHeight }, "*");
  }
  var resizeTimer;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      renderChart(false); setFrameHeight(); }, 80);
  });

  buildLegend();
  refresh(true);
  setTimeout(setFrameHeight, 300);
})();
</script>
</body>
</html>
"""

_FLOWS_TEMPLATE = _HEAD + r"""
<main class="card">
  <header class="head">
    <div class="title-row">
      <h1 id="chartTitle">Net Flows by Category</h1>
      <span class="live-badge"><span class="live-dot"></span>AMC File Data</span>
    </div>
    <p class="subtitle" id="chartSubtitle"></p>
    <div class="controls">
      <span class="view-meta" id="viewMeta"></span>
      <button type="button" class="switch-wrap" id="showValuesToggle"
              role="switch" aria-checked="true">
        <span>Show Values</span>
        <span class="switch-track"><span class="switch-thumb"></span></span>
      </button>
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
          <span class="kpi-label"><span class="kpi-dot" style="background:#9B4500"></span><span id="kpi2Label"></span></span>
          <span class="kpi-badge" id="kpi2Badge"></span>
        </div>
        <div><span class="kpi-value" id="kpi2Value"></span><span class="kpi-sub" id="kpi2Sub"></span></div>
      </div>
      <div class="kpi">
        <div class="kpi-top">
          <span class="kpi-label"><span class="kpi-dot" style="background:#047857"></span><span id="kpi3Label"></span></span>
          <span class="kpi-badge" id="kpi3Badge"></span>
        </div>
        <div><span class="kpi-value" id="kpi3Value"></span><span class="kpi-sub" id="kpi3Sub"></span></div>
      </div>
    </div>
  </header>
  <section class="chart-section">
    <div class="legend-row">
      <div class="legend-btns" id="legendBtns"></div>
      <span class="hint">Click legend to isolate &middot; Hover a category for breakdown</span>
    </div>
    <div id="chartWrapper">
      <svg id="chartSvg" role="img" aria-label="Interactive net flows by category chart">
        <defs id="gradDefs"></defs>
        <g id="gridLayer"></g>
        <g id="barsLayer"></g>
        <g id="axisLayer"></g>
      </svg>
      <div id="tooltip"></div>
    </div>
  </section>
  <footer class="foot">
    <span>Net flow = money in minus money out, as reported by the source; never estimated from AUM change. Negative bars are net outflows.</span>
    <span class="mono" id="footSource"></span>
  </footer>
</main>
<script>
(function () {
  var DATA = __PEER_FLOWS_JSON__;
  var CATS = DATA.categories || [];
  var SERIES = DATA.series || [];
  var state = { showValues: true, hovered: null,
                visible: SERIES.map(function () { return true; }) };

  var svg = document.getElementById("chartSvg");
  var gridLayer = document.getElementById("gridLayer");
  var barsLayer = document.getElementById("barsLayer");
  var axisLayer = document.getElementById("axisLayer");
  var wrapper = document.getElementById("chartWrapper");
  var tooltip = document.getElementById("tooltip");
  function $(id) { return document.getElementById(id); }

  function fmt(v, dec) {
    if (v === null || v === undefined) return "Data not available";
    return v.toLocaleString("en-IN", {
      minimumFractionDigits: dec, maximumFractionDigits: dec });
  }
  function fmtFlow(v) {
    if (v === null || v === undefined) return "Data not available";
    return (v < 0 ? "-\u20B9" : "\u20B9") + fmt(Math.abs(v), 0) + " Cr";
  }
  function fmtAxis(v) {
    var a = Math.abs(v), s = v < 0 ? "-" : "";
    if (a >= 1000) return s + (a / 1000).toFixed(0) + "k";
    return s + a.toFixed(0);
  }
  function setBadge(el, text, cls) { el.textContent = text; el.className = "kpi-badge " + cls; }
  function el(tag, attrs) {
    var e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }

  // Per-AMC gradients (light top -> series colour)
  (function buildGradients() {
    var defs = document.getElementById("gradDefs");
    SERIES.forEach(function (s, i) {
      var g = el("linearGradient", { id: "gradS" + i, x1: 0, y1: 0, x2: 0, y2: 1 });
      g.appendChild(el("stop", { offset: "0%", "stop-color": s.color, "stop-opacity": "0.75" }));
      g.appendChild(el("stop", { offset: "100%", "stop-color": s.color, "stop-opacity": "1" }));
      defs.appendChild(g);
    });
  })();

  function buildLegend() {
    var box = $("legendBtns");
    box.innerHTML = "";
    SERIES.forEach(function (s, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "legend-btn";
      b.innerHTML = '<span class="swatch" style="background:' + s.color +
        '"></span><span class="legend-name">' + s.name + "</span>";
      b.addEventListener("click", function () {
        var shown = state.visible.filter(Boolean).length;
        if (state.visible[i] && shown === 1) return;
        state.visible[i] = !state.visible[i];
        refresh(true);
      });
      box.appendChild(b);
    });
  }

  function updateKPIs() {
    $("chartSubtitle").textContent =
      "Net inflow or outflow by category for " + DATA.monthLabel +
      " (Rs crore), from your file.";
    $("viewMeta").textContent = DATA.monthLabel + " \u00b7 " +
      CATS.length + " categories";
    $("footSource").textContent = DATA.sourceLine || "";

    var base = SERIES[0] || { name: "", values: [] };
    var baseTotal = base.values.reduce(function (a, v) {
      return v === null || v === undefined ? a : a + v; }, 0);
    var hasBase = base.values.some(function (v) {
      return v !== null && v !== undefined; });
    $("kpi1Label").textContent = base.name + " Net Flow";
    $("kpi1Value").textContent = hasBase ? fmtFlow(baseTotal)
                                          : "Data not available";
    $("kpi1Sub").textContent = "all categories, " + DATA.monthLabel;
    setBadge($("kpi1Badge"), baseTotal >= 0 ? "Net inflow" : "Net outflow",
      baseTotal >= 0 ? "badge-green" : "badge-orange");

    var best = null, bestVal = null, worst = null, worstVal = null;
    SERIES.forEach(function (s, i) {
      if (!state.visible[i]) return;
      s.values.forEach(function (v, ci) {
        if (v === null || v === undefined) return;
        if (bestVal === null || v > bestVal) {
          bestVal = v; best = { amc: s.name, cat: CATS[ci] };
        }
        if (worstVal === null || v < worstVal) {
          worstVal = v; worst = { amc: s.name, cat: CATS[ci] };
        }
      });
    });
    $("kpi2Label").textContent = "Strongest Inflow";
    $("kpi2Value").textContent = best ? fmtFlow(bestVal) : "Data not available";
    $("kpi2Sub").textContent = best ? best.amc + " \u00b7 " + best.cat : "";
    setBadge($("kpi2Badge"), "Inflow", "badge-green");
    $("kpi3Label").textContent = "Weakest Flow";
    $("kpi3Value").textContent = worst ? fmtFlow(worstVal) : "Data not available";
    $("kpi3Sub").textContent = worst ? worst.amc + " \u00b7 " + worst.cat : "";
    setBadge($("kpi3Badge"), (worstVal || 0) < 0 ? "Outflow" : "Lowest",
      (worstVal || 0) < 0 ? "badge-orange" : "badge-grey");
  }

  function roundedBarPath(x, y, w, h, r, flip) {
    // flip=true rounds the bottom corners (for negative bars)
    if (h <= 0.5) return "M " + x + " " + y + " L " + (x + w) + " " + y + " Z";
    var rad = Math.min(r, w / 2, h);
    if (!flip) {
      var b = y + h;
      return ["M " + x + " " + b, "L " + x + " " + (y + rad),
        "Q " + x + " " + y + " " + (x + rad) + " " + y,
        "L " + (x + w - rad) + " " + y,
        "Q " + (x + w) + " " + y + " " + (x + w) + " " + (y + rad),
        "L " + (x + w) + " " + b, "Z"].join(" ");
    }
    var b2 = y + h;
    return ["M " + x + " " + y, "L " + x + " " + (b2 - rad),
      "Q " + x + " " + b2 + " " + (x + rad) + " " + b2,
      "L " + (x + w - rad) + " " + b2,
      "Q " + (x + w) + " " + b2 + " " + (x + w) + " " + (b2 - rad),
      "L " + (x + w) + " " + y, "Z"].join(" ");
  }
  function niceCeil(v) {
    if (v <= 0) return 100;
    var mag = Math.pow(10, Math.floor(Math.log10(v)));
    var res = v / mag, nice = 1;
    if (res > 5) nice = 10; else if (res > 2.5) nice = 5;
    else if (res > 2) nice = 2.5; else if (res > 1) nice = 2;
    return nice * mag;
  }

  function renderChart(animate) {
    var rect = wrapper.getBoundingClientRect();
    var width = Math.max(320, Math.floor(rect.width));
    var height = Math.max(260, Math.floor(rect.height));
    svg.setAttribute("viewBox", "0 0 " + width + " " + height);
    var narrow = width < 480;
    var pad = { top: 22, right: 16, bottom: 40, left: narrow ? 48 : 58 };
    var plotW = width - pad.left - pad.right;
    var plotH = height - pad.top - pad.bottom;

    var all = [];
    SERIES.forEach(function (s, i) {
      if (state.visible[i]) all = all.concat(s.values);
    });
    all = all.filter(function (v) { return v !== null && v !== undefined; });
    var maxV = niceCeil(Math.max.apply(null, all.concat([0])) * 1.1);
    var minV = -niceCeil(Math.abs(Math.min.apply(null, all.concat([0]))) * 1.1);
    if (minV === 0) minV = -maxV * 0.15;
    var range = maxV - minV;
    function yAt(v) { return pad.top + ((maxV - v) / range) * plotH; }
    var zeroY = yAt(0);

    gridLayer.innerHTML = ""; barsLayer.innerHTML = "";
    axisLayer.innerHTML = "";
    var ticks = 4;
    for (var t = 0; t <= ticks; t++) {
      var val = minV + range * (t / ticks);
      var y = yAt(val);
      var isZero = Math.abs(val) < range * 0.001;
      gridLayer.appendChild(el("line", { x1: pad.left, y1: y,
        x2: width - pad.right, y2: y,
        stroke: isZero ? "rgba(23,29,28,0.35)" : "rgba(111,121,115,0.28)",
        "stroke-width": isZero ? 1.5 : 1,
        "stroke-dasharray": isZero ? "none" : "4 4" }));
      var lab = el("text", { x: pad.left - 10, y: y + 4,
        "text-anchor": "end", fill: "#3F4944",
        "font-size": narrow ? "10" : "11", "font-weight": "500",
        "font-family": "Space Mono, monospace" });
      lab.textContent = fmtAxis(val);
      axisLayer.appendChild(lab);
    }

    var visIdx = SERIES.map(function (s, i) { return i; })
      .filter(function (i) { return state.visible[i]; });
    var count = CATS.length;
    var segmentW = plotW / Math.max(count, 1);
    var groupMaxW = Math.min(segmentW * 0.72, 120);
    var innerGap = Math.max(3, Math.min(6, groupMaxW * 0.08));
    var nVis = Math.max(visIdx.length, 1);
    var barW = (groupMaxW - innerGap * (nVis - 1)) / nVis;
    var radius = Math.min(6, barW * 0.35);
    var pending = [];

    CATS.forEach(function (cat, ci) {
      var segX = pad.left + ci * segmentW;
      var cx = segX + segmentW / 2;
      var g = el("g", { "class": "segment-group", "data-index": ci });
      var hp = Math.max(4, segmentW * 0.08);
      g.appendChild(el("rect", { x: segX + hp, y: pad.top - 4,
        width: segmentW - hp * 2, height: plotH + 4, rx: 10,
        fill: "rgba(0,69,50,0.06)", opacity: "0",
        "class": "segment-highlight" }));
      var groupW = barW * nVis + innerGap * (nVis - 1);
      visIdx.forEach(function (si, vi) {
        var s = SERIES[si];
        var v = s.values[ci];
        var x = cx - groupW / 2 + vi * (barW + innerGap);
        if (v === null || v === undefined) return;
        var y = yAt(v);
        var top = Math.min(y, zeroY), h = Math.abs(zeroY - y);
        var target = roundedBarPath(x, top, barW, h, radius, v < 0);
        var start = animate
          ? roundedBarPath(x, zeroY, barW, 0, radius, v < 0) : target;
        var bar = el("path", { d: start, fill: "url(#gradS" + si + ")",
          "class": "bar-path" });
        g.appendChild(bar);
        if (animate) pending.push({ el: bar, d: target });
        if (state.showValues) {
          var vl = el("text", { x: x + barW / 2,
            y: v >= 0 ? top - 6 : top + h + 14,
            "text-anchor": "middle", fill: "#171D1C",
            "font-size": narrow ? "8.5" : "10", "font-weight": "600",
            "font-family": "Space Mono, monospace",
            "class": "bar-value-label" });
          vl.textContent = fmtAxis(v);
          g.appendChild(vl);
        }
      });
      g.appendChild(el("rect", { x: segX, y: pad.top,
        width: segmentW, height: plotH + 24, fill: "transparent" }));
      g.addEventListener("mouseenter", function () { hover(ci, cx); });
      g.addEventListener("click", function () { hover(ci, cx); });
      barsLayer.appendChild(g);

      var xl = el("text", { x: cx, y: pad.top + plotH + 24,
        "text-anchor": "middle", fill: "#3F4944",
        "font-size": narrow && count > 5 ? "9" : "11",
        "font-weight": "500" });
      xl.textContent = cat;
      axisLayer.appendChild(xl);
    });

    if (pending.length) {
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          pending.forEach(function (p) { p.el.setAttribute("d", p.d); });
        });
      });
    }
  }

  function hover(ci, anchorX) {
    state.hovered = ci;
    barsLayer.querySelectorAll(".segment-group").forEach(function (g) {
      var active = Number(g.getAttribute("data-index")) === ci;
      g.style.opacity = active ? "1" : "0.45";
      var hl = g.querySelector(".segment-highlight");
      if (hl) hl.setAttribute("opacity", active ? "1" : "0");
    });
    var html = '<div class="tip-head"><span class="tip-month">' +
      CATS[ci] + '</span><span class="tip-period">' + DATA.monthLabel +
      "</span></div>";
    var total = 0, anyVal = false;
    SERIES.forEach(function (s, i) {
      if (!state.visible[i]) return;
      var v = s.values[ci];
      if (v !== null && v !== undefined) { total += v; anyVal = true; }
      html += '<div class="tip-row"><span class="tip-name">' +
        '<span style="width:8px;height:8px;border-radius:9999px;background:' +
        s.color + ';display:inline-block"></span>' + s.name +
        '</span><span class="tip-val">' + fmtFlow(v) + "</span></div>";
    });
    if (anyVal) {
      html += '<div class="tip-diff"><span style="color:#3F4944">' +
        'Shown AMCs total</span><span><span class="tip-val">' +
        fmtFlow(total) + '</span> <span class="kpi-badge ' +
        (total >= 0 ? "badge-green" : "badge-orange") + '">' +
        (total >= 0 ? "Net inflow" : "Net outflow") + "</span></span></div>";
    }
    tooltip.innerHTML = html;
    var tipW = tooltip.offsetWidth || 230;
    var left = anchorX + 18;
    if (left + tipW > wrapper.clientWidth - 8) left = anchorX - tipW - 18;
    tooltip.style.opacity = "1";
    tooltip.style.transform = "translate3d(" + Math.max(8, left) +
      "px, 18px, 0)";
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
    var sw = $("showValuesToggle");
    sw.classList.toggle("off", !state.showValues);
    sw.setAttribute("aria-checked", state.showValues);
    var btns = $("legendBtns").children;
    for (var i = 0; i < btns.length; i++) {
      btns[i].classList.toggle("off", !state.visible[i]);
    }
  }
  function refresh(animate) {
    clearHover(); syncControls(); updateKPIs();
    renderChart(animate); setFrameHeight();
  }
  $("showValuesToggle").addEventListener("click", function () {
    state.showValues = !state.showValues;
    refresh(false);
  });
  function setFrameHeight() {
    window.parent.postMessage(
      { isStreamlitMessage: true, type: "streamlit:setFrameHeight",
        height: document.documentElement.scrollHeight }, "*");
  }
  var resizeTimer;
  window.addEventListener("resize", function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      renderChart(false); setFrameHeight(); }, 80);
  });

  buildLegend();
  refresh(true);
  setTimeout(setFrameHeight, 300);
})();
</script>
</body>
</html>
"""
