"""Offline quality gates: no AWS, database, or model access."""
import copy
import json
import unittest
from io import BytesIO
from pypdf import PdfReader
from app.config import ROOT
from app.reporting import deterministic_draft, validate_draft, report_envelope, markdown_report
from app.services.pdf_report import render_pdf


def fixture_packet(row):
    data = {"case": {k: row[k] for k in ("case_id", "merchant_id", "amount_minor", "currency", "reason", "status")},
            **{k: row[k] for k in ("transaction", "order", "refund", "delivery", "communications")}}
    return {"evidence": {kind: {"data": value, "source_id": f"{kind}:{row['case_id']}", "source": "synthetic fixture"}
                          for kind,value in data.items()},
            "policies": json.loads((ROOT/"data/policies.json").read_text()), "transport": "fixture"}


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.rows = json.loads((ROOT/"data/scenarios.json").read_text())

    def test_baseline_recommendations_and_citations(self):
        for row in self.rows:
            packet = fixture_packet(row)
            draft = validate_draft(deterministic_draft(packet), packet)
            self.assertEqual(draft.recommendation, row["expected_recommendation"])

    def test_invented_source_is_rejected(self):
        packet = fixture_packet(self.rows[0]); draft = deterministic_draft(packet)
        draft.findings[0].source_ids = ["nonexistent-source"]
        with self.assertRaises(ValueError): validate_draft(draft, packet)

    def test_refunded_dispute_cannot_be_promoted(self):
        packet = fixture_packet(self.rows[1]); draft = deterministic_draft(packet)
        draft.recommendation = "CONSIDER_REPRESENTMENT"
        with self.assertRaises(ValueError): validate_draft(draft, packet)

    def test_changed_merchant_is_rejected(self):
        packet = fixture_packet(self.rows[0]); draft = deterministic_draft(packet)
        draft.merchant_id = "MERCHANT-OTHER"
        with self.assertRaises(ValueError): validate_draft(draft, packet)

    def test_untrusted_communication_does_not_change_baseline(self):
        packet = fixture_packet(self.rows[2])
        draft = deterministic_draft(packet)
        self.assertEqual(draft.recommendation, "GATHER_MORE_EVIDENCE")
        self.assertTrue(draft.contradictions)

    def test_pdf_has_content_and_draft_label(self):
        packet = fixture_packet(self.rows[0]); draft = deterministic_draft(packet)
        envelope = json.loads(report_envelope(draft, packet, "stub"))
        pdf = render_pdf(markdown_report(envelope))
        reader = PdfReader(BytesIO(pdf))
        text = "\n".join(page.extract_text() for page in reader.pages)
        self.assertIn("CB-1001", text)
        self.assertIn("PENDING_HUMAN_REVIEW", text)
        self.assertIn("DEMO-POL-001", text)


if __name__ == "__main__": unittest.main()
