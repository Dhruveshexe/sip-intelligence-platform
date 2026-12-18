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
        self.assertAlmostEqual(nov["avg"], 3199.70, places=2)

    def test_missing_avg_stays_null(self):
        sep = self.data["months"][1]
        self.assertIsNone(sep["avg"])

    def test_source_carried(self):
        self.assertIn("VERIFY", self.data["sourceName"])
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
