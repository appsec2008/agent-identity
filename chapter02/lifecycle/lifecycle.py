"""Lifecycle transitions, retirement, and successor inheritance.

This module implements the Chapter 2 state machine. An agent
identity passes through created, approved, active, suspended,
revoked, and retired. Each move names who may trigger it, as
Table 2.2 of the chapter states: the sponsor approves after
security checks, the operator activates, the sponsor, a security
officer, or the operator may suspend, and the revocation owner,
sponsor, or a security officer may revoke. The principal decides
retirement and the operator executes it after finance confirms
open work is closed. Every move produces a new
version of the registration record with the actor and time kept,
so the trace answers who moved the agent, when, and why.

Three rules carry the chapter's argument:

- Only an active agent may act. Created, approved, suspended,
  revoked, and retired agents are all denied, and the Chapter 1
  checker sees the same state through ``to_agent_identity``.
- Revoked and retired are one-way. A revoked agent cannot return
  to active, and a retired identifier is never reused; the
  registry rejects the reuse at registration.
- A successor inherits records, never live authority. The new
  agent takes over the predecessor's evidence and history record
  identifiers, starts in the created state, and needs its own
  approval, activation, and mandate. Nothing the predecessor could
  do, the successor can do until people grant it again.

Retirement also requires two confirmations stated out loud: the
agent's credentials are destroyed and its mandates are terminated.
The record keeps both times, so a later reader can check that
retirement ended the authority and not only the name.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Optional

_HERE = Path(__file__).resolve().parent
for _path in (_HERE.parents[1], _HERE.parent / "agent-registration"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from registry import (  # noqa: E402
    AgentRegistration,
    IdentityRegistry,
    RegistrationDecision,
)

from common.records import (  # noqa: E402
    STATE_ACTIVE,
    STATE_APPROVED,
    STATE_CREATED,
    STATE_RETIRED,
    STATE_REVOKED,
    STATE_SUSPENDED,
    parse_timestamp,
)

# Who may trigger each move, by role. The actor must also be the
# person named in the record for that role; holding the role title
# somewhere else in the company is not enough.
ALLOWED_TRANSITIONS: dict[str, dict[str, tuple[str, ...]]] = {
    STATE_CREATED: {
        STATE_APPROVED: ("sponsor",),
        STATE_REVOKED: (
            "revocation_owner", "sponsor", "security_officer",
        ),
        STATE_RETIRED: ("principal", "operator"),
    },
    STATE_APPROVED: {
        STATE_ACTIVE: ("operator",),
        STATE_REVOKED: (
            "revocation_owner", "sponsor", "security_officer",
        ),
        STATE_RETIRED: ("principal", "operator"),
    },
    STATE_ACTIVE: {
        STATE_SUSPENDED: (
            "sponsor", "security_officer", "operator",
        ),
        STATE_REVOKED: (
            "revocation_owner", "sponsor", "security_officer",
        ),
        STATE_RETIRED: ("principal", "operator"),
    },
    STATE_SUSPENDED: {
        STATE_ACTIVE: ("sponsor",),
        STATE_REVOKED: (
            "revocation_owner", "sponsor", "security_officer",
        ),
        STATE_RETIRED: ("principal", "operator"),
    },
    STATE_REVOKED: {
        STATE_RETIRED: ("principal", "operator"),
    },
    STATE_RETIRED: {},
}

REASON_TRANSITIONED = "transition_recorded"
REASON_ILLEGAL_TRANSITION = "illegal_transition"
REASON_WRONG_ACTOR = "actor_not_authorised_for_transition"
REASON_UNKNOWN_AGENT = "unknown_agent"
REASON_SECURITY_CHECKS_MISSING = "security_checks_not_confirmed"
REASON_RETIREMENT_INCOMPLETE = "retirement_confirmations_missing"
REASON_PREDECESSOR_STILL_ACTIVE = "predecessor_still_active"


@dataclass(frozen=True)
class TransitionDecision:
    """The outcome of one attempted lifecycle move."""

    accepted: bool
    reason_code: str
    reason: str
    record: Optional[AgentRegistration] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "reason_code": self.reason_code,
            "reason": self.reason,
            "record": self.record.to_dict() if self.record else None,
        }


def _role_holder(record: AgentRegistration, role: str) -> str:
    """The identifier of the person named for one role."""
    return {
        "principal": record.principal_id,
        "sponsor": record.sponsor_id,
        "operator": record.operator_id,
        "revocation_owner": record.revocation_owner_id,
        "security_officer": record.security_officer_id,
    }[role]


def can_act(record: AgentRegistration) -> bool:
    """Return True only when the agent is active.

    Registration, approval, suspension, revocation, and retirement
    all leave the agent unable to act. Authority to act exists in
    exactly one state, and even then only under a mandate, which
    the Chapter 1 checker decides.
    """
    return record.state == STATE_ACTIVE


def transition(
    registry: IdentityRegistry,
    agent_id: str,
    to_state: str,
    *,
    actor_id: str,
    actor_role: str,
    at_time: str,
    reason: str,
    credentials_destroyed: bool = False,
    mandates_terminated: bool = False,
    security_checks_passed: bool = False,
    principal_decision_confirmed: bool = False,
    finance_confirmed_open_work_closed: bool = False,
) -> TransitionDecision:
    """Move one agent to a new lifecycle state, or reject the move.

    The move must exist in the state machine, and the actor must
    be the person the record names for an authorised role: the
    sponsor approves, the operator activates, a suspended agent
    returns only when its sponsor says so. Approval requires
    ``security_checks_passed`` to be confirmed. Retirement
    additionally requires the principal's decision, finance
    confirmation that open work is closed,
    ``credentials_destroyed``, and ``mandates_terminated`` to be
    confirmed, and the last two times are written into the record.
    A successor cannot become active while its predecessor is
    still active, so two live identities never hold the same work.
    """
    parse_timestamp(at_time)
    record = registry.agent(agent_id)
    if record is None:
        return TransitionDecision(
            accepted=False,
            reason_code=REASON_UNKNOWN_AGENT,
            reason=f"No agent record {agent_id!r} exists.",
        )
    roles = ALLOWED_TRANSITIONS.get(record.state, {}).get(to_state)
    if roles is None:
        return TransitionDecision(
            accepted=False,
            reason_code=REASON_ILLEGAL_TRANSITION,
            reason=(
                f"An agent in the {record.state} state cannot move "
                f"to {to_state}. "
                + _illegal_hint(record.state, to_state)
            ),
            record=record,
        )
    if actor_role not in roles or (
        _role_holder(record, actor_role) != actor_id
    ):
        return TransitionDecision(
            accepted=False,
            reason_code=REASON_WRONG_ACTOR,
            reason=(
                f"Moving {agent_id} from {record.state} to "
                f"{to_state} is for the "
                + " or ".join(roles)
                + f" named in the record, not for {actor_id!r} "
                f"acting as {actor_role}."
            ),
            record=record,
        )
    if to_state == STATE_APPROVED and not security_checks_passed:
        return TransitionDecision(
            accepted=False,
            reason_code=REASON_SECURITY_CHECKS_MISSING,
            reason=(
                "The sponsor approves only after security checks. "
                "Confirm the checks passed, then approve."
            ),
            record=record,
        )
    if to_state == STATE_RETIRED and not (
        principal_decision_confirmed
        and finance_confirmed_open_work_closed
        and credentials_destroyed
        and mandates_terminated
    ):
        missing = []
        if not principal_decision_confirmed:
            missing.append("the principal's retirement decision")
        if not finance_confirmed_open_work_closed:
            missing.append(
                "finance confirmation that open work is closed"
            )
        if not credentials_destroyed:
            missing.append("credentials destroyed")
        if not mandates_terminated:
            missing.append("mandates terminated")
        return TransitionDecision(
            accepted=False,
            reason_code=REASON_RETIREMENT_INCOMPLETE,
            reason=(
                "Retirement is not confirmed: "
                + " and ".join(missing)
                + " must be stated before the record closes, so "
                "retirement ends the authority and not only the "
                "name."
            ),
            record=record,
        )
    if (
        to_state == STATE_ACTIVE
        and record.predecessor_agent_id is not None
    ):
        predecessor = registry.agent(record.predecessor_agent_id)
        if predecessor is not None and predecessor.state in (
            STATE_ACTIVE,
            STATE_SUSPENDED,
        ):
            return TransitionDecision(
                accepted=False,
                reason_code=REASON_PREDECESSOR_STILL_ACTIVE,
                reason=(
                    f"Predecessor {predecessor.agent_id} is still "
                    f"{predecessor.state}. The successor cannot "
                    "become active while the predecessor holds "
                    "the work; retire or revoke the predecessor "
                    "first."
                ),
                record=record,
            )
    updated = replace(
        record,
        state=to_state,
        version=record.version + 1,
        credentials_destroyed_at=(
            at_time
            if to_state == STATE_RETIRED
            else record.credentials_destroyed_at
        ),
        mandates_terminated_at=(
            at_time
            if to_state == STATE_RETIRED
            else record.mandates_terminated_at
        ),
    )
    stored = registry.record_change(
        updated,
        change=f"{record.state}_to_{to_state}",
        actor_id=actor_id,
        actor_role=actor_role,
        at_time=at_time,
        detail=(
            f"{actor_role} {actor_id} moved the agent from "
            f"{record.state} to {to_state}: {reason}"
        ),
    )
    return TransitionDecision(
        accepted=True,
        reason_code=REASON_TRANSITIONED,
        reason=(
            f"Agent {agent_id} moved from {record.state} to "
            f"{to_state} (record version {stored.version}). "
            + (
                "The agent may now act under a mandate."
                if to_state == STATE_ACTIVE
                else "The agent may not act in this state."
            )
        ),
        record=stored,
    )


def _illegal_hint(from_state: str, to_state: str) -> str:
    """One plain sentence explaining a refused move."""
    if from_state == STATE_RETIRED:
        return (
            "Retired is final. A returning agent registers under "
            "a fresh identifier as a successor."
        )
    if from_state == STATE_REVOKED and to_state == STATE_ACTIVE:
        return (
            "Revocation is one-way. Continuation needs a new "
            "agent identity and a new mandate from a still-valid "
            "principal, never a quiet return to active."
        )
    if from_state == STATE_CREATED and to_state == STATE_ACTIVE:
        return (
            "The sponsor must approve the agent before the "
            "operator can activate it."
        )
    return "The state machine allows no such move."


@dataclass(frozen=True)
class SuccessorDecision:
    """The outcome of registering a successor agent."""

    accepted: bool
    reason_code: str
    reason: str
    record: Optional[AgentRegistration] = None
    inherited_record_ids: tuple[str, ...] = ()
    live_authority_inherited: bool = False
    requires_new_mandate: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "reason_code": self.reason_code,
            "reason": self.reason,
            "record": self.record.to_dict() if self.record else None,
            "inherited_record_ids": list(self.inherited_record_ids),
            "live_authority_inherited": self.live_authority_inherited,
            "requires_new_mandate": self.requires_new_mandate,
        }


def register_successor(
    registry: IdentityRegistry,
    predecessor_agent_id: str,
    *,
    new_agent_id: str,
    display_name: str,
    workload_id: str,
    evidence_record_ids: tuple[str, ...],
    at_time: str,
) -> SuccessorDecision:
    """Register a successor that inherits records, not authority.

    The successor keeps the predecessor's principal, sponsor,
    operator, purpose, and revocation budget, and names the
    predecessor's evidence and history records as inherited, so a
    reader can follow the work across the handover. It starts in
    the created state under a fresh identifier. No mandate, no
    credential, and no permission carries over:
    ``live_authority_inherited`` is always False and
    ``requires_new_mandate`` is always True. The predecessor must
    be suspended, revoked, or retired, so the handover is a
    decision people made, not a second live copy.
    """
    predecessor = registry.agent(predecessor_agent_id)
    if predecessor is None:
        return SuccessorDecision(
            accepted=False,
            reason_code=REASON_UNKNOWN_AGENT,
            reason=f"No agent record {predecessor_agent_id!r} exists.",
        )
    if predecessor.state not in (
        STATE_SUSPENDED,
        STATE_REVOKED,
        STATE_RETIRED,
    ):
        return SuccessorDecision(
            accepted=False,
            reason_code=REASON_PREDECESSOR_STILL_ACTIVE,
            reason=(
                f"Predecessor {predecessor_agent_id} is "
                f"{predecessor.state}. Suspend, revoke, or retire "
                "it before registering a successor, so the "
                "handover never creates two live copies."
            ),
        )
    inherited = tuple(evidence_record_ids) + (
        f"registration-history:{predecessor_agent_id}",
    )
    decision: RegistrationDecision = registry.register_agent(
        agent_id=new_agent_id,
        display_name=display_name,
        principal_id=predecessor.principal_id,
        sponsor_id=predecessor.sponsor_id,
        operator_id=predecessor.operator_id,
        purpose=predecessor.purpose,
        workload_id=workload_id,
        revocation_budget_seconds=(
            predecessor.revocation_budget_seconds
        ),
        at_time=at_time,
        predecessor_agent_id=predecessor_agent_id,
        inherited_record_ids=inherited,
        revocation_owner_id=predecessor.revocation_owner_id,
        security_officer_id=predecessor.security_officer_id,
    )
    if not decision.accepted:
        return SuccessorDecision(
            accepted=False,
            reason_code=decision.reason_code,
            reason=decision.reason,
        )
    return SuccessorDecision(
        accepted=True,
        reason_code=decision.reason_code,
        reason=(
            f"Successor {new_agent_id} registered in the created "
            f"state, inheriting {len(inherited)} record(s) from "
            f"{predecessor_agent_id} and no live authority. The "
            "sponsor must approve it, the operator must activate "
            "it, and the principal must grant a new mandate "
            "before it can act."
        ),
        record=decision.record,
        inherited_record_ids=inherited,
        live_authority_inherited=False,
        requires_new_mandate=True,
    )


def lifecycle_trace(
    registry: IdentityRegistry, agent_id: str
) -> list[dict[str, Any]]:
    """Return the plain-language trace of one agent's life.

    One row per recorded change: version, change, actor, role,
    time, and the state the agent held after that version. The
    demo and the UI print this trace; it is the record a reader
    follows without reading the code.
    """
    states = {
        record.version: record.state
        for record in registry.history(agent_id)
    }
    rows = []
    for event in registry.events(agent_id):
        row = event.to_dict()
        row["state_after"] = states.get(event.version, "")
        rows.append(row)
    return rows
