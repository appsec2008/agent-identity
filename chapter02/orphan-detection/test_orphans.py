"""Tests for Chapter 2 orphan detection."""

import sys
import unittest
from dataclasses import replace
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _path in (_HERE.parents[1], _HERE.parent / "agent-registration",
              _HERE.parent / "lifecycle", _HERE):
    sys.path.insert(0, str(_path))

from lifecycle import transition  # noqa: E402
from orphans import (  # noqa: E402
    MISSING_OPERATOR,
    MISSING_PRINCIPAL,
    MISSING_SPONSOR,
    OPERATOR_LEFT,
    RETIRED_PRINCIPAL,
    SPONSOR_LEFT,
    assign_new_sponsor,
    find_orphans,
    orphan_agent_ids,
)
from registry import AgentRegistration, build_case_registry  # noqa: E402

from common.records import Sponsor  # noqa: E402

AGENT = "agent-procurement-01"
SPONSOR = "sponsor-procurement-lead"
PRINCIPAL = "principal-operations-director"
OPERATOR = "operator-platform-team"


def active_registry():
    registry = build_case_registry()
    transition(registry, AGENT, "approved", actor_id=SPONSOR,
               actor_role="sponsor", at_time="2026-12-20T10:00:00Z",
               reason="Approved.", security_checks_passed=True)
    transition(registry, AGENT, "active", actor_id=OPERATOR,
               actor_role="operator",
               at_time="2026-12-20T11:00:00Z", reason="Activated.")
    return registry


class OrphanTest(unittest.TestCase):
    def test_healthy_registry_has_no_orphans(self):
        self.assertEqual(find_orphans(active_registry()), ())
        self.assertEqual(orphan_agent_ids(active_registry()), ())

    def test_sponsor_leaving_orphans_the_agent(self):
        registry = active_registry()
        registry.set_sponsor_status(SPONSOR, "left")
        findings = find_orphans(registry)
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding.agent_id, AGENT)
        self.assertEqual(finding.missing_role, "sponsor")
        self.assertEqual(finding.missing_record_id, SPONSOR)
        self.assertEqual(finding.reason_code, SPONSOR_LEFT)
        self.assertIn("new sponsor", finding.recommended_action)

    def test_deleted_sponsor_record_is_named_missing(self):
        registry = active_registry()
        registry.remove_sponsor_record(SPONSOR)
        findings = find_orphans(registry)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].reason_code, MISSING_SPONSOR)

    def test_retired_principal_orphans_the_agent(self):
        registry = active_registry()
        registry.set_principal_status(PRINCIPAL, "retired")
        findings = find_orphans(registry)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].missing_role, "principal")
        self.assertEqual(findings[0].reason_code, RETIRED_PRINCIPAL)
        self.assertIn("Suspend", findings[0].recommended_action)

    def test_deleted_principal_and_operator_each_listed(self):
        registry = active_registry()
        registry.remove_principal_record(PRINCIPAL)
        registry.remove_operator_record(OPERATOR)
        findings = find_orphans(registry)
        self.assertEqual(
            [finding.reason_code for finding in findings],
            [MISSING_PRINCIPAL, MISSING_OPERATOR],
        )
        # One agent, listed once in the identifier list.
        self.assertEqual(orphan_agent_ids(registry), (AGENT,))

    def test_operator_leaving_is_an_orphan_finding(self):
        registry = active_registry()
        registry.set_operator_status(OPERATOR, "left")
        findings = find_orphans(registry)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].reason_code, OPERATOR_LEFT)

    def test_retired_agent_is_not_an_orphan(self):
        registry = active_registry()
        transition(
            registry, AGENT, "retired", actor_id=PRINCIPAL,
            actor_role="principal", at_time="2027-06-01T09:00:00Z",
            reason="Work ended.", credentials_destroyed=True,
            mandates_terminated=True,
            principal_decision_confirmed=True,
            finance_confirmed_open_work_closed=True,
        )
        registry.set_sponsor_status(SPONSOR, "left")
        registry.remove_principal_record(PRINCIPAL)
        self.assertEqual(find_orphans(registry), ())

    def test_legacy_import_with_missing_people_is_found(self):
        registry = build_case_registry()
        registry.import_legacy_agent(
            AgentRegistration(
                agent_id="agent-legacy-07",
                display_name="Legacy Reporting Agent",
                principal_id="principal-gone",
                sponsor_id="sponsor-gone",
                operator_id=OPERATOR,
                purpose="Produce the weekly report.",
                workload_id="workload-legacy-reporting",
                revocation_budget_seconds=3600,
                state="active",
                created_at="2025-03-01T09:00:00Z",
                updated_at="2025-03-01T09:00:00Z",
            )
        )
        findings = [
            finding for finding in find_orphans(registry)
            if finding.agent_id == "agent-legacy-07"
        ]
        self.assertEqual(
            [finding.missing_role for finding in findings],
            ["principal", "sponsor"],
        )


class SponsorHandoverTest(unittest.TestCase):
    def test_new_sponsor_clears_the_orphan_finding(self):
        registry = active_registry()
        registry.set_sponsor_status(SPONSOR, "left")
        registry.add_sponsor(
            Sponsor(
                sponsor_id="sponsor-operations-manager",
                display_name="Daniel Osei, Operations Manager",
                team="Operations",
            )
        )
        before = registry.agent(AGENT)
        handover = assign_new_sponsor(
            registry, AGENT, "sponsor-operations-manager",
            at_time="2027-02-10T09:00:00Z",
        )
        self.assertTrue(handover.accepted, handover.reason)
        after = registry.agent(AGENT)
        self.assertEqual(
            after.sponsor_id, "sponsor-operations-manager"
        )
        self.assertEqual(after.version, before.version + 1)
        self.assertEqual(after.state, "active")
        self.assertEqual(find_orphans(registry), ())
        self.assertTrue(registry.verify_history(AGENT))
        # The old sponsor stays visible in the earlier versions.
        self.assertEqual(
            registry.history(AGENT)[0].sponsor_id, SPONSOR
        )

    def test_handover_to_absent_sponsor_rejected(self):
        registry = active_registry()
        handover = assign_new_sponsor(
            registry, AGENT, "sponsor-nobody",
            at_time="2027-02-10T09:00:00Z",
        )
        self.assertFalse(handover.accepted)
        registry.add_sponsor(
            Sponsor(
                sponsor_id="sponsor-departed",
                display_name="Departed Sponsor",
                team="Procurement",
                status="left",
            )
        )
        handover = assign_new_sponsor(
            registry, AGENT, "sponsor-departed",
            at_time="2027-02-10T09:00:00Z",
        )
        self.assertFalse(handover.accepted)

    def test_retired_agent_takes_no_new_sponsor(self):
        registry = active_registry()
        record = registry.agent(AGENT)
        registry.record_change(
            replace(record, state="retired",
                    version=record.version + 1),
            change="active_to_retired",
            actor_id=PRINCIPAL,
            actor_role="principal",
            at_time="2027-06-01T09:00:00Z",
            detail="Retired in the test.",
        )
        handover = assign_new_sponsor(
            registry, AGENT, SPONSOR,
            at_time="2027-06-02T09:00:00Z",
        )
        self.assertFalse(handover.accepted)


if __name__ == "__main__":
    unittest.main()
