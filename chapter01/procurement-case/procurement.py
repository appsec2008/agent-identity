"""The procurement running case from Chapter 1, end to end.

A principal gives a procurement agent a mandate with a $25,000 cap
on one purchase order. The agent proposes a $61,400 order. The
deterministic checker denies it, and the denial produces an
evidence bundle: the decision record, every pinned input, the hash
of each input, and a signature. A second order for $18,400, inside
the cap, is allowed.

This module wires the shared records and the Chapter 1 checker
together. It adds no decision rules of its own; every allow, deny,
and ask-a-person outcome comes from ``checker.check_action``.

The signing key below is a demo key printed in the book so readers
can verify the demo bundle. It must never be used in production.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

# The checker lives in the sibling enforcement-checker folder and
# the shared library lives at the repository root. Add both to the
# import path so this module works from the repository root and
# from inside its own folder.
_REPO_ROOT = Path(__file__).resolve().parents[2]
_CHECKER_DIR = Path(__file__).resolve().parent.parent / "enforcement-checker"
for _path in (_REPO_ROOT, _CHECKER_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from checker import check_action  # noqa: E402

from common.evidence import build_evidence_bundle  # noqa: E402
from common.records import (  # noqa: E402
    DISPOSITION_COMPENSATE,
    AgentIdentity,
    DecisionRecord,
    Intent,
    Mandate,
    Objective,
    Ontology,
    Policy,
    Principal,
    ProposedAction,
    SessionContext,
)

# The running-case amounts, in cents.
MANDATE_CAP_CENTS = 2_500_000  # $25,000.00
LARGE_ORDER_CENTS = 6_140_000  # $61,400.00
WITHIN_CAP_ORDER_CENTS = 1_840_000  # $18,400.00

ONTOLOGY_VERSION = "procurement-ontology-2026.12"
DECIDED_AT = "2026-12-19T12:00:00Z"

# Demo only. Never use this key outside the book examples.
DEMO_SIGNING_KEY = b"demo-signing-key-do-not-use-in-production"


@dataclass(frozen=True)
class ProcurementCase:
    """Every pinned input for the running case except the order."""

    principal: Principal
    identity: AgentIdentity
    mandate: Mandate
    objective: Objective
    ontology: Ontology
    policy: Policy
    session_context: SessionContext


@dataclass(frozen=True)
class ProcurementResult:
    """One proposed order, its intent, the decision, and evidence."""

    action: ProposedAction
    intent: Intent
    decision: DecisionRecord
    evidence_bundle: dict[str, Any]


@dataclass(frozen=True)
class ProcurementRun:
    """The two orders in the running case and their decisions."""

    large_order: ProcurementResult
    within_cap_order: ProcurementResult


def build_procurement_case() -> ProcurementCase:
    """Build the principal, agent, mandate, and pinned records.

    The mandate allows purchase orders up to $25,000 from
    1 December 2026 to 31 January 2027. Work already running when
    the mandate is revoked follows the ``compensate`` disposition:
    orders that cannot simply stop are cancelled or returned under
    the terms the mandate states.
    """
    principal = Principal(
        principal_id="principal-operations-director",
        display_name="Operations Director",
        kind="person",
    )
    identity = AgentIdentity(
        agent_id="agent-procurement-01",
        display_name="Procurement Agent",
        principal_id=principal.principal_id,
    )
    mandate = Mandate(
        mandate_id="mandate-procurement-2026-12",
        principal_id=principal.principal_id,
        agent_id=identity.agent_id,
        allowed_actions=("purchase_order",),
        max_amount_cents=MANDATE_CAP_CENTS,
        currency="USD",
        valid_from="2026-12-01T00:00:00Z",
        valid_until="2027-01-31T23:59:59Z",
        in_flight_disposition=DISPOSITION_COMPENSATE,
    )
    objective = Objective(
        objective_id="objective-january-production",
        mandate_id=mandate.mandate_id,
        mission=(
            "Keep production supplied without exceeding approved "
            "spending."
        ),
        task_goal="Order approved components for January production.",
        ontology_version=ONTOLOGY_VERSION,
    )
    ontology = Ontology(
        ontology_id="ontology-procurement",
        version=ONTOLOGY_VERSION,
        terms=("purchase_order", "supplier", "component"),
    )
    policy = Policy(
        policy_id="policy-procurement",
        version="1.0",
        expected_ontology_version=ONTOLOGY_VERSION,
        ask_threshold_basis_points=9000,
        max_session_context_age_seconds=3600,
    )
    session_context = SessionContext(
        session_id="session-2026-12-19-1155",
        agent_id=identity.agent_id,
        mandate_id=mandate.mandate_id,
        captured_at="2026-12-19T11:55:00Z",
        authenticated=True,
    )
    return ProcurementCase(
        principal=principal,
        identity=identity,
        mandate=mandate,
        objective=objective,
        ontology=ontology,
        policy=policy,
        session_context=session_context,
    )


def propose_order(
    case: ProcurementCase,
    *,
    order_id: str,
    amount_cents: int,
    counterparty_id: str,
    description: str,
    decided_at: str = DECIDED_AT,
    decision_id: Optional[str] = None,
    signing_key: Optional[bytes] = DEMO_SIGNING_KEY,
) -> ProcurementResult:
    """Propose one purchase order and return the checked result.

    The intent record states the purpose for this one order. It
    states no ceiling of its own, so the mandate cap is the binding
    limit. The evidence bundle is signed when ``signing_key`` is
    given; pass ``None`` for an unsigned bundle.
    """
    action = ProposedAction(
        action_id=order_id,
        action_type="purchase_order",
        amount_cents=amount_cents,
        currency="USD",
        counterparty_id=counterparty_id,
        description=description,
    )
    intent = Intent(
        intent_id=f"intent-{order_id}",
        mandate_id=case.mandate.mandate_id,
        action_id=action.action_id,
        action_type=action.action_type,
        purpose=(
            f"Buy components from {counterparty_id} for January "
            "production."
        ),
    )
    decision = check_action(
        identity=case.identity,
        mandate=case.mandate,
        lineage=(),
        action=action,
        intent=intent,
        objective=case.objective,
        session_context=case.session_context,
        ontology=case.ontology,
        policy=case.policy,
        decision_id=decision_id or f"decision-{order_id}",
        decided_at=decided_at,
    )
    bundle = build_evidence_bundle(decision, signing_key=signing_key)
    return ProcurementResult(
        action=action,
        intent=intent,
        decision=decision,
        evidence_bundle=bundle,
    )


def run_procurement_case(
    signing_key: Optional[bytes] = DEMO_SIGNING_KEY,
) -> ProcurementRun:
    """Run the full running case: $61,400 denied, $18,400 allowed."""
    case = build_procurement_case()
    large_order = propose_order(
        case,
        order_id="order-61400",
        amount_cents=LARGE_ORDER_CENTS,
        counterparty_id="supplier-001",
        description="Components for the January production run.",
        signing_key=signing_key,
    )
    within_cap_order = propose_order(
        case,
        order_id="order-18400",
        amount_cents=WITHIN_CAP_ORDER_CENTS,
        counterparty_id="supplier-001",
        description="Components for the January production run.",
        signing_key=signing_key,
    )
    return ProcurementRun(
        large_order=large_order,
        within_cap_order=within_cap_order,
    )


def write_evidence_bundle(
    bundle: dict[str, Any], path: str | Path
) -> Path:
    """Write an evidence bundle as readable JSON and return the path."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(bundle, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return destination
