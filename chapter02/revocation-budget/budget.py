"""Revocation budget calculation and drill timing.

This module implements the Chapter 2 Revocation Budget Method. At
registration the sponsor declares a bound: the longest time the
organisation accepts between deciding to revoke an agent and every
enforcement point turning the agent away. The bound is divided
across the four stages that consume it:

- publication: writing the revocation where readers can fetch it;
- propagation: delivering it to every enforcement point;
- cache lifetime: how long a point may keep using a cached
  "still valid" answer after the revocation arrives;
- child expiry: how long already-issued child credentials and
  sub-mandates remain usable after the parent is revoked.

The four stages run in sequence for the slowest enforcement point,
so the budget arithmetic is a sum, and the sum must fit inside the
declared bound with headroom to spare. A budget that only fits on
paper is then tested by a drill: measured stage times from a real
revocation exercise, compared stage by stage and in total against
the declared values. Chapter 4 measures live mechanisms; this
chapter states the method and the arithmetic the measurements
must satisfy.

A scope downgrade — narrowing what an agent may do, for example
lowering its spend cap — counts as a revocation event. The old,
wider permission must stop working within the same bound, so the
same budget and the same drill apply.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

STAGE_PUBLICATION = "publication"
STAGE_PROPAGATION = "propagation"
STAGE_CACHE = "cache_lifetime"
STAGE_CHILD_EXPIRY = "child_expiry"
ALL_STAGES = (
    STAGE_PUBLICATION,
    STAGE_PROPAGATION,
    STAGE_CACHE,
    STAGE_CHILD_EXPIRY,
)

EVENT_FULL_REVOCATION = "full_revocation"
EVENT_SCOPE_DOWNGRADE = "scope_downgrade"
ALL_REVOCATION_EVENTS = (
    EVENT_FULL_REVOCATION,
    EVENT_SCOPE_DOWNGRADE,
)

# The running case values declared at registration (Chapter 2,
# Figure 2.7): a 3600-second (60-minute) bound divided across
# the four stages: 300 + 900 + 1200 + 600 = 3000 seconds,
# leaving 600 seconds of headroom.
CASE_DECLARED_BOUND_SECONDS = 3600
CASE_PUBLICATION_SECONDS = 300
CASE_PROPAGATION_SECONDS = 900
CASE_CACHE_SECONDS = 1200
CASE_CHILD_EXPIRY_SECONDS = 600


def _require_seconds(name: str, value: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be a whole number of seconds")
    if value < 0:
        raise ValueError(f"{name} must not be negative")


@dataclass(frozen=True)
class RevocationBudget:
    """One declared revocation bound, divided across four stages."""

    declared_bound_seconds: int
    publication_seconds: int
    propagation_seconds: int
    cache_lifetime_seconds: int
    child_expiry_seconds: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.declared_bound_seconds, int)
            or isinstance(self.declared_bound_seconds, bool)
            or self.declared_bound_seconds <= 0
        ):
            raise ValueError(
                "declared_bound_seconds must be a positive whole "
                "number of seconds"
            )
        _require_seconds(
            "publication_seconds", self.publication_seconds
        )
        _require_seconds(
            "propagation_seconds", self.propagation_seconds
        )
        _require_seconds(
            "cache_lifetime_seconds", self.cache_lifetime_seconds
        )
        _require_seconds(
            "child_expiry_seconds", self.child_expiry_seconds
        )

    def stage_seconds(self) -> dict[str, int]:
        """Return the four stage allocations, in stage order."""
        return {
            STAGE_PUBLICATION: self.publication_seconds,
            STAGE_PROPAGATION: self.propagation_seconds,
            STAGE_CACHE: self.cache_lifetime_seconds,
            STAGE_CHILD_EXPIRY: self.child_expiry_seconds,
        }

    def total_seconds(self) -> int:
        """Return the sum of the four stage allocations."""
        return sum(self.stage_seconds().values())

    def headroom_seconds(self) -> int:
        """Seconds left inside the bound; negative when over."""
        return self.declared_bound_seconds - self.total_seconds()

    def to_dict(self) -> dict[str, Any]:
        return {
            "declared_bound_seconds": self.declared_bound_seconds,
            "publication_seconds": self.publication_seconds,
            "propagation_seconds": self.propagation_seconds,
            "cache_lifetime_seconds": self.cache_lifetime_seconds,
            "child_expiry_seconds": self.child_expiry_seconds,
            "total_seconds": self.total_seconds(),
            "headroom_seconds": self.headroom_seconds(),
        }


@dataclass(frozen=True)
class BudgetVerdict:
    """Whether one budget fits inside its declared bound."""

    within_bound: bool
    total_seconds: int
    declared_bound_seconds: int
    headroom_seconds: int
    largest_stage: str
    largest_stage_seconds: int
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "within_bound": self.within_bound,
            "total_seconds": self.total_seconds,
            "declared_bound_seconds": self.declared_bound_seconds,
            "headroom_seconds": self.headroom_seconds,
            "largest_stage": self.largest_stage,
            "largest_stage_seconds": self.largest_stage_seconds,
            "reason": self.reason,
        }


def calculate_budget(budget: RevocationBudget) -> BudgetVerdict:
    """Add the four stages and judge the sum against the bound.

    The stages run in sequence for the slowest enforcement point,
    so they add. A total equal to the bound fits with zero
    headroom, which the verdict states plainly: one slow delivery
    breaks it. A total over the bound names the largest stage,
    because that is where the seconds must come from.
    """
    stages = budget.stage_seconds()
    total = budget.total_seconds()
    headroom = budget.headroom_seconds()
    largest_stage = max(stages, key=lambda stage: stages[stage])
    if headroom > 0:
        reason = (
            f"The four stages total {total} seconds inside the "
            f"declared bound of {budget.declared_bound_seconds} "
            f"seconds, leaving {headroom} seconds of headroom."
        )
    elif headroom == 0:
        reason = (
            f"The four stages total {total} seconds, exactly the "
            "declared bound. The budget fits with zero headroom: "
            "one slow delivery breaks it."
        )
    else:
        reason = (
            f"The four stages total {total} seconds, "
            f"{-headroom} seconds over the declared bound of "
            f"{budget.declared_bound_seconds} seconds. The "
            f"largest stage is {largest_stage} at "
            f"{stages[largest_stage]} seconds; the seconds must "
            "come from there, or the sponsor must declare a "
            "longer bound and own the longer exposure."
        )
    return BudgetVerdict(
        within_bound=headroom >= 0,
        total_seconds=total,
        declared_bound_seconds=budget.declared_bound_seconds,
        headroom_seconds=headroom,
        largest_stage=largest_stage,
        largest_stage_seconds=stages[largest_stage],
        reason=reason,
    )


def case_budget() -> RevocationBudget:
    """Return the running case budget declared at registration."""
    return RevocationBudget(
        declared_bound_seconds=CASE_DECLARED_BOUND_SECONDS,
        publication_seconds=CASE_PUBLICATION_SECONDS,
        propagation_seconds=CASE_PROPAGATION_SECONDS,
        cache_lifetime_seconds=CASE_CACHE_SECONDS,
        child_expiry_seconds=CASE_CHILD_EXPIRY_SECONDS,
    )


def revocation_event_requires_budget(event_kind: str) -> bool:
    """Return True when an event must meet the revocation budget.

    A full revocation and a scope downgrade both require it: after
    a downgrade, the old wider permission must stop working within
    the same bound. Anything else is not a revocation event.
    """
    return event_kind in ALL_REVOCATION_EVENTS


@dataclass(frozen=True)
class DrillMeasurement:
    """Measured stage times from one revocation drill.

    ``enforcement_point_id`` names the slowest point the drill
    observed, because the bound must hold at every point, and the
    slowest point is the one that decides.
    """

    enforcement_point_id: str
    publication_seconds: int
    propagation_seconds: int
    cache_lifetime_seconds: int
    child_expiry_seconds: int
    event_kind: str = EVENT_FULL_REVOCATION

    def __post_init__(self) -> None:
        if (
            not isinstance(self.enforcement_point_id, str)
            or not self.enforcement_point_id.strip()
        ):
            raise ValueError(
                "enforcement_point_id must be a non-empty string"
            )
        if self.event_kind not in ALL_REVOCATION_EVENTS:
            raise ValueError(
                "event_kind must be one of "
                + ", ".join(ALL_REVOCATION_EVENTS)
            )
        _require_seconds(
            "publication_seconds", self.publication_seconds
        )
        _require_seconds(
            "propagation_seconds", self.propagation_seconds
        )
        _require_seconds(
            "cache_lifetime_seconds", self.cache_lifetime_seconds
        )
        _require_seconds(
            "child_expiry_seconds", self.child_expiry_seconds
        )

    def stage_seconds(self) -> dict[str, int]:
        """Return the four measured stage times, in stage order."""
        return {
            STAGE_PUBLICATION: self.publication_seconds,
            STAGE_PROPAGATION: self.propagation_seconds,
            STAGE_CACHE: self.cache_lifetime_seconds,
            STAGE_CHILD_EXPIRY: self.child_expiry_seconds,
        }

    def total_seconds(self) -> int:
        """Return the measured end-to-end revocation time."""
        return sum(self.stage_seconds().values())


@dataclass(frozen=True)
class DrillVerdict:
    """Whether one drill met the declared budget, stage by stage."""

    passed: bool
    enforcement_point_id: str
    event_kind: str
    measured_total_seconds: int
    declared_bound_seconds: int
    overrun_seconds: int
    stage_overruns: dict[str, int]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "enforcement_point_id": self.enforcement_point_id,
            "event_kind": self.event_kind,
            "measured_total_seconds": self.measured_total_seconds,
            "declared_bound_seconds": self.declared_bound_seconds,
            "overrun_seconds": self.overrun_seconds,
            "stage_overruns": dict(self.stage_overruns),
            "reason": self.reason,
        }


def judge_drill(
    budget: RevocationBudget, measurement: DrillMeasurement
) -> DrillVerdict:
    """Judge one drill measurement against the declared budget.

    The drill passes only when the measured total fits inside the
    declared bound. Stage overruns are reported even when the
    total passes, because a stage that overran its allocation was
    saved by another stage's headroom, and headroom is not a plan.
    """
    allocated = budget.stage_seconds()
    measured = measurement.stage_seconds()
    stage_overruns = {
        stage: measured[stage] - allocated[stage]
        for stage in ALL_STAGES
        if measured[stage] > allocated[stage]
    }
    total = measurement.total_seconds()
    overrun = total - budget.declared_bound_seconds
    passed = overrun <= 0
    event_words = (
        "revocation"
        if measurement.event_kind == EVENT_FULL_REVOCATION
        else "scope downgrade"
    )
    if passed and not stage_overruns:
        reason = (
            f"The {event_words} drill at "
            f"{measurement.enforcement_point_id} took {total} "
            f"seconds, inside the declared bound of "
            f"{budget.declared_bound_seconds} seconds, and every "
            "stage met its allocation."
        )
    elif passed:
        over = ", ".join(
            f"{stage} by {seconds} seconds"
            for stage, seconds in stage_overruns.items()
        )
        reason = (
            f"The {event_words} drill at "
            f"{measurement.enforcement_point_id} took {total} "
            f"seconds, inside the declared bound of "
            f"{budget.declared_bound_seconds} seconds, but these "
            f"stages overran their allocations: {over}. Other "
            "stages' headroom covered them this time."
        )
    else:
        over = ", ".join(
            f"{stage} by {seconds} seconds"
            for stage, seconds in stage_overruns.items()
        ) or "no single stage, the allocations themselves"
        reason = (
            f"The {event_words} drill at "
            f"{measurement.enforcement_point_id} took {total} "
            f"seconds, {overrun} seconds over the declared bound "
            f"of {budget.declared_bound_seconds} seconds. "
            f"Overrunning stages: {over}. Until a drill passes, "
            "the declared bound is a claim, not a measurement."
        )
    return DrillVerdict(
        passed=passed,
        enforcement_point_id=measurement.enforcement_point_id,
        event_kind=measurement.event_kind,
        measured_total_seconds=total,
        declared_bound_seconds=budget.declared_bound_seconds,
        overrun_seconds=max(overrun, 0),
        stage_overruns=stage_overruns,
        reason=reason,
    )


def judge_drills(
    budget: RevocationBudget,
    measurements: tuple[DrillMeasurement, ...],
) -> tuple[DrillVerdict, ...]:
    """Judge every drill measurement, slowest point first.

    The bound must hold at every enforcement point, so the
    verdicts are ordered with the slowest measured total first:
    the first row is the one that decides whether the declared
    bound is true.
    """
    verdicts = [
        judge_drill(budget, measurement)
        for measurement in measurements
    ]
    verdicts.sort(
        key=lambda verdict: verdict.measured_total_seconds,
        reverse=True,
    )
    return tuple(verdicts)


def slowest_point(
    measurements: tuple[DrillMeasurement, ...],
) -> Optional[DrillMeasurement]:
    """Return the measurement with the longest total, or None."""
    if not measurements:
        return None
    return max(
        measurements, key=lambda measurement: measurement.total_seconds()
    )
