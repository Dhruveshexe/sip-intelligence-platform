"""
test_peer_and_crm.py — Tests for Page 2 formulas and Page 3 data.

The AMC numbers in this file are TEST FIXTURES ONLY. They exist to
prove the formulas work. They are never written to /data and never
shown in the app as real peer data.
"""

import unittest

import pandas as pd

from src.loader import load_crm_ideas
from src.metrics import (
    aum_trend_table,
    flows_by_category_table,
    flows_last_12m_by_category,
    last_n_months,
    market_share_table,
)


def _aum_fixture(with_industry=True):
    """Small invented AUM table for formula tests only."""
    months = pd.to_datetime(["2026-09-01", "2026-10-01", "2026-11-01"])
    rows = []
    values = {
        "Base AMC": [100.0, 110.0, 120.0],
        "Peer AMC A": [300.0, 300.0, 300.0],
    }
    if with_industry:
        values["Industry Total"] = [1000.0, 1100.0, 1200.0]
    for amc, vals in values.items():
        for month, val in zip(months, vals):
            rows.append({
                "month": month,
                "month_label": month.strftime("%b %Y"),
                "amc_name": amc,
                "aum_cr": val,
                "category": "Total",
            })
    return pd.DataFrame(rows)


def _flows_fixture():
    months = pd.to_datetime(["2026-10-01", "2026-11-01"])
    rows = []
    data = [
        ("Base AMC", "Flexi Cap", [10.0, -5.0]),
        ("Base AMC", "Liquid", [20.0, 30.0]),
        ("Peer AMC A", "Flexi Cap", [40.0, 50.0]),
    ]
    for amc, category, vals in data:
        for month, val in zip(months, vals):
            rows.append({
                "month": month,
                "month_label": month.strftime("%b %Y"),
                "amc_name": amc,
                "net_flow_cr": val,
                "category": category,
            })
    return pd.DataFrame(rows)


class TestPeerFormulas(unittest.TestCase):
    def test_aum_trend_wide_table(self):
        trend = aum_trend_table(
            _aum_fixture(), ["Base AMC", "Peer AMC A"], "Total")
        self.assertEqual(list(trend["month_label"]),
                         ["Sep 2026", "Oct 2026", "Nov 2026"])
        self.assertEqual(list(trend["Base AMC"]),
                         [100.0, 110.0, 120.0])

    def test_market_share_with_industry_total(self):
        share, basis = market_share_table(
            _aum_fixture(with_industry=True), ["Base AMC"], "Total")
        # 100/1000, 110/1100, 120/1200 = 10% each month.
        self.assertEqual(list(share["Base AMC"].round(2)),
                         [10.0, 10.0, 10.0])
        self.assertIn("Industry Total", basis)

    def test_market_share_without_industry_is_file_share(self):
        share, basis = market_share_table(
            _aum_fixture(with_industry=False), ["Base AMC"], "Total")
        # Sep: 100 / (100+300) = 25% of the file total.
        self.assertAlmostEqual(share.iloc[0]["Base AMC"], 25.0)
        self.assertIn("not full industry market share", basis)

    def test_last_12_months(self):
        months = pd.date_range("2025-01-01", periods=15, freq="MS")
        df = pd.DataFrame({"month": months, "aum_cr": range(15)})
        kept = last_n_months(df, 12)
        self.assertEqual(kept["month"].nunique(), 12)
        self.assertEqual(kept["month"].min(), months[3])

    def test_flows_by_category_latest_month(self):
        table = flows_by_category_table(
            _flows_fixture(), ["Base AMC", "Peer AMC A"])
        flexi = table[table["category"] == "Flexi Cap"].iloc[0]
        self.assertEqual(flexi["Base AMC"], -5.0)  # outflow kept
        self.assertEqual(flexi["Peer AMC A"], 50.0)

    def test_flows_last_12m_totals(self):
        table = flows_last_12m_by_category(
            _flows_fixture(), ["Base AMC"])
        flexi = table[table["category"] == "Flexi Cap"].iloc[0]
        liquid = table[table["category"] == "Liquid"].iloc[0]
        self.assertEqual(flexi["Base AMC"], 5.0)   # 10 + (-5)
        self.assertEqual(liquid["Base AMC"], 50.0)  # 20 + 30

    def test_empty_inputs(self):
        empty = pd.DataFrame(columns=["month", "month_label", "amc_name",
                                      "aum_cr", "category"])
        trend = aum_trend_table(empty, ["Base AMC"], "Total")
        self.assertTrue(trend.empty)
        share, basis = market_share_table(empty, ["Base AMC"],
                                          "Total")
        self.assertTrue(share.empty)
        self.assertEqual(basis, "Data not available")


class TestCrmIdeasFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ideas = load_crm_ideas()

    def test_exactly_five_ideas(self):
        self.assertEqual(len(self.ideas), 5)

    def test_first_idea_is_the_required_example(self):
        self.assertEqual(self.ideas.iloc[0]["idea_name"],
                         "Distributor SIP-closure alert")

    def test_every_field_filled(self):
        for col in ["idea_name", "data_signal", "how_it_would_work",
                    "team_benefit"]:
            self.assertTrue(self.ideas[col].notna().all(), col)
            self.assertTrue((self.ideas[col].str.strip() != "").all(), col)

    def test_signals_cite_starter_numbers(self):
        signals = " ".join(self.ideas["data_signal"])
        for needle in ["116.65%", "102.52%", "25.3%", "Rs 3223.25",
                       "1079.21"]:
            self.assertIn(needle, signals)


if __name__ == "__main__":
    unittest.main()
