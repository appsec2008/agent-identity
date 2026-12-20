"""Demo: the declared revocation budget, tested by drills.

Run from the repository root:

    python3 chapter02/revocation-budget/demo.py

At registration the sponsor declared a 3600-second (60-minute) bound. The
budget divides it across publication, propagation, cache lifetime,
and child expiry. Three drill measurements then test the claim:
one point passes cleanly, one passes only on headroom, and the
supplier portal point fails because its cache holds a stale
answer for 2100 seconds. A scope downgrade drill is judged against
the same bound.
"""

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root
sys.path.insert(0, str(_HERE))

from budget import (  # noqa: E402
    EVENT_SCOPE_DOWNGRADE,
    DrillMeasurement,
    calculate_budget,
    case_budget,
    judge_drills,
)


def main() -> None:
    budget = case_budget()
    verdict = calculate_budget(budget)
    print("Revocation budget — Chapter 2 running case")
    print(f"Declared bound: {budget.declared_bound_seconds} "
          "seconds from the revocation decision until every "
          "enforcement point turns the agent away.")
    print()
    print("Stage allocations:")
    for stage, seconds in budget.stage_seconds().items():
        print(f"  {stage:<16} {seconds:>4} seconds")
    print(f"  {'total':<16} {verdict.total_seconds:>4} seconds")
    print(f"  {'headroom':<16} {verdict.headroom_seconds:>4} "
          "seconds")
    print(verdict.reason)
    print()

    measurements = (
        DrillMeasurement(
            enforcement_point_id="point-orders",
            publication_seconds=200,
            propagation_seconds=675,
            cache_lifetime_seconds=1000,
            child_expiry_seconds=400,
        ),
        DrillMeasurement(
            enforcement_point_id="point-finance",
            publication_seconds=250,
            propagation_seconds=1200,
            cache_lifetime_seconds=1100,
            child_expiry_seconds=500,
        ),
        DrillMeasurement(
            enforcement_point_id="point-supplier-portal",
            publication_seconds=250,
            propagation_seconds=1200,
            cache_lifetime_seconds=2100,
            child_expiry_seconds=450,
        ),
        DrillMeasurement(
            enforcement_point_id="point-supplier-portal",
            publication_seconds=250,
            propagation_seconds=1200,
            cache_lifetime_seconds=2100,
            child_expiry_seconds=450,
            event_kind=EVENT_SCOPE_DOWNGRADE,
        ),
    )
    print("Drill results, slowest point first:")
    for drill in judge_drills(budget, measurements):
        print(f"  {drill.enforcement_point_id} "
              f"({drill.event_kind}): "
              f"{drill.measured_total_seconds} seconds — "
              f"{'passed' if drill.passed else 'FAILED'}")
        print(f"    {drill.reason}")
    print()
    print("The bound must hold at every point. Until the supplier "
          "portal cache is shortened and a drill passes there, "
          "the declared 3600 seconds is a claim, not a "
          "measurement.")


if __name__ == "__main__":
    main()
