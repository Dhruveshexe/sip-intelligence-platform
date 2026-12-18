"""Tests for the interactive SVG chart component data + HTML."""

import unittest

from src.chart_component import build_chart_data, render_chart_html
from src.loader import load_sip_monthly
from src.metrics import add_metrics


class TestChartComponent(unittest.TestCase):
    def setUp(self):
        self.sip = add_metrics(load_sip_monthly())
        self.data = build_chart_data(self.sip)

    def test_months_and_values(self):
        months = self.data["months"]
        self.assertEqual(len(months), 4)
        nov = months[-1]
        self.assertEqual(nov["label"], "Nov 2026")
        self.assertAlmostEqual(nov["new"], 49.62)
        self.assertAlmostEqual(nov["closed"], 50.87)
        self.assertAlmostEqual(nov["ratio"], 102.52, places=2)
        self.assertAlmostEqual(nov["contribution"], 31965)
        self.assertAlmostEqual(nov["avg"], 3199.96, places=2)

    def test_avg_present_for_all_verified_months(self):
        sep = self.data["months"][1]
        self.assertAlmostEqual(sep["avg"], 3228.11, places=2)

    def test_source_carried(self):
        self.assertIn("AMFI Monthly Note November 2026", self.data["sourceName"])
        self.assertEqual(self.data["dateChecked"], "2026-12-19")

    def test_html_contains_real_data_and_no_mock_numbers(self):
        html = render_chart_html(self.data)
        self.assertIn("49.62", html)
        self.assertIn("gradNew", html)
        self.assertIn("Stoppage Ratio", html)
        # Sample numbers from design mockups must never appear.
        self.assertNotIn("44.2", html)
        self.assertNotIn("2684", html)
        self.assertNotIn("103.4", html)


if __name__ == "__main__":
    unittest.main()


class TestAggregationViews(unittest.TestCase):
    def setUp(self):
        self.data = build_chart_data(add_metrics(load_sip_monthly()))

    def test_quarterly_sums_and_ratio(self):
        q = self.data["views"]["quarterly"]
        self.assertEqual([x["label"] for x in q], ["Q3 2026", "Q4 2026"])
        self.assertAlmostEqual(q[0]["new"], 129.66)       # Aug + Sep
        self.assertAlmostEqual(q[0]["closed"], 103.50)
        self.assertAlmostEqual(q[0]["ratio"], 79.82, places=2)
        self.assertAlmostEqual(q[1]["new"], 100.30)       # Oct + Nov
        self.assertAlmostEqual(q[1]["ratio"], 109.66, places=2)
        self.assertEqual(q[0]["monthsIncluded"], 2)

    def test_yearly_weighted_average(self):
        y = self.data["views"]["yearly"][0]
        self.assertEqual(y["label"], "2026")
        self.assertAlmostEqual(y["new"], 229.96)
        # Weighted by contributing accounts over all 4 verified months.
        self.assertAlmostEqual(y["avg"], 3217.13, places=2)
        self.assertEqual(y["avgMonths"], 4)
        self.assertEqual(y["monthsIncluded"], 4)

    def test_views_present_in_html(self):
        html = render_chart_html(self.data)
        self.assertIn("Quarterly", html)
        self.assertIn("Show Values", html)
        self.assertIn("Q3 2026", html)
