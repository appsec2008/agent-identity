"""Demo: revoking a parent mandate and everything below it.

Run from the repository root:

    python3 chapter01/revocation-cascade/demo.py

The demo builds a small mandate tree, revokes the root mandate,
and prints the consequences: sub-mandates denied for new actions,
in-flight work following each mandate's pre-stated disposition,
completed work standing, and continuation only under a new
mandate from a still-valid principal.
"""

import sys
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


def make_mandate(mandate_id, parent=None, disposition="abort"):
    return Mandate(
        mandate_id=mandate_id,
        principal_id="principal-operations-director",
        agent_id="agent-procurement-01",
        allowed_actions=("purchase_order",),
        max_amount_cents=2_500_000,
        valid_from="2026-12-01T00:00:00Z",
        valid_until="2027-01-31T23:59:59Z",
        parent_mandate_id=parent,
        in_flight_disposition=disposition,
    )


def main() -> None:
    tree = MandateTree(
        [
            make_mandate("mandate-root", disposition="abort"),
            make_mandate(
                "mandate-buying",
                parent="mandate-root",
                disposition="complete",
            ),
            make_mandate(
                "mandate-shipping",
                parent="mandate-root",
                disposition="compensate",
            ),
            make_mandate(
                "mandate-buying-eu",
                parent="mandate-buying",
                disposition="abort",
            ),
        ]
    )

    print("Revocation cascade demo")
    print("Mandate tree: mandate-root")
    print("  mandate-buying (in-flight disposition: complete)")
    print("    mandate-buying-eu (in-flight disposition: abort)")
    print("  mandate-shipping (in-flight disposition: compensate)")
    print()

    report = revoke_mandate(
        tree,
        "mandate-root",
        revoked_at=REVOKED_AT,
        reason="Budget withdrawn by the operations director.",
        in_flight_work=[
            InFlightWork("work-draft", "mandate-root", "Draft order."),
            InFlightWork("work-open", "mandate-buying", "Open order."),
            InFlightWork(
                "work-shipment", "mandate-shipping", "Booked shipment."
            ),
        ],
        completed_work=[
            CompletedWork(
                "work-confirmed",
                "mandate-buying",
                completed_at="2026-12-19T10:00:00Z",
                description="Order placed and confirmed by supplier.",
            )
        ],
    )

    print(f"Revoked mandate-root at {report.revoked_at}.")
    print(f"Reason: {report.reason}")
    print(
        "Mandates that lose authority: "
        + ", ".join(report.affected_mandate_ids)
    )
    print()

    print("In-flight work follows each mandate's stated disposition:")
    for outcome in report.in_flight_outcomes:
        print(
            f"  {outcome.work_id} under {outcome.mandate_id}: "
            f"{outcome.disposition}. {outcome.required_action}"
        )
    print()

    print("Completed work stands; revocation time is recorded:")
    for item in report.completed_work_standing:
        print(
            f"  {item.work_id} completed at {item.completed_at}; "
            f"revocation recorded at {item.revocation_recorded_at}."
        )
    print()

    orders_point = EnforcementPoint("point-orders")
    orders_point.receive_revocation(
        "mandate-root", "2026-12-19T12:05:00Z"
    )
    warehouse_point = EnforcementPoint("point-warehouse")

    print("New action under mandate-buying-eu at 12:30:")
    denied = new_action_decision(
        tree,
        "mandate-buying-eu",
        at_time="2026-12-19T12:30:00Z",
        enforcement_point=orders_point,
    )
    print(f"  point-orders (received 12:05): allowed={denied.allowed}")
    print(f"    {denied.reason}")
    gap = new_action_decision(
        tree,
        "mandate-buying-eu",
        at_time="2026-12-19T12:30:00Z",
        enforcement_point=warehouse_point,
    )
    print(
        f"  point-warehouse (not received yet): allowed={gap.allowed}"
    )
    print(f"    {gap.reason}")
    print()

    print("Continuation:")
    refused = continue_with_new_mandate(
        tree,
        revoked_mandate_id="mandate-root",
        new_mandate=None,
        valid_principal_ids={"principal-operations-director"},
        at_time="2026-12-19T12:30:00Z",
    )
    print(f"  without a new mandate: allowed={refused.allowed}")
    print(f"    {refused.reason}")

    redelegated = continue_with_new_mandate(
        tree,
        revoked_mandate_id="mandate-root",
        new_mandate=make_mandate(
            "mandate-buying-2", parent="mandate-buying"
        ),
        valid_principal_ids={"principal-operations-director"},
        at_time="2026-12-19T12:30:00Z",
    )
    print(
        "  new mandate below the revoked subtree: "
        f"allowed={redelegated.allowed}"
    )
    print(f"    {redelegated.reason}")

    accepted = continue_with_new_mandate(
        tree,
        revoked_mandate_id="mandate-root",
        new_mandate=make_mandate("mandate-replacement"),
        valid_principal_ids={"principal-operations-director"},
        at_time="2026-12-19T12:30:00Z",
    )
    print(
        "  fresh mandate from the still-valid principal: "
        f"allowed={accepted.allowed}"
    )
    print(f"    {accepted.reason}")


if __name__ == "__main__":
    main()
