"""Shared records for the Agent Identity book code.

Every record is a frozen dataclass. A record states who or what it
describes, carries a version where versions matter, and can be turned
into a plain dictionary with ``to_dict()`` and rebuilt with
``from_dict()``. The dictionary form is what gets hashed, signed, and
stored in evidence bundles, so the same record always produces the
same dictionary.

Conventions used in every chapter:

- Money is an integer number of cents. ``2500000`` means $25,000.00.
  Integers avoid rounding differences between runs.
- Timestamps are ISO 8601 strings with a time zone, for example
  ``"2026-12-19T12:00:00Z"``. Code in this repository never reads the
  clock. Callers pass timestamps in, so every run is repeatable.
- Identifiers are plain strings chosen by the caller.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

# The three outcomes a checker decision can have. They are plain
# strings so they read clearly in JSON evidence bundles.
OUTCOME_ALLOW = "allow"
OUTCOME_DENY = "deny"
OUTCOME_ASK_A_PERSON = "ask_a_person"
ALL_OUTCOMES = (OUTCOME_ALLOW, OUTCOME_DENY, OUTCOME_ASK_A_PERSON)

# What happens to work that is already running when a mandate is
# revoked. The mandate states the choice in advance; nobody invents
# it at revocation time.
DISPOSITION_ABORT = "abort"
DISPOSITION_COMPLETE = "complete"
DISPOSITION_COMPENSATE = "compensate"
ALL_DISPOSITIONS = (
    DISPOSITION_ABORT,
    DISPOSITION_COMPLETE,
    DISPOSITION_COMPENSATE,
)

# The states an agent identity passes through (Chapter 2). Only an
# active identity may act. Revoked and retired identities keep their
# records for evidence, but neither state can return to active, and
# a retired identifier is never reused.
STATE_CREATED = "created"
STATE_APPROVED = "approved"
STATE_ACTIVE = "active"
STATE_SUSPENDED = "suspended"
STATE_REVOKED = "revoked"
STATE_RETIRED = "retired"
ALL_AGENT_STATES = (
    STATE_CREATED,
    STATE_APPROVED,
    STATE_ACTIVE,
    STATE_SUSPENDED,
    STATE_REVOKED,
    STATE_RETIRED,
)

# The standing of a person record (principal, sponsor, operator).
# "left" means the person has left the organisation or the team;
# "retired" means the record itself has been closed.
PERSON_ACTIVE = "active"
PERSON_LEFT = "left"
PERSON_RETIRED = "retired"
ALL_PERSON_STATUSES = (PERSON_ACTIVE, PERSON_LEFT, PERSON_RETIRED)


def parse_timestamp(value: str) -> datetime:
    """Parse an ISO 8601 timestamp that carries a time zone.

    Raises ``ValueError`` for text that is not a timestamp, or for a
    timestamp with no time zone, because a time with no zone cannot
    be compared safely with other times.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp must be a non-empty string")
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as error:
        raise ValueError(f"not an ISO 8601 timestamp: {value!r}") from error
    if parsed.tzinfo is None:
        raise ValueError(f"timestamp has no time zone: {value!r}")
    return parsed.astimezone(timezone.utc)


def format_money(amount_cents: int, currency: str = "USD") -> str:
    """Format integer cents as a plain money string.

    ``format_money(6140000)`` returns ``"$61,400.00"``. Currencies
    other than USD are printed as a code followed by the amount, for
    example ``"EUR 1,234.56"``.
    """
    sign = "-" if amount_cents < 0 else ""
    whole, cents = divmod(abs(amount_cents), 100)
    amount = f"{whole:,}.{cents:02d}"
    if currency == "USD":
        return f"{sign}${amount}"
    return f"{sign}{currency} {amount}"


def _require_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")


def _require_non_negative_cents(name: str, value: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer number of cents")
    if value < 0:
        raise ValueError(f"{name} must not be negative")


def _require_currency(value: str) -> None:
    if (
        not isinstance(value, str)
        or len(value) != 3
        or not value.isalpha()
        or value != value.upper()
    ):
        raise ValueError("currency must be a three-letter upper-case code")


@dataclass(frozen=True)
class Principal:
    """A person or organisation that can give an agent permission.

    This is layer L0 of the Principal-to-Payment Identity Stack in
    Chapter 1: every chain of permission starts at a principal.
    """

    principal_id: str
    display_name: str
    kind: str  # "person" or "organization"
    status: str = PERSON_ACTIVE
    version: int = 1

    def __post_init__(self) -> None:
        _require_text("principal_id", self.principal_id)
        _require_text("display_name", self.display_name)
        if self.kind not in ("person", "organization"):
            raise ValueError('kind must be "person" or "organization"')
        if self.status not in ALL_PERSON_STATUSES:
            raise ValueError(
                "status must be one of " + ", ".join(ALL_PERSON_STATUSES)
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "principal_id": self.principal_id,
            "display_name": self.display_name,
            "kind": self.kind,
            "status": self.status,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Principal":
        return cls(
            principal_id=data["principal_id"],
            display_name=data["display_name"],
            kind=data["kind"],
            status=data.get("status", PERSON_ACTIVE),
            version=data.get("version", 1),
        )


@dataclass(frozen=True)
class AgentIdentity:
    """The identity record for one agent.

    ``status`` is one of the Chapter 2 lifecycle states: created,
    approved, active, suspended, revoked, or retired. Only an
    active identity can act under a mandate.
    """

    agent_id: str
    display_name: str
    principal_id: str
    status: str = "active"
    version: int = 1

    def __post_init__(self) -> None:
        _require_text("agent_id", self.agent_id)
        _require_text("display_name", self.display_name)
        _require_text("principal_id", self.principal_id)
        if self.status not in ALL_AGENT_STATES:
            raise ValueError(
                "status must be one of " + ", ".join(ALL_AGENT_STATES)
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "display_name": self.display_name,
            "principal_id": self.principal_id,
            "status": self.status,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentIdentity":
        return cls(
            agent_id=data["agent_id"],
            display_name=data["display_name"],
            principal_id=data["principal_id"],
            status=data.get("status", "active"),
            version=data.get("version", 1),
        )



@dataclass(frozen=True)
class Sponsor:
    """The person answerable for one agent's purpose (Chapter 2).

    The sponsor asked for the agent, owns its stated purpose, and
    approves it before it becomes active. When the sponsor leaves
    and nobody takes over, the agent is an orphan: it still runs,
    but no named person answers for it.
    """

    sponsor_id: str
    display_name: str
    team: str
    status: str = PERSON_ACTIVE
    version: int = 1

    def __post_init__(self) -> None:
        _require_text("sponsor_id", self.sponsor_id)
        _require_text("display_name", self.display_name)
        _require_text("team", self.team)
        if self.status not in ALL_PERSON_STATUSES:
            raise ValueError(
                "status must be one of " + ", ".join(ALL_PERSON_STATUSES)
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "sponsor_id": self.sponsor_id,
            "display_name": self.display_name,
            "team": self.team,
            "status": self.status,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Sponsor":
        return cls(
            sponsor_id=data["sponsor_id"],
            display_name=data["display_name"],
            team=data["team"],
            status=data.get("status", PERSON_ACTIVE),
            version=data.get("version", 1),
        )


@dataclass(frozen=True)
class Operator:
    """The person or team that runs one agent (Chapter 2).

    The operator starts, suspends, and retires the agent and owns
    revocation delivery. The operator is not the sponsor: the
    sponsor owns the purpose, the operator owns the running.
    """

    operator_id: str
    display_name: str
    team: str
    status: str = PERSON_ACTIVE
    version: int = 1

    def __post_init__(self) -> None:
        _require_text("operator_id", self.operator_id)
        _require_text("display_name", self.display_name)
        _require_text("team", self.team)
        if self.status not in ALL_PERSON_STATUSES:
            raise ValueError(
                "status must be one of " + ", ".join(ALL_PERSON_STATUSES)
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "operator_id": self.operator_id,
            "display_name": self.display_name,
            "team": self.team,
            "status": self.status,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Operator":
        return cls(
            operator_id=data["operator_id"],
            display_name=data["display_name"],
            team=data["team"],
            status=data.get("status", PERSON_ACTIVE),
            version=data.get("version", 1),
        )


@dataclass(frozen=True)
class Mandate:
    """Permission from a principal for one agent to act, with limits.

    A mandate names the actions the agent may take, the largest
    amount it may commit in one action (``max_amount_cents``), the
    largest total it may commit across one session
    (``session_max_amount_cents``, ``None`` when the mandate states
    no session total), and the period in which the permission is
    valid. A mandate can have
    a parent mandate (``parent_mandate_id``) when permission was
    delegated in steps; the chain of parents is the mandate lineage.

    ``in_flight_disposition`` states in advance what happens to work
    already running if this mandate is revoked: ``"abort"`` stops
    the work, ``"complete"`` lets the running work finish without
    starting anything new, and ``"compensate"`` undoes or pays for
    the effects of work that cannot simply stop.

    ``revoked_at`` and ``revocation_reason`` stay ``None`` until the
    mandate is revoked.
    """

    mandate_id: str
    principal_id: str
    agent_id: str
    allowed_actions: tuple[str, ...]
    max_amount_cents: int
    valid_from: str
    valid_until: str
    session_max_amount_cents: Optional[int] = None
    currency: str = "USD"
    parent_mandate_id: Optional[str] = None
    in_flight_disposition: str = DISPOSITION_ABORT
    version: int = 1
    revoked_at: Optional[str] = None
    revocation_reason: Optional[str] = None

    def __post_init__(self) -> None:
        _require_text("mandate_id", self.mandate_id)
        _require_text("principal_id", self.principal_id)
        _require_text("agent_id", self.agent_id)
        actions = tuple(self.allowed_actions)
        if not actions or any(
            not isinstance(action, str) or not action.strip()
            for action in actions
        ):
            raise ValueError(
                "allowed_actions must name at least one action"
            )
        object.__setattr__(self, "allowed_actions", actions)
        _require_non_negative_cents(
            "max_amount_cents", self.max_amount_cents
        )
        if self.session_max_amount_cents is not None:
            _require_non_negative_cents(
                "session_max_amount_cents",
                self.session_max_amount_cents,
            )
        _require_currency(self.currency)
        if parse_timestamp(self.valid_from) > parse_timestamp(
            self.valid_until
        ):
            raise ValueError("valid_from must not be after valid_until")
        if self.in_flight_disposition not in ALL_DISPOSITIONS:
            raise ValueError(
                "in_flight_disposition must be one of "
                + ", ".join(ALL_DISPOSITIONS)
            )
        if self.revoked_at is not None:
            parse_timestamp(self.revoked_at)

    def is_revoked_at(self, at_time: str) -> bool:
        """Return True when revocation had taken effect by ``at_time``."""
        if self.revoked_at is None:
            return False
        return parse_timestamp(self.revoked_at) <= parse_timestamp(at_time)

    def is_valid_at(self, at_time: str) -> bool:
        """Return True when ``at_time`` is inside the validity period.

        Both ends of the period are included.
        """
        moment = parse_timestamp(at_time)
        return (
            parse_timestamp(self.valid_from)
            <= moment
            <= parse_timestamp(self.valid_until)
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "mandate_id": self.mandate_id,
            "principal_id": self.principal_id,
            "agent_id": self.agent_id,
            "allowed_actions": list(self.allowed_actions),
            "max_amount_cents": self.max_amount_cents,
            "session_max_amount_cents": self.session_max_amount_cents,
            "currency": self.currency,
            "valid_from": self.valid_from,
            "valid_until": self.valid_until,
            "parent_mandate_id": self.parent_mandate_id,
            "in_flight_disposition": self.in_flight_disposition,
            "version": self.version,
            "revoked_at": self.revoked_at,
            "revocation_reason": self.revocation_reason,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Mandate":
        return cls(
            mandate_id=data["mandate_id"],
            principal_id=data["principal_id"],
            agent_id=data["agent_id"],
            allowed_actions=tuple(data["allowed_actions"]),
            max_amount_cents=data["max_amount_cents"],
            session_max_amount_cents=data.get(
                "session_max_amount_cents"
            ),
            currency=data.get("currency", "USD"),
            valid_from=data["valid_from"],
            valid_until=data["valid_until"],
            parent_mandate_id=data.get("parent_mandate_id"),
            in_flight_disposition=data.get(
                "in_flight_disposition", DISPOSITION_ABORT
            ),
            version=data.get("version", 1),
            revoked_at=data.get("revoked_at"),
            revocation_reason=data.get("revocation_reason"),
        )


@dataclass(frozen=True)
class ProposedAction:
    """One action an agent proposes to take.

    The model proposes; the checker decides. This record is the
    proposal, stated exactly enough to check: what kind of action,
    how much money it commits, in which currency, and with whom.
    """

    action_id: str
    action_type: str
    amount_cents: int
    currency: str = "USD"
    counterparty_id: str = ""
    description: str = ""

    def __post_init__(self) -> None:
        _require_text("action_id", self.action_id)
        _require_text("action_type", self.action_type)
        _require_non_negative_cents("amount_cents", self.amount_cents)
        _require_currency(self.currency)

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "action_type": self.action_type,
            "amount_cents": self.amount_cents,
            "currency": self.currency,
            "counterparty_id": self.counterparty_id,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProposedAction":
        return cls(
            action_id=data["action_id"],
            action_type=data["action_type"],
            amount_cents=data["amount_cents"],
            currency=data.get("currency", "USD"),
            counterparty_id=data.get("counterparty_id", ""),
            description=data.get("description", ""),
        )


@dataclass(frozen=True)
class Intent:
    """A signed statement of intent for one proposed action.

    The intent record covers exactly one action under one mandate.
    ``amount_limit_cents`` is an optional ceiling the agent states
    for itself. An intent may narrow the permission in the mandate
    (a lower ceiling), but it may never widen it (a higher ceiling
    than the mandate allows). The checker denies a widening intent.
    """

    intent_id: str
    mandate_id: str
    action_id: str
    action_type: str
    purpose: str
    amount_limit_cents: Optional[int] = None
    version: int = 1

    def __post_init__(self) -> None:
        _require_text("intent_id", self.intent_id)
        _require_text("mandate_id", self.mandate_id)
        _require_text("action_id", self.action_id)
        _require_text("action_type", self.action_type)
        _require_text("purpose", self.purpose)
        if self.amount_limit_cents is not None:
            _require_non_negative_cents(
                "amount_limit_cents", self.amount_limit_cents
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent_id": self.intent_id,
            "mandate_id": self.mandate_id,
            "action_id": self.action_id,
            "action_type": self.action_type,
            "purpose": self.purpose,
            "amount_limit_cents": self.amount_limit_cents,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Intent":
        return cls(
            intent_id=data["intent_id"],
            mandate_id=data["mandate_id"],
            action_id=data["action_id"],
            action_type=data["action_type"],
            purpose=data["purpose"],
            amount_limit_cents=data.get("amount_limit_cents"),
            version=data.get("version", 1),
        )


@dataclass(frozen=True)
class Objective:
    """The standing objective behind a mandate.

    ``mission`` is the standing objective: what the agent is for.
    ``task_goal`` is the goal of the current task. Keeping both in
    one signed record lets the checker confirm that a proposed
    action belongs to the work the principal actually asked for.
    ``ontology_version`` records which version of the domain
    definitions the objective was written against.
    """

    objective_id: str
    mandate_id: str
    mission: str
    task_goal: str
    ontology_version: str
    version: int = 1

    def __post_init__(self) -> None:
        _require_text("objective_id", self.objective_id)
        _require_text("mandate_id", self.mandate_id)
        _require_text("mission", self.mission)
        _require_text("task_goal", self.task_goal)
        _require_text("ontology_version", self.ontology_version)

    def to_dict(self) -> dict[str, Any]:
        return {
            "objective_id": self.objective_id,
            "mandate_id": self.mandate_id,
            "mission": self.mission,
            "task_goal": self.task_goal,
            "ontology_version": self.ontology_version,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Objective":
        return cls(
            objective_id=data["objective_id"],
            mandate_id=data["mandate_id"],
            mission=data["mission"],
            task_goal=data["task_goal"],
            ontology_version=data["ontology_version"],
            version=data.get("version", 1),
        )


@dataclass(frozen=True)
class SessionContext:
    """A snapshot of the session in which an action is proposed.

    The snapshot states which agent and mandate the session belongs
    to, when it was captured, and whether the session was
    authenticated, and how much the agent has already committed in
    this session (``spent_cents``: completed actions plus sent
    actions not yet accepted, in the mandate currency).
    ``spent_cents`` is ``None`` when the snapshot does not state a
    total; the checker then refuses to guess a session total.
    The checker also refuses to guess when the snapshot is
    missing, belongs to a different agent or mandate, or is too
    old under the policy.
    """

    session_id: str
    agent_id: str
    mandate_id: str
    captured_at: str
    authenticated: bool = True
    spent_cents: Optional[int] = None
    version: int = 1

    def __post_init__(self) -> None:
        _require_text("session_id", self.session_id)
        _require_text("agent_id", self.agent_id)
        _require_text("mandate_id", self.mandate_id)
        parse_timestamp(self.captured_at)
        if self.spent_cents is not None:
            _require_non_negative_cents("spent_cents", self.spent_cents)

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "agent_id": self.agent_id,
            "mandate_id": self.mandate_id,
            "captured_at": self.captured_at,
            "authenticated": self.authenticated,
            "spent_cents": self.spent_cents,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SessionContext":
        return cls(
            session_id=data["session_id"],
            agent_id=data["agent_id"],
            mandate_id=data["mandate_id"],
            captured_at=data["captured_at"],
            authenticated=data.get("authenticated", True),
            spent_cents=data.get("spent_cents"),
            version=data.get("version", 1),
        )


@dataclass(frozen=True)
class Ontology:
    """Versioned definitions for one domain.

    The ontology fixes what words such as ``purchase_order`` mean in
    a domain. Its ``version`` is a string chosen by the domain
    owner, for example ``"procurement-ontology-2026.12"``. When the
    pinned ontology version and the version the policy expects
    disagree, the checker escalates instead of guessing which
    definitions apply.
    """

    ontology_id: str
    version: str
    terms: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _require_text("ontology_id", self.ontology_id)
        _require_text("version", self.version)
        object.__setattr__(self, "terms", tuple(self.terms))

    def to_dict(self) -> dict[str, Any]:
        return {
            "ontology_id": self.ontology_id,
            "version": self.version,
            "terms": list(self.terms),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Ontology":
        return cls(
            ontology_id=data["ontology_id"],
            version=data["version"],
            terms=tuple(data.get("terms", ())),
        )


@dataclass(frozen=True)
class Policy:
    """The rules a checker applies, pinned to a version.

    ``expected_ontology_version`` is the ontology version this
    policy was written against. ``ask_threshold_basis_points`` sets
    the near-limit line: at or above this share of the mandate cap
    (9000 basis points is 90 percent), the checker asks a person
    instead of allowing the action on its own.
    ``max_session_context_age_seconds`` sets how old a session
    snapshot may be before the checker asks for a fresh one.
    """

    policy_id: str
    version: str
    expected_ontology_version: str
    ask_threshold_basis_points: int = 9000
    max_session_context_age_seconds: int = 3600

    def __post_init__(self) -> None:
        _require_text("policy_id", self.policy_id)
        _require_text("version", self.version)
        _require_text(
            "expected_ontology_version", self.expected_ontology_version
        )
        if not 0 <= self.ask_threshold_basis_points <= 10000:
            raise ValueError(
                "ask_threshold_basis_points must be between 0 and 10000"
            )
        if self.max_session_context_age_seconds < 0:
            raise ValueError(
                "max_session_context_age_seconds must not be negative"
            )

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "version": self.version,
            "expected_ontology_version": self.expected_ontology_version,
            "ask_threshold_basis_points": self.ask_threshold_basis_points,
            "max_session_context_age_seconds": (
                self.max_session_context_age_seconds
            ),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Policy":
        return cls(
            policy_id=data["policy_id"],
            version=data["version"],
            expected_ontology_version=data["expected_ontology_version"],
            ask_threshold_basis_points=data.get(
                "ask_threshold_basis_points", 9000
            ),
            max_session_context_age_seconds=data.get(
                "max_session_context_age_seconds", 3600
            ),
        )


@dataclass(frozen=True)
class DecisionRecord:
    """The record of one checker decision, kept for replay.

    The record cites every pinned input twice: once by hash
    (``input_hashes``) and once in full (``pinned_inputs``), with
    the version of each input in ``input_versions``. Anyone holding
    the record can re-run the checker on the pinned inputs and
    confirm that the same outcome and the same reasons come out.
    ``outcome`` is ``"allow"``, ``"deny"``, or ``"ask_a_person"``.
    ``reason_codes`` are stable machine-readable codes;
    ``reasons`` are the same findings in plain language.
    """

    decision_id: str
    outcome: str
    reason_codes: tuple[str, ...]
    reasons: tuple[str, ...]
    decided_at: str
    checker_version: str
    input_hashes: dict[str, str] = field(default_factory=dict)
    input_versions: dict[str, Any] = field(default_factory=dict)
    pinned_inputs: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _require_text("decision_id", self.decision_id)
        if self.outcome not in ALL_OUTCOMES:
            raise ValueError(
                "outcome must be one of " + ", ".join(ALL_OUTCOMES)
            )
        parse_timestamp(self.decided_at)
        _require_text("checker_version", self.checker_version)
        object.__setattr__(self, "reason_codes", tuple(self.reason_codes))
        object.__setattr__(self, "reasons", tuple(self.reasons))
        object.__setattr__(
            self, "input_hashes", copy.deepcopy(dict(self.input_hashes))
        )
        object.__setattr__(
            self, "input_versions", copy.deepcopy(dict(self.input_versions))
        )
        object.__setattr__(
            self, "pinned_inputs", copy.deepcopy(dict(self.pinned_inputs))
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "outcome": self.outcome,
            "reason_codes": list(self.reason_codes),
            "reasons": list(self.reasons),
            "decided_at": self.decided_at,
            "checker_version": self.checker_version,
            "input_hashes": copy.deepcopy(self.input_hashes),
            "input_versions": copy.deepcopy(self.input_versions),
            "pinned_inputs": copy.deepcopy(self.pinned_inputs),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DecisionRecord":
        return cls(
            decision_id=data["decision_id"],
            outcome=data["outcome"],
            reason_codes=tuple(data.get("reason_codes", ())),
            reasons=tuple(data.get("reasons", ())),
            decided_at=data["decided_at"],
            checker_version=data["checker_version"],
            input_hashes=data.get("input_hashes", {}),
            input_versions=data.get("input_versions", {}),
            pinned_inputs=data.get("pinned_inputs", {}),
        )
