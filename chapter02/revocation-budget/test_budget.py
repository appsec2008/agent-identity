"""Tests for the Chapter 2 revocation budget and drill."""

import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root
sys.path.insert(0, str(_HERE))

from budget import (  # noqa: E402
    EVENT_FULL_REVOCATION,
    EVENT_SCOPE_DOWNGRADE,
    DrillMeasurement,
    RevocationBudget,
    calculate_budget,
    case_budget,
    judge_drill,
    judge_drills,
    revocation_event_requires_budget,
    slowest_point,
)


class BudgetCalculationTest(unittest.TestCase):
    def test_case_budget_fits_with_headroom(self):
        verdict = calculate_budget(case_budget())
        self.assertTrue(verdict.within_bound)
        self.assertEqual(verdict.total_seconds, 3000)
        self.assertEqual(verdict.declared_bound_seconds, 3600)
        self.assertEqual(verdict.headroom_seconds, 600)
        self.assertEqual(verdict.largest_stage, "cache_lifetime")
        self.assertEqual(verdict.largest_stage_seconds, 1200)

    def test_exact_fit_states_zero_headroom(self):
        budget = RevocationBudget(
            declared_bound_seconds=3000,
            publication_seconds=300,
            propagation_seconds=900,
            cache_lifetime_seconds=1200,
            child_expiry_seconds=600,
        )
        verdict = calculate_budget(budget)
        self.assertTrue(verdict.within_bound)
        self.assertEqual(verdict.headroom_seconds, 0)
        self.assertIn("zero headroom", verdict.reason)

    def test_over_bound_names_largest_stage(self):
        budget = RevocationBudget(
            declared_bound_seconds=3600,
            publication_seconds=300,
            propagation_seconds=1350,
            cache_lifetime_seconds=2400,
            child_expiry_seconds=600,
        )
        verdict = calculate_budget(budget)
        self.assertFalse(verdict.within_bound)
        self.assertEqual(verdict.total_seconds, 4650)
        self.assertEqual(verdict.headroom_seconds, -1050)
        self.assertEqual(verdict.largest_stage, "cache_lifetime")
        self.assertIn("1050 seconds over", verdict.reason)

    def test_negative_stage_rejected(self):
        with self.assertRaises(ValueError):
            RevocationBudget(
                declared_bound_seconds=3600,
                publication_seconds=-1,
                propagation_seconds=900,
                cache_lifetime_seconds=1200,
                child_expiry_seconds=600,
            )

    def test_scope_downgrade_counts_as_revocation_event(self):
        self.assertTrue(
            revocation_event_requires_budget(EVENT_FULL_REVOCATION)
        )
        self.assertTrue(
            revocation_event_requires_budget(EVENT_SCOPE_DOWNGRADE)
        )
        self.assertFalse(
            revocation_event_requires_budget("display_name_change")
        )


class DrillTest(unittest.TestCase):
    def test_drill_inside_allocations_passes(self):
        verdict = judge_drill(
            case_budget(),
            DrillMeasurement(
                enforcement_point_id="point-orders",
                publication_seconds=200,
                propagation_seconds=675,
                cache_lifetime_seconds=1000,
                child_expiry_seconds=400,
            ),
        )
        self.assertTrue(verdict.passed)
        self.assertEqual(verdict.measured_total_seconds, 2275)
        self.assertEqual(verdict.overrun_seconds, 0)
        self.assertEqual(verdict.stage_overruns, {})

    def test_drill_passing_on_headroom_reports_stage_overrun(self):
        verdict = judge_drill(
            case_budget(),
            DrillMeasurement(
                enforcement_point_id="point-orders",
                publication_seconds=250,
                propagation_seconds=1200,
                cache_lifetime_seconds=1100,
                child_expiry_seconds=500,
            ),
        )
        self.assertTrue(verdict.passed)
        self.assertEqual(verdict.measured_total_seconds, 3050)
        self.assertEqual(
            verdict.stage_overruns, {"propagation": 300}
        )
        self.assertIn("headroom", verdict.reason)

    def test_slow_cache_fails_the_drill(self):
        verdict = judge_drill(
            case_budget(),
            DrillMeasurement(
                enforcement_point_id="point-supplier-portal",
                publication_seconds=250,
                propagation_seconds=1200,
                cache_lifetime_seconds=2100,
                child_expiry_seconds=450,
            ),
        )
        self.assertFalse(verdict.passed)
        self.assertEqual(verdict.measured_total_seconds, 4000)
        self.assertEqual(verdict.overrun_seconds, 400)
        self.assertEqual(
            verdict.stage_overruns,
            {"propagation": 300, "cache_lifetime": 900},
        )
        self.assertIn("claim, not a measurement", verdict.reason)

    def test_scope_downgrade_drill_uses_same_bound(self):
        verdict = judge_drill(
            case_budget(),
            DrillMeasurement(
                enforcement_point_id="point-orders",
                publication_seconds=250,
                propagation_seconds=1200,
                cache_lifetime_seconds=2100,
                child_expiry_seconds=450,
                event_kind=EVENT_SCOPE_DOWNGRADE,
            ),
        )
        self.assertFalse(verdict.passed)
        self.assertIn("scope downgrade", verdict.reason)

    def test_slowest_point_decides_and_sorts_first(self):
        measurements = (
            DrillMeasurement(
                enforcement_point_id="point-orders",
                publication_seconds=200,
                propagation_seconds=675,
                cache_lifetime_seconds=1000,
                child_expiry_seconds=400,
            ),
            DrillMeasurement(
                enforcement_point_id="point-supplier-portal",
                publication_seconds=250,
                propagation_seconds=1200,
                cache_lifetime_seconds=2100,
                child_expiry_seconds=450,
            ),
        )
        verdicts = judge_drills(case_budget(), measurements)
        self.assertEqual(
            verdicts[0].enforcement_point_id,
            "point-supplier-portal",
        )
        self.assertFalse(verdicts[0].passed)
        self.assertTrue(verdicts[1].passed)
        self.assertEqual(
            slowest_point(measurements).enforcement_point_id,
            "point-supplier-portal",
        )
        self.assertIsNone(slowest_point(()))


if __name__ == "__main__":
    unittest.main()
