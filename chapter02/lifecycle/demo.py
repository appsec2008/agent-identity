"""Demo: the procurement agent's full lifecycle, and its successor.

Run from the repository root:

    python3 chapter02/lifecycle/demo.py

The agent moves created, approved, active, suspended, active,
retired. Each move names its actor and time, and the trace prints
every version. Skipping approval, restarting a suspended agent
as the operator, and retiring without confirmations are each
refused. The successor then inherits the retired agent's records with no live
authority: it starts created and needs its own approval,
activation, and mandate.
"""

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _path in (_HERE.parents[1],
              _HERE.parent / "agent-registration", _HERE):
    sys.path.insert(0, str(_path))

from lifecycle import (  # noqa: E402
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


def move(registry, to_state, actor_id, actor_role, at, reason,
         **kwargs):
    decision = transition(
        registry, AGENT, to_state, actor_id=actor_id,
        actor_role=actor_role, at_time=at, reason=reason, **kwargs,
    )
    print(f"  -> {to_state}: "
          f"{'accepted' if decision.accepted else 'rejected'} "
          f"({decision.reason_code})")
    if not decision.accepted:
        print(f"     {decision.reason}")
    return decision


def main() -> None:
    registry = build_case_registry()
    print("Agent lifecycle — Chapter 2 running case")
    print(f"Agent {AGENT} starts created. "
          f"May it act? {can_act(registry.agent(AGENT))}")
    print()
    print("Moves:")
    move(registry, "active", OPERATOR, "operator",
         "2026-12-20T09:30:00Z", "Skip approval and start.")
    move(registry, "approved", SPONSOR, "sponsor",
         "2026-12-20T10:00:00Z",
         "Purpose, operator, and revocation budget checked.",
         security_checks_passed=True)
    move(registry, "active", OPERATOR, "operator",
         "2026-12-20T11:00:00Z", "Workload started.")
    print(f"  May it act now? {can_act(registry.agent(AGENT))} "
          "(under a mandate, which Chapter 1 checks)")
    move(registry, "suspended", SPONSOR, "sponsor",
         "2027-01-05T09:00:00Z",
         "Supplier prices under review.")
    move(registry, "active", OPERATOR, "operator",
         "2027-01-06T09:00:00Z", "Operator tries to restart it.")
    move(registry, "active", SPONSOR, "sponsor",
         "2027-01-06T10:00:00Z", "Review finished.")
    move(registry, "retired", PRINCIPAL, "principal",
         "2027-06-01T09:00:00Z", "Replacement agent ready.")
    move(registry, "retired", PRINCIPAL, "principal",
         "2027-06-01T10:00:00Z", "Replacement agent ready.",
         credentials_destroyed=True, mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
    print()
    print("Lifecycle trace (one row per record version):")
    for row in lifecycle_trace(registry, AGENT):
        print(f"  v{row['version']} {row['at_time']} "
              f"{row['change']:<22} by {row['actor_role']} "
              f"{row['actor_id']} -> state {row['state_after']}")
    print(f"History chain verifies: {registry.verify_history(AGENT)}")
    print()

    decision = register_successor(
        registry, AGENT,
        new_agent_id="agent-procurement-02",
        display_name="Procurement Agent",
        workload_id="workload-procurement-service",
        evidence_record_ids=("evidence-bundle-order-61400",),
        at_time="2027-06-02T09:00:00Z",
    )
    print("Successor:")
    print(f"  {decision.reason}")
    successor = registry.agent("agent-procurement-02")
    print(f"  state: {successor.state}; may it act? "
          f"{can_act(successor)}; live authority inherited: "
          f"{decision.live_authority_inherited}; new mandate "
          f"required: {decision.requires_new_mandate}")
    print(f"  inherited records: "
          f"{', '.join(successor.inherited_record_ids)}")
    reuse = registry.register_agent(
        agent_id=AGENT,
        display_name="Procurement Agent",
        principal_id=PRINCIPAL,
        sponsor_id=SPONSOR,
        operator_id=OPERATOR,
        purpose="Place purchase orders for production components.",
        workload_id="workload-new-service",
        revocation_budget_seconds=3600,
        at_time="2027-06-03T09:00:00Z",
    )
    print()
    print("Reusing the retired identifier:")
    print(f"  rejected ({reuse.reason_code}): {reuse.reason}")


if __name__ == "__main__":
    main()
