"""Comprehensive unit and pipeline tests for the Customer Complaint Resolution System."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.analyzer import analyze_conversation, get_model_info
from app.services.conversation_parser import parse_conversation
from app.services.entity_extractor import extract_entities
from app.services.issue_detector import detect_issues
from app.services.router import route_complaint
from app.services.urgency_engine import evaluate_urgency


class TestConversationParser(unittest.TestCase):
    def test_single_message(self):
        p = parse_conversation("I was charged twice on my card today.")
        self.assertFalse(p.is_multi_turn)
        self.assertEqual(p.turn_count, 1)
        self.assertEqual(p.turns[0].role, "customer")

    def test_multi_turn_with_repeat_contact(self):
        raw = (
            "Customer: My API keeps returning HTTP 500 errors.\n"
            "Agent: Sorry! Could you share your reference?\n"
            "User: This is the second time I am reaching out today."
        )
        p = parse_conversation(raw)
        self.assertTrue(p.is_multi_turn)
        self.assertEqual(p.turn_count, 3)
        self.assertTrue(p.is_repeat_contact)
        self.assertIn("HTTP 500", p.customer_text)
        self.assertNotIn("Sorry!", p.customer_text)


class TestEntityExtractor(unittest.TestCase):
    def test_extracts_ids_amounts_emails_errors(self):
        text = (
            "Order ORD-48291 and invoice INV-2026-9914 billed $149.99 twice. "
            "Email me at john.doe@example.com. Error ERR_502 appeared 2 days ago."
        )
        e = extract_entities(text)
        self.assertIn("ORD-48291", e.get("order_ids", []))
        self.assertIn("INV-2026-9914", e.get("invoice_ids", []))
        self.assertIn("$149.99", e.get("amounts", []))
        self.assertIn("john.doe@example.com", e.get("emails", []))
        self.assertTrue(any("ERR_502" in x for x in e.get("error_codes", [])))
        self.assertTrue(len(e.get("timeframes", [])) >= 1)


class TestIssueDetector(unittest.TestCase):
    def test_detects_security_fraud(self):
        hits = detect_issues("Someone hacked into my account and made an unauthorized charge of $500!")
        codes = [h["code"] for h in hits]
        self.assertIn("ACCOUNT_COMPROMISED", codes)
        self.assertIn("UNAUTHORIZED_CHARGE", codes)

    def test_detects_duplicate_charge(self):
        hits = detect_issues("I was billed twice for the same subscription renewal today.")
        self.assertTrue(any(h["code"] == "DUPLICATE_CHARGE" for h in hits))


class TestUrgencyEngine(unittest.TestCase):
    def test_critical_for_fraud_and_low_for_inquiry(self):
        fraud_res = evaluate_urgency(
            text="URGENT! Someone hacked my account and stole $600 immediately!",
            category="Security & Fraud",
            detected_issues=[{"label": "Account Compromised", "severity_boost": 30}],
            is_repeat_contact=True,
            entities={"amounts": ["$600"]},
        )
        self.assertEqual(fraud_res["urgency"], "Critical")
        self.assertGreaterEqual(fraud_res["urgency_score"], 78)

        inq_res = evaluate_urgency(
            text="Hi, quick question: does this monitor support dual 4K over USB-C? Thanks!",
            category="Product Inquiry",
            detected_issues=[],
            is_repeat_contact=False,
            entities={},
        )
        self.assertEqual(inq_res["urgency"], "Low")
        self.assertLess(inq_res["urgency_score"], 32)


class TestRouter(unittest.TestCase):
    def test_critical_auto_escalates(self):
        r = route_complaint(
            db=None,
            category="Security & Fraud",
            urgency="Critical",
            confidence=0.92,
            customer_name="Priya Nair",
            entities={"amounts": ["$499.00"]},
        )
        self.assertTrue(r["escalated"])
        self.assertEqual(r["assigned_team"], "Incident Response Desk")
        self.assertEqual(r["priority_queue"], "P1 - Critical")
        self.assertIn("Priya", r["suggested_reply"])

    def test_low_confidence_triggers_human_review(self):
        r = route_complaint(
            db=None,
            category="Billing & Payments",
            urgency="Medium",
            confidence=0.35,
        )
        self.assertTrue(r["needs_human_review"])


class TestEndToEndAnalyzer(unittest.TestCase):
    def test_model_info_loaded(self):
        info = get_model_info()
        self.assertTrue(info["loaded"])
        self.assertEqual(len(info["classes"]), 7)

    def test_hybrid_pipeline_categories(self):
        cases = [
            ("Security & Fraud", "Someone hacked into my account and placed an unauthorized order of $420!"),
            ("Billing & Payments", "I was charged twice ($89.50) for invoice INV-2026-111 today."),
            ("Refund & Return", "I returned my damaged jacket two weeks ago and still have not received my refund."),
            ("Cancellation & Account", "Please cancel my monthly subscription before it renews on Friday."),
            ("Technical Issue", "Our app crashes on startup with HTTP 500 and all project files vanished."),
            ("Delivery & Shipping", "Tracking shows delivered yesterday but no parcel arrived at my doorstep."),
            ("Product Inquiry", "Will this USB-C dock work natively with macOS and dual 4K monitors?"),
        ]
        for expected_cat, text in cases:
            res = analyze_conversation(text, customer_name="Test User", channel="Chat", db=None)
            self.assertEqual(
                res["category"],
                expected_cat,
                f"Expected {expected_cat}, got {res['category']} for: {text}",
            )
            self.assertTrue(res["assigned_team"])
            self.assertTrue(res["suggested_reply"])
            self.assertGreater(len(res["urgency_reasons"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
