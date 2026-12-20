"""Orphan detection: agents whose responsible person is gone.

This module implements the Chapter 2 ownerless-agent check. An
agent becomes an orphan when the record of a person answerable for
it goes missing or stops being active: the sponsor leaves the
company, the principal record is retired, a directory entry is
deleted, the operating team dissolves. The agent keeps running.
Nobody named answers for its purpose, its permission, or its
revocation. That is the failure this check exists to catch.

``find_orphans`` lists every orphan agent with each missing or
inactive record named, so the fix is a named person, not a search.
Retired agents are not orphans: their work has ended and their
records are kept for evidence. Every other state is checked,
including created and approved agents, because an agent nobody
owns should be caught before it becomes active, not after.

Finding an orphan is not the fix. ``assign_new_sponsor`` records
the fix for the common case — a new sponsor takes over — as a new
version of the agent record, so the handover itself leaves
evidence. Until a person takes over, the safe move is to suspend
the agent, which the finding states in plain words.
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

from registry import AgentRegistration, IdentityRegistry  # noqa: E402

from common.records import (  # noqa: E402
    PERSON_ACTIVE,
    STATE_RETIRED,
    parse_timestamp,
)

MISSING_PRINCIPAL = "principal_record_missing"
RETIRED_PRINCIPAL = "principal_record_retired"
MISSING_SPONSOR = "sponsor_record_missing"
SPONSOR_LEFT = "sponsor_left"
MISSING_OPERATOR = "operator_record_missing"
OPERATOR_LEFT = "operator_left"


@dataclass(frozen=True)
class OrphanFinding:
    """One agent and one responsible record that no longer holds."""

    agent_id: str
    display_name: str
    state: str
    missing_role: str  # "principal", "sponsor", or "operator"
    missing_record_id: str
    reason_code: str
    reason: str
    recommended_action: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "display_name": self.display_name,
            "state": self.state,
            "missing_role": self.missing_role,
            "missing_record_id": self.missing_record_id,
            "reason_code": self.reason_code,
            "reason": self.reason,
            "recommended_action": self.recommended_action,
        }


def _check_person(
    record: AgentRegistration,
    role: str,
    person_id: str,
    person: Optional[Any],
) -> Optional[OrphanFinding]:
    """One finding when a responsible record is missing or inactive."""
    if person is not None and person.status == PERSON_ACTIVE:
        return None
    if role == "principal":
        code = MISSING_PRINCIPAL if person is None else RETIRED_PRINCIPAL
        reason = (
            f"The principal record {person_id!r} is missing. No "
            "accountable principal stands behind this agent's "
            "permission."
            if person is None
            else f"The principal record {person_id!r} is "
            f"{person.status}. The permission chain starts at a "
            "principal who no longer holds the role."
        )
        action = (
            "Suspend the agent. A still-valid principal must "
            "adopt it under a new mandate, or the agent must be "
            "retired."
        )
    elif role == "sponsor":
        code = MISSING_SPONSOR if person is None else SPONSOR_LEFT
        reason = (
            f"The sponsor record {person_id!r} is missing. "
            "Nobody named owns this agent's purpose."
            if person is None
            else f"Sponsor {person_id!r} has status "
            f"{person.status!r} and no successor sponsor is "
            "named. Nobody "
            "named owns this agent's purpose."
        )
        action = (
            "Name a new sponsor who accepts the purpose, or "
            "suspend the agent until one does."
        )
    else:
        code = MISSING_OPERATOR if person is None else OPERATOR_LEFT
        reason = (
            f"The operator record {person_id!r} is missing. "
            "Nobody named runs this agent or owns its revocation."
            if person is None
            else f"Operator {person_id!r} has status "
            f"{person.status!r}. Nobody named runs this agent "
            "or owns its "
            "revocation."
        )
        action = (
            "Name a new operator who accepts the running and "
            "the revocation duty, or suspend the agent."
        )
    return OrphanFinding(
        agent_id=record.agent_id,
        display_name=record.display_name,
        state=record.state,
        missing_role=role,
        missing_record_id=person_id,
        reason_code=code,
        reason=reason,
        recommended_action=action,
    )


def find_orphans(
    registry: IdentityRegistry,
) -> tuple[OrphanFinding, ...]:
    """List every orphan agent with each missing record named.

    One finding is returned per missing or inactive responsible
    record, so an agent that lost both its sponsor and its
    operator appears twice, once for each record a person must
    replace. Retired agents are skipped: their work has ended.
    The result is ordered by agent identifier, then role, so two
    runs over the same registry print the same list.
    """
    findings: list[OrphanFinding] = []
    for record in registry.agents():
        if record.state == STATE_RETIRED:
            continue
        checks = (
            (
                "principal",
                record.principal_id,
                registry.principal(record.principal_id),
            ),
            (
                "sponsor",
                record.sponsor_id,
                registry.sponsor(record.sponsor_id),
            ),
            (
                "operator",
                record.operator_id,
                registry.operator(record.operator_id),
            ),
        )
        for role, person_id, person in checks:
            finding = _check_person(record, role, person_id, person)
            if finding is not None:
                findings.append(finding)
    role_order = {"principal": 0, "sponsor": 1, "operator": 2}
    findings.sort(
        key=lambda finding: (
            finding.agent_id,
            role_order[finding.missing_role],
        )
    )
    return tuple(findings)


def orphan_agent_ids(
    registry: IdentityRegistry,
) -> tuple[str, ...]:
    """Return each orphan agent identifier once, in order."""
    seen: list[str] = []
    for finding in find_orphans(registry):
        if finding.agent_id not in seen:
            seen.append(finding.agent_id)
    return tuple(seen)


@dataclass(frozen=True)
class SponsorHandover:
    """The outcome of naming a new sponsor for one agent."""

    accepted: bool
    reason: str
    record: Optional[AgentRegistration] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "reason": self.reason,
            "record": self.record.to_dict() if self.record else None,
        }


def assign_new_sponsor(
    registry: IdentityRegistry,
    agent_id: str,
    new_sponsor_id: str,
    *,
    at_time: str,
) -> SponsorHandover:
    """Name a new sponsor for an agent, as a new record version.

    The new sponsor's record must exist and be active: handing an
    orphan to another absent person fixes nothing. The handover
    changes who owns the purpose and nothing else — the agent's
    state, principal, operator, and authority are untouched, and
    the old sponsor stays visible in the earlier record versions.
    """
    parse_timestamp(at_time)
    record = registry.agent(agent_id)
    if record is None:
        return SponsorHandover(
            accepted=False,
            reason=f"No agent record {agent_id!r} exists.",
        )
    if record.state == STATE_RETIRED:
        return SponsorHandover(
            accepted=False,
            reason=(
                f"Agent {agent_id} is retired. Its record is kept "
                "for evidence and takes no new sponsor."
            ),
            record=record,
        )
    sponsor = registry.sponsor(new_sponsor_id)
    if sponsor is None:
        return SponsorHandover(
            accepted=False,
            reason=(
                f"No sponsor record {new_sponsor_id!r} exists. "
                "Create the new sponsor's record first."
            ),
            record=record,
        )
    if sponsor.status != PERSON_ACTIVE:
        return SponsorHandover(
            accepted=False,
            reason=(
                f"Sponsor {new_sponsor_id!r} is not active "
                f"(status {sponsor.status!r}). Name a sponsor "
                "who is present and answerable."
            ),
            record=record,
        )
    updated = replace(
        record,
        sponsor_id=new_sponsor_id,
        version=record.version + 1,
    )
    stored = registry.record_change(
        updated,
        change="sponsor_handover",
        actor_id=new_sponsor_id,
        actor_role="sponsor",
        at_time=at_time,
        detail=(
            f"Sponsor {new_sponsor_id} took over the purpose "
            f"from {record.sponsor_id}."
        ),
    )
    return SponsorHandover(
        accepted=True,
        reason=(
            f"Sponsor {new_sponsor_id} now owns the purpose of "
            f"{agent_id} (record version {stored.version}). The "
            "agent's state and authority did not change."
        ),
        record=stored,
    )
