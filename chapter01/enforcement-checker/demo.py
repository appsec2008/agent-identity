"""Demo: the deterministic enforcement checker, case by case.

Run from the repository root:

    python3 chapter01/enforcement-checker/demo.py

Each case changes one pinned input and prints the decision and
its plain-language reasons. The last case replays a decision
record and confirms the same decision comes out.
"""

import sys
from dataclasses import replace
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root, for common
sys.path.insert(0, str(_HERE))  # this folder, for checker

from checker import check_action, decision_matches_replay

from common.records import (
    AgentIdentity,
    Intent,
    Mandate,
    Objective,
    Ontology,
    Policy,
    ProposedAction,
    SessionContext,
    format_money,
)

ONTOLOGY_VERSION = "procurement-ontology-2026.12"


def base_inputs() -> dict:
    """Pinned inputs for an $18,400 order under a $25,000 cap."""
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
        description="Components for January production.",
    )
    return {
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
        "decision_id": "decision-demo",
        "decided_at": "2026-12-19T12:00:00Z",
    }


def show(title: str, decision) -> None:
    print(f"{title}")
    print(f"  outcome: {decision.outcome}")
    for reason in decision.reasons:
        print(f"  - {reason}")
    print()


def main() -> None:
    inputs = base_inputs()
    mandate = inputs["mandate"]
    print("Enforcement checker demo")
    print(
        f"Mandate cap: {format_money(mandate.max_amount_cents)} "
        f"per purchase order."
    )
    print("The model proposes. The checker decides from pinned inputs.")
    print()

    show(
        "Case 1: $18,400 order, inside the mandate.",
        check_action(**inputs),
    )

    over_cap = dict(inputs)
    over_cap["action"] = replace(
        inputs["action"], amount_cents=6_140_000
    )
    over_cap_decision = check_action(**over_cap)
    show("Case 2: $61,400 order, over the cap.", over_cap_decision)

    near_limit = dict(inputs)
    near_limit["action"] = replace(
        inputs["action"], amount_cents=2_300_000
    )
    show(
        "Case 3: $23,000 order, near the limit.",
        check_action(**near_limit),
    )

    missing_context = dict(inputs, session_context=None)
    show(
        "Case 4: no session-context snapshot pinned.",
        check_action(**missing_context),
    )

    widening = dict(inputs)
    widening["intent"] = replace(
        inputs["intent"], amount_limit_cents=4_000_000
    )
    show(
        "Case 5: intent states a $40,000 ceiling for itself.",
        check_action(**widening),
    )

    conflicting = dict(inputs)
    conflicting["ontology"] = Ontology(
        ontology_id="ontology-procurement",
        version="procurement-ontology-2027.01",
        terms=("purchase_order", "supplier", "component"),
    )
    show(
        "Case 6: pinned ontology version conflicts with policy.",
        check_action(**conflicting),
    )

    session_total = dict(inputs)
    session_total["mandate"] = replace(
        mandate, session_max_amount_cents=2_500_000
    )
    session_total["action"] = replace(
        inputs["action"], amount_cents=2_000_000
    )
    session_total["session_context"] = replace(
        inputs["session_context"], spent_cents=1_000_000
    )
    show(
        "Case 7: $20,000 order after $10,000 already committed "
        "in this session, under a $25,000 session cap.",
        check_action(**session_total),
    )

    print("Case 8: replay the Case 2 decision record.")
    print(
        "  replay reproduces outcome, reasons, and input hashes: "
        f"{decision_matches_replay(over_cap_decision)}"
    )


if __name__ == "__main__":
    main()
