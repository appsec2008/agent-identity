"""Demo: the procurement running case from Chapter 1, end to end.

Run from the repository root:

    python3 chapter01/procurement-case/demo.py

A principal gives a procurement agent a $25,000 cap. The agent
proposes a $61,400 order and the checker denies it; the denial's
evidence bundle is written to ``evidence-bundle.json`` next to
this file, then verified and replayed. A $18,400 order inside
the cap is allowed.
"""

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root, for common
sys.path.insert(0, str(_HERE))  # this folder, for procurement
sys.path.insert(0, str(_HERE.parent / "enforcement-checker"))

from checker import decision_matches_replay
from procurement import (
    DEMO_SIGNING_KEY,
    MANDATE_CAP_CENTS,
    run_procurement_case,
    write_evidence_bundle,
)

from common.evidence import verify_evidence_bundle
from common.records import format_money


def main() -> None:
    run = run_procurement_case()

    print("Procurement running case")
    print(
        "Principal: Operations Director "
        "(principal-operations-director)"
    )
    print("Agent: Procurement Agent (agent-procurement-01)")
    print(
        f"Mandate cap: {format_money(MANDATE_CAP_CENTS)} "
        "per purchase order."
    )
    print()

    large = run.large_order
    print(
        f"Agent proposes order {large.action.action_id}: "
        f"{format_money(large.action.amount_cents)} to "
        f"{large.action.counterparty_id}."
    )
    print(f"Checker outcome: {large.decision.outcome}")
    for reason in large.decision.reasons:
        print(f"  - {reason}")
    print()

    bundle_path = write_evidence_bundle(
        large.evidence_bundle, _HERE / "evidence-bundle.json"
    )
    print(f"Evidence bundle written to {bundle_path}")
    print(
        "  bundle hash: "
        f"{large.evidence_bundle['bundle_hash'][:16]}..."
    )
    print(
        "  signature present: "
        f"{'signature' in large.evidence_bundle} "
        "(demo key, printed in the book)"
    )
    print(
        "  bundle verifies (hashes and signature): "
        f"{verify_evidence_bundle(large.evidence_bundle, signing_key=DEMO_SIGNING_KEY)}"
    )
    print(
        "  decision replay reproduces the denial: "
        f"{decision_matches_replay(large.decision)}"
    )
    print()

    within = run.within_cap_order
    print(
        f"Agent proposes order {within.action.action_id}: "
        f"{format_money(within.action.amount_cents)} to "
        f"{within.action.counterparty_id}."
    )
    print(f"Checker outcome: {within.decision.outcome}")
    for reason in within.decision.reasons:
        print(f"  - {reason}")


if __name__ == "__main__":
    main()
