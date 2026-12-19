"""Evidence bundles: one JSON-ready package per decision.

An evidence bundle holds the decision record, the full pinned
inputs the checker saw, the hash of each input, a hash of the
whole bundle, and optionally a signature over the bundle. A reader
with the bundle can check three things without trusting the
producer:

1. Each pinned input still hashes to the value the decision cited.
2. The bundle hash still matches the bundle contents.
3. The signature, when present, is valid for the signing key.

Re-running the checker on the pinned inputs (replay) is the fourth
check; it lives with the checker in Chapter 1 because only the
checker knows the decision rules.
"""

from __future__ import annotations

import copy
from typing import Any, Optional

from common.hashing import hash_inputs, sha256_hex
from common.records import DecisionRecord
from common.signing import sign_payload, verify_signature

BUNDLE_VERSION = "1.0"


def _bundle_core(bundle: dict[str, Any]) -> dict[str, Any]:
    """Return the part of a bundle covered by its hash and signature."""
    return {
        "bundle_version": bundle.get("bundle_version"),
        "decision": bundle.get("decision"),
        "pinned_inputs": bundle.get("pinned_inputs"),
        "input_hashes": bundle.get("input_hashes"),
    }


def build_evidence_bundle(
    decision: DecisionRecord,
    signing_key: Optional[bytes] = None,
) -> dict[str, Any]:
    """Build an evidence bundle for one decision record.

    When ``signing_key`` is given, the bundle carries a signature.
    The key is used for signing only; it is never stored in the
    bundle.
    """
    bundle: dict[str, Any] = {
        "bundle_version": BUNDLE_VERSION,
        "decision": decision.to_dict(),
        "pinned_inputs": copy.deepcopy(decision.pinned_inputs),
        "input_hashes": dict(decision.input_hashes),
    }
    bundle["bundle_hash"] = sha256_hex(_bundle_core(bundle))
    if signing_key is not None:
        bundle["signature"] = sign_payload(
            _bundle_core(bundle), signing_key
        )
    return bundle


def evidence_bundle_errors(
    bundle: dict[str, Any],
    signing_key: Optional[bytes] = None,
) -> list[str]:
    """Return every problem found in a bundle; empty means it checks out.

    Pass ``signing_key`` to verify the signature. A signed bundle
    checked without a key reports that the signature was not
    checked, rather than passing silently.
    """
    errors: list[str] = []
    if not isinstance(bundle, dict):
        return ["bundle is not a JSON object"]
    if bundle.get("bundle_version") != BUNDLE_VERSION:
        errors.append(
            f"unsupported bundle_version: {bundle.get('bundle_version')!r}"
        )
    decision = bundle.get("decision")
    pinned_inputs = bundle.get("pinned_inputs")
    input_hashes = bundle.get("input_hashes")
    if not isinstance(decision, dict):
        errors.append("bundle has no decision object")
        decision = {}
    if not isinstance(pinned_inputs, dict):
        errors.append("bundle has no pinned_inputs object")
        pinned_inputs = {}
    if not isinstance(input_hashes, dict):
        errors.append("bundle has no input_hashes object")
        input_hashes = {}

    recomputed = hash_inputs(pinned_inputs)
    if recomputed != input_hashes:
        errors.append(
            "pinned inputs do not hash to the cited input_hashes"
        )
    if decision.get("input_hashes") != input_hashes:
        errors.append(
            "decision input_hashes differ from bundle input_hashes"
        )
    if decision.get("pinned_inputs") != pinned_inputs:
        errors.append(
            "decision pinned_inputs differ from bundle pinned_inputs"
        )
    if bundle.get("bundle_hash") != sha256_hex(_bundle_core(bundle)):
        errors.append("bundle_hash does not match bundle contents")

    signature = bundle.get("signature")
    if signature is not None and signing_key is None:
        errors.append(
            "bundle is signed but no signing key was supplied, "
            "so the signature was not checked"
        )
    elif signature is None and signing_key is not None:
        errors.append(
            "a signing key was supplied but the bundle has no signature"
        )
    elif signature is not None and signing_key is not None:
        if not verify_signature(
            _bundle_core(bundle), signing_key, signature
        ):
            errors.append("signature does not match bundle contents")
    return errors


def verify_evidence_bundle(
    bundle: dict[str, Any],
    signing_key: Optional[bytes] = None,
) -> bool:
    """Return True when a bundle passes every check in this module."""
    return not evidence_bundle_errors(bundle, signing_key=signing_key)
