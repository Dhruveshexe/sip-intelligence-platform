"""
loader.py — Read and clean data files from the /data folder.

Simple rules:
- This file only reads files you place in /data. It never scrapes websites.
- If a file or a value is missing, we keep it missing (empty / NaN).
  We never fill in or guess a number.
- Every data file must keep its source columns:
  source_name, source_url, date_checked.
"""

from pathlib import Path

import pandas as pd

# The project root is one folder above /src.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"

# Columns each file must have. If a column is missing in the file,
# we add it as empty so the app can show "Data not available".
SIP_MONTHLY_COLUMNS = [
    "month",
    "new_sip_lakh",
    "closed_or_matured_lakh",
    "outstanding_accounts_lakh",
    "contributing_accounts_lakh",
    "sip_contribution_cr",
    "sip_aum_lakh_cr",
    "source_name",
    "source_url",
    "date_checked",
]

SIP_NUMERIC_COLUMNS = [
    "new_sip_lakh",
    "closed_or_matured_lakh",
    "outstanding_accounts_lakh",
    "contributing_accounts_lakh",
    "sip_contribution_cr",
    "sip_aum_lakh_cr",
]

AMC_FLOWS_COLUMNS = [
    "month",
    "amc_name",
    "net_flow_cr",
    "category",
    "source_name",
    "source_url",
    "date_checked",
]

AMC_AUM_COLUMNS = [
    "month",
    "amc_name",
    "aum_cr",
    "category",
    "source_name",
    "source_url",
    "date_checked",
]

CRM_IDEAS_COLUMNS = [
    "idea_name",
    "data_signal",
    "how_it_would_work",
    "team_benefit",
]


def _read_table(path: Path) -> pd.DataFrame:
    """Read one CSV or Excel file. Return an empty DataFrame if not found."""
    if not path.exists():
        return pd.DataFrame()

    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, dtype=str)
    raise ValueError(f"Unsupported file type: {path.name}. Use CSV or Excel.")


def _find_file(stem: str) -> Path:
    """
    Find a data file by name without extension.
    Example: stem='sip_monthly' finds sip_monthly.csv or sip_monthly.xlsx.
    CSV is checked first.
    """
    for suffix in [".csv", ".xlsx", ".xls"]:
        candidate = DATA_DIR / f"{stem}{suffix}"
        if candidate.exists():
            return candidate
    return DATA_DIR / f"{stem}.csv"  # default path (may not exist)


def _clean_text(value):
    """Clean one text cell: strip spaces, turn blanks into None."""
    if value is None:
        return None
    if isinstance(value, float) and pd.isna(value):
        return None
    text = str(value).strip()
    return text if text else None


def _ensure_columns(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    """Make sure all expected columns exist. Missing ones become empty."""
    df = df.copy()
    # Clean column names: remove spaces and make lower-case.
    df.columns = [str(c).strip().lower() for c in df.columns]
    for col in columns:
        if col not in df.columns:
            df[col] = None
    return df[columns]


def _parse_month(series: pd.Series) -> pd.Series:
    """
    Parse month values like '2026-11' or '2026-11-01' into dates.
    Bad or empty months become NaT (missing). We do not guess them.
    """
    cleaned = series.apply(_clean_text)
    return pd.to_datetime(cleaned, errors="coerce")


def _parse_numbers(df: pd.DataFrame, numeric_columns: list) -> pd.DataFrame:
    """
    Convert numeric columns to numbers.
    Text like '1,075.32' becomes 1075.32. Empty or bad values become NaN.
    """
    df = df.copy()
    for col in numeric_columns:
        cleaned = df[col].apply(
            lambda v: str(v).replace(",", "").strip() if _clean_text(v) else None
        )
        df[col] = pd.to_numeric(cleaned, errors="coerce")
    return df


def load_sip_monthly(path=None) -> pd.DataFrame:
    """
    Load data/sip_monthly.csv (or .xlsx).

    Returns a clean DataFrame sorted by month (oldest first).
    Adds a helper column 'month_label' like 'Nov 2026' for charts.
    If the file is missing or empty, returns an empty DataFrame
    with the right columns so the app can show "Data not available".
    """
    file_path = Path(path) if path else _find_file("sip_monthly")
    raw = _read_table(file_path)

    if raw.empty:
        empty = pd.DataFrame(columns=SIP_MONTHLY_COLUMNS + ["month_label"])
        empty["month"] = pd.to_datetime(empty["month"])
        return empty

    df = _ensure_columns(raw, SIP_MONTHLY_COLUMNS)
    df["month"] = _parse_month(df["month"])
    df = _parse_numbers(df, SIP_NUMERIC_COLUMNS)

    for col in ["source_name", "source_url", "date_checked"]:
        df[col] = df[col].apply(_clean_text)

    # Keep rows even if a month is bad; checks.py will warn about them.
    # Sort valid months first, oldest to newest.
    df = df.sort_values("month", na_position="last").reset_index(drop=True)
    df["month_label"] = df["month"].dt.strftime("%b %Y")
    return df


def load_amc_flows(path=None) -> pd.DataFrame:
    """Load data/amc_flows.csv (or .xlsx). Empty template returns empty."""
    file_path = Path(path) if path else _find_file("amc_flows")
    raw = _read_table(file_path)

    if raw.empty:
        empty = pd.DataFrame(columns=AMC_FLOWS_COLUMNS + ["month_label"])
        empty["month"] = pd.to_datetime(empty["month"])
        return empty

    df = _ensure_columns(raw, AMC_FLOWS_COLUMNS)
    df["month"] = _parse_month(df["month"])
    df = _parse_numbers(df, ["net_flow_cr"])
    for col in ["amc_name", "category", "source_name", "source_url", "date_checked"]:
        df[col] = df[col].apply(_clean_text)

    df = df.sort_values(["month", "amc_name"], na_position="last").reset_index(drop=True)
    df["month_label"] = df["month"].dt.strftime("%b %Y")
    return df


def load_amc_aum(path=None) -> pd.DataFrame:
    """Load data/amc_aum.csv (or .xlsx). Empty template returns empty."""
    file_path = Path(path) if path else _find_file("amc_aum")
    raw = _read_table(file_path)

    if raw.empty:
        empty = pd.DataFrame(columns=AMC_AUM_COLUMNS + ["month_label"])
        empty["month"] = pd.to_datetime(empty["month"])
        return empty

    df = _ensure_columns(raw, AMC_AUM_COLUMNS)
    df["month"] = _parse_month(df["month"])
    df = _parse_numbers(df, ["aum_cr"])
    for col in ["amc_name", "category", "source_name", "source_url", "date_checked"]:
        df[col] = df[col].apply(_clean_text)

    df = df.sort_values(["month", "amc_name"], na_position="last").reset_index(drop=True)
    df["month_label"] = df["month"].dt.strftime("%b %Y")
    return df


def load_crm_ideas(path=None) -> pd.DataFrame:
    """Load data/crm_ideas.csv. Used by Page 3 in Phase 4."""
    file_path = Path(path) if path else _find_file("crm_ideas")
    raw = _read_table(file_path)

    if raw.empty:
        return pd.DataFrame(columns=CRM_IDEAS_COLUMNS)

    df = _ensure_columns(raw, CRM_IDEAS_COLUMNS)
    for col in CRM_IDEAS_COLUMNS:
        df[col] = df[col].apply(_clean_text)
    return df


def load_all() -> dict:
    """Load every data file at once. Handy for app.py."""
    return {
        "sip_monthly": load_sip_monthly(),
        "amc_flows": load_amc_flows(),
        "amc_aum": load_amc_aum(),
        "crm_ideas": load_crm_ideas(),
    }
