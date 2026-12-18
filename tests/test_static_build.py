"""Tests for build_static.py — the static GitHub Pages site.

Builds the site into a temporary folder and checks that the real
verified AMFI numbers are present, design-mockup sample numbers are
absent, downloads are valid, and no Streamlit dependency remains.
"""

import io
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

import build_static
from src.loader import load_all
from src.metrics import add_metrics
from src.checks import run_all_checks


class TestStaticBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "docs"
        cls.written = build_static.build_site(cls.out)
        cls.index = Path(cls.written["index"]).read_text(
            encoding="utf-8")
        # Whitespace/entity-normalised copy for text assertions.
        import re
        cls.index_text = re.sub(
            r"\s+", " ", cls.index.replace("&amp;", "&"))
        cls.chart = Path(cls.written["chart"]).read_text(
            encoding="utf-8")
        cls.text = Path(cls.written["summary_text"]).read_text(
            encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_files_written(self):
        for key in ["index", "chart", "excel", "summary_text"]:
            self.assertTrue(Path(self.written[key]).exists(), key)

    def test_verified_badge_and_key_numbers(self):
        self.assertIn("AMFI · Verified 19 Dec 2026", self.index)
        self.assertIn("102.52%", self.index)
        self.assertIn("49.62", self.index)
        self.assertIn("50.87", self.index)
        self.assertIn("3,200", self.index)
        self.assertIn("Rs 3,199.96", self.text)

    def test_chart_views_and_quarterly_values(self):
        self.assertIn("Quarterly", self.chart)
        self.assertIn("109.66", self.chart)   # Q4 2026 stoppage
        self.assertIn("79.82", self.chart)    # Q3 2026 stoppage
        self.assertIn("3228.11", self.chart)  # Sep 2026 avg ticket

    def test_no_mockup_numbers(self):
        for blob in [self.index, self.chart, self.text]:
            self.assertNotIn("44.2", blob)
            self.assertNotIn("2684", blob)
            self.assertNotIn("103.4", blob)

    def test_no_streamlit_dependency(self):
        self.assertNotIn("streamlit:setFrameHeight", self.chart)
        self.assertNotIn("streamlit:setFrameHeight", self.index)
        self.assertNotIn("isStreamlitMessage", self.chart)

    def test_all_five_pages_present(self):
        for page_id in ["page-health", "page-peer", "page-crm",
                        "page-quality", "page-summary"]:
            self.assertIn(f'id="{page_id}"', self.index)
        for label in ["SIP Health", "Peer AMC View",
                      "CRM Enhancement Ideas", "Data Quality & Sources",
                      "Summary & Download"]:
            self.assertIn(label, self.index_text)

    def test_peer_empty_state_is_honest(self):
        self.assertIn("Data not available yet", self.index)
        self.assertIn("How to add peer AMC data", self.index)

    def test_data_quality_clean(self):
        self.assertIn("AMFI Monthly Note November 2026", self.index)
        self.assertIn("Open source", self.index)

    def test_downloads_valid(self):
        wb = load_workbook(io.BytesIO(
            Path(self.written["excel"]).read_bytes()))
        self.assertIn("SIP_Metrics", wb.sheetnames)
        self.assertIn("102.52%", self.text)
        self.assertIn("downloads/sip_intelligence_export.xlsx",
                      self.index)
        self.assertIn("downloads/sip_intelligence_summary.txt",
                      self.index)

    def test_no_single_amc_branding(self):
        self.assertNotIn("Franklin", self.index)
        self.assertNotIn("Templeton", self.index)
        self.assertIn("Not an official product of any AMC", self.index_text)


class TestStaticPeerPayload(unittest.TestCase):
    """Peer payload + page JS data, using synthetic AMC rows."""

    def _synthetic_data(self):
        data = load_all()
        aum_rows = []
        for month, alpha, beta, total in [
                ("2026-09", 500000, 300000, 1000000),
                ("2026-12", 540000, 310000, 1040000)]:
            for name, value in [("Alpha AMC", alpha),
                                ("Beta AMC", beta),
                                ("Industry Total", total)]:
                aum_rows.append({
                    "month": pd.Timestamp(month + "-01"),
                    "month_label": pd.Timestamp(
                        month + "-01").strftime("%b %Y"),
                    "amc_name": name, "aum_cr": float(value),
                    "category": "Total",
                    "source_name": "Test source",
                    "source_url": "https://example.invalid",
                    "date_checked": "2026-12-19",
                })
        flow_rows = []
        for name, value in [("Alpha AMC", 1200.0),
                            ("Beta AMC", -300.0),
                            ("Industry", 900.0)]:
            flow_rows.append({
                "month": pd.Timestamp("2026-11-01"),
                "month_label": "Nov 2026",
                "amc_name": name, "net_flow_cr": value,
                "category": "Flexi Cap",
                "source_name": "Test source",
                "source_url": "https://example.invalid",
                "date_checked": "2026-12-19",
            })
        data = dict(data)
        data["amc_aum"] = pd.DataFrame(aum_rows)
        data["amc_flows"] = pd.DataFrame(flow_rows)
        return data

    def test_payload_shape_and_defaults(self):
        payload = build_static._peer_payload(self._synthetic_data())
        self.assertIsNotNone(payload)
        self.assertEqual(payload["amcs"], ["Alpha AMC", "Beta AMC"])
        self.assertEqual(payload["defaultBase"], "Alpha AMC")
        self.assertEqual(payload["defaultCategory"], "Total")
        total = payload["byCategory"]["Total"]
        self.assertEqual(total["labels"], ["Sep 2026", "Dec 2026"])
        self.assertEqual(total["aum"]["Alpha AMC"], [500000.0, 540000.0])
        self.assertAlmostEqual(total["share"]["Alpha AMC"][0], 50.0)
        self.assertIn("Industry Total", total["basis"])
        flows = payload["flows"]
        self.assertEqual(flows["monthLabel"], "Nov 2026")
        self.assertEqual(flows["values"]["Beta AMC"], [-300.0])

    def test_peer_page_embeds_selector_and_templates(self):
        data = self._synthetic_data()
        sip = add_metrics(data["sip_monthly"])
        findings = run_all_checks(
            sip, data["amc_flows"], data["amc_aum"])
        peer = build_static._peer_payload(data)
        html_text = build_static._index_html(data, sip, findings, peer)
        self.assertIn('id="peerBase"', html_text)
        self.assertIn("__PEER_LINE_JSON__", html_text)
        self.assertIn("__PEER_FLOWS_JSON__", html_text)
        self.assertIn("Alpha AMC", html_text)
        self.assertNotIn("streamlit:setFrameHeight", html_text)


if __name__ == "__main__":
    unittest.main()
