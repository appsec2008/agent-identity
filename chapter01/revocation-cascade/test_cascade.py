"""Tests for the parent-revocation cascade."""

import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root, for common
sys.path.insert(0, str(_HERE))  # this folder, for cascade

from cascade import (
    CompletedWork,
    EnforcementPoint,
    InFlightWork,
    MandateTree,
    continue_with_new_mandate,
    new_action_decision,
    revoke_mandate,
)

from common.records import Mandate

REVOKED_AT = "2026-12-19T12:00:00Z"
AFTER = "2026-12-19T12:30:00Z"


def mandate(mandate_id, parent=None, disposition="abort", **overrides):
    values = {
        "mandate_id": mandate_id,
        "principal_id": "principal-operations-director",
        "agent_id": "agent-procurement-01",
        "allowed_actions": ("purchase_order",),
        "max_amount_cents": 2_500_000,
        "valid_from": "2026-12-01T00:00:00Z",
        "valid_until": "2027-01-31T23:59:59Z",
        "parent_mandate_id": parent,
        "in_flight_disposition": disposition,
    }
    values.update(overrides)
    return Mandate(**values)


def build_tree() -> MandateTree:
    """Root mandate with two children and one grandchild.

    Each level states a different in-flight disposition so tests
    can show all three: abort, complete, and compensate.
    """
    return MandateTree(
        [
            mandate("mandate-root", disposition="abort"),
            mandate(
                "mandate-buying",
                parent="mandate-root",
                disposition="complete",
            ),
            mandate(
                "mandate-shipping",
                parent="mandate-root",
                disposition="compensate",
            ),
            mandate(
                "mandate-buying-eu",
                parent="mandate-buying",
                disposition="abort",
            ),
            mandate("mandate-unrelated", disposition="abort"),
        ]
    )


class MandateTreeTests(unittest.TestCase):
    def test_descendants_and_ancestors(self):
        tree = build_tree()
        self.assertEqual(
            [m.mandate_id for m in tree.descendants_of("mandate-root")],
            ["mandate-buying", "mandate-shipping", "mandate-buying-eu"],
        )
        self.assertEqual(
            [m.mandate_id for m in tree.ancestors_of("mandate-buying-eu")],
            ["mandate-root", "mandate-buying"],
        )

    def test_child_before_parent_is_rejected(self):
        tree = MandateTree()
        with self.assertRaises(ValueError):
            tree.add_mandate(mandate("child", parent="missing-parent"))

    def test_duplicate_mandate_id_is_rejected(self):
        tree = build_tree()
        with self.assertRaises(ValueError):
            tree.add_mandate(mandate("mandate-root"))


class RevocationTests(unittest.TestCase):
    def test_revoking_parent_affects_every_sub_mandate(self):
        tree = build_tree()
        report = revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
        )
        self.assertEqual(
            report.affected_mandate_ids,
            (
                "mandate-root",
                "mandate-buying",
                "mandate-shipping",
                "mandate-buying-eu",
            ),
        )
        self.assertEqual(
            report.denied_new_action_mandate_ids,
            report.affected_mandate_ids,
        )
        self.assertNotIn("mandate-unrelated", report.affected_mandate_ids)

    def test_only_the_revoked_record_carries_revoked_at(self):
        tree = build_tree()
        revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
        )
        self.assertEqual(
            tree.get_mandate("mandate-root").revoked_at, REVOKED_AT
        )
        # Sub-mandates lose authority through their ancestor; their
        # own records are not rewritten.
        self.assertIsNone(tree.get_mandate("mandate-buying").revoked_at)

    def test_new_actions_denied_under_revoked_subtree(self):
        tree = build_tree()
        revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
        )
        for mandate_id in (
            "mandate-root",
            "mandate-buying",
            "mandate-buying-eu",
        ):
            decision = new_action_decision(
                tree, mandate_id, at_time=AFTER
            )
            self.assertFalse(decision.allowed, mandate_id)
            self.assertEqual(decision.reason_code, "mandate_revoked")
        unrelated = new_action_decision(
            tree, "mandate-unrelated", at_time=AFTER
        )
        self.assertTrue(unrelated.allowed)

    def test_denial_starts_at_receipt_at_each_enforcement_point(self):
        tree = build_tree()
        revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
        )
        received = EnforcementPoint("point-orders")
        received.receive_revocation("mandate-root", "2026-12-19T12:05:00Z")
        not_received = EnforcementPoint("point-warehouse")

        denied = new_action_decision(
            tree,
            "mandate-buying",
            at_time=AFTER,
            enforcement_point=received,
        )
        self.assertFalse(denied.allowed)

        gap = new_action_decision(
            tree,
            "mandate-buying",
            at_time=AFTER,
            enforcement_point=not_received,
        )
        self.assertTrue(gap.allowed)
        self.assertEqual(gap.reason_code, "revocation_not_yet_received")

        not_received.receive_revocation(
            "mandate-root", "2026-12-19T12:40:00Z"
        )
        after_receipt = new_action_decision(
            tree,
            "mandate-buying",
            at_time="2026-12-19T12:45:00Z",
            enforcement_point=not_received,
        )
        self.assertFalse(after_receipt.allowed)

    def test_in_flight_work_follows_pre_stated_dispositions(self):
        tree = build_tree()
        report = revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
            in_flight_work=[
                InFlightWork("work-1", "mandate-root", "Draft order."),
                InFlightWork("work-2", "mandate-buying", "Open order."),
                InFlightWork(
                    "work-3", "mandate-shipping", "Booked shipment."
                ),
            ],
        )
        dispositions = {
            outcome.work_id: outcome.disposition
            for outcome in report.in_flight_outcomes
        }
        self.assertEqual(
            dispositions,
            {
                "work-1": "abort",
                "work-2": "complete",
                "work-3": "compensate",
            },
        )
        for outcome in report.in_flight_outcomes:
            self.assertIn(
                "no new consequential action",
                outcome.required_action.lower(),
            )

    def test_completed_work_stands_with_revocation_time_recorded(self):
        tree = build_tree()
        report = revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
            completed_work=[
                CompletedWork(
                    "work-done",
                    "mandate-buying",
                    completed_at="2026-12-19T10:00:00Z",
                    description="Order placed and confirmed.",
                )
            ],
        )
        self.assertEqual(len(report.completed_work_standing), 1)
        standing = report.completed_work_standing[0]
        self.assertEqual(standing.work_id, "work-done")
        self.assertEqual(standing.completed_at, "2026-12-19T10:00:00Z")
        self.assertEqual(standing.revocation_recorded_at, REVOKED_AT)

    def test_work_outside_revoked_subtree_is_rejected(self):
        tree = build_tree()
        with self.assertRaises(ValueError):
            revoke_mandate(
                tree,
                "mandate-root",
                revoked_at=REVOKED_AT,
                reason="Budget withdrawn.",
                in_flight_work=[
                    InFlightWork("work-x", "mandate-unrelated")
                ],
            )
        # The failed call changed nothing.
        self.assertIsNone(tree.get_mandate("mandate-root").revoked_at)

    def test_double_revocation_is_rejected(self):
        tree = build_tree()
        revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
        )
        with self.assertRaises(ValueError):
            revoke_mandate(
                tree,
                "mandate-root",
                revoked_at=AFTER,
                reason="Again.",
            )


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.tree = build_tree()
        revoke_mandate(
            self.tree,
            "mandate-root",
            revoked_at=REVOKED_AT,
            reason="Budget withdrawn.",
        )

    def test_continuation_without_new_mandate_is_refused(self):
        decision = continue_with_new_mandate(
            self.tree,
            revoked_mandate_id="mandate-root",
            new_mandate=None,
            valid_principal_ids={"principal-operations-director"},
            at_time=AFTER,
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "new_mandate_required")

    def test_new_mandate_from_valid_principal_allows_continuation(self):
        new_mandate = mandate("mandate-replacement")
        decision = continue_with_new_mandate(
            self.tree,
            revoked_mandate_id="mandate-root",
            new_mandate=new_mandate,
            valid_principal_ids={"principal-operations-director"},
            at_time=AFTER,
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.reason_code, "new_mandate_accepted")
        self.assertIn("mandate-replacement", self.tree)
        follow_up = new_action_decision(
            self.tree, "mandate-replacement", at_time=AFTER
        )
        self.assertTrue(follow_up.allowed)

    def test_redelegation_under_revoked_parent_is_refused(self):
        new_mandate = mandate(
            "mandate-sneaky", parent="mandate-buying"
        )
        decision = continue_with_new_mandate(
            self.tree,
            revoked_mandate_id="mandate-root",
            new_mandate=new_mandate,
            valid_principal_ids={"principal-operations-director"},
            at_time=AFTER,
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "parent_authority_revoked")
        self.assertNotIn("mandate-sneaky", self.tree)

    def test_new_mandate_from_invalid_principal_is_refused(self):
        new_mandate = mandate(
            "mandate-other", principal_id="principal-unknown"
        )
        decision = continue_with_new_mandate(
            self.tree,
            revoked_mandate_id="mandate-root",
            new_mandate=new_mandate,
            valid_principal_ids={"principal-operations-director"},
            at_time=AFTER,
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "principal_not_valid")

    def test_reused_mandate_id_is_refused(self):
        decision = continue_with_new_mandate(
            self.tree,
            revoked_mandate_id="mandate-root",
            new_mandate=mandate("mandate-buying"),
            valid_principal_ids={"principal-operations-director"},
            at_time=AFTER,
        )
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "new_mandate_id_reused")


if __name__ == "__main__":
    unittest.main()
