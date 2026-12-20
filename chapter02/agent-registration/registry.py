"""Agent registration with principal, sponsor, and operator records.

This module implements the Chapter 2 registration record. Before an
agent acts, the registry holds four records: the accountable
principal who gives permission, the sponsor who owns the purpose,
the operator who runs the agent, and the agent's own identity
record. The identity record is versioned from its first day. Every
change produces a new version, and each version carries the hash of
the version before it, so a silent edit breaks the chain and a
reader can see exactly what changed and who approved it.

Registration rejects three look-alikes, with different reason codes
so the reader can tell them apart:

- a duplicate: the same agent identifier submitted again with the
  same details;
- a copy: the same agent identifier claimed by a different
  workload, or a new identifier claiming the same principal,
  purpose, and workload as a live agent;
- a reused identifier: an identifier that belonged to a retired
  agent. A returning agent receives a fresh identifier, always.

The registry is a local simulation with invented example records.
It connects to no real company directory or identity provider.
Timestamps are passed in by the caller; nothing here reads a clock.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Optional

_HERE = Path(__file__).resolve().parent
if str(_HERE.parents[1]) not in sys.path:
    sys.path.insert(0, str(_HERE.parents[1]))  # repository root

from common.hashing import sha256_hex  # noqa: E402
from common.records import (  # noqa: E402
    PERSON_ACTIVE,
    STATE_CREATED,
    STATE_RETIRED,
    AgentIdentity,
    Operator,
    Principal,
    Sponsor,
    parse_timestamp,
)

# Reason codes for a registration decision. They are stable strings
# so the book, the UI, and the tests can name the same outcome.
REASON_REGISTERED = "registered"
REASON_DUPLICATE = "duplicate_registration"
REASON_CLONE = "clone_rejected"
REASON_RETIRED_ID_REUSED = "retired_id_reused"
REASON_MISSING_PRINCIPAL = "missing_principal_record"
REASON_MISSING_SPONSOR = "missing_sponsor_record"
REASON_MISSING_OPERATOR = "missing_operator_record"
REASON_PERSON_NOT_ACTIVE = "responsible_person_not_active"
REASON_MISSING_PURPOSE = "missing_stated_purpose"


@dataclass(frozen=True)
class AgentRegistration:
    """One version of one agent's registration record.

    ``state`` is the Chapter 2 lifecycle state (created, approved,
    active, suspended, revoked, retired). ``version`` starts at 1
    and rises by one at every change. ``record_hash`` hashes every
    other field, and ``previous_hash`` names the hash of the version
    before this one, so the versions form a chain a reader can
    verify. ``inherited_record_ids`` names evidence and history
    records a successor takes over; it never carries live authority.
    """

    agent_id: str
    display_name: str
    principal_id: str
    sponsor_id: str
    operator_id: str
    purpose: str
    workload_id: str
    revocation_budget_seconds: int
    state: str = STATE_CREATED
    version: int = 1
    created_at: str = ""
    updated_at: str = ""
    predecessor_agent_id: Optional[str] = None
    inherited_record_ids: tuple[str, ...] = ()
    revocation_owner_id: str = ""
    security_officer_id: str = ""
    credentials_destroyed_at: Optional[str] = None
    mandates_terminated_at: Optional[str] = None
    previous_hash: Optional[str] = None
    record_hash: str = ""

    def __post_init__(self) -> None:
        for name in (
            "agent_id",
            "display_name",
            "principal_id",
            "sponsor_id",
            "operator_id",
            "purpose",
            "workload_id",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")
        if (
            not isinstance(self.revocation_budget_seconds, int)
            or isinstance(self.revocation_budget_seconds, bool)
            or self.revocation_budget_seconds <= 0
        ):
            raise ValueError(
                "revocation_budget_seconds must be a positive "
                "whole number of seconds"
            )
        parse_timestamp(self.created_at)
        parse_timestamp(self.updated_at)
        object.__setattr__(
            self,
            "inherited_record_ids",
            tuple(self.inherited_record_ids),
        )

    def fingerprint(self) -> tuple[str, str, str]:
        """The details that make this agent this agent, not a copy.

        Two live registrations with the same principal, the same
        stated purpose, and the same workload are one agent claimed
        twice, whatever identifiers they carry.
        """
        return (self.principal_id, self.purpose, self.workload_id)

    def to_dict(self) -> dict[str, Any]:
        """Return the record as a plain dictionary, hash included."""
        data = self._hashable_dict()
        data["record_hash"] = self.record_hash
        return data

    def _hashable_dict(self) -> dict[str, Any]:
        """Every field except the hash itself, for hashing."""
        return {
            "agent_id": self.agent_id,
            "display_name": self.display_name,
            "principal_id": self.principal_id,
            "sponsor_id": self.sponsor_id,
            "operator_id": self.operator_id,
            "purpose": self.purpose,
            "workload_id": self.workload_id,
            "revocation_budget_seconds": (
                self.revocation_budget_seconds
            ),
            "state": self.state,
            "version": self.version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "predecessor_agent_id": self.predecessor_agent_id,
            "inherited_record_ids": list(self.inherited_record_ids),
            "revocation_owner_id": self.revocation_owner_id,
            "security_officer_id": self.security_officer_id,
            "credentials_destroyed_at": self.credentials_destroyed_at,
            "mandates_terminated_at": self.mandates_terminated_at,
            "previous_hash": self.previous_hash,
        }

    def compute_hash(self) -> str:
        """Hash this version's fields, previous hash included."""
        return sha256_hex(self._hashable_dict())

    def with_hash(self) -> "AgentRegistration":
        """Return a copy whose ``record_hash`` matches its fields."""
        return replace(self, record_hash=self.compute_hash())

    def hash_is_valid(self) -> bool:
        """Return True when the stored hash matches the fields."""
        return bool(self.record_hash) and (
            self.record_hash == self.compute_hash()
        )

    def to_agent_identity(self) -> AgentIdentity:
        """The Chapter 1 identity record for this registration.

        The lifecycle state becomes the identity status, so the
        Chapter 1 checker denies every state except active.
        """
        return AgentIdentity(
            agent_id=self.agent_id,
            display_name=self.display_name,
            principal_id=self.principal_id,
            status=self.state,
            version=self.version,
        )


@dataclass(frozen=True)
class RegistrationDecision:
    """The outcome of one registration attempt, accepted or not."""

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


@dataclass(frozen=True)
class RegistryEvent:
    """One recorded change to one agent's registration record."""

    agent_id: str
    version: int
    change: str
    actor_id: str
    actor_role: str
    at_time: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "version": self.version,
            "change": self.change,
            "actor_id": self.actor_id,
            "actor_role": self.actor_role,
            "at_time": self.at_time,
            "detail": self.detail,
        }


class IdentityRegistry:
    """The local registry of principals, people, and agents.

    The registry keeps every version of every agent record and
    every identifier it has ever issued, including retired ones.
    Person records can be updated or removed after registration —
    people leave, teams dissolve, directory entries are deleted —
    which is how orphan agents arise; the orphan-detection use case
    finds them.
    """

    def __init__(self) -> None:
        self._principals: dict[str, Principal] = {}
        self._sponsors: dict[str, Sponsor] = {}
        self._operators: dict[str, Operator] = {}
        self._agents: dict[str, AgentRegistration] = {}
        self._history: dict[str, list[AgentRegistration]] = {}
        self._events: list[RegistryEvent] = []
        self._ever_used_agent_ids: set[str] = set()

    # -- person records ------------------------------------------------

    def add_principal(self, principal: Principal) -> None:
        """Store one accountable-principal record."""
        self._principals[principal.principal_id] = principal

    def add_sponsor(self, sponsor: Sponsor) -> None:
        """Store one sponsor record."""
        self._sponsors[sponsor.sponsor_id] = sponsor

    def add_operator(self, operator: Operator) -> None:
        """Store one operator record."""
        self._operators[operator.operator_id] = operator

    def principal(self, principal_id: str) -> Optional[Principal]:
        """Return the principal record, or None when it is missing."""
        return self._principals.get(principal_id)

    def sponsor(self, sponsor_id: str) -> Optional[Sponsor]:
        """Return the sponsor record, or None when it is missing."""
        return self._sponsors.get(sponsor_id)

    def operator(self, operator_id: str) -> Optional[Operator]:
        """Return the operator record, or None when it is missing."""
        return self._operators.get(operator_id)

    def set_principal_status(
        self, principal_id: str, status: str
    ) -> Principal:
        """Change a principal's standing, as a new record version."""
        current = self._require(self._principals, principal_id)
        updated = replace(
            current, status=status, version=current.version + 1
        )
        self._principals[principal_id] = updated
        return updated

    def set_sponsor_status(
        self, sponsor_id: str, status: str
    ) -> Sponsor:
        """Change a sponsor's standing, as a new record version.

        Marking a sponsor ``left`` is the sponsor-departure case:
        every agent that sponsor owned needs a new sponsor, or the
        orphan check will list it.
        """
        current = self._require(self._sponsors, sponsor_id)
        updated = replace(
            current, status=status, version=current.version + 1
        )
        self._sponsors[sponsor_id] = updated
        return updated

    def set_operator_status(
        self, operator_id: str, status: str
    ) -> Operator:
        """Change an operator's standing, as a new record version."""
        current = self._require(self._operators, operator_id)
        updated = replace(
            current, status=status, version=current.version + 1
        )
        self._operators[operator_id] = updated
        return updated

    def remove_principal_record(self, principal_id: str) -> None:
        """Delete a principal record, as a directory deletion would."""
        self._principals.pop(principal_id, None)

    def remove_sponsor_record(self, sponsor_id: str) -> None:
        """Delete a sponsor record, as a directory deletion would."""
        self._sponsors.pop(sponsor_id, None)

    def remove_operator_record(self, operator_id: str) -> None:
        """Delete an operator record, as a directory deletion would."""
        self._operators.pop(operator_id, None)

    @staticmethod
    def _require(records: dict, record_id: str) -> Any:
        if record_id not in records:
            raise KeyError(f"no record with id {record_id!r}")
        return records[record_id]

    # -- agent records ---------------------------------------------------

    def agent(self, agent_id: str) -> Optional[AgentRegistration]:
        """Return the current version of one agent record."""
        return self._agents.get(agent_id)

    def agents(self) -> tuple[AgentRegistration, ...]:
        """Return every current agent record, ordered by identifier."""
        return tuple(
            self._agents[agent_id]
            for agent_id in sorted(self._agents)
        )

    def history(
        self, agent_id: str
    ) -> tuple[AgentRegistration, ...]:
        """Return every version of one agent record, oldest first."""
        return tuple(self._history.get(agent_id, ()))

    def events(
        self, agent_id: Optional[str] = None
    ) -> tuple[RegistryEvent, ...]:
        """Return recorded changes, for one agent or for all."""
        if agent_id is None:
            return tuple(self._events)
        return tuple(
            event
            for event in self._events
            if event.agent_id == agent_id
        )

    def verify_history(self, agent_id: str) -> bool:
        """Check the version chain of one agent record.

        Every version's hash must match its fields, versions must
        rise by one with no gap, and each version must name the
        hash of the version before it.
        """
        versions = self.history(agent_id)
        if not versions:
            return False
        previous: Optional[AgentRegistration] = None
        for record in versions:
            if not record.hash_is_valid():
                return False
            if previous is None:
                if record.version != 1 or record.previous_hash:
                    return False
            else:
                if record.version != previous.version + 1:
                    return False
                if record.previous_hash != previous.record_hash:
                    return False
            previous = record
        return True

    # -- registration ----------------------------------------------------

    def register_agent(
        self,
        *,
        agent_id: str,
        display_name: str,
        principal_id: str,
        sponsor_id: str,
        operator_id: str,
        purpose: str,
        workload_id: str,
        revocation_budget_seconds: int,
        at_time: str,
        predecessor_agent_id: Optional[str] = None,
        inherited_record_ids: tuple[str, ...] = (),
        revocation_owner_id: str = "",
        security_officer_id: str = "",
    ) -> RegistrationDecision:
        """Register one new agent, or reject the attempt with a reason.

        The principal, sponsor, and operator records must already
        exist and be active, and the purpose must be stated: an
        agent with nobody answerable for it is never created. A
        duplicate, a copy, and a reused retired identifier are
        each rejected with their own reason code. An accepted agent
        starts in the created state; approval and activation are
        separate lifecycle steps, so registration alone gives the
        agent no authority to act.
        """
        parse_timestamp(at_time)
        if not isinstance(purpose, str) or not purpose.strip():
            return RegistrationDecision(
                accepted=False,
                reason_code=REASON_MISSING_PURPOSE,
                reason=(
                    "Registration states no purpose. The sponsor "
                    "must state what the agent is for before the "
                    "registry creates its identity."
                ),
            )
        missing = self._missing_people(
            principal_id, sponsor_id, operator_id
        )
        if missing is not None:
            return missing
        candidate = AgentRegistration(
            agent_id=agent_id,
            display_name=display_name,
            principal_id=principal_id,
            sponsor_id=sponsor_id,
            operator_id=operator_id,
            purpose=purpose.strip(),
            workload_id=workload_id,
            revocation_budget_seconds=revocation_budget_seconds,
            state=STATE_CREATED,
            version=1,
            created_at=at_time,
            updated_at=at_time,
            predecessor_agent_id=predecessor_agent_id,
            inherited_record_ids=tuple(inherited_record_ids),
            revocation_owner_id=revocation_owner_id,
            security_officer_id=security_officer_id,
        )
        clash = self._identity_clash(candidate)
        if clash is not None:
            return clash
        record = candidate.with_hash()
        self._agents[agent_id] = record
        self._history[agent_id] = [record]
        self._ever_used_agent_ids.add(agent_id)
        self._events.append(
            RegistryEvent(
                agent_id=agent_id,
                version=1,
                change="registered",
                actor_id=sponsor_id,
                actor_role="sponsor",
                at_time=at_time,
                detail=(
                    f"Sponsor {sponsor_id} registered the agent "
                    f"for principal {principal_id}; operator "
                    f"{operator_id} runs it. State: created."
                ),
            )
        )
        return RegistrationDecision(
            accepted=True,
            reason_code=REASON_REGISTERED,
            reason=(
                f"Agent {agent_id} registered in the created "
                "state. Registration gives it no authority; the "
                "sponsor must still approve it and the operator "
                "must still activate it."
            ),
            record=record,
        )

    def _missing_people(
        self,
        principal_id: str,
        sponsor_id: str,
        operator_id: str,
    ) -> Optional[RegistrationDecision]:
        """Reject when a responsible person's record is unusable."""
        checks = (
            (
                self.principal(principal_id),
                REASON_MISSING_PRINCIPAL,
                f"No principal record {principal_id!r} exists. An "
                "agent needs an accountable principal before it "
                "is created.",
            ),
            (
                self.sponsor(sponsor_id),
                REASON_MISSING_SPONSOR,
                f"No sponsor record {sponsor_id!r} exists. A named "
                "sponsor must own the agent's purpose before it "
                "is created.",
            ),
            (
                self.operator(operator_id),
                REASON_MISSING_OPERATOR,
                f"No operator record {operator_id!r} exists. A "
                "named operator must run the agent before it is "
                "created.",
            ),
        )
        for person, code, reason in checks:
            if person is None:
                return RegistrationDecision(False, code, reason)
            if person.status != PERSON_ACTIVE:
                return RegistrationDecision(
                    accepted=False,
                    reason_code=REASON_PERSON_NOT_ACTIVE,
                    reason=(
                        "A responsible person's record is not "
                        f"active (status {person.status!r}). Name "
                        "a person who is present and answerable, "
                        "then register the agent."
                    ),
                )
        return None

    def _identity_clash(
        self, candidate: AgentRegistration
    ) -> Optional[RegistrationDecision]:
        """Reject duplicates, copies, and reused identifiers."""
        existing = self._agents.get(candidate.agent_id)
        if existing is not None:
            if existing.state == STATE_RETIRED:
                return RegistrationDecision(
                    accepted=False,
                    reason_code=REASON_RETIRED_ID_REUSED,
                    reason=(
                        f"Identifier {candidate.agent_id!r} "
                        "belonged to a retired agent and is never "
                        "reused. Register the returning agent "
                        "under a fresh identifier so its history "
                        "cannot be confused with the retired "
                        "agent's evidence."
                    ),
                )
            if existing.fingerprint() == candidate.fingerprint():
                return RegistrationDecision(
                    accepted=False,
                    reason_code=REASON_DUPLICATE,
                    reason=(
                        f"Agent {candidate.agent_id!r} is already "
                        "registered with the same principal, "
                        "purpose, and workload. This submission "
                        "is a duplicate; the existing record "
                        f"(version {existing.version}, state "
                        f"{existing.state}) stands."
                    ),
                )
            return RegistrationDecision(
                accepted=False,
                reason_code=REASON_CLONE,
                reason=(
                    f"Identifier {candidate.agent_id!r} is already "
                    "registered, but this submission claims a "
                    "different principal, purpose, or workload. "
                    "One identifier names one agent; a second "
                    "claimant is treated as a copy and rejected."
                ),
            )
        if candidate.agent_id in self._ever_used_agent_ids:
            return RegistrationDecision(
                accepted=False,
                reason_code=REASON_RETIRED_ID_REUSED,
                reason=(
                    f"Identifier {candidate.agent_id!r} was issued "
                    "before and is never reissued."
                ),
            )
        for other in self._agents.values():
            if other.state == STATE_RETIRED:
                continue
            if other.fingerprint() == candidate.fingerprint():
                return RegistrationDecision(
                    accepted=False,
                    reason_code=REASON_CLONE,
                    reason=(
                        "A live agent already holds this principal, "
                        f"purpose, and workload: {other.agent_id!r} "
                        f"(state {other.state}). A second "
                        "identifier for the same agent is a copy "
                        "claim and is rejected. Retire the first "
                        "agent and register a successor instead."
                    ),
                )
        return None

    def import_legacy_agent(
        self, record: AgentRegistration
    ) -> AgentRegistration:
        """Import an existing agent record without the usual checks.

        Real fleets contain agents created before registration
        rules existed, or imported from another directory. This
        method models that import so the orphan check has something
        honest to find. New agents must use ``register_agent``.
        """
        stored = record.with_hash()
        self._agents[stored.agent_id] = stored
        self._history[stored.agent_id] = [stored]
        self._ever_used_agent_ids.add(stored.agent_id)
        return stored

    def record_change(
        self,
        updated: AgentRegistration,
        *,
        change: str,
        actor_id: str,
        actor_role: str,
        at_time: str,
        detail: str,
    ) -> AgentRegistration:
        """Store the next version of one agent record, with its event.

        The lifecycle and orphan use cases build the changed record;
        this method enforces the versioning rules they share: the
        version rises by exactly one, the new version names the
        previous version's hash, and the change is recorded with
        its actor and time.
        """
        parse_timestamp(at_time)
        current = self._agents.get(updated.agent_id)
        if current is None:
            raise KeyError(
                f"no agent record with id {updated.agent_id!r}"
            )
        if updated.version != current.version + 1:
            raise ValueError(
                "a change must raise the version by exactly one"
            )
        stamped = replace(
            updated,
            updated_at=at_time,
            previous_hash=current.record_hash,
        ).with_hash()
        self._agents[stamped.agent_id] = stamped
        self._history[stamped.agent_id].append(stamped)
        self._events.append(
            RegistryEvent(
                agent_id=stamped.agent_id,
                version=stamped.version,
                change=change,
                actor_id=actor_id,
                actor_role=actor_role,
                at_time=at_time,
                detail=detail,
            )
        )
        return stamped


def build_case_registry() -> IdentityRegistry:
    """Build the running case: the procurement agent, registered.

    The principal is the operations director from Chapter 1. The
    sponsor owns the buying purpose; the operator runs the agent.
    The declared revocation budget is 3600 seconds (60 minutes), the value the
    revocation-budget use case divides across its four stages.
    """
    registry = IdentityRegistry()
    registry.add_principal(
        Principal(
            principal_id="principal-operations-director",
            display_name="Operations Director",
            kind="person",
        )
    )
    registry.add_sponsor(
        Sponsor(
            sponsor_id="sponsor-procurement-lead",
            display_name="Priya Nair, Procurement Lead",
            team="Procurement",
        )
    )
    registry.add_operator(
        Operator(
            operator_id="operator-platform-team",
            display_name="Platform Team",
            team="Platform",
        )
    )
    decision = registry.register_agent(
        agent_id="agent-procurement-01",
        display_name="Procurement Agent",
        principal_id="principal-operations-director",
        sponsor_id="sponsor-procurement-lead",
        operator_id="operator-platform-team",
        purpose="Place purchase orders for production components.",
        workload_id="workload-procurement-service",
        revocation_budget_seconds=3600,
        at_time="2026-12-20T09:00:00Z",
        revocation_owner_id="revocation-owner-operations-manager",
        security_officer_id="security-officer-identity-team",
    )
    if not decision.accepted:  # pragma: no cover - case is fixed
        raise RuntimeError(decision.reason)
    return registry
