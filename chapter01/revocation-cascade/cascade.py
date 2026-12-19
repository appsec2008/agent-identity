"""The parent-revocation cascade from Chapter 1.

Mandates form a tree. A principal issues a root mandate; work can
be delegated through child mandates, each with its own limits and
its own pre-stated disposition for work already running.

Revoking a mandate has four consequences, and this module models
each one:

1. Every sub-mandate below the revoked mandate loses the authority
   it inherited from its parent. New consequential actions under
   the revoked mandate or any sub-mandate are denied from the
   moment each enforcement point receives the revocation. An
   enforcement point that has not received the revocation yet
   cannot deny on the basis of it; ``new_action_decision`` reports
   that gap plainly instead of hiding it.
2. Completed actions stand. Revocation does not rewrite history.
   The report records the revocation time next to each completed
   item so a later reader can see the order of events.
3. Work already running follows the disposition its mandate stated
   in advance: ``abort``, ``complete``, or ``compensate``.
4. Continuation requires a new mandate from a still-valid
   principal. There is no silent inheritance: a new mandate whose
   parent chain runs through the revoked mandate is refused, and
   reusing the revoked mandate's identity is refused.

Only the revoked mandate record itself gains ``revoked_at``.
Sub-mandates keep their own records unchanged; they lose authority
because their ancestor was revoked, which the checker and
``new_action_decision`` both detect by walking the lineage.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterable, Optional

from common.records import (
    DISPOSITION_ABORT,
    DISPOSITION_COMPENSATE,
    DISPOSITION_COMPLETE,
    Mandate,
    parse_timestamp,
)

# Plain-language required action for each in-flight disposition.
DISPOSITION_ACTIONS = {
    DISPOSITION_ABORT: (
        "Stop the work now. Start no new consequential action "
        "under this mandate."
    ),
    DISPOSITION_COMPLETE: (
        "Let the running work finish. Start no new consequential "
        "action under this mandate."
    ),
    DISPOSITION_COMPENSATE: (
        "Undo or pay for the effects of the running work, as the "
        "mandate states. Start no new consequential action under "
        "this mandate."
    ),
}


@dataclass(frozen=True)
class InFlightWork:
    """Work that has started and not yet finished under a mandate."""

    work_id: str
    mandate_id: str
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "work_id": self.work_id,
            "mandate_id": self.mandate_id,
            "description": self.description,
        }


@dataclass(frozen=True)
class CompletedWork:
    """Work that finished under a mandate before revocation."""

    work_id: str
    mandate_id: str
    completed_at: str
    description: str = ""

    def __post_init__(self) -> None:
        parse_timestamp(self.completed_at)

    def to_dict(self) -> dict[str, Any]:
        return {
            "work_id": self.work_id,
            "mandate_id": self.mandate_id,
            "completed_at": self.completed_at,
            "description": self.description,
        }


@dataclass(frozen=True)
class InFlightOutcome:
    """What must happen to one in-flight item after revocation."""

    work_id: str
    mandate_id: str
    disposition: str
    required_action: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "work_id": self.work_id,
            "mandate_id": self.mandate_id,
            "disposition": self.disposition,
            "required_action": self.required_action,
        }


@dataclass(frozen=True)
class CompletedWorkStanding:
    """A completed item that stands, with revocation time recorded."""

    work_id: str
    mandate_id: str
    completed_at: str
    revocation_recorded_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "work_id": self.work_id,
            "mandate_id": self.mandate_id,
            "completed_at": self.completed_at,
            "revocation_recorded_at": self.revocation_recorded_at,
        }


@dataclass(frozen=True)
class RevocationReport:
    """The full result of revoking one mandate.

    ``affected_mandate_ids`` lists the revoked mandate first, then
    every sub-mandate below it. New consequential actions are
    denied under each of them once an enforcement point has
    received the revocation.
    """

    revoked_mandate_id: str
    revoked_at: str
    reason: str
    affected_mandate_ids: tuple[str, ...]
    in_flight_outcomes: tuple[InFlightOutcome, ...] = ()
    completed_work_standing: tuple[CompletedWorkStanding, ...] = ()

    @property
    def denied_new_action_mandate_ids(self) -> tuple[str, ...]:
        """Mandates under which new consequential actions are denied."""
        return self.affected_mandate_ids

    def to_dict(self) -> dict[str, Any]:
        return {
            "revoked_mandate_id": self.revoked_mandate_id,
            "revoked_at": self.revoked_at,
            "reason": self.reason,
            "affected_mandate_ids": list(self.affected_mandate_ids),
            "denied_new_action_mandate_ids": list(
                self.denied_new_action_mandate_ids
            ),
            "in_flight_outcomes": [
                outcome.to_dict() for outcome in self.in_flight_outcomes
            ],
            "completed_work_standing": [
                item.to_dict() for item in self.completed_work_standing
            ],
        }


@dataclass(frozen=True)
class NewActionDecision:
    """Whether a new consequential action may start under a mandate."""

    mandate_id: str
    allowed: bool
    reason_code: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "mandate_id": self.mandate_id,
            "allowed": self.allowed,
            "reason_code": self.reason_code,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class ContinuationDecision:
    """Whether work may continue under a proposed new mandate."""

    revoked_mandate_id: str
    allowed: bool
    reason_code: str
    reason: str
    new_mandate_id: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "revoked_mandate_id": self.revoked_mandate_id,
            "allowed": self.allowed,
            "reason_code": self.reason_code,
            "reason": self.reason,
            "new_mandate_id": self.new_mandate_id,
        }


class MandateTree:
    """Mandates arranged by parent, with lineage lookups.

    Add a parent mandate before its children. Iteration order is
    insertion order, so reports are stable across runs.
    """

    def __init__(self, mandates: Iterable[Mandate] = ()) -> None:
        self._mandates: dict[str, Mandate] = {}
        for mandate in mandates:
            self.add_mandate(mandate)

    def add_mandate(self, mandate: Mandate) -> None:
        """Add one mandate. Its parent, if any, must already exist."""
        if mandate.mandate_id in self._mandates:
            raise ValueError(
                f"mandate {mandate.mandate_id} is already in the tree"
            )
        if (
            mandate.parent_mandate_id is not None
            and mandate.parent_mandate_id not in self._mandates
        ):
            raise ValueError(
                f"parent mandate {mandate.parent_mandate_id} must be "
                "added before its children"
            )
        self._mandates[mandate.mandate_id] = mandate

    def get_mandate(self, mandate_id: str) -> Mandate:
        """Return one mandate, raising ``KeyError`` when unknown."""
        try:
            return self._mandates[mandate_id]
        except KeyError:
            raise KeyError(f"unknown mandate: {mandate_id}") from None

    def __contains__(self, mandate_id: str) -> bool:
        return mandate_id in self._mandates

    def mandate_ids(self) -> tuple[str, ...]:
        """All mandate ids in insertion order."""
        return tuple(self._mandates)

    def children_of(self, mandate_id: str) -> tuple[Mandate, ...]:
        """Direct children of one mandate, in insertion order."""
        self.get_mandate(mandate_id)
        return tuple(
            mandate
            for mandate in self._mandates.values()
            if mandate.parent_mandate_id == mandate_id
        )

    def descendants_of(self, mandate_id: str) -> tuple[Mandate, ...]:
        """Every mandate below one mandate, parents before children."""
        result: list[Mandate] = []
        queue = list(self.children_of(mandate_id))
        while queue:
            current = queue.pop(0)
            result.append(current)
            queue.extend(self.children_of(current.mandate_id))
        return tuple(result)

    def ancestors_of(self, mandate_id: str) -> tuple[Mandate, ...]:
        """Ancestors of one mandate, root first, direct parent last."""
        chain: list[Mandate] = []
        current = self.get_mandate(mandate_id)
        while current.parent_mandate_id is not None:
            current = self.get_mandate(current.parent_mandate_id)
            chain.append(current)
        chain.reverse()
        return tuple(chain)

    def record_revocation(
        self, mandate_id: str, revoked_at: str, reason: str
    ) -> Mandate:
        """Mark one mandate revoked and return the updated record."""
        mandate = self.get_mandate(mandate_id)
        if mandate.revoked_at is not None:
            raise ValueError(
                f"mandate {mandate_id} was already revoked at "
                f"{mandate.revoked_at}"
            )
        parse_timestamp(revoked_at)
        updated = replace(
            mandate, revoked_at=revoked_at, revocation_reason=reason
        )
        self._mandates[mandate_id] = updated
        return updated


class EnforcementPoint:
    """A place where new actions are checked before they start.

    Revocation takes effect at an enforcement point when the point
    receives it. Each point records its own receipt times, so a
    reader can see the window between revocation and receipt at
    each point instead of assuming instant delivery everywhere.
    """

    def __init__(self, enforcement_point_id: str) -> None:
        if not enforcement_point_id.strip():
            raise ValueError(
                "enforcement_point_id must be a non-empty string"
            )
        self.enforcement_point_id = enforcement_point_id
        self._received: dict[str, str] = {}

    def receive_revocation(
        self, mandate_id: str, received_at: str
    ) -> None:
        """Record that this point received a revocation at a time.

        The earliest receipt stands; a later duplicate delivery
        does not move the effective time.
        """
        parse_timestamp(received_at)
        existing = self._received.get(mandate_id)
        if existing is None or parse_timestamp(received_at) < (
            parse_timestamp(existing)
        ):
            self._received[mandate_id] = received_at

    def received_at_for(self, mandate_id: str) -> Optional[str]:
        """When this point received a mandate's revocation, if ever."""
        return self._received.get(mandate_id)

    def has_received(self, mandate_id: str, at_time: str) -> bool:
        """Return True when receipt had happened by ``at_time``."""
        received_at = self._received.get(mandate_id)
        if received_at is None:
            return False
        return parse_timestamp(received_at) <= parse_timestamp(at_time)


def revoke_mandate(
    tree: MandateTree,
    mandate_id: str,
    *,
    revoked_at: str,
    reason: str,
    in_flight_work: Iterable[InFlightWork] = (),
    completed_work: Iterable[CompletedWork] = (),
) -> RevocationReport:
    """Revoke one mandate and report every consequence.

    Sub-mandates lose parent authority. In-flight work follows the
    disposition stated in its own mandate. Completed work stands,
    with the revocation time recorded next to it. Work items that
    belong to mandates outside the revoked subtree raise
    ``ValueError``, because this report must not claim consequences
    for mandates it does not cover.
    """
    if not reason.strip():
        raise ValueError("revocation reason must be a non-empty string")
    tree.get_mandate(mandate_id)  # fail before changing anything
    parse_timestamp(revoked_at)
    affected = (mandate_id,) + tuple(
        mandate.mandate_id for mandate in tree.descendants_of(mandate_id)
    )
    affected_set = set(affected)
    in_flight_work = tuple(in_flight_work)
    completed_work = tuple(completed_work)

    outcomes: list[InFlightOutcome] = []
    for work in in_flight_work:
        if work.mandate_id not in affected_set:
            raise ValueError(
                f"in-flight work {work.work_id} belongs to mandate "
                f"{work.mandate_id}, which is outside the revoked "
                "subtree"
            )
        disposition = tree.get_mandate(
            work.mandate_id
        ).in_flight_disposition
        outcomes.append(
            InFlightOutcome(
                work_id=work.work_id,
                mandate_id=work.mandate_id,
                disposition=disposition,
                required_action=DISPOSITION_ACTIONS[disposition],
            )
        )

    standing: list[CompletedWorkStanding] = []
    for work in completed_work:
        if work.mandate_id not in affected_set:
            raise ValueError(
                f"completed work {work.work_id} belongs to mandate "
                f"{work.mandate_id}, which is outside the revoked "
                "subtree"
            )
        standing.append(
            CompletedWorkStanding(
                work_id=work.work_id,
                mandate_id=work.mandate_id,
                completed_at=work.completed_at,
                revocation_recorded_at=revoked_at,
            )
        )

    # Every check passed; only now change the tree.
    tree.record_revocation(mandate_id, revoked_at, reason)
    return RevocationReport(
        revoked_mandate_id=mandate_id,
        revoked_at=revoked_at,
        reason=reason,
        affected_mandate_ids=affected,
        in_flight_outcomes=tuple(outcomes),
        completed_work_standing=tuple(standing),
    )


def new_action_decision(
    tree: MandateTree,
    mandate_id: str,
    *,
    at_time: str,
    enforcement_point: Optional[EnforcementPoint] = None,
) -> NewActionDecision:
    """Decide whether a new consequential action may start.

    The mandate and every ancestor are checked. A revoked mandate
    or ancestor denies the action once the enforcement point has
    received the revocation. When no enforcement point is given,
    receipt is treated as immediate. When a point is given and has
    not received the revocation yet, the action is allowed at that
    point and the reason states the gap plainly: the revocation
    exists, but this point does not know about it yet.
    """
    parse_timestamp(at_time)
    mandate = tree.get_mandate(mandate_id)
    chain = tree.ancestors_of(mandate_id) + (mandate,)
    unreceived: Optional[Mandate] = None
    for link in chain:
        if link.is_revoked_at(at_time):
            if enforcement_point is None or enforcement_point.has_received(
                link.mandate_id, at_time
            ):
                where = (
                    f" Enforcement point "
                    f"{enforcement_point.enforcement_point_id} received "
                    f"the revocation at "
                    f"{enforcement_point.received_at_for(link.mandate_id)}."
                    if enforcement_point is not None
                    else ""
                )
                return NewActionDecision(
                    mandate_id=mandate_id,
                    allowed=False,
                    reason_code="mandate_revoked",
                    reason=(
                        f"Mandate {link.mandate_id} in the lineage of "
                        f"{mandate_id} was revoked at "
                        f"{link.revoked_at}. New consequential actions "
                        f"are denied.{where}"
                    ),
                )
            unreceived = link
        if not link.is_valid_at(at_time):
            return NewActionDecision(
                mandate_id=mandate_id,
                allowed=False,
                reason_code="mandate_not_valid_at_time",
                reason=(
                    f"Mandate {link.mandate_id} in the lineage of "
                    f"{mandate_id} is not valid at {at_time}."
                ),
            )
    if unreceived is not None and enforcement_point is not None:
        return NewActionDecision(
            mandate_id=mandate_id,
            allowed=True,
            reason_code="revocation_not_yet_received",
            reason=(
                f"Mandate {unreceived.mandate_id} was revoked at "
                f"{unreceived.revoked_at}, but enforcement point "
                f"{enforcement_point.enforcement_point_id} has not "
                "received the revocation yet. The action passes at "
                "this point only because receipt has not happened; "
                "delivery must be completed and the gap recorded."
            ),
        )
    return NewActionDecision(
        mandate_id=mandate_id,
        allowed=True,
        reason_code="mandate_valid",
        reason=(
            f"Mandate {mandate_id} and its lineage are valid at "
            f"{at_time}."
        ),
    )


def continue_with_new_mandate(
    tree: MandateTree,
    *,
    revoked_mandate_id: str,
    new_mandate: Optional[Mandate],
    valid_principal_ids: Iterable[str],
    at_time: str,
) -> ContinuationDecision:
    """Decide whether work may continue under a new mandate.

    Continuation requires a new mandate from a still-valid
    principal. The new mandate must be a fresh record: it must not
    reuse an existing mandate id, must not already be revoked, must
    be valid at ``at_time``, and must not hang below the revoked
    mandate or any mandate whose lineage runs through it. That last
    rule is the ban on silent inheritance and re-delegation: old
    authority does not flow into the new record by itself.

    On success the new mandate is added to ``tree``. On refusal the
    tree is unchanged.
    """
    tree.get_mandate(revoked_mandate_id)
    parse_timestamp(at_time)
    if new_mandate is None:
        return ContinuationDecision(
            revoked_mandate_id=revoked_mandate_id,
            allowed=False,
            reason_code="new_mandate_required",
            reason=(
                "Continuation requires a new mandate from a "
                "still-valid principal. No new mandate was supplied, "
                "and authority is never inherited silently."
            ),
        )
    new_id = new_mandate.mandate_id

    def refuse(code: str, reason: str) -> ContinuationDecision:
        return ContinuationDecision(
            revoked_mandate_id=revoked_mandate_id,
            allowed=False,
            reason_code=code,
            reason=reason,
            new_mandate_id=new_id,
        )

    if new_id in tree:
        return refuse(
            "new_mandate_id_reused",
            f"Mandate id {new_id} already exists. Continuation "
            "needs a fresh mandate record, not a reused one.",
        )
    if new_mandate.principal_id not in set(valid_principal_ids):
        return refuse(
            "principal_not_valid",
            f"Principal {new_mandate.principal_id} is not a "
            "still-valid principal, so the new mandate carries no "
            "authority.",
        )
    if new_mandate.revoked_at is not None:
        return refuse(
            "new_mandate_already_revoked",
            f"New mandate {new_id} was already revoked at "
            f"{new_mandate.revoked_at}.",
        )
    if not new_mandate.is_valid_at(at_time):
        return refuse(
            "new_mandate_not_valid_at_time",
            f"New mandate {new_id} is not valid at {at_time}.",
        )
    if new_mandate.parent_mandate_id is not None:
        parent_id = new_mandate.parent_mandate_id
        if parent_id not in tree:
            return refuse(
                "unknown_parent_mandate",
                f"New mandate {new_id} names parent {parent_id}, "
                "which is not in the tree. The chain of permission "
                "cannot be confirmed.",
            )
        parent_chain = tree.ancestors_of(parent_id) + (
            tree.get_mandate(parent_id),
        )
        if any(
            link.mandate_id == revoked_mandate_id
            or link.is_revoked_at(at_time)
            for link in parent_chain
        ):
            return refuse(
                "parent_authority_revoked",
                f"New mandate {new_id} hangs below mandate "
                f"{parent_id}, whose authority runs through revoked "
                f"mandate {revoked_mandate_id}. Re-delegation under "
                "revoked authority is not allowed; the new mandate "
                "must start from a still-valid principal.",
            )
    tree.add_mandate(new_mandate)
    return ContinuationDecision(
        revoked_mandate_id=revoked_mandate_id,
        allowed=True,
        reason_code="new_mandate_accepted",
        reason=(
            f"Work may continue under new mandate {new_id} from "
            f"principal {new_mandate.principal_id}. The new mandate "
            "states its own limits; nothing was inherited from the "
            f"revoked mandate {revoked_mandate_id}."
        ),
        new_mandate_id=new_id,
    )
