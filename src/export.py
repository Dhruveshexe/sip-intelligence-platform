"""
export.py — Excel and text downloads for Page 5.

The Excel file contains:
- Summary: main question, 3 findings, 3 recommendations
- SIP_Monthly_Clean: the cleaned SIP data exactly as loaded
- SIP_Metrics: the same months with every calculated column
- AMC_AUM and AMC_Flows: peer files (headers + note if still empty)
- CRM_Ideas: the 5 ideas from data/crm_ideas.csv
- Data_Quality: every check finding from checks.py
- Sources: every source with link, date checked and coverage

Missing values stay blank in Excel. Nothing is filled in.
"""

import io
from datetime import datetime

try:
    from zoneinfo import ZoneInfo

    def _today():
        """Today's date in India (the project's timezone)."""
        return datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
except Exception:  # pragma: no cover - very old Python fallback
    from datetime import date

    def _today():
        return date.today().isoformat()

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.checks import findings_to_frame, sources_table
from src.insights import MAIN_QUESTION, three_findings, three_recommendations
from src.metrics import HOW_CALCULATED

ACCENT = "0B2C4A"
HEADER_FILL = PatternFill("solid", fgColor=ACCENT)
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(color=ACCENT, bold=True, size=14)
SECTION_FONT = Font(color=ACCENT, bold=True, size=12)

LIMITS = [
    "Public data only. Every number comes from files in the data folder.",
    "SIP counts are plans, not unique investors. One investor can hold many SIPs.",
    "Every number is only as good as its source. Loaded rows were verified against AMFI; check any new row on amfiindia.com before using it.",
    "No access to company internal data. CRM ideas are assumptions to be tested.",
    "No confident claims about why investors stop SIPs. Possible reasons are labelled as possible reasons to test.",
    "Not an official product of any AMC. Built from public data only.",
]


def _summary_frame(sip) -> pd.DataFrame:
    rows = [
        ["SIP Intelligence Platform — Summary", ""],
        ["Main question", MAIN_QUESTION],
        ["Generated on", _today()],
        ["", ""],
        ["3 findings", ""],
    ]
    for i, finding in enumerate(three_findings(sip), 1):
        rows.append([f"Finding {i}", finding])
    rows.append(["", ""])
    rows.append(["3 recommendations", ""])
    for i, rec in enumerate(three_recommendations(sip), 1):
        rows.append([f"Recommendation {i}", rec])
    rows.append(["", ""])
    rows.append(["Limits of this project", ""])
    for limit in LIMITS:
        rows.append(["", limit])
    return pd.DataFrame(rows, columns=["Item", "Detail"])


def _clean_sip_frame(sip) -> pd.DataFrame:
    cols = ["month", "new_sip_lakh", "closed_or_matured_lakh",
            "outstanding_accounts_lakh", "contributing_accounts_lakh",
            "sip_contribution_cr", "sip_aum_lakh_cr",
            "source_name", "source_url", "date_checked"]
    frame = sip[[c for c in cols if c in sip.columns]].copy()
    if "month" in frame.columns:
        frame["month"] = pd.to_datetime(frame["month"]).dt.strftime("%Y-%m")
    return frame


def _metrics_frame(sip) -> pd.DataFrame:
    cols = ["month_label", "new_sip_lakh", "closed_or_matured_lakh",
            "stoppage_ratio_pct", "net_sip_added_lakh",
            "outstanding_accounts_lakh", "contributing_accounts_lakh",
            "sip_contribution_cr", "avg_contribution_rs",
            "mom_new_pct", "mom_closed_pct", "mom_contribution_pct",
            "mom_avg_contribution_pct", "mom_stoppage_pct_points",
            "yoy_new_pct", "yoy_closed_pct", "yoy_contribution_pct"]
    frame = sip[[c for c in cols if c in sip.columns]].copy()
    rename = {
        "month_label": "Month",
        "new_sip_lakh": "New SIPs (lakh)",
        "closed_or_matured_lakh": "Closed or matured SIPs (lakh)",
        "stoppage_ratio_pct": "Stoppage ratio (%)",
        "net_sip_added_lakh": "Net SIPs added (lakh)",
        "outstanding_accounts_lakh": "Outstanding accounts (lakh)",
        "contributing_accounts_lakh": "Contributing accounts (lakh)",
        "sip_contribution_cr": "SIP contribution (Rs crore)",
        "avg_contribution_rs": "Avg contribution per account (Rs)",
        "mom_new_pct": "New SIPs MoM (%)",
        "mom_closed_pct": "Closed SIPs MoM (%)",
        "mom_contribution_pct": "Contribution MoM (%)",
        "mom_avg_contribution_pct": "Avg contribution MoM (%)",
        "mom_stoppage_pct_points": "Stoppage change (points)",
        "yoy_new_pct": "New SIPs YoY (%)",
        "yoy_closed_pct": "Closed SIPs YoY (%)",
        "yoy_contribution_pct": "Contribution YoY (%)",
    }
    return frame.rename(columns=rename)


def _amc_frame(df, value_col):
    cols = ["month", "amc_name", value_col, "category",
            "source_name", "source_url", "date_checked"]
    frame = df[[c for c in cols if c in df.columns]].copy()
    if "month" in frame.columns and not frame.empty:
        frame["month"] = pd.to_datetime(frame["month"]).dt.strftime("%Y-%m")
    return frame


def _sources_frame(data, sip) -> pd.DataFrame:
    return pd.concat(
        [sources_table(sip, "sip_monthly"),
         sources_table(data["amc_flows"], "amc_flows"),
         sources_table(data["amc_aum"], "amc_aum")],
        ignore_index=True)


def _formulas_frame() -> pd.DataFrame:
    rows = [[key, text] for key, text in HOW_CALCULATED.items()]
    rows.append(["market_share_pct",
                 "How this is calculated: market share (%) = AMC AUM / "
                 "Industry Total AUM x 100 for the same month and "
                 "category. Without an Industry Total row, the app "
                 "shows share of the AUM covered by the file and "
                 "labels it as such."])
    return pd.DataFrame(rows, columns=["Metric", "How this is calculated"])


def _style_sheet(ws, wrap_columns=None):
    """Dark blue header row, frozen panes, readable column widths."""
    wrap_columns = wrap_columns or set()
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="left", vertical="center",
                                   wrap_text=True)
    ws.freeze_panes = "A2"
    for idx, column in enumerate(ws.columns, 1):
        letter = get_column_letter(idx)
        max_len = 0
        for cell in column:
            if cell.value is not None:
                max_len = max(max_len, len(str(cell.value)))
            if idx in wrap_columns:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        ws.column_dimensions[letter].width = min(max(max_len + 2, 12), 60)


def build_excel_bytes(data, sip, findings) -> bytes:
    """Build the full Excel workbook and return it as bytes."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        _summary_frame(sip).to_excel(writer, sheet_name="Summary",
                                     index=False)
        _clean_sip_frame(sip).to_excel(writer, sheet_name="SIP_Monthly_Clean",
                                       index=False)
        _metrics_frame(sip).to_excel(writer, sheet_name="SIP_Metrics",
                                     index=False)
        _formulas_frame().to_excel(writer, sheet_name="Formulas",
                                   index=False)
        aum = _amc_frame(data["amc_aum"], "aum_cr")
        aum.to_excel(writer, sheet_name="AMC_AUM", index=False)
        flows = _amc_frame(data["amc_flows"], "net_flow_cr")
        flows.to_excel(writer, sheet_name="AMC_Flows", index=False)
        data["crm_ideas"].to_excel(writer, sheet_name="CRM_Ideas",
                                   index=False)
        findings_to_frame(findings).to_excel(writer, sheet_name="Data_Quality",
                                             index=False)
        _sources_frame(data, sip).to_excel(writer, sheet_name="Sources",
                                           index=False)

        wb = writer.book
        _style_sheet(wb["Summary"], wrap_columns={2})
        wb["Summary"]["A1"].font = TITLE_FONT
        wb["Summary"].column_dimensions["A"].width = 26
        wb["Summary"].column_dimensions["B"].width = 110
        for sheet in ["SIP_Monthly_Clean", "SIP_Metrics", "AMC_AUM",
                      "AMC_Flows", "Sources"]:
            _style_sheet(wb[sheet])
        _style_sheet(wb["Formulas"], wrap_columns={2})
        _style_sheet(wb["CRM_Ideas"], wrap_columns={1, 2, 3, 4})
        _style_sheet(wb["Data_Quality"], wrap_columns={3})
        for sheet, frame in [("AMC_AUM", aum), ("AMC_Flows", flows)]:
            if frame.empty:
                ws = wb[sheet]
                ws["A2"] = ("Data not available yet. Add rows from AMFI "
                            "downloads; see Page 2 for steps.")
    return output.getvalue()


def build_summary_text(data, sip, findings) -> str:
    """Plain-text one-page summary for download."""
    lines = []
    lines.append("SIP INTELLIGENCE PLATFORM — SUMMARY")
    lines.append("Built for AMC sales and business-intelligence teams, using public AMFI data only.")
    lines.append("This is not an official product of any AMC.")
    lines.append(f"Generated on: {_today()}")
    lines.append("")
    lines.append("MAIN QUESTION")
    lines.append(MAIN_QUESTION)
    lines.append("")
    lines.append("3 FINDINGS")
    for i, finding in enumerate(three_findings(sip), 1):
        lines.append(f"{i}. {finding}")
    lines.append("")
    lines.append("3 RECOMMENDATIONS")
    for i, rec in enumerate(three_recommendations(sip), 1):
        lines.append(f"{i}. {rec}")
    lines.append("")
    lines.append("KEY NUMBERS (from data/sip_monthly.csv)")
    if sip is None or sip.empty:
        lines.append("Data not available.")
    else:
        for _, row in sip.iterrows():
            avg = ("Data not available" if pd.isna(row["avg_contribution_rs"])
                   else f"Rs {row['avg_contribution_rs']:,.2f}")
            lines.append(
                f"- {row['month_label']}: new {row['new_sip_lakh']:.2f} lakh, "
                f"closed {row['closed_or_matured_lakh']:.2f} lakh, "
                f"stoppage {row['stoppage_ratio_pct']:.2f}%, "
                f"contribution Rs {row['sip_contribution_cr']:,.0f} crore, "
                f"avg contribution {avg}")
    lines.append("")
    lines.append("DATA QUALITY")
    frame = findings_to_frame(findings)
    counts = frame["Level"].value_counts().to_dict() if not frame.empty else {}
    lines.append(
        f"Errors: {counts.get('Error', 0)} | "
        f"Warnings: {counts.get('Warning', 0)} | "
        f"Information: {counts.get('Info', 0)} | "
        f"Passed: {counts.get('Pass', 0)}")
    for _, row in frame[frame["Level"].isin(["Error", "Warning"])].iterrows():
        lines.append(f"- [{row['Level']}] {row['What we found']}")
    lines.append("")
    lines.append("SOURCES")
    sources = _sources_frame(data, sip)
    if sources.empty:
        lines.append("Data not available.")
    else:
        for _, row in sources.iterrows():
            lines.append(
                f"- {row['File']}: {row['Source']} | {row['Link']} | "
                f"checked {row['Date checked']} | {row['Months covered']}")
    lines.append("")
    lines.append("LIMITS OF THIS PROJECT")
    for limit in LIMITS:
        lines.append(f"- {limit}")
    lines.append("")
    lines.append("HOW TO USE THIS PROJECT")
    lines.append("Run: pip install -r requirements.txt, then streamlit run app.py")
    lines.append("Check any new data row on amfiindia.com before using "
                 "this summary.")
    return "\n".join(lines) + "\n"
