"""
metrics.py — All formulas in one place.

Rules:
- If an input is missing, the result is missing (NaN).
  The app will show "Data not available". We never guess.
- Every formula here has a test in tests/test_metrics.py.
- HOW_CALCULATED holds the short text for the
  "How this is calculated" box next to each metric.
"""

import math

import numpy as np
import pandas as pd

# Short, simple-English explanations for the app screen.
HOW_CALCULATED = {
    "stoppage_ratio_pct": (
        "How this is calculated: SIP stoppage ratio (%) = "
        "closed or matured SIPs / new SIPs x 100. "
        "Above 100% means more SIPs closed than new SIPs started that month."
    ),
    "net_sip_added_lakh": (
        "How this is calculated: Net SIP accounts added (lakh) = "
        "new SIPs - closed or matured SIPs. "
        "A negative number means outstanding SIP accounts fell that month."
    ),
    "avg_contribution_rs": (
        "How this is calculated: Average contribution per contributing "
        "account (Rs) = (SIP contribution in crore x 10,000,000) / "
        "(contributing accounts in lakh x 100,000). "
        "It is shown only for months where contributing accounts are available."
    ),
    "mom_pct": (
        "How this is calculated: Month-on-month change (%) = "
        "(this month - last month) / last month x 100."
    ),
    "yoy_pct": (
        "How this is calculated: Year-on-year change (%) = "
        "(this month - same month last year) / same month last year x 100. "
        "It needs 13 months of data, so it stays blank until then."
    ),
}


def _is_missing(value) -> bool:
    """True if a value is None, NaN, or not a real number."""
    if value is None:
        return True
    try:
        return math.isnan(float(value))
    except (TypeError, ValueError):
        return True


def stoppage_ratio_pct(closed_or_matured_lakh, new_sip_lakh):
    """
    SIP stoppage ratio (%) = closed / new x 100.
    Example: closed 59.12, new 50.68 -> 116.65%.
    Returns NaN if new is missing or zero, or closed is missing.
    """
    if _is_missing(closed_or_matured_lakh) or _is_missing(new_sip_lakh):
        return float("nan")
    if float(new_sip_lakh) == 0:
        return float("nan")
    return float(closed_or_matured_lakh) / float(new_sip_lakh) * 100


def net_sip_added_lakh(new_sip_lakh, closed_or_matured_lakh):
    """
    Net SIP accounts added (lakh) = new - closed.
    Example: new 50.68, closed 59.12 -> -8.44 lakh.
    Returns NaN if either input is missing.
    """
    if _is_missing(new_sip_lakh) or _is_missing(closed_or_matured_lakh):
        return float("nan")
    return float(new_sip_lakh) - float(closed_or_matured_lakh)


def avg_contribution_rs(sip_contribution_cr, contributing_accounts_lakh):
    """
    Average contribution per contributing account (Rs)
    = (contribution_cr x 10,000,000) / (contributing_lakh x 100,000).

    Example: contribution 32,297 crore, contributing 1,002 lakh
    -> (32297 x 10,000,000) / (1002 x 100,000) = Rs 3,223.25 approx.
    Returns NaN if either input is missing, or contributing is zero.
    """
    if _is_missing(sip_contribution_cr) or _is_missing(contributing_accounts_lakh):
        return float("nan")
    if float(contributing_accounts_lakh) == 0:
        return float("nan")
    return (float(sip_contribution_cr) * 10_000_000) / (
        float(contributing_accounts_lakh) * 100_000
    )


def pct_change(current, previous):
    """
    Percentage change = (current - previous) / previous x 100.
    Used for both month-on-month and year-on-year changes.
    Returns NaN if either input is missing, or previous is zero.
    """
    if _is_missing(current) or _is_missing(previous):
        return float("nan")
    if float(previous) == 0:
        return float("nan")
    return (float(current) - float(previous)) / float(previous) * 100


def add_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add all calculated columns to the SIP monthly DataFrame.

    The DataFrame must already be sorted by month, oldest first
    (loader.py does this). Month-on-month compares each row with
    the row above it. Year-on-year compares with the row 12 rows above,
    so it stays NaN until 13 months of data exist.

    New columns:
    - stoppage_ratio_pct
    - net_sip_added_lakh
    - avg_contribution_rs
    - mom_new_pct, mom_closed_pct, mom_contribution_pct,
      mom_stoppage_pct_points (change in percentage points, not %)
    - yoy_new_pct, yoy_closed_pct, yoy_contribution_pct
    """
    if df is None or df.empty:
        return df.copy() if df is not None else pd.DataFrame()

    out = df.copy()

    out["stoppage_ratio_pct"] = [
        stoppage_ratio_pct(c, n)
        for c, n in zip(out["closed_or_matured_lakh"], out["new_sip_lakh"])
    ]
    out["net_sip_added_lakh"] = [
        net_sip_added_lakh(n, c)
        for n, c in zip(out["new_sip_lakh"], out["closed_or_matured_lakh"])
    ]
    out["avg_contribution_rs"] = [
        avg_contribution_rs(contrib, accounts)
        for contrib, accounts in zip(
            out["sip_contribution_cr"], out["contributing_accounts_lakh"]
        )
    ]

    # Month-on-month % change (needs the previous row).
    out["mom_new_pct"] = out["new_sip_lakh"].pct_change(periods=1, fill_method=None) * 100
    out["mom_closed_pct"] = out["closed_or_matured_lakh"].pct_change(periods=1, fill_method=None) * 100
    out["mom_contribution_pct"] = out["sip_contribution_cr"].pct_change(periods=1, fill_method=None) * 100
    out["mom_avg_contribution_pct"] = out["avg_contribution_rs"].pct_change(periods=1, fill_method=None) * 100

    # Stoppage ratio change is shown in percentage points.
    # Example: 81.4% last month to 116.7% this month = +35.3 points.
    out["mom_stoppage_pct_points"] = out["stoppage_ratio_pct"].diff(periods=1)

    # Year-on-year % change (needs the row 12 months above).
    out["yoy_new_pct"] = out["new_sip_lakh"].pct_change(periods=12, fill_method=None) * 100
    out["yoy_closed_pct"] = out["closed_or_matured_lakh"].pct_change(periods=12, fill_method=None) * 100
    out["yoy_contribution_pct"] = out["sip_contribution_cr"].pct_change(periods=12, fill_method=None) * 100

    # pct_change can produce inf if the previous value is 0. Turn inf into NaN.
    out = out.replace([np.inf, -np.inf], np.nan)
    return out


def latest_row(df: pd.DataFrame):
    """
    Return the last (most recent) row as a Series, or None if empty.
    Page 1 headline cards use this row.
    """
    if df is None or df.empty:
        return None
    return df.iloc[-1]


def format_value(value, decimals=2, suffix=""):
    """
    Format a number for the screen.
    Missing values show exactly: Data not available
    """
    if _is_missing(value):
        return "Data not available"
    return f"{float(value):,.{decimals}f}{suffix}"


def format_pct_change(value, decimals=1):
    """
    Format a % change with a + or - sign, like +2.4% or -19.9%.
    Missing values show: Data not available
    """
    if _is_missing(value):
        return "Data not available"
    return f"{float(value):+,.{decimals}f}%"


# ---------------------------------------------------------------------------
# Peer AMC formulas (Page 2)
# ---------------------------------------------------------------------------
# These functions only reshape and divide numbers that are already in
# amc_aum.csv / amc_flows.csv. They never add a peer number of their own.

# Names that mean "the whole industry" in amc_aum.csv.
INDUSTRY_TOTAL_NAMES = {"industry total", "industry", "grand total", "total industry"}


def _is_industry_total(amc_name) -> bool:
    return str(amc_name).strip().lower() in INDUSTRY_TOTAL_NAMES


def last_n_months(df: pd.DataFrame, n: int = 12) -> pd.DataFrame:
    """Keep only the most recent n distinct months in the file."""
    if df is None or df.empty:
        return df
    months = sorted(df.dropna(subset=["month"])["month"].unique())
    keep = set(months[-n:])
    return df[df["month"].isin(keep)].copy()


def aum_trend_table(aum_df: pd.DataFrame, amcs: list,
                    category: str, months: int = 12) -> pd.DataFrame:
    """
    AUM by month for the selected AMCs and one category.

    Returns a wide table: one row per month, one column per AMC.
    Missing AMC-months stay blank (NaN). Industry Total rows are
    excluded here; they are used only as the market-share denominator.
    """
    columns = ["month", "month_label"] + list(amcs)
    if aum_df is None or aum_df.empty or not amcs:
        return pd.DataFrame(columns=columns)
    part = aum_df[(aum_df["category"] == category)
                  & (aum_df["amc_name"].isin(amcs))]
    part = last_n_months(part, months)
    if part.empty:
        return pd.DataFrame(columns=columns)
    wide = part.pivot_table(index=["month", "month_label"],
                            columns="amc_name", values="aum_cr",
                            aggfunc="first").reset_index()
    for amc in amcs:
        if amc not in wide.columns:
            wide[amc] = np.nan
    return wide[columns].sort_values("month").reset_index(drop=True)


def market_share_table(aum_df: pd.DataFrame, amcs: list,
                       category: str, months: int = 12):
    """
    Market share (%) = AMC AUM / denominator AUM x 100, by month.

    Denominator rule (important for honesty):
    - If the file has an Industry Total row for that month and category,
      the denominator is the industry total, so this is true market share.
    - Otherwise the denominator is the sum of ALL AMCs in the file for
      that month and category, and the result is only the share of the
      AUM covered by the file. The returned basis text says which one
      was used, and Page 2 shows that text under the chart.

    Returns (wide_table, basis_text).
    """
    columns = ["month", "month_label"] + list(amcs)
    empty_basis = "Data not available"
    if aum_df is None or aum_df.empty or not amcs:
        return pd.DataFrame(columns=columns), empty_basis

    part = last_n_months(aum_df[aum_df["category"] == category], months)
    if part.empty:
        return pd.DataFrame(columns=columns), empty_basis

    industry = part[part["amc_name"].apply(_is_industry_total)]
    has_industry = not industry.empty
    if has_industry:
        denominator = industry.groupby("month")["aum_cr"].first()
        basis = ("How this is calculated: market share (%) = AMC AUM / "
                 "Industry Total AUM in your file x 100, for the same "
                 "month and category.")
    else:
        denominator = part.groupby("month")["aum_cr"].sum(min_count=1)
        basis = ("How this is calculated: share (%) = AMC AUM / total AUM "
                 "of all AMCs in your file x 100. Your file has no "
                 "Industry Total row, so this is the share of the AUM "
                 "covered by your file, not full industry market share. "
                 "Add an Industry Total row to amc_aum.csv for true "
                 "market share.")

    trend = aum_trend_table(aum_df, amcs, category, months)
    if trend.empty:
        return trend, basis
    share = trend.copy()
    denom = share["month"].map(denominator)
    for amc in amcs:
        share[amc] = np.where(
            denom.notna() & (denom != 0), share[amc] / denom * 100, np.nan)
    return share, basis


def flows_by_category_table(flows_df: pd.DataFrame, amcs: list,
                            month=None) -> pd.DataFrame:
    """
    Net flows by category for the selected AMCs in one month
    (the latest month in the file if month is not given).

    Returns a wide table: one row per category, one column per AMC.
    Negative values are kept: they mean net outflow.
    """
    columns = ["category"] + list(amcs)
    if flows_df is None or flows_df.empty or not amcs:
        return pd.DataFrame(columns=columns)
    part = flows_df[flows_df["amc_name"].isin(amcs)].dropna(subset=["month"])
    if part.empty:
        return pd.DataFrame(columns=columns)
    chosen = month if month is not None else part["month"].max()
    part = part[part["month"] == chosen]
    if part.empty:
        return pd.DataFrame(columns=columns)
    wide = part.pivot_table(index="category", columns="amc_name",
                            values="net_flow_cr", aggfunc="sum").reset_index()
    for amc in amcs:
        if amc not in wide.columns:
            wide[amc] = np.nan
    return wide[columns].sort_values("category").reset_index(drop=True)


def flows_last_12m_by_category(flows_df: pd.DataFrame,
                               amcs: list) -> pd.DataFrame:
    """
    Total net flow over the last 12 months in the file, by category.
    Used as the supporting table under the flows chart.
    """
    columns = ["category"] + list(amcs)
    if flows_df is None or flows_df.empty or not amcs:
        return pd.DataFrame(columns=columns)
    part = last_n_months(flows_df[flows_df["amc_name"].isin(amcs)], 12)
    if part.empty:
        return pd.DataFrame(columns=columns)
    wide = part.pivot_table(index="category", columns="amc_name",
                            values="net_flow_cr", aggfunc="sum").reset_index()
    for amc in amcs:
        if amc not in wide.columns:
            wide[amc] = np.nan
    return wide[columns].sort_values("category").reset_index(drop=True)
