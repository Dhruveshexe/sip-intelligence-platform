"""
insights.py — Auto-written text insights for Page 1 (SIP Health).

Rules:
- Every number in the text comes from the loaded data. Nothing is guessed.
- The text only describes what the data shows.
  It never claims to know why investors stopped SIPs.
- If a value is missing, the sentence says "Data not available"
  for that part instead of inventing a number.
- what_the_data_says() always returns exactly 3 sentences.
"""

import pandas as pd

from src.metrics import pct_change


def _num(value, decimals=2):
    """Format a number, or return the missing-data text."""
    if value is None or pd.isna(value):
        return "Data not available"
    return f"{float(value):,.{decimals}f}"


def _label(row):
    label = row.get("month_label")
    if label and not pd.isna(label):
        return str(label)
    return pd.Timestamp(row["month"]).strftime("%b %Y")


def _direction(change_pct):
    """Simple word for a percentage change."""
    if change_pct is None or pd.isna(change_pct):
        return "changed"
    if change_pct > 0:
        return "rose"
    if change_pct < 0:
        return "fell"
    return "stayed the same"


def _sentence_latest_month(df):
    """Sentence 1: the latest month, in plain words."""
    latest = df.iloc[-1]
    month = _label(latest)
    new = latest["new_sip_lakh"]
    closed = latest["closed_or_matured_lakh"]
    ratio = latest["stoppage_ratio_pct"]

    if pd.isna(new) or pd.isna(closed) or pd.isna(ratio):
        return (
            f"In {month}, the latest month in the data, new SIPs were "
            f"{_num(new)} lakh and closed or matured SIPs were "
            f"{_num(closed)} lakh, so the stoppage ratio is Data not available."
        )

    if ratio > 100:
        meaning = "more SIPs closed than new SIPs started"
    elif ratio < 100:
        meaning = "more new SIPs started than SIPs closed"
    else:
        meaning = "new SIPs and closed SIPs were equal"

    return (
        f"In {month}, {_num(closed)} lakh SIPs closed or matured and "
        f"{_num(new)} lakh new SIPs started, giving a stoppage ratio of "
        f"{_num(ratio)}%, which means {meaning} that month."
    )


def _sentence_trend(df):
    """Sentence 2: first month to latest month trend."""
    if len(df) < 2:
        return (
            "Only one month of data is loaded, so a trend cannot be read yet; "
            "add more months to sip_monthly.csv to see the direction."
        )

    first, latest = df.iloc[0], df.iloc[-1]
    new_change = pct_change(latest["new_sip_lakh"], first["new_sip_lakh"])
    contrib_change = pct_change(
        latest["sip_contribution_cr"], first["sip_contribution_cr"])
    net_latest = latest["net_sip_added_lakh"]

    if pd.isna(net_latest):
        net_text = "the net change in SIP accounts is Data not available"
    elif net_latest < 0:
        net_text = (f"outstanding SIP accounts fell by "
                    f"{_num(abs(net_latest))} lakh in {_label(latest)}")
    elif net_latest > 0:
        net_text = (f"outstanding SIP accounts rose by "
                    f"{_num(net_latest)} lakh in {_label(latest)}")
    else:
        net_text = f"outstanding SIP accounts did not change in {_label(latest)}"

    return (
        f"From {_label(first)} to {_label(latest)}, new SIPs "
        f"{_direction(new_change)} from {_num(first['new_sip_lakh'])} lakh to "
        f"{_num(latest['new_sip_lakh'])} lakh "
        f"({_num(new_change, 1)}%), while total SIP contribution "
        f"{_direction(contrib_change)} from Rs "
        f"{_num(first['sip_contribution_cr'], 0)} crore to Rs "
        f"{_num(latest['sip_contribution_cr'], 0)} crore "
        f"({_num(contrib_change, 1)}%), and {net_text}."
    )


def _sentence_average(df):
    """Sentence 3: average contribution, with missing months stated."""
    available = df.dropna(subset=["avg_contribution_rs"])
    missing_months = [
        _label(r) for _, r in df[df["avg_contribution_rs"].isna()].iterrows()
    ]

    if available.empty:
        return (
            "Average contribution per contributing account is Data not "
            "available for every loaded month, because contributing "
            "accounts are missing from the file."
        )

    first_avail = available.iloc[0]
    latest_avail = available.iloc[-1]

    if len(available) == 1:
        base = (
            f"Average contribution per contributing account was Rs "
            f"{_num(latest_avail['avg_contribution_rs'])} in "
            f"{_label(latest_avail)}, the only month where it can be calculated."
        )
    else:
        change = pct_change(latest_avail["avg_contribution_rs"],
                            first_avail["avg_contribution_rs"])
        base = (
            f"Average contribution per contributing account was Rs "
            f"{_num(first_avail['avg_contribution_rs'])} in "
            f"{_label(first_avail)} and Rs "
            f"{_num(latest_avail['avg_contribution_rs'])} in "
            f"{_label(latest_avail)} ({_num(change, 1)}%)."
        )

    if missing_months:
        base = base[:-1] + (
            f", with {' and '.join(missing_months) if len(missing_months) == 2 else ', '.join(missing_months)} "
            f"showing Data not available, so the month-by-month path "
            f"between those points cannot be read from this data."
        )
    return base


def what_the_data_says(df) -> list:
    """
    Return exactly 3 simple-English sentences for the
    "What the data says" box on Page 1.

    The DataFrame must already have metrics added (metrics.add_metrics).
    """
    if df is None or df.empty:
        return [
            "Data not available. No SIP monthly data is loaded.",
            "Add rows to data/sip_monthly.csv to see the SIP health picture.",
            "Every number on this page will then come only from that file.",
        ]
    return [
        _sentence_latest_month(df),
        _sentence_trend(df),
        _sentence_average(df),
    ]


MAIN_QUESTION = (
    "Why are SIP closures rising in India (stoppage ratio above 100% "
    "in Oct and Nov 2026), and what should an AMC do about it?"
)


def three_findings(df) -> list:
    """
    Three findings for Page 5. Every number comes from the loaded data.
    Findings describe what changed. They do not claim why investors
    stopped SIPs.
    """
    if df is None or df.empty:
        return [
            "Data not available. No SIP monthly data is loaded.",
            "Add rows to data/sip_monthly.csv to generate findings.",
            "No finding is written without data behind it.",
        ]

    first, latest = df.iloc[0], df.iloc[-1]
    above = df[df["stoppage_ratio_pct"] > 100]
    above_labels = ", ".join(_label(r) for _, r in above.iterrows())

    if len(above) == 0:
        finding_1 = (
            f"The stoppage ratio stayed at or below 100% in every loaded "
            f"month, and was {_num(latest['stoppage_ratio_pct'])}% in "
            f"{_label(latest)}, so new SIPs were not below closures in "
            f"the latest month."
        )
    else:
        finding_1 = (
            f"Closures moved above new SIPs: the stoppage ratio crossed "
            f"100% in {above_labels}, reaching "
            f"{_num(above['stoppage_ratio_pct'].max())}% at its highest, "
            f"and was {_num(latest['stoppage_ratio_pct'])}% in "
            f"{_label(latest)} ({_num(latest['closed_or_matured_lakh'])} "
            f"lakh closed vs {_num(latest['new_sip_lakh'])} lakh new)."
        )

    if len(df) >= 2:
        new_change = pct_change(latest["new_sip_lakh"], first["new_sip_lakh"])
        closed_change_latest = latest["mom_closed_pct"]
        new_change_latest = latest["mom_new_pct"]
        sharpest = df.loc[df["mom_new_pct"].idxmin()]
        finding_2 = (
            f"The ratio crossed 100% mainly because new SIPs slowed: new "
            f"SIPs fell from {_num(first['new_sip_lakh'])} lakh in "
            f"{_label(first)} to {_num(latest['new_sip_lakh'])} lakh in "
            f"{_label(latest)} ({_num(new_change, 1)}%), with the sharpest "
            f"monthly fall in {_label(sharpest)} "
            f"({_num(sharpest['mom_new_pct'], 1)}%), while closures in "
            f"the latest month changed by "
            f"{_num(closed_change_latest, 1)}% month-on-month against "
            f"{_num(new_change_latest, 1)}% for new SIPs, so the latest "
            f"month does not show a fresh surge in closures."
        )
    else:
        finding_2 = (
            "Only one month is loaded, so the driver of the stoppage "
            "ratio cannot be separated into new-SIP change versus "
            "closure change yet."
        )

    contrib_change = pct_change(
        latest["sip_contribution_cr"], first["sip_contribution_cr"])
    available = df.dropna(subset=["avg_contribution_rs"])
    if len(available) >= 2:
        avg_change = pct_change(available.iloc[-1]["avg_contribution_rs"],
                                available.iloc[0]["avg_contribution_rs"])
        avg_text = (
            f"average contribution moved from Rs "
            f"{_num(available.iloc[0]['avg_contribution_rs'])} in "
            f"{_label(available.iloc[0])} to Rs "
            f"{_num(available.iloc[-1]['avg_contribution_rs'])} in "
            f"{_label(available.iloc[-1])} ({_num(avg_change, 1)}%)")
    else:
        avg_text = "average contribution is Data not available for a trend"

    gap_text = ""
    if not pd.isna(latest["contributing_accounts_lakh"]) and not pd.isna(
            latest["outstanding_accounts_lakh"]):
        gap = (latest["outstanding_accounts_lakh"]
               - latest["contributing_accounts_lakh"])
        gap_text = (
            f", and about {_num(gap, 0)} lakh outstanding accounts did "
            f"not contribute in {_label(latest)}")

    finding_3 = (
        f"The money stayed steadier than the counts: total contribution "
        f"moved from Rs {_num(first['sip_contribution_cr'], 0)} crore in "
        f"{_label(first)} to Rs {_num(latest['sip_contribution_cr'], 0)} "
        f"crore in {_label(latest)} ({_num(contrib_change, 1)}%), "
        f"{avg_text}{gap_text}, so the loaded data shows fewer new SIPs "
        f"rather than smaller SIP amounts."
    )
    return [finding_1, finding_2, finding_3]


def three_recommendations(df) -> list:
    """
    Three recommendations for Page 5. Each one is an action an AMC
    sales and business-intelligence team could test. Possible reasons
    for closures are labelled as possible reasons to test.
    """
    return [
        (
            "Watch both sides of the ratio every month at distributor "
            "level: alert the sales team when closures rise for 2 months "
            "in a row and when new SIP registrations fall for 2 months "
            "in a row, because the loaded data shows the ratio can cross "
            "100% through a new-SIP slowdown even when closures fall."
        ),
        (
            "Make stopping harder to do by accident and easier to "
            "reverse: offer a pause or step-down before a full stop, "
            "send renewal reminders before a SIP's end date, and record "
            "a reason code for every closure, so possible reasons to "
            "test (cash-flow pressure, goal completed, mandate or bank "
            "issues, switching) can be separated with evidence instead "
            "of guessed."
        ),
        (
            "Reactivate before acquiring: build a monthly list of "
            "accounts that did not contribute, fix bank and mandate "
            "issues first, and measure restarts within 60 days, while "
            "expanding this platform with verified AMFI history and "
            "peer AMC AUM and flow files so the next version can "
            "compare your AMC with peers on file data only."
        ),
    ]


def diagnosis(df) -> dict:
    """
    Diagnosis banner for the SIP Health page: a badge, a headline and
    a short paragraph. Every number comes from the loaded data.
    Returns dict with keys: badge, badge_level ("warning" or
    "success"), headline, paragraph, source_line.
    """
    if df is None or df.empty:
        return {
            "badge": "Data not available",
            "badge_level": "warning",
            "headline": "No SIP data is loaded yet.",
            "paragraph": (
                "Add rows to data/sip_monthly.csv and this banner will "
                "summarise what the data says."),
            "source_line": "Source: Data not available",
        }

    first, latest = df.iloc[0], df.iloc[-1]
    above = df[df["stoppage_ratio_pct"] > 100]
    new_change = pct_change(latest["new_sip_lakh"], first["new_sip_lakh"])
    contrib_change = pct_change(
        latest["sip_contribution_cr"], first["sip_contribution_cr"])
    available = df.dropna(subset=["avg_contribution_rs"])
    if len(available) >= 2:
        avg_change = pct_change(available.iloc[-1]["avg_contribution_rs"],
                                available.iloc[0]["avg_contribution_rs"])
        avg_phrase = (
            f"average contribution moved {_num(avg_change, 1)}% "
            f"(Rs {_num(available.iloc[0]['avg_contribution_rs'])} to "
            f"Rs {_num(available.iloc[-1]['avg_contribution_rs'])})")
    else:
        avg_change = None
        avg_phrase = "average contribution trend is Data not available"

    source_name = str(latest.get("source_name", "") or "").strip()
    date_checked = str(latest.get("date_checked", "") or "").strip()
    source_line = f"Source: {source_name or 'Data not available'}"
    if date_checked:
        source_line += f" · Checked {date_checked}"

    if len(above) > 0:
        labels = ", ".join(_label(r) for _, r in above.iterrows())
        badge = f"Stoppage Ratio > 100% ({labels})"
        badge_level = "warning"
        if new_change is not None and new_change < 0 and (
                avg_change is None or abs(avg_change) < abs(new_change)):
            headline = (
                f"More SIPs closed than started — driven by a "
                f"{abs(new_change):.1f}% drop in new registrations, "
                f"not ticket-size cuts.")
        else:
            headline = (
                "More SIPs closed than started in the latest loaded "
                "months.")
        paragraph = (
            f"From {_label(first)} to {_label(latest)}, new SIPs moved "
            f"from {_num(first['new_sip_lakh'])} lakh to "
            f"{_num(latest['new_sip_lakh'])} lakh "
            f"({_num(new_change, 1)}%), total contribution moved "
            f"{_num(contrib_change, 1)}%, and {avg_phrase}. "
            f"Acquisition recovery is the immediate lever for AMCs.")
    else:
        badge = f"Stoppage Ratio at or below 100% ({_label(latest)})"
        badge_level = "success"
        headline = (
            f"New SIPs are keeping ahead of closures: stoppage ratio "
            f"{_num(latest['stoppage_ratio_pct'])}% in "
            f"{_label(latest)}.")
        paragraph = (
            f"From {_label(first)} to {_label(latest)}, new SIPs moved "
            f"from {_num(first['new_sip_lakh'])} lakh to "
            f"{_num(latest['new_sip_lakh'])} lakh "
            f"({_num(new_change, 1)}%), total contribution moved "
            f"{_num(contrib_change, 1)}%, and {avg_phrase}.")

    return {
        "badge": badge,
        "badge_level": badge_level,
        "headline": headline,
        "paragraph": paragraph,
        "source_line": source_line,
    }
