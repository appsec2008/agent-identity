"""Demo: registering the procurement agent, and rejecting look-alikes.

Run from the repository root:

    python3 chapter02/agent-registration/demo.py

The registry holds the principal, sponsor, and operator records
first. The procurement agent registers in the created state with a
declared 3600-second revocation budget. A duplicate submission, a
clone claiming the same identity from another workload, a clone
under a new identifier, and a registration with no sponsor record
are each rejected with their own reason. The registry is a local
simulation with invented example records.
"""

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root
sys.path.insert(0, str(_HERE))

from registry import build_case_registry  # noqa: E402

CASE = {
    "agent_id": "agent-procurement-01",
    "display_name": "Procurement Agent",
    "principal_id": "principal-operations-director",
    "sponsor_id": "sponsor-procurement-lead",
    "operator_id": "operator-platform-team",
    "purpose": "Place purchase orders for production components.",
    "workload_id": "workload-procurement-service",
    "revocation_budget_seconds": 3600,
    "at_time": "2026-12-20T09:05:00Z",
}


def show(label, decision):
    print(label)
    print(
        f"  outcome: {'accepted' if decision.accepted else 'rejected'}"
        f" ({decision.reason_code})"
    )
    print(f"  {decision.reason}")
    print()


def main() -> None:
    registry = build_case_registry()
    record = registry.agent("agent-procurement-01")
    print("Agent registration — Chapter 2 running case")
    print("Principal: Operations Director "
          "(principal-operations-director)")
    print("Sponsor:   Priya Nair, Procurement Lead "
          "(sponsor-procurement-lead)")
    print("Operator:  Platform Team (operator-platform-team)")
    print(f"Agent:     {record.display_name} ({record.agent_id})")
    print(f"Purpose:   {record.purpose}")
    print(f"State:     {record.state} (record version "
          f"{record.version}, hash {record.record_hash[:16]}...)")
    print(f"Declared revocation budget: "
          f"{record.revocation_budget_seconds} seconds")
    print("Registration gives the agent no authority. The sponsor "
          "must approve it and the operator must activate it.")
    print()

    show("The same registration submitted again:",
         registry.register_agent(**CASE))
    show("A clone claiming the identity from another workload:",
         registry.register_agent(
             **{**CASE, "workload_id": "workload-attacker-copy"}))
    show("A clone under a new identifier, same purpose and "
         "workload:",
         registry.register_agent(
             **{**CASE, "agent_id": "agent-procurement-copy"}))
    show("A registration naming a sponsor with no record:",
         registry.register_agent(
             **{**CASE,
                "agent_id": "agent-catalogue-01",
                "display_name": "Catalogue Agent",
                "sponsor_id": "sponsor-nobody",
                "purpose": "Keep the supplier catalogue current.",
                "workload_id": "workload-catalogue-service"}))
    print(f"History chain verifies: "
          f"{registry.verify_history('agent-procurement-01')}")


if __name__ == "__main__":
    main()
