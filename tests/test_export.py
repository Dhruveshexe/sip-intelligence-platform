"""
test_export.py — Tests for src/export.py and Page 5 content (Phase 5).
"""

import io
import unittest

import pandas as pd
from openpyxl import load_workbook

from src.checks import run_all_checks
from src.export import build_excel_bytes, build_summary_text
from src.insights import MAIN_QUESTION, three_findings, three_recommendations
from src.loader import load_all
from src.metrics import add_metrics


class TestFindingsAndRecommendations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sip = add_metrics(load_all()["sip_monthly"])
        cls.findings = three_findings(cls.sip)
        cls.recommendations = three_recommendations(cls.sip)

    def test_exactly_three_each(self):
        self.assertEqual(len(self.findings), 3)
        self.assertEqual(len(self.recommendations), 3)

    def test_finding_numbers(self):
        text = " ".join(self.findings)
        for needle in ["116.65%", "102.52%", "50.87 lakh", "49.62 lakh",
                       "-25.3%", "-19.9%", "-14.0%", "-1.0%",
                       "Rs 3,223.93", "Rs 3,199.96", "about 80 lakh"]:
            self.assertIn(needle, text)

    def test_recommendations_are_testable_actions(self):
        text = " ".join(self.recommendations)
        self.assertIn("possible reasons to test", text)
        self.assertIn("reason code", text)
        self.assertIn("60 days", text)

    def test_no_confident_causal_claims(self):
        text = " ".join(self.findings + self.recommendations).lower()
        for banned in ["investors stopped because", "due to panic",
                       "lost confidence", "market crash caused"]:
            self.assertNotIn(banned, text)


class TestExcelExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_all()
        cls.sip = add_metrics(cls.data["sip_monthly"])
        cls.findings = run_all_checks(
            cls.sip, cls.data["amc_flows"], cls.data["amc_aum"])
        cls.blob = build_excel_bytes(cls.data, cls.sip, cls.findings)
        cls.wb = load_workbook(io.BytesIO(cls.blob))

    def test_all_sheets_present(self):
        self.assertEqual(
            self.wb.sheetnames,
            ["Summary", "SIP_Monthly_Clean", "SIP_Metrics", "Formulas",
             "AMC_AUM", "AMC_Flows", "CRM_Ideas", "Data_Quality",
             "Sources"])

    def test_metrics_sheet_values(self):
        frame = pd.read_excel(io.BytesIO(self.blob), sheet_name="SIP_Metrics")
        nov = frame[frame["Month"] == "Nov 2026"].iloc[0]
        self.assertAlmostEqual(nov["Stoppage ratio (%)"], 102.52, places=2)
        self.assertAlmostEqual(
            nov["Avg contribution per account (Rs)"], 3199.96, places=2)
        sep = frame[frame["Month"] == "Sep 2026"].iloc[0]
        self.assertAlmostEqual(
            sep["Avg contribution per account (Rs)"], 3228.11, places=2)

    def test_sources_sheet(self):
        frame = pd.read_excel(io.BytesIO(self.blob), sheet_name="Sources")
        self.assertEqual(len(frame), 4)
        self.assertTrue(all("AMFI Monthly Note" in s for s in frame["Source"]))
        self.assertTrue(all(frame["Date checked"] == "2026-12-19"))

    def test_empty_amc_sheets_have_note(self):
        for sheet in ["AMC_AUM", "AMC_Flows"]:
            self.assertIn("Data not available", str(self.wb[sheet]["A2"].value))

    def test_summary_sheet_has_question(self):
        values = [str(c.value) for row in self.wb["Summary"].iter_rows()
                  for c in row if c.value]
        self.assertTrue(any(MAIN_QUESTION[:40] in v for v in values))


class TestTextSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = load_all()
        sip = add_metrics(data["sip_monthly"])
        findings = run_all_checks(sip, data["amc_flows"], data["amc_aum"])
        cls.text = build_summary_text(data, sip, findings)

    def test_sections_present(self):
        for needle in ["MAIN QUESTION", "3 FINDINGS",
                       "3 RECOMMENDATIONS", "KEY NUMBERS",
                       "DATA QUALITY", "SOURCES",
                       "LIMITS OF THIS PROJECT",
                       "not an official product of any AMC"]:
            self.assertIn(needle, self.text)

    def test_no_single_amc_branding(self):
        # The platform must read as usable by any AMC.
        self.assertNotIn("Franklin", self.text)
        self.assertNotIn("Templeton", self.text)
        self.assertIn("any AMC", self.text)

    def test_key_numbers_present(self):
        self.assertIn("Nov 2026: new 49.62 lakh", self.text)
        self.assertIn("stoppage 102.52%", self.text)
        self.assertIn("Rs 3,199.96", self.text)
        self.assertIn("Warnings: 0", self.text)


if __name__ == "__main__":
    unittest.main()
