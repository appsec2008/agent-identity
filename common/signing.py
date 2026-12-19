"""Signing payloads with HMAC-SHA256 from the standard library.

A signature shows that whoever held the signing key approved this
exact payload, and that the payload has not changed since. The key
itself is never stored in a bundle or printed.

This module is teaching code. It shows the shape of signing and
verification with no third-party packages. A production system
needs key storage, key rotation, and usually asymmetric signatures
so verifiers do not hold the signing key. Those choices belong to
the deployment, not to this repository, and no demo key in this
repository may be used in production.
"""

from __future__ import annotations

import hmac
from typing import Any

from common.hashing import canonical_json


def sign_payload(payload: Any, key: bytes) -> str:
    """Sign ``payload`` with ``key`` and return a hex signature.

    The payload is converted to canonical JSON first, so the same
    payload always produces the same signature for the same key.
    """
    if not isinstance(key, (bytes, bytearray)) or not key:
        raise ValueError("signing key must be non-empty bytes")
    message = canonical_json(payload).encode("utf-8")
    return hmac.new(bytes(key), message, "sha256").hexdigest()


def verify_signature(payload: Any, key: bytes, signature: str) -> bool:
    """Return True when ``signature`` is valid for ``payload``.

    Comparison uses ``hmac.compare_digest`` so the check does not
    leak how much of a wrong signature matched.
    """
    if not isinstance(signature, str) or not signature:
        return False
    try:
        expected = sign_payload(payload, key)
    except ValueError:
        return False
    return hmac.compare_digest(expected, signature)
