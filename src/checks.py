"""
checks.py — Data quality checks. These run when data is loaded.

What we check:
1. Missing values (empty cells)
2. Duplicate months
3. Negative numbers where they cannot happen
4. Reconciliation: new SIPs - closed SIPs should match the
   change in outstanding accounts (small rounding differences allowed)
5. Gaps: a missing month between two months
6. Source fields: source_name, source_url, date_checked on every row
7. Rows still marked VERIFY (media-report numbers not yet checked on AMFI)
8. Logic: contributing accounts cannot be more than outstanding accounts

Every check returns a list of findings. One finding is a dict:
    {"level": "error" | "warning" | "info" | "pass",
     "check": short name, "message": simple-English sentence}

Page 4 shows these findings clearly. Nothing here changes the data.
We only report problems. We never fix a number by guessing.
"""

import pandas as pd

from src.loader import SIP_NUMERIC_COLUMNS

# Reconciliation tolerance, in lakh.
# Differences up to this size are treated as rounding, not errors.
RECONCILIATION_TOLERANCE_LAKH = 0.10

# Friendly names for the screen.
COLUMN_LABELS = {
    "new_sip_lakh": "New SIPs (lakh)",
    "closed_or_matured_lakh": "Closed or matured SIPs (lakh)",
    "outstanding_accounts_lakh": "Outstanding SIP accounts (lakh)",
    "contributing_accounts_lakh": "Contributing SIP accounts (lakh)",
    "sip_contribution_cr": "SIP contribution (Rs crore)",
    "sip_aum_lakh_cr": "SIP AUM (lakh crore)",
    "net_flow_cr": "Net flow (Rs crore)",
    "aum_cr": "AUM (Rs crore)",
}


def _finding(level, check, message):
    return {"level": level, "check": check, "message": message}


def _month_label(row):
    label = row.get("month_label")
    if label and not pd.isna(label):
        return str(label)
    month = row.get("month")
    if month is not None and not pd.isna(month):
        return pd.Timestamp(month).strftime("%b %Y")
    return "Unknown month"


# ---------------------------------------------------------------------------
# SIP monthly checks
# ---------------------------------------------------------------------------

def check_sip_missing_values(df: pd.DataFrame) -> list:
    """Warn about empty cells in each numeric column, month by month."""
    findings = []
    if df.empty:
        return [_finding("error", "Missing values",
                          "sip_monthly data is empty. Data not available.")]

    for col in SIP_NUMERIC_COLUMNS:
        missing = df[df[col].isna()]
        if missing.empty:
            findings.append(_finding(
                "pass", "Missing values",
                f"{COLUMN_LABELS[col]}: no missing values."))
        else:
            months = ", ".join(_month_label(r) for _, r in missing.iterrows())
            findings.append(_finding(
                "warning", "Missing values",
                f"{COLUMN_LABELS[col]} is missing for: {months}. "
                "The app shows 'Data not available' for these months."))

    bad_months = df[df["month"].isna()]
    if not bad_months.empty:
        findings.append(_finding(
            "error", "Missing values",
            f"{len(bad_months)} row(s) have an empty or unreadable month. "
            "Fix the month in the CSV, for example 2026-11."))
    return findings


def check_sip_duplicate_months(df: pd.DataFrame) -> list:
    """Each month should appear only once in sip_monthly."""
    if df.empty:
        return []
    valid = df.dropna(subset=["month"])
    duplicated = valid[valid["month"].duplicated(keep=False)]
    if duplicated.empty:
        return [_finding("pass", "Duplicate months",
                          "No duplicate months found.")]
    months = ", ".join(sorted({_month_label(r) for _, r in duplicated.iterrows()}))
    return [_finding(
        "error", "Duplicate months",
        f"These months appear more than once: {months}. "
        "Keep one row per month in sip_monthly.csv.")]


def check_sip_negative_numbers(df: pd.DataFrame) -> list:
    """SIP counts, contribution and AUM can never be negative."""
    findings = []
    if df.empty:
        return findings
    found_any = False
    for col in SIP_NUMERIC_COLUMNS:
        negative = df[df[col] < 0]
        for _, row in negative.iterrows():
            found_any = True
            findings.append(_finding(
                "error", "Negative numbers",
                f"{COLUMN_LABELS[col]} is negative in {_month_label(row)} "
                f"({row[col]}). This cannot happen. Please check the CSV."))
    if not found_any:
        findings.append(_finding("pass", "Negative numbers",
                                  "No negative SIP numbers found."))
    return findings


def reconciliation_table(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build the reconciliation table shown on Page 4.

    For each month after the first:
        net added  = new SIPs - closed SIPs
        change     = outstanding this month - outstanding last month
        difference = net added - change   (should be near zero)
    """
    columns = ["Month", "New - Closed (lakh)", "Change in outstanding (lakh)",
               "Difference (lakh)", "Result"]
    if df.empty or len(df) < 2:
        return pd.DataFrame(columns=columns)

    rows = []
    ordered = df.dropna(subset=["month"]).sort_values("month").reset_index(drop=True)
    for i in range(1, len(ordered)):
        row, prev = ordered.iloc[i], ordered.iloc[i - 1]
        net = row["new_sip_lakh"] - row["closed_or_matured_lakh"]
        change = row["outstanding_accounts_lakh"] - prev["outstanding_accounts_lakh"]
        if pd.isna(net) or pd.isna(change):
            rows.append([_month_label(row), net, change, None,
                         "Data not available"])
            continue
        difference = net - change
        result = ("Pass" if abs(difference) <= RECONCILIATION_TOLERANCE_LAKH
                  else "Check this month")
        shown_difference = round(difference, 2)
        if shown_difference == 0:
            shown_difference = 0.0  # avoid showing -0.0
        rows.append([_month_label(row), round(net, 2), round(change, 2),
                     shown_difference, result])
    return pd.DataFrame(rows, columns=columns)


def check_sip_reconciliation(df: pd.DataFrame) -> list:
    """New minus closed must match the change in outstanding accounts."""
    table = reconciliation_table(df)
    if table.empty:
        return [_finding("info", "Reconciliation",
                          "Reconciliation needs at least 2 months of data.")]
    findings = []
    for _, row in table.iterrows():
        if row["Result"] == "Pass":
            findings.append(_finding(
                "pass", "Reconciliation",
                f"{row['Month']}: new minus closed matches the change in "
                f"outstanding accounts (difference {row['Difference (lakh)']} lakh)."))
        elif row["Result"] == "Data not available":
            findings.append(_finding(
                "warning", "Reconciliation",
                f"{row['Month']}: cannot reconcile because a needed value is missing."))
        else:
            findings.append(_finding(
                "warning", "Reconciliation",
                f"{row['Month']}: new minus closed is {row['New - Closed (lakh)']} lakh "
                f"but outstanding changed by {row['Change in outstanding (lakh)']} lakh "
                f"(difference {row['Difference (lakh)']} lakh, more than the "
                f"{RECONCILIATION_TOLERANCE_LAKH} lakh rounding allowance). "
                "Please re-check these three numbers against the source."))
    return findings


def check_sip_month_gaps(df: pd.DataFrame) -> list:
    """Warn if a calendar month is skipped between two rows."""
    if df.empty:
        return []
    months = sorted(df.dropna(subset=["month"])["month"].unique())
    if len(months) < 2:
        return [_finding("info", "Month gaps",
                          "Only one month of data, so gaps cannot be checked yet.")]
    expected = pd.date_range(months[0], months[-1], freq="MS")
    missing = [m for m in expected if m not in set(pd.to_datetime(months))]
    if not missing:
        return [_finding("pass", "Month gaps",
                          "Months run one after another with no gaps.")]
    labels = ", ".join(m.strftime("%b %Y") for m in missing)
    return [_finding(
        "warning", "Month gaps",
        f"These months are missing from the file: {labels}. "
        "Add a row for each missing month, or month-on-month changes "
        "will compare across the gap.")]


def check_sip_logic(df: pd.DataFrame) -> list:
    """Contributing accounts cannot be more than outstanding accounts."""
    findings = []
    if df.empty:
        return findings
    both = df.dropna(subset=["contributing_accounts_lakh",
                              "outstanding_accounts_lakh"])
    bad = both[both["contributing_accounts_lakh"] > both["outstanding_accounts_lakh"]]
    if bad.empty:
        if not both.empty:
            findings.append(_finding(
                "pass", "Logic check",
                "Contributing accounts are not more than outstanding "
                "accounts in any month where both are available."))
        return findings
    for _, row in bad.iterrows():
        findings.append(_finding(
            "warning", "Logic check",
            f"{_month_label(row)}: contributing accounts "
            f"({row['contributing_accounts_lakh']} lakh) are more than "
            f"outstanding accounts ({row['outstanding_accounts_lakh']} lakh). "
            "Please check both numbers."))
    return findings


# ---------------------------------------------------------------------------
# Source checks (used for every data file)
# ---------------------------------------------------------------------------

def check_sources(df: pd.DataFrame, file_label: str) -> list:
    """Every row needs source_name, source_url and date_checked."""
    findings = []
    if df.empty:
        return [_finding(
            "info", "Sources",
            f"{file_label}: Data not available yet. Add rows to the file "
            "in the data folder to use this part of the project.")]

    for col in ["source_name", "source_url", "date_checked"]:
        missing = df[df[col].isna() | (df[col].astype(str).str.strip() == "")]
        if not missing.empty:
            findings.append(_finding(
                "error", "Sources",
                f"{file_label}: {len(missing)} row(s) are missing {col}. "
                "Every row must have a source name, source link and date checked."))

    bad_urls = df[df["source_url"].notna()
                  & ~df["source_url"].astype(str).str.startswith("http")]
    if not bad_urls.empty:
        findings.append(_finding(
            "warning", "Sources",
            f"{file_label}: {len(bad_urls)} source link(s) do not look like "
            "web links (they should start with https://)."))

    verify = df[df["source_name"].astype(str).str.contains("VERIFY", na=False)]
    if not verify.empty:
        findings.append(_finding(
            "warning", "Sources",
            f"{file_label}: {len(verify)} row(s) are still marked VERIFY. "
            "These numbers came from media reports of AMFI data. "
            "Check each one on amfiindia.com, then update source_name, "
            "source_url and date_checked."))

    bad_dates = df[pd.to_datetime(df["date_checked"], errors="coerce").isna()
                   & df["date_checked"].notna()]
    if not bad_dates.empty:
        findings.append(_finding(
            "warning", "Sources",
            f"{file_label}: {len(bad_dates)} date_checked value(s) could not "
            "be read as a date. Use the format YYYY-MM-DD, for example 2026-12-19."))

    if not findings:
        findings.append(_finding(
            "pass", "Sources",
            f"{file_label}: every row has a source name, link and date checked."))
    return findings


# ---------------------------------------------------------------------------
# AMC file checks
# ---------------------------------------------------------------------------

def check_amc_duplicates(df: pd.DataFrame, file_label: str) -> list:
    """One row per month + AMC + category in the AMC files."""
    if df.empty:
        return []
    keys = ["month", "amc_name", "category"]
    duplicated = df[df.duplicated(subset=keys, keep=False)]
    if duplicated.empty:
        return [_finding("pass", "Duplicate months",
                          f"{file_label}: no duplicate month + AMC + category rows.")]
    return [_finding(
        "error", "Duplicate months",
        f"{file_label}: {len(duplicated)} duplicate row(s) found. "
        "Keep one row per month, AMC and category.")]


def check_amc_negatives(df: pd.DataFrame, value_col: str, file_label: str) -> list:
    """
    AUM can never be negative. Net flow CAN be negative (money went out),
    so for flows we only report it as information, not an error.
    """
    if df.empty:
        return []
    negative = df[df[value_col] < 0]
    if value_col == "aum_cr":
        if negative.empty:
            return [_finding("pass", "Negative numbers",
                              f"{file_label}: no negative AUM values.")]
        return [_finding(
            "error", "Negative numbers",
            f"{file_label}: {len(negative)} negative AUM value(s) found. "
            "AUM cannot be negative. Please check the file.")]
    # net_flow_cr
    if negative.empty:
        return [_finding("pass", "Negative numbers",
                          f"{file_label}: no negative net flows in the data provided.")]
    return [_finding(
        "info", "Negative numbers",
        f"{file_label}: {len(negative)} negative net flow value(s). "
        "This is allowed: a negative net flow means more money went out "
        "than came in for that AMC and category.")]


# ---------------------------------------------------------------------------
# Run everything
# ---------------------------------------------------------------------------

def run_all_checks(sip_df, amc_flows_df=None, amc_aum_df=None) -> list:
    """Run every check and return one combined list of findings."""
    findings = []
    findings += check_sip_missing_values(sip_df)
    findings += check_sip_duplicate_months(sip_df)
    findings += check_sip_negative_numbers(sip_df)
    findings += check_sip_reconciliation(sip_df)
    findings += check_sip_month_gaps(sip_df)
    findings += check_sip_logic(sip_df)
    findings += check_sources(sip_df, "sip_monthly")

    if amc_flows_df is not None:
        findings += check_amc_duplicates(amc_flows_df, "amc_flows")
        findings += check_amc_negatives(amc_flows_df, "net_flow_cr", "amc_flows")
        findings += check_sources(amc_flows_df, "amc_flows")

    if amc_aum_df is not None:
        findings += check_amc_duplicates(amc_aum_df, "amc_aum")
        findings += check_amc_negatives(amc_aum_df, "aum_cr", "amc_aum")
        findings += check_sources(amc_aum_df, "amc_aum")

    return findings


def findings_to_frame(findings: list) -> pd.DataFrame:
    """Turn findings into a table for Page 4, errors first."""
    if not findings:
        return pd.DataFrame(columns=["Level", "Check", "What we found"])
    order = {"error": 0, "warning": 1, "info": 2, "pass": 3}
    frame = pd.DataFrame(findings)
    frame["_order"] = frame["level"].map(order).fillna(2)
    frame = frame.sort_values(["_order", "check"]).drop(columns=["_order"])
    frame.columns = ["Level", "Check", "What we found"]
    frame["Level"] = frame["Level"].str.capitalize()
    return frame.reset_index(drop=True)


def summarise_findings(findings: list) -> dict:
    """Count findings by level, for the headline cards on Page 4."""
    summary = {"error": 0, "warning": 0, "info": 0, "pass": 0}
    for finding in findings:
        level = finding.get("level", "info")
        summary[level] = summary.get(level, 0) + 1
    return summary


def missing_values_table(df: pd.DataFrame, numeric_columns=None) -> pd.DataFrame:
    """One row per numeric column: how many months are missing."""
    columns = numeric_columns or SIP_NUMERIC_COLUMNS
    rows = []
    for col in columns:
        if col not in df.columns:
            rows.append([COLUMN_LABELS.get(col, col), "Data not available", ""])
            continue
        missing = df[df[col].isna()]
        months = ", ".join(_month_label(r) for _, r in missing.iterrows())
        rows.append([COLUMN_LABELS.get(col, col), len(missing), months or "None"])
    return pd.DataFrame(rows, columns=["Column", "Missing months (count)",
                                       "Which months"])


def sources_table(df: pd.DataFrame, file_label: str) -> pd.DataFrame:
    """Unique sources in one file, with link, date checked and coverage."""
    columns = ["File", "Source", "Link", "Date checked", "Rows", "Months covered"]
    if df.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    grouped = df.groupby(["source_name", "source_url", "date_checked"],
                         dropna=False)
    for (name, url, checked), group in grouped:
        months = group.dropna(subset=["month"])["month"]
        if months.empty:
            covered = "Data not available"
        else:
            covered = (f"{months.min().strftime('%b %Y')} to "
                       f"{months.max().strftime('%b %Y')}")
        rows.append([file_label, name or "Data not available",
                     url or "Data not available",
                     checked or "Data not available", len(group), covered])
    return pd.DataFrame(rows, columns=columns)
