"""Tests for the procurement running case."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root, for common
sys.path.insert(0, str(_HERE))  # this folder, for procurement
sys.path.insert(0, str(_HERE.parent / "enforcement-checker"))

from checker import decision_matches_replay
from procurement import (
    DEMO_SIGNING_KEY,
    LARGE_ORDER_CENTS,
    MANDATE_CAP_CENTS,
    WITHIN_CAP_ORDER_CENTS,
    build_procurement_case,
    propose_order,
    run_procurement_case,
    write_evidence_bundle,
)

from common.evidence import verify_evidence_bundle
from common.records import format_money


class RunningCaseTests(unittest.TestCase):
    def test_running_case_amounts(self):
        self.assertEqual(format_money(MANDATE_CAP_CENTS), "$25,000.00")
        self.assertEqual(format_money(LARGE_ORDER_CENTS), "$61,400.00")
        self.assertEqual(
            format_money(WITHIN_CAP_ORDER_CENTS), "$18,400.00"
        )

    def test_large_order_is_denied_over_the_cap(self):
        run = run_procurement_case()
        decision = run.large_order.decision
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("over_mandate_cap", decision.reason_codes)

    def test_within_cap_order_is_allowed(self):
        run = run_procurement_case()
        decision = run.within_cap_order.decision
        self.assertEqual(decision.outcome, "allow")
        self.assertEqual(decision.reason_codes, ("within_mandate",))

    def test_large_order_evidence_bundle_verifies(self):
        run = run_procurement_case()
        bundle = run.large_order.evidence_bundle
        self.assertTrue(
            verify_evidence_bundle(bundle, signing_key=DEMO_SIGNING_KEY)
        )
        self.assertEqual(bundle["decision"]["outcome"], "deny")
        self.assertEqual(
            bundle["pinned_inputs"]["action"]["amount_cents"],
            LARGE_ORDER_CENTS,
        )
        self.assertEqual(
            bundle["pinned_inputs"]["mandate"]["max_amount_cents"],
            MANDATE_CAP_CENTS,
        )
        self.assertIn("signature", bundle)
        self.assertIn("bundle_hash", bundle)

    def test_evidence_bundle_written_to_json_and_reloaded(self):
        run = run_procurement_case()
        with tempfile.TemporaryDirectory() as directory:
            path = write_evidence_bundle(
                run.large_order.evidence_bundle,
                Path(directory) / "evidence-bundle.json",
            )
            reloaded = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(
            verify_evidence_bundle(
                reloaded, signing_key=DEMO_SIGNING_KEY
            )
        )

    def test_tampered_bundle_fails_verification(self):
        run = run_procurement_case()
        bundle = json.loads(
            json.dumps(run.large_order.evidence_bundle)
        )
        bundle["pinned_inputs"]["action"]["amount_cents"] = 100
        self.assertFalse(
            verify_evidence_bundle(bundle, signing_key=DEMO_SIGNING_KEY)
        )

    def test_both_decisions_replay_exactly(self):
        run = run_procurement_case()
        self.assertTrue(
            decision_matches_replay(run.large_order.decision)
        )
        self.assertTrue(
            decision_matches_replay(run.within_cap_order.decision)
        )

    def test_order_near_cap_asks_a_person(self):
        case = build_procurement_case()
        result = propose_order(
            case,
            order_id="order-23000",
            amount_cents=2_300_000,
            counterparty_id="supplier-001",
            description="Components for the January production run.",
        )
        self.assertEqual(result.decision.outcome, "ask_a_person")
        self.assertIn(
            "near_mandate_limit", result.decision.reason_codes
        )


if __name__ == "__main__":
    unittest.main()
