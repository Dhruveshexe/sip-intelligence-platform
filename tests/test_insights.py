"""
test_insights.py — Tests for src/insights.py (Phase 3).

The insight text must use only numbers from the loaded data,
must say "Data not available" where data is missing, and must
never claim a reason why investors stopped SIPs.
"""

import unittest

import pandas as pd

from src.insights import what_the_data_says
from src.loader import load_sip_monthly
from src.metrics import add_metrics


class TestInsightsOnStarterData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sentences = what_the_data_says(add_metrics(load_sip_monthly()))
        cls.text = " ".join(cls.sentences)

    def test_exactly_three_sentences(self):
        self.assertEqual(len(self.sentences), 3)

    def test_latest_month_numbers_are_correct(self):
        self.assertIn("Nov 2026", self.sentences[0])
        self.assertIn("50.87 lakh", self.sentences[0])
        self.assertIn("49.62 lakh", self.sentences[0])
        self.assertIn("102.52%", self.sentences[0])
        self.assertIn("more SIPs closed than new SIPs started",
                      self.sentences[0])

    def test_trend_numbers_are_correct(self):
        self.assertIn("66.40 lakh", self.sentences[1])
        self.assertIn("-25.3%", self.sentences[1])
        self.assertIn("Rs 32,297 crore", self.sentences[1])
        self.assertIn("Rs 31,965 crore", self.sentences[1])
        self.assertIn("fell by 1.25 lakh", self.sentences[1])

    def test_average_sentence_values(self):
        # Verified AMFI data: average available for all four months.
        self.assertIn("Rs 3,223.93", self.sentences[2])
        self.assertIn("Rs 3,199.96", self.sentences[2])
        self.assertIn("-0.7%", self.sentences[2])

    def test_no_causal_claims(self):
        lowered = self.text.lower()
        for banned in ["because investors", "due to market",
                       "investors stopped because", "panic",
                       "lost confidence"]:
            self.assertNotIn(banned, lowered)


class TestInsightsEdgeCases(unittest.TestCase):
    def test_empty_data(self):
        sentences = what_the_data_says(pd.DataFrame())
        self.assertEqual(len(sentences), 3)
        self.assertIn("Data not available", sentences[0])

    def test_below_100_wording(self):
        df = add_metrics(load_sip_monthly().iloc[[0]])  # Aug only, 81.05%
        sentences = what_the_data_says(df)
        self.assertIn("81.05%", sentences[0])
        self.assertIn("more new SIPs started than SIPs closed", sentences[0])
        self.assertIn("Only one month", sentences[1])

    def test_missing_latest_values(self):
        df = add_metrics(load_sip_monthly())
        df.loc[df.index[-1], "new_sip_lakh"] = None
        df = add_metrics(df.drop(columns=[
            "stoppage_ratio_pct", "net_sip_added_lakh", "avg_contribution_rs",
            "mom_new_pct", "mom_closed_pct", "mom_contribution_pct",
            "mom_avg_contribution_pct", "mom_stoppage_pct_points",
            "yoy_new_pct", "yoy_closed_pct", "yoy_contribution_pct"]))
        sentences = what_the_data_says(df)
        self.assertIn("Data not available", sentences[0])


if __name__ == "__main__":
    unittest.main()


class TestDiagnosis(unittest.TestCase):
    def test_starter_diagnosis(self):
        from src.insights import diagnosis
        d = diagnosis(add_metrics(load_sip_monthly()))
        self.assertEqual(d["badge_level"], "warning")
        self.assertIn("Oct 2026, Nov 2026", d["badge"])
        self.assertIn("25.3% drop in new registrations", d["headline"])
        self.assertIn("Rs 3,223.93 to Rs 3,199.96", d["paragraph"])
        self.assertIn("AMFI Monthly Note November 2026", d["source_line"])
        self.assertNotIn("VERIFY", d["source_line"])

    def test_empty_diagnosis(self):
        from src.insights import diagnosis
        d = diagnosis(pd.DataFrame())
        self.assertEqual(d["badge"], "Data not available")
