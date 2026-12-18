"""
test_checks.py — Tests for src/checks.py (Phase 2).

Run with:  python -m unittest discover -s tests -v
"""

import unittest

import pandas as pd

from src.checks import (
    check_amc_negatives,
    check_sip_duplicate_months,
    check_sip_missing_values,
    check_sip_month_gaps,
    check_sip_negative_numbers,
    check_sip_reconciliation,
    check_sources,
    findings_to_frame,
    missing_values_table,
    reconciliation_table,
    run_all_checks,
    sources_table,
    summarise_findings,
)
from src.loader import load_all, load_sip_monthly


def levels(findings):
    return [f["level"] for f in findings]


def messages(findings):
    return " ".join(f["message"] for f in findings)


class TestChecksOnStarterData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_all()
        cls.sip = cls.data["sip_monthly"]
        cls.findings = run_all_checks(
            cls.sip, cls.data["amc_flows"], cls.data["amc_aum"])

    def test_no_errors_on_starter_data(self):
        self.assertEqual(summarise_findings(self.findings)["error"], 0)

    def test_three_warnings_on_starter_data(self):
        # Contributing missing (Sep, Oct), SIP AUM missing (Aug, Sep),
        # and 4 rows still marked VERIFY.
        self.assertEqual(summarise_findings(self.findings)["warning"], 3)

    def test_missing_months_are_named(self):
        text = messages(self.findings)
        self.assertIn("Sep 2026, Oct 2026", text)
        self.assertIn("Aug 2026, Sep 2026", text)
        self.assertIn("VERIFY", text)

    def test_reconciliation_passes_all_months(self):
        table = reconciliation_table(self.sip)
        self.assertEqual(list(table["Result"]), ["Pass", "Pass", "Pass"])
        self.assertEqual(list(table["Difference (lakh)"]), [0.0, 0.0, 0.0])

    def test_missing_values_table(self):
        table = missing_values_table(self.sip)
        row = table[table["Column"].str.startswith("Contributing")].iloc[0]
        self.assertEqual(row["Missing months (count)"], 2)
        self.assertEqual(row["Which months"], "Sep 2026, Oct 2026")

    def test_sources_table(self):
        table = sources_table(self.sip, "sip_monthly")
        self.assertEqual(len(table), 1)
        self.assertEqual(table.iloc[0]["Rows"], 4)
        self.assertEqual(table.iloc[0]["Months covered"], "Aug 2026 to Nov 2026")
        self.assertEqual(table.iloc[0]["Date checked"], "2026-12-19")

    def test_findings_frame_errors_first(self):
        frame = findings_to_frame(self.findings)
        self.assertEqual(list(frame.columns), ["Level", "Check", "What we found"])
        # No errors in starter data, so warnings come first.
        self.assertEqual(frame.iloc[0]["Level"], "Warning")


class TestChecksCatchBadData(unittest.TestCase):
    """Each check must catch a deliberately broken copy (test data only)."""

    def setUp(self):
        self.sip = load_sip_monthly()

    def test_duplicate_month_is_error(self):
        broken = pd.concat([self.sip, self.sip.iloc[[0]]], ignore_index=True)
        findings = check_sip_duplicate_months(broken)
        self.assertIn("error", levels(findings))
        self.assertIn("Aug 2026", messages(findings))

    def test_negative_number_is_error(self):
        broken = self.sip.copy()
        broken.loc[0, "new_sip_lakh"] = -5
        findings = check_sip_negative_numbers(broken)
        self.assertIn("error", levels(findings))

    def test_reconciliation_mismatch_warns(self):
        broken = self.sip.copy()
        broken.loc[3, "outstanding_accounts_lakh"] = 1100.0  # wrong on purpose
        findings = check_sip_reconciliation(broken)
        self.assertIn("warning", levels(findings))
        self.assertIn("Nov 2026", messages(findings))

    def test_small_rounding_difference_passes(self):
        broken = self.sip.copy()
        broken.loc[3, "outstanding_accounts_lakh"] += 0.05  # within tolerance
        findings = check_sip_reconciliation(broken)
        nov = [f for f in findings if "Nov 2026" in f["message"]]
        self.assertEqual(nov[0]["level"], "pass")

    def test_month_gap_warns(self):
        broken = self.sip.drop(index=1).reset_index(drop=True)  # remove Sep
        findings = check_sip_month_gaps(broken)
        self.assertIn("warning", levels(findings))
        self.assertIn("Sep 2026", messages(findings))

    def test_missing_source_is_error(self):
        broken = self.sip.copy()
        broken.loc[0, "source_url"] = None
        findings = check_sources(broken, "sip_monthly")
        self.assertIn("error", levels(findings))

    def test_missing_value_names_month(self):
        broken = self.sip.copy()
        broken.loc[0, "sip_contribution_cr"] = None
        findings = check_sip_missing_values(broken)
        self.assertIn("Aug 2026", messages(findings))


class TestAmcChecks(unittest.TestCase):
    def test_negative_flow_is_info_not_error(self):
        flows = pd.DataFrame({"net_flow_cr": [-120.0, 300.0]})
        findings = check_amc_negatives(flows, "net_flow_cr", "amc_flows")
        self.assertEqual(levels(findings), ["info"])

    def test_negative_aum_is_error(self):
        aum = pd.DataFrame({"aum_cr": [-10.0]})
        findings = check_amc_negatives(aum, "aum_cr", "amc_aum")
        self.assertEqual(levels(findings), ["error"])

    def test_empty_amc_file_is_info(self):
        findings = check_sources(load_all()["amc_flows"], "amc_flows")
        self.assertEqual(levels(findings), ["info"])
        self.assertIn("Data not available", messages(findings))


if __name__ == "__main__":
    unittest.main()
