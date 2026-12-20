"""Tests for the shared records, hashing, signing, and evidence."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.evidence import (
    build_evidence_bundle,
    evidence_bundle_errors,
    verify_evidence_bundle,
)
from common.hashing import canonical_json, hash_inputs, hash_record, sha256_hex
from common.records import (
    AgentIdentity,
    DecisionRecord,
    Mandate,
    Operator,
    Principal,
    Sponsor,
    format_money,
    parse_timestamp,
)
from common.signing import sign_payload, verify_signature

KEY = b"test-signing-key"


def sample_mandate() -> Mandate:
    return Mandate(
        mandate_id="mandate-1",
        principal_id="principal-1",
        agent_id="agent-1",
        allowed_actions=("purchase_order",),
        max_amount_cents=2_500_000,
        valid_from="2026-12-01T00:00:00Z",
        valid_until="2027-01-31T23:59:59Z",
    )


def sample_decision() -> DecisionRecord:
    pinned = {"mandate": sample_mandate().to_dict(), "intent": None}
    return DecisionRecord(
        decision_id="decision-1",
        outcome="deny",
        reason_codes=("over_mandate_cap",),
        reasons=("Amount exceeds the mandate cap.",),
        decided_at="2026-12-19T12:00:00Z",
        checker_version="1.0.0",
        input_hashes=hash_inputs(pinned),
        input_versions={"mandate": 1, "intent": None},
        pinned_inputs=pinned,
    )


class RecordTests(unittest.TestCase):
    def test_mandate_round_trip_through_dict(self):
        mandate = sample_mandate()
        self.assertEqual(Mandate.from_dict(mandate.to_dict()), mandate)

    def test_mandate_rejects_negative_cap(self):
        with self.assertRaises(ValueError):
            Mandate(
                mandate_id="m",
                principal_id="p",
                agent_id="a",
                allowed_actions=("purchase_order",),
                max_amount_cents=-1,
                valid_from="2026-12-01T00:00:00Z",
                valid_until="2027-01-31T23:59:59Z",
            )

    def test_mandate_rejects_unknown_disposition(self):
        with self.assertRaises(ValueError):
            Mandate(
                mandate_id="m",
                principal_id="p",
                agent_id="a",
                allowed_actions=("purchase_order",),
                max_amount_cents=100,
                valid_from="2026-12-01T00:00:00Z",
                valid_until="2027-01-31T23:59:59Z",
                in_flight_disposition="ignore",
            )

    def test_timestamp_must_carry_a_time_zone(self):
        with self.assertRaises(ValueError):
            parse_timestamp("2026-12-19T12:00:00")
        parsed = parse_timestamp("2026-12-19T12:00:00Z")
        self.assertEqual(parsed.hour, 12)

    def test_format_money(self):
        self.assertEqual(format_money(6_140_000), "$61,400.00")
        self.assertEqual(format_money(2_500_000), "$25,000.00")
        self.assertEqual(format_money(5), "$0.05")
        self.assertEqual(format_money(123_456, "EUR"), "EUR 1,234.56")


class HashingTests(unittest.TestCase):
    def test_canonical_json_sorts_keys(self):
        self.assertEqual(
            canonical_json({"b": 1, "a": 2}), '{"a":2,"b":1}'
        )
        self.assertEqual(
            canonical_json({"a": 2, "b": 1}),
            canonical_json({"b": 1, "a": 2}),
        )

    def test_same_record_same_hash(self):
        self.assertEqual(
            hash_record(sample_mandate()), hash_record(sample_mandate())
        )
        self.assertEqual(len(sha256_hex("x")), 64)

    def test_missing_input_still_hashes(self):
        self.assertEqual(hash_record(None), sha256_hex(None))
        self.assertNotEqual(
            hash_record(None), hash_record(sample_mandate())
        )


class SigningTests(unittest.TestCase):
    def test_sign_and_verify(self):
        payload = {"decision_id": "decision-1", "outcome": "deny"}
        signature = sign_payload(payload, KEY)
        self.assertTrue(verify_signature(payload, KEY, signature))

    def test_tampered_payload_fails_verification(self):
        payload = {"decision_id": "decision-1", "outcome": "deny"}
        signature = sign_payload(payload, KEY)
        tampered = {"decision_id": "decision-1", "outcome": "allow"}
        self.assertFalse(verify_signature(tampered, KEY, signature))
        self.assertFalse(
            verify_signature(payload, b"other-key", signature)
        )

    def test_empty_key_is_rejected(self):
        with self.assertRaises(ValueError):
            sign_payload({"a": 1}, b"")


class EvidenceBundleTests(unittest.TestCase):
    def test_signed_bundle_verifies(self):
        bundle = build_evidence_bundle(sample_decision(), signing_key=KEY)
        self.assertTrue(verify_evidence_bundle(bundle, signing_key=KEY))
        self.assertEqual(
            evidence_bundle_errors(bundle, signing_key=KEY), []
        )

    def test_unsigned_bundle_verifies_without_key(self):
        bundle = build_evidence_bundle(sample_decision())
        self.assertNotIn("signature", bundle)
        self.assertTrue(verify_evidence_bundle(bundle))

    def test_tampered_input_is_detected(self):
        bundle = build_evidence_bundle(sample_decision(), signing_key=KEY)
        bundle["pinned_inputs"]["mandate"]["max_amount_cents"] = 9_999_999
        self.assertFalse(verify_evidence_bundle(bundle, signing_key=KEY))
        errors = evidence_bundle_errors(bundle, signing_key=KEY)
        self.assertTrue(any("hash" in error for error in errors))

    def test_signed_bundle_without_key_reports_unchecked_signature(self):
        bundle = build_evidence_bundle(sample_decision(), signing_key=KEY)
        errors = evidence_bundle_errors(bundle)
        self.assertTrue(
            any("not checked" in error for error in errors)
        )


class Chapter2RecordTests(unittest.TestCase):
    """Sponsor, operator, principal status, lifecycle states."""

    def test_sponsor_and_operator_round_trip(self):
        sponsor = Sponsor(
            sponsor_id="sponsor-1",
            display_name="Priya Nair",
            team="Procurement",
            status="left",
        )
        operator = Operator(
            operator_id="operator-1",
            display_name="Platform Team",
            team="Platform",
        )
        self.assertEqual(Sponsor.from_dict(sponsor.to_dict()), sponsor)
        self.assertEqual(
            Operator.from_dict(operator.to_dict()), operator
        )

    def test_principal_status_defaults_active_and_round_trips(self):
        principal = Principal(
            principal_id="principal-1",
            display_name="Operations Director",
            kind="person",
        )
        self.assertEqual(principal.status, "active")
        retired = Principal(
            principal_id="principal-1",
            display_name="Operations Director",
            kind="person",
            status="retired",
            version=2,
        )
        self.assertEqual(
            Principal.from_dict(retired.to_dict()), retired
        )
        # Old dictionaries without a status still load.
        old = principal.to_dict()
        del old["status"]
        self.assertEqual(Principal.from_dict(old).status, "active")

    def test_agent_identity_accepts_every_lifecycle_state(self):
        for state in (
            "created",
            "approved",
            "active",
            "suspended",
            "revoked",
            "retired",
        ):
            identity = AgentIdentity(
                agent_id="agent-1",
                display_name="Procurement Agent",
                principal_id="principal-1",
                status=state,
            )
            self.assertEqual(identity.status, state)
        with self.assertRaises(ValueError):
            AgentIdentity(
                agent_id="agent-1",
                display_name="Procurement Agent",
                principal_id="principal-1",
                status="deleted",
            )

    def test_person_records_reject_unknown_status(self):
        with self.assertRaises(ValueError):
            Sponsor(
                sponsor_id="sponsor-1",
                display_name="Priya Nair",
                team="Procurement",
                status="on_leave",
            )


if __name__ == "__main__":
    unittest.main()
