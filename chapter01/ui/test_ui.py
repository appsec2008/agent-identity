"""Smoke tests for the Chapter 1 interactive web UI.

The handler logic is tested without binding a port: ``handle_api``
routes every JSON endpoint and ``render_page`` returns the page,
so these tests call both directly. The decisions asserted here are
the book's Chapter 1 results — $61,400 denied, $18,400 allowed,
$23,000 ask-a-person, intent widening denied, missing session
context escalated, and the revocation cascade with and without
enforcement-point receipt.
"""

import importlib.util
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))  # repository root, for common
sys.path.insert(0, str(_HERE))  # this folder

_spec = importlib.util.spec_from_file_location(
    "chapter01_ui_server", _HERE / "server.py"
)
server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(server)


def post(path, payload):
    """Call one API endpoint the way the page does."""
    status, data = server.handle_api("POST", path, payload)
    return status, data


class PageTest(unittest.TestCase):
    """The page renders with all three panels and the disclaimer."""

    @classmethod
    def setUpClass(cls):
        cls.page = server.render_page()

    def test_page_has_three_panels(self):
        for panel_id in ("procurement", "checker", "cascade"):
            self.assertIn(f'id="{panel_id}"', self.page)
        self.assertIn("Why Agents Need Their Own Identity", self.page)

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

    def test_page_loads_nothing_from_the_network(self):
        self.assertNotIn('src="http', self.page)
        self.assertNotIn('href="http', self.page)
        self.assertNotIn("@import", self.page)

    def test_page_offers_the_book_presets(self):
        for preset in ("61400,25000", "18400,25000", "23000,25000"):
            self.assertIn(preset, self.page)
        self.assertIn("Revoke parent mandate", self.page)


class ProcurementPanelTest(unittest.TestCase):
    """Panel 1 returns the running case's decisions and evidence."""

    def decide(self, amount, cap="25000"):
        status, data = post(
            "/api/procurement", {"amount": amount, "cap": cap}
        )
        self.assertEqual(status, 200, data)
        return data

    def test_large_order_denied(self):
        data = self.decide("61400")
        self.assertEqual(data["outcome"], "deny")
        self.assertEqual(data["reason_codes"], ["over_mandate_cap"])
        self.assertTrue(data["signature_present"])

    def test_within_cap_order_allowed(self):
        data = self.decide("18400")
        self.assertEqual(data["outcome"], "allow")
        self.assertEqual(data["reason_codes"], ["within_mandate"])

    def test_near_limit_order_asks_a_person(self):
        data = self.decide("23000")
        self.assertEqual(data["outcome"], "ask_a_person")
        self.assertEqual(data["reason_codes"], ["near_mandate_limit"])

    def test_reader_can_raise_the_cap(self):
        data = self.decide("61400", cap="100000")
        self.assertEqual(data["outcome"], "allow")

    def test_bundle_verifies_and_decision_replays(self):
        data = self.decide("61400")
        status, verified = post(
            "/api/procurement/verify",
            {"evidence_bundle": data["evidence_bundle"]},
        )
        self.assertEqual(status, 200)
        self.assertTrue(verified["verified"])
        self.assertEqual(verified["errors"], [])
        status, replayed = post(
            "/api/procurement/replay", {"decision": data["decision"]}
        )
        self.assertEqual(status, 200)
        self.assertTrue(replayed["matches"])
        self.assertEqual(replayed["replayed_outcome"], "deny")

    def test_tampered_bundle_fails_verification(self):
        data = self.decide("61400")
        bundle = data["evidence_bundle"]
        bundle["pinned_inputs"]["action"]["amount_cents"] = 100
        bundle["decision"]["pinned_inputs"]["action"][
            "amount_cents"
        ] = 100
        status, verified = post(
            "/api/procurement/verify", {"evidence_bundle": bundle}
        )
        self.assertEqual(status, 200)
        self.assertFalse(verified["verified"])
        self.assertTrue(verified["errors"])


class CheckerPanelTest(unittest.TestCase):
    """Panel 2 escalates missing and conflicting pinned inputs."""

    def decide(self, **overrides):
        payload = {
            "amount": "18400",
            "intent_ceiling": "",
            "session_context": "present",
            "ontology": "match",
        }
        payload.update(overrides)
        status, data = post("/api/checker", payload)
        self.assertEqual(status, 200, data)
        return data

    def test_all_inputs_agree_allows(self):
        data = self.decide()
        self.assertEqual(data["outcome"], "allow")
        self.assertEqual(len(data["input_hashes"]), 9)
        for digest in data["input_hashes"].values():
            self.assertEqual(len(digest), 64)

    def test_intent_widening_denied(self):
        data = self.decide(intent_ceiling="40000")
        self.assertEqual(data["outcome"], "deny")
        self.assertIn("intent_widens_permission", data["reason_codes"])

    def test_intent_narrowing_binds(self):
        data = self.decide(intent_ceiling="10000")
        self.assertEqual(data["outcome"], "deny")
        self.assertIn("over_intent_limit", data["reason_codes"])

    def test_missing_session_context_asks_a_person(self):
        data = self.decide(session_context="absent")
        self.assertEqual(data["outcome"], "ask_a_person")
        self.assertIn("missing_session_context", data["reason_codes"])

    def test_ontology_conflict_asks_a_person(self):
        data = self.decide(ontology="conflict")
        self.assertEqual(data["outcome"], "ask_a_person")
        self.assertIn(
            "ontology_version_conflict", data["reason_codes"]
        )


class CascadePanelTest(unittest.TestCase):
    """Panel 3 shows revocation, dispositions, and the receipt gap."""

    def state(self, revoked, receipt_received=True):
        status, data = post(
            "/api/cascade",
            {"revoked": revoked, "receipt_received": receipt_received},
        )
        self.assertEqual(status, 200, data)
        return data

    def test_before_revocation_new_action_allowed(self):
        data = self.state(revoked=False)
        self.assertTrue(
            all(node["status"] == "active" for node in data["tree"])
        )
        self.assertTrue(data["new_action"]["allowed"])
        self.assertEqual(
            data["new_action"]["reason_code"], "mandate_valid"
        )
        self.assertIsNone(data["report"])

    def test_revocation_removes_authority_from_subtree(self):
        data = self.state(revoked=True, receipt_received=True)
        statuses = {
            node["mandate_id"]: node["status"] for node in data["tree"]
        }
        self.assertEqual(statuses["mandate-root"], "revoked")
        self.assertEqual(statuses["mandate-buying"], "authority_lost")
        self.assertEqual(
            statuses["mandate-buying-eu"], "authority_lost"
        )
        self.assertEqual(statuses["mandate-shipping"], "authority_lost")
        self.assertEqual(
            data["report"]["affected_mandate_ids"],
            [
                "mandate-root",
                "mandate-buying",
                "mandate-shipping",
                "mandate-buying-eu",
            ],
        )

    def test_in_flight_dispositions_and_completed_work(self):
        data = self.state(revoked=True)
        dispositions = {
            work["work_id"]: work["disposition"]
            for work in data["in_flight"]
        }
        self.assertEqual(
            dispositions,
            {
                "work-draft": "abort",
                "work-open": "complete",
                "work-shipment": "compensate",
            },
        )
        self.assertTrue(
            all(work["applied"] for work in data["in_flight"])
        )
        completed = data["completed"][0]
        self.assertTrue(completed["stands"])
        self.assertEqual(
            completed["revocation_recorded_at"],
            "2026-12-19T12:00:00Z",
        )

    def test_new_action_denied_after_receipt(self):
        data = self.state(revoked=True, receipt_received=True)
        self.assertFalse(data["new_action"]["allowed"])
        self.assertEqual(
            data["new_action"]["reason_code"], "mandate_revoked"
        )

    def test_receipt_gap_reported_plainly(self):
        data = self.state(revoked=True, receipt_received=False)
        self.assertTrue(data["new_action"]["allowed"])
        self.assertEqual(
            data["new_action"]["reason_code"],
            "revocation_not_yet_received",
        )
        self.assertIn("has not received", data["new_action"]["reason"])


class BadInputTest(unittest.TestCase):
    """Bad browser input is a plain-language 400, never a crash."""

    def test_negative_amount_rejected(self):
        status, data = post(
            "/api/procurement", {"amount": "-5", "cap": "25000"}
        )
        self.assertEqual(status, 400)
        self.assertIn("must not be negative", data["error"])

    def test_non_numeric_amount_rejected(self):
        status, data = post(
            "/api/checker", {"amount": "a lot"}
        )
        self.assertEqual(status, 400)
        self.assertIn("dollar amount", data["error"])

    def test_unknown_endpoint_is_404(self):
        status, _ = post("/api/nope", {})
        self.assertEqual(status, 404)

    def test_wrong_method_is_405(self):
        status, _ = server.handle_api("GET", "/api/checker", {})
        self.assertEqual(status, 405)

    def test_health_endpoint(self):
        status, data = server.handle_api("GET", "/api/health", {})
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")


if __name__ == "__main__":
    unittest.main()
