"""Tests for Chapter 2 agent registration."""

import sys
import unittest
from dataclasses import replace
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root
sys.path.insert(0, str(_HERE))

from registry import (  # noqa: E402
    REASON_CLONE,
    REASON_DUPLICATE,
    REASON_MISSING_OPERATOR,
    REASON_MISSING_PRINCIPAL,
    REASON_MISSING_PURPOSE,
    REASON_MISSING_SPONSOR,
    REASON_PERSON_NOT_ACTIVE,
    REASON_REGISTERED,
    REASON_RETIRED_ID_REUSED,
    IdentityRegistry,
    build_case_registry,
)

from common.records import Operator, Principal, Sponsor  # noqa: E402

AT = "2026-12-20T09:00:00Z"


def register_case_agent(registry, **overrides):
    """Register the procurement agent, with optional changes."""
    fields = {
        "agent_id": "agent-procurement-01",
        "display_name": "Procurement Agent",
        "principal_id": "principal-operations-director",
        "sponsor_id": "sponsor-procurement-lead",
        "operator_id": "operator-platform-team",
        "purpose": "Place purchase orders for production components.",
        "workload_id": "workload-procurement-service",
        "revocation_budget_seconds": 3600,
        "at_time": AT,
    }
    fields.update(overrides)
    return registry.register_agent(**fields)


def empty_registry_with_people():
    registry = IdentityRegistry()
    registry.add_principal(
        Principal(
            principal_id="principal-operations-director",
            display_name="Operations Director",
            kind="person",
        )
    )
    registry.add_sponsor(
        Sponsor(
            sponsor_id="sponsor-procurement-lead",
            display_name="Priya Nair, Procurement Lead",
            team="Procurement",
        )
    )
    registry.add_operator(
        Operator(
            operator_id="operator-platform-team",
            display_name="Platform Team",
            team="Platform",
        )
    )
    return registry


class RegistrationTest(unittest.TestCase):
    def test_case_agent_registers_in_created_state(self):
        registry = build_case_registry()
        record = registry.agent("agent-procurement-01")
        self.assertEqual(record.state, "created")
        self.assertEqual(record.version, 1)
        self.assertEqual(record.principal_id,
                         "principal-operations-director")
        self.assertEqual(record.sponsor_id,
                         "sponsor-procurement-lead")
        self.assertEqual(record.operator_id,
                         "operator-platform-team")
        self.assertEqual(record.revocation_budget_seconds, 3600)
        self.assertTrue(record.hash_is_valid())
        self.assertTrue(
            registry.verify_history("agent-procurement-01")
        )

    def test_accepted_decision_names_no_authority_yet(self):
        registry = empty_registry_with_people()
        decision = register_case_agent(registry)
        self.assertTrue(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_REGISTERED)
        self.assertIn("no authority", decision.reason)

    def test_missing_principal_sponsor_operator_rejected(self):
        for field, code in (
            ("principal_id", REASON_MISSING_PRINCIPAL),
            ("sponsor_id", REASON_MISSING_SPONSOR),
            ("operator_id", REASON_MISSING_OPERATOR),
        ):
            registry = empty_registry_with_people()
            decision = register_case_agent(
                registry, **{field: "nobody-by-this-name"}
            )
            self.assertFalse(decision.accepted, field)
            self.assertEqual(decision.reason_code, code, field)
            self.assertIsNone(
                registry.agent("agent-procurement-01")
            )

    def test_departed_sponsor_cannot_register_an_agent(self):
        registry = empty_registry_with_people()
        registry.set_sponsor_status(
            "sponsor-procurement-lead", "left"
        )
        decision = register_case_agent(registry)
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, REASON_PERSON_NOT_ACTIVE
        )

    def test_missing_purpose_rejected(self):
        registry = empty_registry_with_people()
        decision = register_case_agent(registry, purpose="  ")
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_MISSING_PURPOSE)

    def test_duplicate_submission_rejected(self):
        registry = build_case_registry()
        decision = register_case_agent(registry)
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_DUPLICATE)
        self.assertEqual(
            registry.agent("agent-procurement-01").version, 1
        )

    def test_clone_with_same_id_other_workload_rejected(self):
        registry = build_case_registry()
        decision = register_case_agent(
            registry, workload_id="workload-attacker-copy"
        )
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_CLONE)

    def test_clone_with_new_id_same_fingerprint_rejected(self):
        registry = build_case_registry()
        decision = register_case_agent(
            registry, agent_id="agent-procurement-copy"
        )
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason_code, REASON_CLONE)
        self.assertIn("agent-procurement-01", decision.reason)

    def test_second_agent_with_own_purpose_and_workload_ok(self):
        registry = build_case_registry()
        decision = register_case_agent(
            registry,
            agent_id="agent-catalogue-01",
            display_name="Catalogue Agent",
            purpose="Keep the supplier catalogue current.",
            workload_id="workload-catalogue-service",
        )
        self.assertTrue(decision.accepted, decision.reason)

    def test_retired_identifier_is_never_reused(self):
        registry = build_case_registry()
        record = registry.agent("agent-procurement-01")
        retired = replace(
            record, state="retired", version=record.version + 1
        )
        registry.record_change(
            retired,
            change="created_to_retired",
            actor_id="principal-operations-director",
            actor_role="principal",
            at_time="2027-06-01T09:00:00Z",
            detail="Retired in the test.",
        )
        decision = register_case_agent(
            registry,
            purpose="A different purpose entirely.",
            workload_id="workload-new-service",
            at_time="2027-06-02T09:00:00Z",
        )
        self.assertFalse(decision.accepted)
        self.assertEqual(
            decision.reason_code, REASON_RETIRED_ID_REUSED
        )

    def test_history_chain_detects_a_silent_edit(self):
        registry = build_case_registry()
        record = registry.agent("agent-procurement-01")
        registry.record_change(
            replace(record, version=2, state="approved"),
            change="created_to_approved",
            actor_id="sponsor-procurement-lead",
            actor_role="sponsor",
            at_time="2026-12-20T10:00:00Z",
            detail="Approved in the test.",
        )
        self.assertTrue(
            registry.verify_history("agent-procurement-01")
        )
        # A silent edit to a stored version breaks its hash.
        tampered = replace(
            registry.history("agent-procurement-01")[0],
            purpose="Place orders with no stated limit.",
        )
        self.assertFalse(tampered.hash_is_valid())

    def test_record_change_enforces_version_steps(self):
        registry = build_case_registry()
        record = registry.agent("agent-procurement-01")
        with self.assertRaises(ValueError):
            registry.record_change(
                replace(record, version=5),
                change="jump",
                actor_id="sponsor-procurement-lead",
                actor_role="sponsor",
                at_time=AT,
                detail="Version jump.",
            )

    def test_identity_record_carries_lifecycle_state(self):
        registry = build_case_registry()
        identity = registry.agent(
            "agent-procurement-01"
        ).to_agent_identity()
        self.assertEqual(identity.status, "created")
        self.assertEqual(identity.agent_id, "agent-procurement-01")


if __name__ == "__main__":
    unittest.main()
