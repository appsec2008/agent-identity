"""Smoke tests for the Chapter 2 interactive web UI.

The handler logic is tested without binding a port: ``handle_api``
routes every JSON endpoint and ``render_page`` returns the page,
so these tests call both directly. The results asserted here are
the book's Chapter 2 outcomes — duplicate and clone registrations
rejected, the full lifecycle trace, the orphan list with missing
records named, and the 3600-second revocation budget with its
failing supplier-portal drill.
"""

import importlib.util
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root
sys.path.insert(0, str(_HERE))

_spec = importlib.util.spec_from_file_location(
    "chapter02_ui_server", _HERE / "server.py"
)
server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(server)

BUDGET_PAYLOAD = {
    "declared_bound_seconds": 3600,
    "publication_seconds": 300,
    "propagation_seconds": 900,
    "cache_lifetime_seconds": 1200,
    "child_expiry_seconds": 600,
    "event_kind": "full_revocation",
    "drill_publication_seconds": 250,
    "drill_propagation_seconds": 1200,
    "drill_cache_lifetime_seconds": 2100,
    "drill_child_expiry_seconds": 450,
}


def post(path, payload):
    """Call one API endpoint the way the page does."""
    return server.handle_api("POST", path, payload)


class PageTest(unittest.TestCase):
    """The page renders with all four panels and the disclaimer."""

    @classmethod
    def setUpClass(cls):
        cls.page = server.render_page()

    def test_page_has_four_panels(self):
        for panel_id in (
            "registration",
            "lifecycle",
            "orphans",
            "budget",
        ):
            self.assertIn(f'id="{panel_id}"', self.page)
        self.assertIn(
            "Creating, Managing, and Retiring Agent Identities",
            self.page,
        )

    def test_page_uses_book_colours(self):
        self.assertIn("#1b2a3a", self.page)  # navy headings
        self.assertIn("--cream", self.page)  # cream background
        self.assertIn("--clay", self.page)  # clay accent

    def test_page_has_disclaimer_footer(self):
        self.assertIn("Disclaimer", self.page)
        self.assertIn(
            "do not put it directly into production", self.page
        )
        self.assertIn("security testing", self.page)
        self.assertIn("performance testing", self.page)
        self.assertIn("integration testing", self.page)
        self.assertIn("local simulation", self.page)

    def test_page_loads_nothing_from_the_network(self):
        self.assertNotIn('src="http', self.page)
        self.assertNotIn('href="http', self.page)
        self.assertNotIn("@import", self.page)

    def test_page_offers_the_book_presets(self):
        for preset in (
            "duplicate",
            "clone_same_id",
            "full_lifecycle",
            "revoked_return",
            "sponsor_left",
            "scope_downgrade",
        ):
            self.assertIn(preset, self.page)


class RegistrationPanelTest(unittest.TestCase):
    def decide(self, scenario, **fields):
        status, data = post(
            "/api/registration", {"scenario": scenario, **fields}
        )
        self.assertEqual(status, 200, data)
        return data

    def test_new_agent_registers_created(self):
        data = self.decide("register_new")
        self.assertTrue(data["accepted"])
        self.assertEqual(data["record"]["state"], "created")
        self.assertEqual(
            data["record"]["agent_id"], "agent-catalogue-01"
        )

    def test_duplicate_and_clones_rejected(self):
        self.assertEqual(
            self.decide("duplicate")["reason_code"],
            "duplicate_registration",
        )
        self.assertEqual(
            self.decide("clone_same_id")["reason_code"],
            "clone_rejected",
        )
        self.assertEqual(
            self.decide("clone_new_id")["reason_code"],
            "clone_rejected",
        )

    def test_missing_sponsor_and_retired_reuse_rejected(self):
        self.assertEqual(
            self.decide("missing_sponsor")["reason_code"],
            "missing_sponsor_record",
        )
        data = self.decide("retired_id_reuse")
        self.assertFalse(data["accepted"])
        self.assertEqual(data["reason_code"], "retired_id_reused")
        self.assertEqual(
            data["existing_agent"]["state"], "retired"
        )


class LifecyclePanelTest(unittest.TestCase):
    def run_scenario(self, scenario):
        status, data = post(
            "/api/lifecycle", {"scenario": scenario}
        )
        self.assertEqual(status, 200, data)
        return data

    def test_full_lifecycle_trace(self):
        data = self.run_scenario("full_lifecycle")
        self.assertEqual(
            [row["state_after"] for row in data["trace"]],
            ["created", "approved", "active", "suspended",
             "active", "retired"],
        )
        self.assertTrue(data["history_verifies"])
        # The operator's restart attempt was refused mid-trace.
        refused = [
            step for step in data["steps"] if not step["accepted"]
        ]
        self.assertEqual(len(refused), 1)
        self.assertEqual(
            refused[0]["reason_code"],
            "actor_not_authorised_for_transition",
        )

    def test_skip_approval_and_revoked_return_refused(self):
        data = self.run_scenario("skip_approval")
        self.assertFalse(data["steps"][0]["accepted"])
        self.assertEqual(
            data["steps"][0]["reason_code"], "illegal_transition"
        )
        data = self.run_scenario("revoked_return")
        codes = [step["reason_code"] for step in data["steps"]]
        self.assertIn("illegal_transition", codes)
        self.assertEqual(
            data["final_record"]["state"], "retired"
        )

    def test_retire_unconfirmed_then_confirmed(self):
        data = self.run_scenario("retire_unconfirmed")
        self.assertEqual(
            data["steps"][0]["reason_code"],
            "retirement_confirmations_missing",
        )
        self.assertTrue(data["steps"][1]["accepted"])

    def test_successor_inherits_no_live_authority(self):
        data = self.run_scenario("successor")
        step = data["steps"][-1]
        self.assertTrue(step["accepted"])
        self.assertFalse(step["live_authority_inherited"])
        self.assertTrue(step["requires_new_mandate"])
        self.assertFalse(step["can_act"])
        self.assertIn(
            "evidence-bundle-order-61400",
            step["inherited_record_ids"],
        )


class OrphanPanelTest(unittest.TestCase):
    def run_orphans(self, **fields):
        status, data = post("/api/orphans", fields)
        self.assertEqual(status, 200, data)
        return data

    def test_healthy_registry_has_no_orphans(self):
        data = self.run_orphans()
        self.assertEqual(data["findings"], [])
        self.assertEqual(data["orphan_count"], 0)

    def test_sponsor_left_and_legacy_agent_listed(self):
        data = self.run_orphans(
            sponsor_left=True, include_legacy=True
        )
        self.assertEqual(data["orphan_count"], 2)
        codes = {
            (f["agent_id"], f["reason_code"])
            for f in data["findings"]
        }
        self.assertIn(
            ("agent-procurement-01", "sponsor_left"), codes
        )
        self.assertIn(
            ("agent-legacy-07", "principal_record_missing"), codes
        )
        self.assertIn(
            ("agent-legacy-07", "sponsor_record_missing"), codes
        )

    def test_new_sponsor_clears_the_finding(self):
        data = self.run_orphans(
            sponsor_left=True, assign_new_sponsor=True
        )
        self.assertTrue(data["handover"]["accepted"])
        self.assertEqual(data["findings"], [])
        self.assertEqual(
            len(data["findings_before_handover"]), 1
        )

    def test_principal_retired_and_operator_left(self):
        data = self.run_orphans(
            principal_retired=True, operator_left=True
        )
        self.assertEqual(
            [f["reason_code"] for f in data["findings"]],
            ["principal_record_retired", "operator_left"],
        )


class BudgetPanelTest(unittest.TestCase):
    def test_case_budget_and_failing_drill(self):
        status, data = post("/api/budget", BUDGET_PAYLOAD)
        self.assertEqual(status, 200, data)
        self.assertTrue(data["verdict"]["within_bound"])
        self.assertEqual(data["verdict"]["total_seconds"], 3000)
        self.assertEqual(data["verdict"]["headroom_seconds"], 600)
        self.assertFalse(data["drill"]["passed"])
        self.assertEqual(
            data["drill"]["measured_total_seconds"], 4000
        )
        self.assertEqual(data["drill"]["overrun_seconds"], 400)

    def test_passing_drill_and_downgrade_event(self):
        payload = dict(
            BUDGET_PAYLOAD,
            drill_publication_seconds=200,
            drill_propagation_seconds=675,
            drill_cache_lifetime_seconds=1000,
            drill_child_expiry_seconds=400,
        )
        status, data = post("/api/budget", payload)
        self.assertEqual(status, 200, data)
        self.assertTrue(data["drill"]["passed"])
        payload = dict(
            BUDGET_PAYLOAD, event_kind="scope_downgrade"
        )
        status, data = post("/api/budget", payload)
        self.assertEqual(status, 200, data)
        self.assertFalse(data["drill"]["passed"])
        self.assertIn("scope downgrade", data["drill"]["reason"])


class BadInputTest(unittest.TestCase):
    def test_health(self):
        status, data = server.handle_api("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data, {"status": "ok", "chapter": 2})

    def test_unknown_scenario_is_a_plain_400(self):
        status, data = post(
            "/api/lifecycle", {"scenario": "explode"}
        )
        self.assertEqual(status, 400)
        self.assertIn("scenario", data["error"])

    def test_negative_seconds_is_a_plain_400(self):
        payload = dict(BUDGET_PAYLOAD, cache_lifetime_seconds=-5)
        status, data = post("/api/budget", payload)
        self.assertEqual(status, 400)
        self.assertIn("cache_lifetime_seconds", data["error"])

    def test_unknown_endpoint_and_wrong_method(self):
        self.assertEqual(
            server.handle_api("POST", "/api/nope", {})[0], 404
        )
        self.assertEqual(
            server.handle_api("GET", "/api/budget")[0], 405
        )


if __name__ == "__main__":
    unittest.main()
