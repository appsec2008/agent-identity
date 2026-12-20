"""Tests for Chapter 2 lifecycle transitions and successors."""

import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _path in (_HERE.parents[1], _HERE.parent / "agent-registration",
              _HERE):
    sys.path.insert(0, str(_path))

from lifecycle import (  # noqa: E402
    REASON_ILLEGAL_TRANSITION,
    REASON_PREDECESSOR_STILL_ACTIVE,
    REASON_RETIREMENT_INCOMPLETE,
    REASON_WRONG_ACTOR,
    can_act,
    lifecycle_trace,
    register_successor,
    transition,
)
from registry import build_case_registry  # noqa: E402

AGENT = "agent-procurement-01"
PRINCIPAL = "principal-operations-director"
SPONSOR = "sponsor-procurement-lead"
OPERATOR = "operator-platform-team"
REVOCATION_OWNER = "revocation-owner-operations-manager"
SECURITY_OFFICER = "security-officer-identity-team"


def move(registry, to_state, actor_id, actor_role, at, **kwargs):
    return transition(
        registry,
        AGENT,
        to_state,
        actor_id=actor_id,
        actor_role=actor_role,
        at_time=at,
        reason=f"Test move to {to_state}.",
        **kwargs,
    )


def active_registry():
    registry = build_case_registry()
    assert move(registry, "approved", SPONSOR, "sponsor",
                "2026-12-20T10:00:00Z",
                security_checks_passed=True).accepted
    assert move(registry, "active", OPERATOR, "operator",
                "2026-12-20T11:00:00Z").accepted
    return registry


class LifecycleTest(unittest.TestCase):
    def test_full_lifecycle_trace_and_versions(self):
        registry = active_registry()
        self.assertTrue(can_act(registry.agent(AGENT)))
        self.assertTrue(move(registry, "suspended", SPONSOR,
                             "sponsor",
                             "2027-01-05T09:00:00Z").accepted)
        self.assertFalse(can_act(registry.agent(AGENT)))
        self.assertTrue(move(registry, "active", SPONSOR,
                             "sponsor",
                             "2027-01-06T09:00:00Z").accepted)
        decision = move(
            registry, "retired", PRINCIPAL, "principal",
            "2027-06-01T09:00:00Z",
            credentials_destroyed=True, mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True,
        )
        self.assertTrue(decision.accepted, decision.reason)
        record = registry.agent(AGENT)
        self.assertEqual(record.state, "retired")
        self.assertEqual(record.version, 6)
        self.assertEqual(
            record.credentials_destroyed_at, "2027-06-01T09:00:00Z"
        )
        self.assertEqual(
            record.mandates_terminated_at, "2027-06-01T09:00:00Z"
        )
        self.assertTrue(registry.verify_history(AGENT))
        trace = lifecycle_trace(registry, AGENT)
        self.assertEqual(
            [row["state_after"] for row in trace],
            ["created", "approved", "active", "suspended",
             "active", "retired"],
        )
        self.assertEqual(trace[1]["actor_id"], SPONSOR)
        self.assertEqual(trace[2]["actor_role"], "operator")

    def test_created_agent_cannot_skip_approval(self):
        registry = build_case_registry()
        decision = move(registry, "active", OPERATOR, "operator",
                        "2026-12-20T10:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, REASON_ILLEGAL_TRANSITION
        )
        self.assertIn("approve", decision.reason)

    def test_wrong_actor_cannot_approve_or_activate(self):
        registry = build_case_registry()
        decision = move(registry, "approved", OPERATOR, "operator",
                        "2026-12-20T10:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_WRONG_ACTOR)
        # The principal cannot approve either: Table 2.2 gives
        # approval to the sponsor after security checks.
        decision = move(registry, "approved", PRINCIPAL,
                        "principal", "2026-12-20T10:00:00Z",
                        security_checks_passed=True)
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_WRONG_ACTOR)
        # The sponsor cannot approve before security checks pass.
        decision = move(registry, "approved", SPONSOR, "sponsor",
                        "2026-12-20T10:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, "security_checks_not_confirmed"
        )
        # The right role title with the wrong person also fails.
        decision = move(registry, "approved", "sponsor-someone-else",
                        "sponsor", "2026-12-20T10:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_WRONG_ACTOR)

    def test_only_active_agent_can_act(self):
        registry = build_case_registry()
        self.assertFalse(can_act(registry.agent(AGENT)))
        move(registry, "approved", SPONSOR, "sponsor",
             "2026-12-20T10:00:00Z", security_checks_passed=True)
        self.assertFalse(can_act(registry.agent(AGENT)))

    def test_suspended_agent_returns_only_by_sponsor(self):
        registry = active_registry()
        # A security officer may suspend in an incident, and the
        # principal may not: Table 2.2 names sponsor, security
        # officer, or operator.
        decision = move(registry, "suspended", PRINCIPAL,
                        "principal", "2027-01-05T08:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_WRONG_ACTOR)
        self.assertTrue(move(
            registry, "suspended", SECURITY_OFFICER,
            "security_officer", "2027-01-05T09:00:00Z",
        ).accepted)
        decision = move(registry, "active", OPERATOR, "operator",
                        "2027-01-06T09:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_WRONG_ACTOR)
        self.assertTrue(move(registry, "active", SPONSOR,
                             "sponsor",
                             "2027-01-06T10:00:00Z").accepted)

    def test_revoked_agent_cannot_return_to_active(self):
        registry = active_registry()
        # Only the revocation owner, sponsor, or a security
        # officer may revoke (Table 2.2).
        for actor, role in ((PRINCIPAL, "principal"),
                            (OPERATOR, "operator")):
            decision = move(registry, "revoked", actor, role,
                            "2027-02-01T08:00:00Z")
            self.assertFalse(decision.accepted, role)
            self.assertEqual(
                decision.reason_code, REASON_WRONG_ACTOR
            )
        self.assertTrue(move(
            registry, "revoked", REVOCATION_OWNER,
            "revocation_owner", "2027-02-01T09:00:00Z",
        ).accepted)
        self.assertFalse(can_act(registry.agent(AGENT)))
        decision = move(registry, "active", OPERATOR, "operator",
                        "2027-02-02T09:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, REASON_ILLEGAL_TRANSITION
        )
        self.assertIn("one-way", decision.reason)
        # Revoked can still be retired, closing the record.
        self.assertTrue(move(
            registry, "retired", OPERATOR, "operator",
            "2027-02-03T09:00:00Z",
            credentials_destroyed=True, mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True,
        ).accepted)

    def test_retirement_needs_both_confirmations(self):
        registry = active_registry()
        decision = move(registry, "retired", PRINCIPAL,
                        "principal", "2027-06-01T09:00:00Z")
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, REASON_RETIREMENT_INCOMPLETE
        )
        decision = move(
            registry, "retired", PRINCIPAL, "principal",
            "2027-06-01T09:00:00Z", credentials_destroyed=True,
        )
        self.assertFalse(decision.accepted)
        self.assertIn("mandates terminated", decision.reason)
        self.assertIn("principal", decision.reason)
        self.assertIn("finance", decision.reason)
        self.assertEqual(registry.agent(AGENT).state, "active")

    def test_retired_is_final(self):
        registry = active_registry()
        move(registry, "retired", PRINCIPAL, "principal",
             "2027-06-01T09:00:00Z", credentials_destroyed=True,
             mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
        for target in ("active", "suspended", "approved"):
            decision = move(registry, target, SPONSOR, "sponsor",
                            "2027-06-02T09:00:00Z")
            self.assertFalse(decision.accepted, target)


class SuccessorTest(unittest.TestCase):
    def retired_registry(self):
        registry = active_registry()
        move(registry, "retired", PRINCIPAL, "principal",
             "2027-06-01T09:00:00Z", credentials_destroyed=True,
             mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
        return registry

    def test_successor_inherits_records_not_authority(self):
        registry = self.retired_registry()
        decision = register_successor(
            registry,
            AGENT,
            new_agent_id="agent-procurement-02",
            display_name="Procurement Agent",
            workload_id="workload-procurement-service",
            evidence_record_ids=("evidence-bundle-order-61400",),
            at_time="2027-06-02T09:00:00Z",
        )
        self.assertTrue(decision.accepted, decision.reason)
        self.assertFalse(decision.live_authority_inherited)
        self.assertTrue(decision.requires_new_mandate)
        successor = registry.agent("agent-procurement-02")
        self.assertEqual(successor.state, "created")
        self.assertFalse(can_act(successor))
        self.assertEqual(successor.predecessor_agent_id, AGENT)
        self.assertIn(
            "evidence-bundle-order-61400",
            successor.inherited_record_ids,
        )
        self.assertIn(
            f"registration-history:{AGENT}",
            successor.inherited_record_ids,
        )
        self.assertEqual(successor.principal_id, PRINCIPAL)
        self.assertEqual(successor.revocation_budget_seconds, 3600)

    def test_successor_needs_own_approval_and_activation(self):
        registry = self.retired_registry()
        register_successor(
            registry, AGENT,
            new_agent_id="agent-procurement-02",
            display_name="Procurement Agent",
            workload_id="workload-procurement-service",
            evidence_record_ids=(),
            at_time="2027-06-02T09:00:00Z",
        )
        decision = transition(
            registry, "agent-procurement-02", "active",
            actor_id=OPERATOR, actor_role="operator",
            at_time="2027-06-02T10:00:00Z", reason="Skip approval.",
        )
        self.assertFalse(decision.accepted)

    def test_no_successor_while_predecessor_active(self):
        registry = active_registry()
        decision = register_successor(
            registry, AGENT,
            new_agent_id="agent-procurement-02",
            display_name="Procurement Agent",
            workload_id="workload-other-service",
            evidence_record_ids=(),
            at_time="2027-01-10T09:00:00Z",
        )
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, REASON_PREDECESSOR_STILL_ACTIVE
        )

    def test_successor_cannot_activate_while_predecessor_suspended(
            self):
        registry = active_registry()
        move(registry, "suspended", SPONSOR, "sponsor",
             "2027-03-01T09:00:00Z")
        decision = register_successor(
            registry, AGENT,
            new_agent_id="agent-procurement-02",
            display_name="Procurement Agent",
            workload_id="workload-procurement-service-v2",
            evidence_record_ids=(),
            at_time="2027-03-02T09:00:00Z",
        )
        self.assertTrue(decision.accepted, decision.reason)
        for target, actor, role in (
            ("approved", SPONSOR, "sponsor"),
        ):
            self.assertTrue(transition(
                registry, "agent-procurement-02", target,
                actor_id=actor, actor_role=role,
                at_time="2027-03-02T10:00:00Z", reason="Approve.",
                security_checks_passed=True,
            ).accepted)
        decision = transition(
            registry, "agent-procurement-02", "active",
            actor_id=OPERATOR, actor_role="operator",
            at_time="2027-03-02T11:00:00Z", reason="Activate.",
        )
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, REASON_PREDECESSOR_STILL_ACTIVE
        )
        # Retiring the predecessor frees the successor.
        move(registry, "retired", PRINCIPAL, "principal",
             "2027-03-03T09:00:00Z", credentials_destroyed=True,
             mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
        self.assertTrue(transition(
            registry, "agent-procurement-02", "active",
            actor_id=OPERATOR, actor_role="operator",
            at_time="2027-03-03T10:00:00Z", reason="Activate.",
        ).accepted)


if __name__ == "__main__":
    unittest.main()
