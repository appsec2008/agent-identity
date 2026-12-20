"""Tests for the deterministic enforcement checker."""

import sys
import unittest
from dataclasses import replace
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root, for common
sys.path.insert(0, str(_HERE))  # this folder, for checker

from checker import check_action, decision_matches_replay, replay_decision

from common.records import (
    AgentIdentity,
    Intent,
    Mandate,
    Objective,
    Ontology,
    Policy,
    ProposedAction,
    SessionContext,
)

DECIDED_AT = "2026-12-19T12:00:00Z"
ONTOLOGY_VERSION = "procurement-ontology-2026.12"


def build_inputs(**overrides):
    """Pinned inputs for an order inside a $25,000 mandate cap.

    Tests override one input at a time so each test shows exactly
    which input changed the decision.
    """
    identity = AgentIdentity(
        agent_id="agent-procurement-01",
        display_name="Procurement Agent",
        principal_id="principal-operations-director",
    )
    mandate = Mandate(
        mandate_id="mandate-procurement-2026-12",
        principal_id="principal-operations-director",
        agent_id="agent-procurement-01",
        allowed_actions=("purchase_order",),
        max_amount_cents=2_500_000,
        valid_from="2026-12-01T00:00:00Z",
        valid_until="2027-01-31T23:59:59Z",
    )
    action = ProposedAction(
        action_id="order-1",
        action_type="purchase_order",
        amount_cents=1_840_000,
        counterparty_id="supplier-001",
    )
    inputs = {
        "identity": identity,
        "mandate": mandate,
        "lineage": (),
        "action": action,
        "intent": Intent(
            intent_id="intent-order-1",
            mandate_id=mandate.mandate_id,
            action_id=action.action_id,
            action_type=action.action_type,
            purpose="Buy components for January production.",
        ),
        "objective": Objective(
            objective_id="objective-1",
            mandate_id=mandate.mandate_id,
            mission="Keep production supplied within approved spending.",
            task_goal="Order approved components for January production.",
            ontology_version=ONTOLOGY_VERSION,
        ),
        "session_context": SessionContext(
            session_id="session-1",
            agent_id=identity.agent_id,
            mandate_id=mandate.mandate_id,
            captured_at="2026-12-19T11:55:00Z",
            authenticated=True,
        ),
        "ontology": Ontology(
            ontology_id="ontology-procurement",
            version=ONTOLOGY_VERSION,
            terms=("purchase_order", "supplier", "component"),
        ),
        "policy": Policy(
            policy_id="policy-procurement",
            version="1.0",
            expected_ontology_version=ONTOLOGY_VERSION,
        ),
        "decision_id": "decision-1",
        "decided_at": DECIDED_AT,
    }
    inputs.update(overrides)
    return inputs


def decide(**overrides):
    return check_action(**build_inputs(**overrides))


class CheckerOutcomeTests(unittest.TestCase):
    def test_action_inside_mandate_is_allowed(self):
        decision = decide()
        self.assertEqual(decision.outcome, "allow")
        self.assertEqual(decision.reason_codes, ("within_mandate",))

    def test_order_over_cap_is_denied(self):
        action = replace(
            build_inputs()["action"], amount_cents=6_140_000
        )
        decision = decide(action=action)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("over_mandate_cap", decision.reason_codes)
        self.assertTrue(
            any("$61,400.00" in reason for reason in decision.reasons)
        )
        self.assertTrue(
            any("$25,000.00" in reason for reason in decision.reasons)
        )

    def test_amount_near_limit_asks_a_person(self):
        # $23,000 is 92 percent of the $25,000 cap; the policy
        # asks a person at or above 90 percent.
        action = replace(
            build_inputs()["action"], amount_cents=2_300_000
        )
        decision = decide(action=action)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("near_mandate_limit", decision.reason_codes)

    def test_amount_at_cap_asks_a_person(self):
        action = replace(
            build_inputs()["action"], amount_cents=2_500_000
        )
        decision = decide(action=action)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("near_mandate_limit", decision.reason_codes)

    def test_missing_session_context_asks_a_person(self):
        decision = decide(session_context=None)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("missing_session_context", decision.reason_codes)

    def test_missing_intent_and_objective_ask_a_person(self):
        decision = decide(intent=None, objective=None)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("missing_intent", decision.reason_codes)
        self.assertIn("missing_objective", decision.reason_codes)

    def test_intent_widening_attempt_is_denied(self):
        # The agent states a $40,000 ceiling for itself under a
        # $25,000 mandate. The proposed amount is small; the
        # widening attempt alone is denied.
        intent = replace(
            build_inputs()["intent"], amount_limit_cents=4_000_000
        )
        decision = decide(intent=intent)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("intent_widens_permission", decision.reason_codes)

    def test_intent_narrowing_binds_the_agent(self):
        # The agent narrows itself to $10,000, then proposes
        # $18,400. Inside the mandate, outside its own intent.
        intent = replace(
            build_inputs()["intent"], amount_limit_cents=1_000_000
        )
        decision = decide(intent=intent)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("over_intent_limit", decision.reason_codes)

    def test_conflicting_ontology_version_escalates(self):
        ontology = Ontology(
            ontology_id="ontology-procurement",
            version="procurement-ontology-2027.01",
            terms=("purchase_order",),
        )
        decision = decide(ontology=ontology)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("ontology_version_conflict", decision.reason_codes)

    def test_action_type_outside_mandate_is_denied(self):
        action = replace(
            build_inputs()["action"], action_type="wire_transfer"
        )
        intent = replace(
            build_inputs()["intent"], action_type="wire_transfer"
        )
        decision = decide(action=action, intent=intent)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("action_not_allowed", decision.reason_codes)

    def test_revoked_mandate_is_denied(self):
        mandate = replace(
            build_inputs()["mandate"],
            revoked_at="2026-12-19T11:00:00Z",
            revocation_reason="Budget withdrawn.",
        )
        decision = decide(mandate=mandate)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("mandate_revoked", decision.reason_codes)

    def test_expired_mandate_is_denied(self):
        decision = decide(decided_at="2027-02-15T12:00:00Z")
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("mandate_expired", decision.reason_codes)

    def test_revoked_ancestor_removes_authority(self):
        inputs = build_inputs()
        parent = Mandate(
            mandate_id="mandate-parent",
            principal_id="principal-operations-director",
            agent_id="agent-procurement-01",
            allowed_actions=("purchase_order",),
            max_amount_cents=5_000_000,
            valid_from="2026-12-01T00:00:00Z",
            valid_until="2027-01-31T23:59:59Z",
            revoked_at="2026-12-19T11:00:00Z",
            revocation_reason="Parent budget withdrawn.",
        )
        child = replace(
            inputs["mandate"], parent_mandate_id="mandate-parent"
        )
        decision = decide(mandate=child, lineage=(parent,))
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("ancestor_mandate_revoked", decision.reason_codes)

    def test_stale_session_context_asks_a_person(self):
        session = replace(
            build_inputs()["session_context"],
            captured_at="2026-12-19T09:00:00Z",  # three hours old
        )
        decision = decide(session_context=session)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("stale_session_context", decision.reason_codes)

    def test_unauthenticated_session_is_denied(self):
        session = replace(
            build_inputs()["session_context"], authenticated=False
        )
        decision = decide(session_context=session)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("session_not_authenticated", decision.reason_codes)

    def test_currency_mismatch_asks_a_person(self):
        action = replace(build_inputs()["action"], currency="EUR")
        decision = decide(action=action)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("currency_mismatch", decision.reason_codes)

    def test_deny_beats_ask_a_person(self):
        # Over the cap and missing session context: the clear
        # limit decides, and both findings are recorded.
        action = replace(
            build_inputs()["action"], amount_cents=6_140_000
        )
        decision = decide(action=action, session_context=None)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("over_mandate_cap", decision.reason_codes)
        self.assertIn("missing_session_context", decision.reason_codes)


class CheckerRecordTests(unittest.TestCase):
    def test_decision_record_cites_every_input_and_version(self):
        decision = decide()
        self.assertEqual(
            set(decision.input_hashes),
            {
                "identity",
                "mandate",
                "lineage",
                "action",
                "intent",
                "objective",
                "session_context",
                "ontology",
                "policy",
            },
        )
        self.assertEqual(decision.input_versions["policy"], "1.0")
        self.assertEqual(
            decision.input_versions["ontology"], ONTOLOGY_VERSION
        )
        self.assertEqual(decision.checker_version, "1.0.0")

    def test_same_inputs_produce_the_same_record(self):
        first = decide()
        second = decide()
        self.assertEqual(first.to_dict(), second.to_dict())

    def test_replay_reproduces_the_decision(self):
        action = replace(
            build_inputs()["action"], amount_cents=6_140_000
        )
        decision = decide(action=action)
        replayed = replay_decision(decision)
        self.assertEqual(replayed.outcome, decision.outcome)
        self.assertEqual(replayed.reason_codes, decision.reason_codes)
        self.assertEqual(replayed.input_hashes, decision.input_hashes)
        self.assertTrue(decision_matches_replay(decision))

    def test_replay_of_allow_and_ask_decisions(self):
        self.assertTrue(decision_matches_replay(decide()))
        self.assertTrue(
            decision_matches_replay(decide(session_context=None))
        )

    def test_tampered_pinned_input_breaks_replay_match(self):
        decision = decide()
        tampered = replace(decision, pinned_inputs=dict(decision.pinned_inputs))
        tampered.pinned_inputs["action"] = dict(
            tampered.pinned_inputs["action"], amount_cents=6_140_000
        )
        # The stored outcome still says allow, but replaying the
        # tampered inputs denies, so the record no longer matches.
        self.assertFalse(decision_matches_replay(tampered))



class SessionTotalTests(unittest.TestCase):
    """The chapter's session example: a $25,000 session cap."""

    def decide_session(self, amount_cents, spent_cents):
        inputs = build_inputs()
        mandate = replace(
            inputs["mandate"], session_max_amount_cents=2_500_000
        )
        return decide(
            mandate=mandate,
            action=replace(inputs["action"], amount_cents=amount_cents),
            intent=replace(inputs["intent"], mandate_id=mandate.mandate_id),
            objective=replace(
                inputs["objective"], mandate_id=mandate.mandate_id
            ),
            session_context=replace(
                inputs["session_context"],
                mandate_id=mandate.mandate_id,
                spent_cents=spent_cents,
            ),
        )

    def test_order_passes_when_nothing_spent_yet(self):
        # $20,000 order, $0 already committed, $25,000 session cap.
        decision = self.decide_session(2_000_000, 0)
        self.assertEqual(decision.outcome, "allow")

    def test_same_order_denied_after_earlier_spending(self):
        # The same $20,000 order fails once $10,000 already counts
        # against the $25,000 session cap, even though the order
        # alone sits inside the $25,000 per-action cap.
        decision = self.decide_session(2_000_000, 1_000_000)
        self.assertEqual(decision.outcome, "deny")
        self.assertIn("over_session_cap", decision.reason_codes)
        self.assertTrue(decision_matches_replay(decision))

    def test_unstated_session_spend_asks_a_person(self):
        # A snapshot with no stated total is never read as zero.
        decision = self.decide_session(500_000, None)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("missing_session_spend", decision.reason_codes)

    def test_near_session_limit_asks_a_person(self):
        # $18,400 on top of $5,000 committed reaches $23,400,
        # above 90 percent of the $25,000 session cap.
        decision = self.decide_session(1_840_000, 500_000)
        self.assertEqual(decision.outcome, "ask_a_person")
        self.assertIn("near_session_limit", decision.reason_codes)

    def test_no_session_cap_means_no_session_check(self):
        # Mandates that state no session total keep the old
        # behaviour: the per-action cap alone decides.
        inputs = build_inputs()
        decision = decide(
            session_context=replace(
                inputs["session_context"], spent_cents=9_900_000
            )
        )
        self.assertEqual(decision.outcome, "allow")

if __name__ == "__main__":
    unittest.main()
