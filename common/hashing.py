"""Canonical JSON and SHA-256 hashing for evidence.

Two runs that hash the same record must produce the same hash, on
any machine. That requires one exact text form for each value:
``canonical_json`` sorts object keys, uses fixed separators, and
writes text as UTF-8. ``sha256_hex`` hashes that text.

A hash proves that a record has not changed since the hash was
taken. It does not prove who produced the record; signing (see
``common/signing.py``) covers that separate question.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping, Optional


def _plain(value: Any) -> Any:
    """Convert a value to plain JSON types (dict, list, str, ...)."""
    if hasattr(value, "to_dict"):
        return _plain(value.to_dict())
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def canonical_json(value: Any) -> str:
    """Return the one canonical JSON text form of ``value``.

    Keys are sorted, separators are fixed, and non-ASCII text is
    kept as-is. Records with a ``to_dict()`` method are converted
    through it first.
    """
    return json.dumps(
        _plain(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def sha256_hex(value: Any) -> str:
    """Return the SHA-256 hash of ``value`` as a hex string.

    Strings are hashed as their UTF-8 bytes. Bytes are hashed
    directly. Any other value is hashed as its canonical JSON text.
    """
    if isinstance(value, bytes):
        data = value
    elif isinstance(value, str):
        data = value.encode("utf-8")
    else:
        data = canonical_json(value).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def hash_record(record: Optional[Any]) -> str:
    """Return the hash of one record, or of ``None`` when missing.

    A missing input still gets a hash (the hash of JSON ``null``),
    so a decision record can cite every input slot, present or not,
    and a later reader can tell the slot was empty at decision time.
    """
    if record is None:
        return sha256_hex(None)
    return sha256_hex(record)


def hash_inputs(inputs: Mapping[str, Any]) -> dict[str, str]:
    """Hash each named input and return ``{name: hash}``.

    Keys are returned in sorted order so printed output is stable.
    """
    return {
        name: hash_record(inputs[name]) for name in sorted(inputs)
    }
