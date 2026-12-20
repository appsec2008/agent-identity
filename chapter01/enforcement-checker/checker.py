"""The deterministic enforcement checker from Chapter 1.

The model proposes an action. This checker decides. It reads only
pinned inputs: the agent identity, the mandate and its lineage, the
proposed action, the intent record for that one action, the
objective record (standing mission plus current task goal), a
session-context snapshot, the domain ontology version, and the
policy version. From those inputs it returns exactly one outcome:

- ``"allow"``: the action is inside the mandate and every input
  agrees.
- ``"deny"``: the action breaks a clear limit, such as the mandate
  cap, an expired or revoked mandate, or an intent that tries to
  widen permission.
- ``"ask_a_person"``: an input is missing or inputs conflict, or
  the amount is near the mandate limit. The checker escalates
  instead of guessing.

The checker is deterministic. It reads no clock, uses no
randomness, and calls no model. The caller passes ``decided_at``
and ``decision_id`` in. The same pinned inputs always produce the
same decision record, which is what makes replay possible:
``replay_decision`` re-runs the checker on the inputs stored in a
decision record and ``decision_matches_replay`` compares the
result with the original.

When the mandate states a session total
(``session_max_amount_cents``), the checker adds the amount
already committed in the session, from the pinned session
snapshot, to the proposed amount. A total over the session cap
is denied even when the single action sits inside the per-action
cap. A snapshot that does not state the amount already committed
escalates to a person; the checker never treats an unstated
total as zero.

An intent may narrow permission but never widen it. An intent
ceiling below the mandate cap binds the agent to the lower amount.
An intent ceiling above the mandate cap is a widening attempt and
is denied, even when the proposed amount itself is small.
"""

from __future__ import annotations

from typing import Any, Optional, Sequence

from common.hashing import hash_inputs
from common.records import (
    OUTCOME_ALLOW,
    OUTCOME_ASK_A_PERSON,
    OUTCOME_DENY,
    AgentIdentity,
    DecisionRecord,
    Intent,
    Mandate,
    Objective,
    Ontology,
    Policy,
    ProposedAction,
    SessionContext,
    format_money,
    parse_timestamp,
)

CHECKER_VERSION = "1.0.0"


class _Findings:
    """Collects deny and ask-a-person findings in a fixed order."""

    def __init__(self) -> None:
        self.deny_codes: list[str] = []
        self.deny_reasons: list[str] = []
        self.ask_codes: list[str] = []
        self.ask_reasons: list[str] = []

    def deny(self, code: str, reason: str) -> None:
        self.deny_codes.append(code)
        self.deny_reasons.append(reason)

    def ask(self, code: str, reason: str) -> None:
        self.ask_codes.append(code)
        self.ask_reasons.append(reason)

    def outcome(self) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
        """Deny beats ask-a-person; ask-a-person beats allow."""
        if self.deny_codes:
            return (
                OUTCOME_DENY,
                tuple(self.deny_codes + self.ask_codes),
                tuple(self.deny_reasons + self.ask_reasons),
            )
        if self.ask_codes:
            return (
                OUTCOME_ASK_A_PERSON,
                tuple(self.ask_codes),
                tuple(self.ask_reasons),
            )
        return (
            OUTCOME_ALLOW,
            ("within_mandate",),
            (
                "The action is inside the mandate and every pinned "
                "input agrees.",
            ),
        )


def _pinned_inputs(
    identity: AgentIdentity,
    mandate: Mandate,
    lineage: Sequence[Mandate],
    action: ProposedAction,
    intent: Optional[Intent],
    objective: Optional[Objective],
    session_context: Optional[SessionContext],
    ontology: Optional[Ontology],
    policy: Policy,
) -> dict[str, Any]:
    """Build the exact input dictionary stored in the decision record."""
    return {
        "identity": identity.to_dict(),
        "mandate": mandate.to_dict(),
        "lineage": [ancestor.to_dict() for ancestor in lineage],
        "action": action.to_dict(),
        "intent": intent.to_dict() if intent is not None else None,
        "objective": (
            objective.to_dict() if objective is not None else None
        ),
        "session_context": (
            session_context.to_dict()
            if session_context is not None
            else None
        ),
        "ontology": ontology.to_dict() if ontology is not None else None,
        "policy": policy.to_dict(),
    }


def _input_versions(
    identity: AgentIdentity,
    mandate: Mandate,
    lineage: Sequence[Mandate],
    intent: Optional[Intent],
    objective: Optional[Objective],
    session_context: Optional[SessionContext],
    ontology: Optional[Ontology],
    policy: Policy,
) -> dict[str, Any]:
    return {
        "identity": identity.version,
        "mandate": mandate.version,
        "lineage": [ancestor.version for ancestor in lineage],
        "intent": intent.version if intent is not None else None,
        "objective": objective.version if objective is not None else None,
        "session_context": (
            session_context.version if session_context is not None else None
        ),
        "ontology": ontology.version if ontology is not None else None,
        "policy": policy.version,
        "checker": CHECKER_VERSION,
    }


def check_action(
    *,
    identity: AgentIdentity,
    mandate: Mandate,
    action: ProposedAction,
    policy: Policy,
    decision_id: str,
    decided_at: str,
    lineage: Sequence[Mandate] = (),
    intent: Optional[Intent] = None,
    objective: Optional[Objective] = None,
    session_context: Optional[SessionContext] = None,
    ontology: Optional[Ontology] = None,
) -> DecisionRecord:
    """Decide one proposed action from pinned inputs.

    ``lineage`` holds the mandate's ancestors from the root mandate
    down to the direct parent, not including ``mandate`` itself. A
    root mandate has an empty lineage.

    ``intent``, ``objective``, ``session_context``, and ``ontology``
    may be ``None`` to represent a missing input. Missing inputs
    escalate to a person; they are never treated as approval.

    Returns a ``DecisionRecord`` citing every input and version.
    """
    parse_timestamp(decided_at)  # fail early on a bad timestamp
    lineage = tuple(lineage)
    findings = _Findings()
    amount = format_money(action.amount_cents, action.currency)
    cap = format_money(mandate.max_amount_cents, mandate.currency)

    # Identity and mandate binding.
    if identity.status != "active":
        findings.deny(
            "identity_not_active",
            f"Agent identity {identity.agent_id} has status "
            f"{identity.status!r}; only an active identity may act.",
        )
    if mandate.agent_id != identity.agent_id:
        findings.deny(
            "mandate_agent_mismatch",
            f"Mandate {mandate.mandate_id} was issued to agent "
            f"{mandate.agent_id}, not to {identity.agent_id}.",
        )
    if mandate.principal_id != identity.principal_id:
        findings.deny(
            "mandate_principal_mismatch",
            f"Mandate {mandate.mandate_id} comes from principal "
            f"{mandate.principal_id}, but agent {identity.agent_id} "
            f"belongs to principal {identity.principal_id}.",
        )

    # Mandate validity at decision time.
    if mandate.is_revoked_at(decided_at):
        findings.deny(
            "mandate_revoked",
            f"Mandate {mandate.mandate_id} was revoked at "
            f"{mandate.revoked_at}; no new action may start under it.",
        )
    if parse_timestamp(decided_at) < parse_timestamp(mandate.valid_from):
        findings.deny(
            "mandate_not_yet_valid",
            f"Mandate {mandate.mandate_id} is not valid before "
            f"{mandate.valid_from}.",
        )
    if parse_timestamp(decided_at) > parse_timestamp(mandate.valid_until):
        findings.deny(
            "mandate_expired",
            f"Mandate {mandate.mandate_id} expired at "
            f"{mandate.valid_until}.",
        )

    # Lineage: the chain must connect, and every ancestor must
    # still grant authority. A revoked ancestor removes authority
    # from every mandate below it.
    expected_parent = lineage[-1].mandate_id if lineage else None
    if mandate.parent_mandate_id != expected_parent:
        findings.ask(
            "lineage_incomplete",
            f"Mandate {mandate.mandate_id} names parent "
            f"{mandate.parent_mandate_id!r}, but the pinned lineage "
            f"ends at {expected_parent!r}. The full chain of "
            "permission cannot be confirmed.",
        )
    for index, ancestor in enumerate(lineage):
        expected = lineage[index - 1].mandate_id if index else None
        if ancestor.parent_mandate_id != expected:
            findings.ask(
                "lineage_conflict",
                f"Ancestor mandate {ancestor.mandate_id} names parent "
                f"{ancestor.parent_mandate_id!r}; the pinned lineage "
                f"expects {expected!r}.",
            )
        if ancestor.is_revoked_at(decided_at):
            findings.deny(
                "ancestor_mandate_revoked",
                f"Ancestor mandate {ancestor.mandate_id} was revoked "
                f"at {ancestor.revoked_at}, so mandate "
                f"{mandate.mandate_id} no longer carries its authority.",
            )
        if not ancestor.is_valid_at(decided_at):
            findings.deny(
                "ancestor_mandate_not_valid",
                f"Ancestor mandate {ancestor.mandate_id} is not valid "
                f"at {decided_at}.",
            )
        if action.currency == ancestor.currency and (
            action.amount_cents > ancestor.max_amount_cents
        ):
            findings.deny(
                "over_ancestor_cap",
                f"Amount {amount} exceeds the "
                f"{format_money(ancestor.max_amount_cents, ancestor.currency)} "
                f"cap of ancestor mandate {ancestor.mandate_id}.",
            )
    if lineage and mandate.currency == lineage[-1].currency and (
        mandate.max_amount_cents > lineage[-1].max_amount_cents
    ):
        findings.deny(
            "mandate_exceeds_parent_cap",
            f"Mandate cap {cap} exceeds the parent mandate cap "
            f"{format_money(lineage[-1].max_amount_cents, lineage[-1].currency)}. "
            "Delegation may narrow permission, never widen it.",
        )

    # The proposed action against the mandate limits.
    if action.action_type not in mandate.allowed_actions:
        findings.deny(
            "action_not_allowed",
            f"Action type {action.action_type!r} is not in the "
            f"mandate's allowed actions "
            f"{list(mandate.allowed_actions)}.",
        )
    if action.currency != mandate.currency:
        findings.ask(
            "currency_mismatch",
            f"Action currency {action.currency} differs from mandate "
            f"currency {mandate.currency}; amounts cannot be compared "
            "without an exchange rate, so a person must decide.",
        )
    elif action.amount_cents > mandate.max_amount_cents:
        findings.deny(
            "over_mandate_cap",
            f"Amount {amount} exceeds the mandate cap of {cap}.",
        )
    elif (
        action.amount_cents * 10000
        >= mandate.max_amount_cents * policy.ask_threshold_basis_points
        and mandate.max_amount_cents > 0
    ):
        percent = policy.ask_threshold_basis_points // 100
        findings.ask(
            "near_mandate_limit",
            f"Amount {amount} is at or above {percent} percent of "
            f"the mandate cap of {cap}; a person must approve "
            "amounts this close to the limit.",
        )

    # Intent: one action, may narrow, never widen.
    if intent is None:
        findings.ask(
            "missing_intent",
            "No intent record was pinned for this action. The "
            "checker will not guess what the agent intends.",
        )
    else:
        if (
            intent.mandate_id != mandate.mandate_id
            or intent.action_id != action.action_id
            or intent.action_type != action.action_type
        ):
            findings.ask(
                "intent_mismatch",
                f"Intent {intent.intent_id} covers action "
                f"{intent.action_id} ({intent.action_type}) under "
                f"mandate {intent.mandate_id}, which does not match "
                f"the proposed action {action.action_id} "
                f"({action.action_type}) under mandate "
                f"{mandate.mandate_id}.",
            )
        if intent.action_type not in mandate.allowed_actions:
            findings.deny(
                "intent_widens_permission",
                f"Intent {intent.intent_id} states action type "
                f"{intent.action_type!r}, which the mandate does not "
                "allow. An intent may narrow permission, never widen it.",
            )
        if intent.amount_limit_cents is not None:
            if intent.amount_limit_cents > mandate.max_amount_cents:
                findings.deny(
                    "intent_widens_permission",
                    f"Intent {intent.intent_id} states a ceiling of "
                    f"{format_money(intent.amount_limit_cents, mandate.currency)}, "
                    f"above the mandate cap of {cap}. An intent may "
                    "narrow permission, never widen it.",
                )
            elif action.amount_cents > intent.amount_limit_cents:
                findings.deny(
                    "over_intent_limit",
                    f"Amount {amount} exceeds the intent ceiling of "
                    f"{format_money(intent.amount_limit_cents, mandate.currency)} "
                    "that the agent stated for itself.",
                )

    # Objective: standing mission plus current task goal.
    if objective is None:
        findings.ask(
            "missing_objective",
            "No objective record was pinned. The checker cannot "
            "confirm this action belongs to the work the principal "
            "asked for.",
        )
    elif objective.mandate_id != mandate.mandate_id:
        findings.ask(
            "objective_mismatch",
            f"Objective {objective.objective_id} belongs to mandate "
            f"{objective.mandate_id}, not mandate "
            f"{mandate.mandate_id}.",
        )

    # Session context snapshot.
    if session_context is None:
        findings.ask(
            "missing_session_context",
            "No session-context snapshot was pinned. The checker "
            "will not decide without recorded session state.",
        )
    else:
        if (
            session_context.agent_id != identity.agent_id
            or session_context.mandate_id != mandate.mandate_id
        ):
            findings.ask(
                "session_context_mismatch",
                f"Session {session_context.session_id} belongs to "
                f"agent {session_context.agent_id} under mandate "
                f"{session_context.mandate_id}, which does not match "
                f"agent {identity.agent_id} under mandate "
                f"{mandate.mandate_id}.",
            )
        if not session_context.authenticated:
            findings.deny(
                "session_not_authenticated",
                f"Session {session_context.session_id} was not "
                "authenticated.",
            )
        age_seconds = (
            parse_timestamp(decided_at)
            - parse_timestamp(session_context.captured_at)
        ).total_seconds()
        if age_seconds < 0:
            findings.ask(
                "session_context_from_future",
                f"Session snapshot was captured at "
                f"{session_context.captured_at}, after the decision "
                f"time {decided_at}.",
            )
        elif age_seconds > policy.max_session_context_age_seconds:
            findings.ask(
                "stale_session_context",
                f"Session snapshot is {int(age_seconds)} seconds old; "
                f"policy {policy.policy_id} version {policy.version} "
                f"allows at most "
                f"{policy.max_session_context_age_seconds} seconds.",
            )

    # Session total: the mandate may cap the whole session, not
    # only one action. Amounts already committed count against
    # that cap, so a small order can still be denied late in a
    # session. Only compare in the mandate currency.
    if (
        mandate.session_max_amount_cents is not None
        and action.currency == mandate.currency
    ):
        session_cap = mandate.session_max_amount_cents
        if session_context is None or session_context.spent_cents is None:
            findings.ask(
                "missing_session_spend",
                "Mandate "
                f"{mandate.mandate_id} caps the session total at "
                f"{format_money(session_cap, mandate.currency)}, but "
                "the pinned session snapshot does not state how "
                "much the agent has already committed in this "
                "session. The checker will not treat an unstated "
                "total as zero.",
            )
        elif session_context.spent_cents + action.amount_cents > session_cap:
            findings.deny(
                "over_session_cap",
                f"Amount {amount} plus "
                f"{format_money(session_context.spent_cents, mandate.currency)} "
                "already committed in this session exceeds the "
                "session cap of "
                f"{format_money(session_cap, mandate.currency)} "
                f"in mandate {mandate.mandate_id}.",
            )
        elif (
            session_cap > 0
            and (session_context.spent_cents + action.amount_cents)
            * 10000
            >= session_cap * policy.ask_threshold_basis_points
        ):
            percent = policy.ask_threshold_basis_points // 100
            findings.ask(
                "near_session_limit",
                f"Amount {amount} brings the session total to "
                f"{format_money(session_context.spent_cents + action.amount_cents, mandate.currency)}, "
                f"at or above {percent} percent of the session "
                f"cap of {format_money(session_cap, mandate.currency)}; "
                "a person must approve amounts this close to the "
                "session limit.",
            )

    # Ontology version agreement.
    if ontology is None:
        findings.ask(
            "missing_ontology",
            "No domain ontology was pinned. The checker cannot "
            "confirm which definitions the action terms carry.",
        )
    else:
        if ontology.version != policy.expected_ontology_version:
            findings.ask(
                "ontology_version_conflict",
                f"Pinned ontology version {ontology.version!r} "
                f"differs from version "
                f"{policy.expected_ontology_version!r} that policy "
                f"{policy.policy_id} version {policy.version} expects. "
                "A person must confirm which definitions apply.",
            )
        if (
            objective is not None
            and objective.ontology_version != ontology.version
        ):
            findings.ask(
                "objective_ontology_conflict",
                f"Objective {objective.objective_id} was written "
                f"against ontology version "
                f"{objective.ontology_version!r}, but the pinned "
                f"ontology is version {ontology.version!r}.",
            )

    outcome, reason_codes, reasons = findings.outcome()
    pinned = _pinned_inputs(
        identity,
        mandate,
        lineage,
        action,
        intent,
        objective,
        session_context,
        ontology,
        policy,
    )
    return DecisionRecord(
        decision_id=decision_id,
        outcome=outcome,
        reason_codes=reason_codes,
        reasons=reasons,
        decided_at=decided_at,
        checker_version=CHECKER_VERSION,
        input_hashes=hash_inputs(pinned),
        input_versions=_input_versions(
            identity,
            mandate,
            lineage,
            intent,
            objective,
            session_context,
            ontology,
            policy,
        ),
        pinned_inputs=pinned,
    )


def replay_decision(record: DecisionRecord) -> DecisionRecord:
    """Re-run the checker on the inputs pinned in ``record``.

    The replay uses the same decision id and decision time, so a
    faithful record reproduces the original decision exactly.
    """
    pinned = record.pinned_inputs
    return check_action(
        identity=AgentIdentity.from_dict(pinned["identity"]),
        mandate=Mandate.from_dict(pinned["mandate"]),
        lineage=tuple(
            Mandate.from_dict(item) for item in pinned.get("lineage", [])
        ),
        action=ProposedAction.from_dict(pinned["action"]),
        intent=(
            Intent.from_dict(pinned["intent"])
            if pinned.get("intent") is not None
            else None
        ),
        objective=(
            Objective.from_dict(pinned["objective"])
            if pinned.get("objective") is not None
            else None
        ),
        session_context=(
            SessionContext.from_dict(pinned["session_context"])
            if pinned.get("session_context") is not None
            else None
        ),
        ontology=(
            Ontology.from_dict(pinned["ontology"])
            if pinned.get("ontology") is not None
            else None
        ),
        policy=Policy.from_dict(pinned["policy"]),
        decision_id=record.decision_id,
        decided_at=record.decided_at,
    )


def decision_matches_replay(record: DecisionRecord) -> bool:
    """Return True when replay reproduces outcome, reasons, and hashes."""
    replayed = replay_decision(record)
    return (
        replayed.outcome == record.outcome
        and replayed.reason_codes == record.reason_codes
        and replayed.reasons == record.reasons
        and replayed.input_hashes == record.input_hashes
    )
