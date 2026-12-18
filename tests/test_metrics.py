"""
test_metrics.py — Tests for every formula in src/metrics.py.

Run with either command:
    python -m unittest discover -s tests -v
    pytest tests/test_metrics.py -v   (if pytest is installed)

The starter numbers below come from data/sip_monthly.csv
(verified against AMFI's SIP page and monthly notes on 2026-12-19).
"""

import math
import unittest

import pandas as pd

from src.loader import load_sip_monthly
from src.metrics import (
    add_metrics,
    avg_contribution_rs,
    format_pct_change,
    format_value,
    net_sip_added_lakh,
    pct_change,
    stoppage_ratio_pct,
)


class TestStoppageRatio(unittest.TestCase):
    def test_oct_2026_above_100(self):
        # Oct 2026: closed 59.12, new 50.68 -> 116.65%
        result = stoppage_ratio_pct(59.12, 50.68)
        self.assertAlmostEqual(result, 116.65, places=2)

    def test_nov_2026_above_100(self):
        # Nov 2026: closed 50.87, new 49.62 -> 102.52%
        result = stoppage_ratio_pct(50.87, 49.62)
        self.assertAlmostEqual(result, 102.52, places=2)

    def test_aug_2026_below_100(self):
        # Aug 2026: closed 53.82, new 66.40 -> 81.05%
        result = stoppage_ratio_pct(53.82, 66.40)
        self.assertAlmostEqual(result, 81.05, places=2)

    def test_missing_inputs_give_nan(self):
        self.assertTrue(math.isnan(stoppage_ratio_pct(None, 50.68)))
        self.assertTrue(math.isnan(stoppage_ratio_pct(59.12, None)))
        self.assertTrue(math.isnan(stoppage_ratio_pct(float("nan"), 50.68)))

    def test_zero_new_gives_nan_not_error(self):
        self.assertTrue(math.isnan(stoppage_ratio_pct(10, 0)))


class TestNetSipAdded(unittest.TestCase):
    def test_oct_2026_negative(self):
        # 50.68 - 59.12 = -8.44 lakh
        self.assertAlmostEqual(net_sip_added_lakh(50.68, 59.12), -8.44, places=2)

    def test_aug_2026_positive(self):
        # 66.40 - 53.82 = 12.58 lakh
        self.assertAlmostEqual(net_sip_added_lakh(66.40, 53.82), 12.58, places=2)

    def test_missing_gives_nan(self):
        self.assertTrue(math.isnan(net_sip_added_lakh(None, 10)))
        self.assertTrue(math.isnan(net_sip_added_lakh(10, None)))


class TestAvgContribution(unittest.TestCase):
    def test_aug_2026(self):
        # (32297 x 10,000,000) / (1002 x 100,000) = 3223.25 Rs approx.
        result = avg_contribution_rs(32297, 1002)
        self.assertAlmostEqual(result, 3223.25, places=2)

    def test_nov_2026(self):
        # (31965 x 10,000,000) / (999 x 100,000) = 3199.70 Rs approx.
        result = avg_contribution_rs(31965, 999)
        self.assertAlmostEqual(result, 3199.70, places=2)

    def test_missing_contributing_gives_nan(self):
        # Sep and Oct 2026 have no contributing accounts in the starter file.
        self.assertTrue(math.isnan(avg_contribution_rs(32490, None)))
        self.assertTrue(math.isnan(avg_contribution_rs(32160, float("nan"))))

    def test_zero_contributing_gives_nan(self):
        self.assertTrue(math.isnan(avg_contribution_rs(32000, 0)))


class TestPctChange(unittest.TestCase):
    def test_mom_new_sips_sep_to_oct(self):
        # New SIPs: Sep 63.26 -> Oct 50.68 = -19.89%
        result = pct_change(50.68, 63.26)
        self.assertAlmostEqual(result, -19.89, places=2)

    def test_mom_contribution_oct_to_nov(self):
        # Contribution: Oct 32160 -> Nov 31965 = -0.61%
        result = pct_change(31965, 32160)
        self.assertAlmostEqual(result, -0.61, places=2)

    def test_missing_or_zero_previous_gives_nan(self):
        self.assertTrue(math.isnan(pct_change(10, None)))
        self.assertTrue(math.isnan(pct_change(None, 10)))
        self.assertTrue(math.isnan(pct_change(10, 0)))


class TestAddMetricsOnStarterData(unittest.TestCase):
    """End-to-end check: loader + metrics on the real starter CSV."""

    @classmethod
    def setUpClass(cls):
        cls.df = add_metrics(load_sip_monthly())

    def test_four_months_loaded_in_order(self):
        self.assertEqual(len(self.df), 4)
        labels = list(self.df["month_label"])
        self.assertEqual(labels, ["Aug 2026", "Sep 2026", "Oct 2026", "Nov 2026"])

    def test_stoppage_ratios_match_hand_calc(self):
        ratios = list(self.df["stoppage_ratio_pct"].round(2))
        self.assertEqual(ratios, [81.05, 78.53, 116.65, 102.52])

    def test_net_added_matches_outstanding_change(self):
        # Net added should equal the change in outstanding accounts.
        # Aug->Sep: +13.58, Sep->Oct: -8.44, Oct->Nov: -1.25
        net = list(self.df["net_sip_added_lakh"].round(2))
        self.assertEqual(net, [12.58, 13.58, -8.44, -1.25])
        outstanding_change = list(
            self.df["outstanding_accounts_lakh"].diff().round(2)
        )
        self.assertEqual(outstanding_change[1:], net[1:])

    def test_avg_contribution_on_verified_data(self):
        # All four months verified against AMFI on 2026-12-19, so the
        # average is available for every month.
        avg = list(self.df["avg_contribution_rs"])
        self.assertAlmostEqual(avg[0], 3223.93, places=2)  # Aug 2026
        self.assertAlmostEqual(avg[1], 3228.11, places=2)  # Sep 2026
        self.assertAlmostEqual(avg[2], 3216.42, places=2)  # Oct 2026
        self.assertAlmostEqual(avg[3], 3199.96, places=2)  # Nov 2026

    def test_mom_first_month_is_nan(self):
        self.assertTrue(math.isnan(self.df.iloc[0]["mom_new_pct"]))
        # Oct MoM for new SIPs = -19.89%
        self.assertAlmostEqual(self.df.iloc[2]["mom_new_pct"], -19.89, places=2)

    def test_yoy_is_nan_until_13_months(self):
        # Only 4 months exist, so every YoY value must stay missing.
        self.assertTrue(self.df["yoy_new_pct"].isna().all())
        self.assertTrue(self.df["yoy_closed_pct"].isna().all())
        self.assertTrue(self.df["yoy_contribution_pct"].isna().all())

    def test_yoy_works_with_13_months(self):
        # Build 13 fake months in the test only (never in /data).
        months = pd.date_range("2025-01-01", periods=13, freq="MS")
        fake = pd.DataFrame(
            {
                "month": months,
                "new_sip_lakh": [100.0] * 12 + [110.0],
                "closed_or_matured_lakh": [50.0] * 13,
                "outstanding_accounts_lakh": [1000.0] * 13,
                "contributing_accounts_lakh": [900.0] * 13,
                "sip_contribution_cr": [30000.0] * 13,
                "sip_aum_lakh_cr": [None] * 13,
            }
        )
        out = add_metrics(fake)
        # Month 13 vs month 1: 100 -> 110 = +10%
        self.assertAlmostEqual(out.iloc[12]["yoy_new_pct"], 10.0, places=6)
        self.assertTrue(math.isnan(out.iloc[11]["yoy_new_pct"]))


class TestFormatting(unittest.TestCase):
    def test_missing_shows_data_not_available(self):
        self.assertEqual(format_value(None), "Data not available")
        self.assertEqual(format_value(float("nan")), "Data not available")
        self.assertEqual(format_pct_change(None), "Data not available")

    def test_numbers_format_with_units(self):
        self.assertEqual(format_value(102.52, suffix="%"), "102.52%")
        self.assertEqual(format_pct_change(-19.89), "-19.9%")


if __name__ == "__main__":
    unittest.main()
