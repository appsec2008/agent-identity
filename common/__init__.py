"""Shared library for the Agent Identity book code.

Chapter code imports records, hashing, signing, and evidence
helpers from here instead of redefining them per chapter. Run all
code from the repository root so ``common`` is importable.
"""

from common.evidence import (
    BUNDLE_VERSION,
    build_evidence_bundle,
    evidence_bundle_errors,
    verify_evidence_bundle,
)
from common.hashing import (
    canonical_json,
    hash_inputs,
    hash_record,
    sha256_hex,
)
from common.records import (
    ALL_DISPOSITIONS,
    ALL_OUTCOMES,
    DISPOSITION_ABORT,
    DISPOSITION_COMPENSATE,
    DISPOSITION_COMPLETE,
    OUTCOME_ALLOW,
    OUTCOME_ASK_A_PERSON,
    OUTCOME_DENY,
    AgentIdentity,
    DecisionRecord,
    Intent,
    Mandate,
    Objective,
    Ontology,
    Policy,
    Principal,
    ProposedAction,
    SessionContext,
    format_money,
    parse_timestamp,
)
from common.signing import sign_payload, verify_signature

__all__ = [
    "ALL_DISPOSITIONS",
    "ALL_OUTCOMES",
    "BUNDLE_VERSION",
    "DISPOSITION_ABORT",
    "DISPOSITION_COMPENSATE",
    "DISPOSITION_COMPLETE",
    "OUTCOME_ALLOW",
    "OUTCOME_ASK_A_PERSON",
    "OUTCOME_DENY",
    "AgentIdentity",
    "DecisionRecord",
    "Intent",
    "Mandate",
    "Objective",
    "Ontology",
    "Policy",
    "Principal",
    "ProposedAction",
    "SessionContext",
    "build_evidence_bundle",
    "canonical_json",
    "evidence_bundle_errors",
    "format_money",
    "hash_inputs",
    "hash_record",
    "parse_timestamp",
    "sha256_hex",
    "sign_payload",
    "verify_evidence_bundle",
    "verify_signature",
]
