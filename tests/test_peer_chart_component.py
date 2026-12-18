"""Tests for the interactive Peer AMC chart components.

Fixture numbers are TEST FIXTURES ONLY (same spirit as
test_peer_and_crm.py): they prove the builders carry values through
faithfully and are never written to /data.
"""

import unittest

import pandas as pd

from src.metrics import (
    aum_trend_table,
    flows_by_category_table,
    market_share_table,
)
from src.peer_chart_component import (
    build_peer_flows_data,
    build_peer_line_data,
    render_peer_flows_html,
    render_peer_line_html,
)


def _aum_fixture():
    months = pd.to_datetime(["2026-09-01", "2026-10-01", "2026-11-01"])
    rows = []
    values = {
        "Base AMC": [100.0, 110.0, 120.0],
        "Peer AMC A": [300.0, None, 320.0],
        "Industry Total": [1000.0, 1100.0, 1200.0],
    }
    for amc, vals in values.items():
        for month, val in zip(months, vals):
            if val is None:
                continue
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


class TestPeerLineData(unittest.TestCase):
    def setUp(self):
        aum = _aum_fixture()
        self.amcs = ["Base AMC", "Peer AMC A"]
        trend = aum_trend_table(aum, self.amcs, "Total")
        share, basis = market_share_table(aum, self.amcs, "Total")
        self.data = build_peer_line_data(
            trend, share, self.amcs, "Total", basis,
            source_line="Source: test fixture")

    def test_labels_and_series(self):
        self.assertEqual(self.data["labels"],
                         ["Sep 2026", "Oct 2026", "Nov 2026"])
        base, peer = self.data["series"]
        self.assertEqual(base["aum"], [100.0, 110.0, 120.0])
        self.assertEqual(base["share"], [10.0, 10.0, 10.0])
        self.assertEqual(peer["aum"][0], 300.0)
        self.assertIsNone(peer["aum"][1])  # missing month stays a gap

    def test_basis_and_html(self):
        self.assertIn("Industry Total", self.data["basis"])
        html = render_peer_line_html(self.data)
        self.assertIn("Market Share", html)
        self.assertIn("Base AMC", html)
        self.assertIn("Show Values", html)


class TestPeerFlowsData(unittest.TestCase):
    def setUp(self):
        flows = _flows_fixture()
        self.amcs = ["Base AMC", "Peer AMC A"]
        by_cat = flows_by_category_table(flows, self.amcs)
        self.data = build_peer_flows_data(
            by_cat, self.amcs, "Nov 2026",
            source_line="Source: test fixture")

    def test_negative_flow_kept(self):
        base = self.data["series"][0]
        flexi = self.data["categories"].index("Flexi Cap")
        self.assertEqual(base["values"][flexi], -5.0)
        liquid = self.data["categories"].index("Liquid")
        self.assertEqual(base["values"][liquid], 30.0)
        peer = self.data["series"][1]
        self.assertIsNone(peer["values"][liquid])

    def test_html(self):
        html = render_peer_flows_html(self.data)
        self.assertIn("Net Flows by Category", html)
        self.assertIn("Nov 2026", html)
        self.assertIn("Net outflow", html)


if __name__ == "__main__":
    unittest.main()
