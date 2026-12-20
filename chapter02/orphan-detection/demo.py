"""Demo: finding orphan agents when people leave.

Run from the repository root:

    python3 chapter02/orphan-detection/demo.py

The procurement agent is active. Its sponsor leaves, a legacy
agent's principal and sponsor records are missing, and the orphan
check lists every orphan with each missing record named. A new
sponsor then takes over the procurement agent, and that finding
clears. The registry is a local simulation with invented records.
"""

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _path in (_HERE.parents[1],
              _HERE.parent / "agent-registration",
              _HERE.parent / "lifecycle", _HERE):
    sys.path.insert(0, str(_path))

from lifecycle import transition  # noqa: E402
from orphans import assign_new_sponsor, find_orphans  # noqa: E402
from registry import AgentRegistration, build_case_registry  # noqa: E402

from common.records import Sponsor  # noqa: E402

AGENT = "agent-procurement-01"


def show_orphans(registry, heading):
    findings = find_orphans(registry)
    print(heading)
    if not findings:
        print("  No orphan agents. Every agent has a principal, "
              "a sponsor, and an operator on record.")
    for finding in findings:
        print(f"  {finding.agent_id} ({finding.state}): "
              f"{finding.missing_role} record "
              f"{finding.missing_record_id!r} — "
              f"{finding.reason_code}")
        print(f"    {finding.reason}")
        print(f"    Fix: {finding.recommended_action}")
    print()
    return findings


def main() -> None:
    registry = build_case_registry()
    transition(registry, AGENT, "approved",
               actor_id="sponsor-procurement-lead",
               actor_role="sponsor",
               at_time="2026-12-20T10:00:00Z", reason="Approved.",
               security_checks_passed=True)
    transition(registry, AGENT, "active",
               actor_id="operator-platform-team",
               actor_role="operator",
               at_time="2026-12-20T11:00:00Z", reason="Activated.")
    print("Orphan detection — Chapter 2 running case")
    print()
    show_orphans(registry, "Before anyone leaves:")

    registry.set_sponsor_status("sponsor-procurement-lead", "left")
    print("The sponsor, Priya Nair, leaves the company. "
          "No successor sponsor is named.")
    registry.import_legacy_agent(
        AgentRegistration(
            agent_id="agent-legacy-07",
            display_name="Legacy Reporting Agent",
            principal_id="principal-gone",
            sponsor_id="sponsor-gone",
            operator_id="operator-platform-team",
            purpose="Produce the weekly report.",
            workload_id="workload-legacy-reporting",
            revocation_budget_seconds=3600,
            state="active",
            created_at="2025-03-01T09:00:00Z",
            updated_at="2025-03-01T09:00:00Z",
        )
    )
    print("A legacy reporting agent is imported from the old "
          "directory; its principal and sponsor records are gone.")
    print()
    show_orphans(registry, "Orphan agents found:")

    registry.add_sponsor(
        Sponsor(
            sponsor_id="sponsor-operations-manager",
            display_name="Daniel Osei, Operations Manager",
            team="Operations",
        )
    )
    handover = assign_new_sponsor(
        registry, AGENT, "sponsor-operations-manager",
        at_time="2027-02-10T09:00:00Z",
    )
    print("A new sponsor takes over the procurement agent:")
    print(f"  {handover.reason}")
    print()
    show_orphans(registry, "After the handover:")


if __name__ == "__main__":
    main()
