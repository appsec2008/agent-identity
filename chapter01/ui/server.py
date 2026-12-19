"""Interactive web UI for the Chapter 1 use cases.

Run from the repository root:

    python3 chapter01/ui/server.py

Then open http://127.0.0.1:8765 in a browser. Press Ctrl-C in the
terminal to stop the server.

The page has one panel per Chapter 1 use case:

1. The procurement running case: enter an order amount and a
   mandate cap, run the checker, then verify and replay the
   evidence bundle it produces.
2. The enforcement checker: change the amount, the intent ceiling,
   the session-context snapshot, and the ontology version, and see
   the decision, its reason codes, and the pinned-input hashes.
3. The revocation cascade: revoke the parent mandate, toggle
   whether the enforcement point has received the revocation, and
   see what happens to sub-mandates, in-flight work, completed
   work, and a new action.

Every panel calls the real Chapter 1 code. This module imports
``checker``, ``cascade``, and ``procurement`` from the sibling
use-case folders and the shared records from ``common``; it
reimplements no decision rule. The only logic here is turning
browser input into records, calling the use-case functions, and
turning their results into JSON and HTML.

Standard library only (``http.server``), no external assets, works
offline. The server binds to 127.0.0.1 by default, so it is
reachable only from your own machine. It keeps no state between
requests: each request rebuilds the pinned inputs from the values
the page sends, which keeps every result repeatable and makes the
handler functions testable without binding a port (see
``test_ui.py``).

Disclaimer: this code works and is tested, but do not put it
directly into production. Before production use, adapt it to your
environment and do security testing, performance testing, and
integration testing.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

# The use-case folders sit next to this one and the shared library
# lives at the repository root. Add all four to the import path so
# this module works from the repository root and from inside its
# own folder, following the pattern the demos and tests use.
_HERE = Path(__file__).resolve().parent
_CHAPTER_DIR = _HERE.parent
_REPO_ROOT = _CHAPTER_DIR.parent
for _path in (
    _REPO_ROOT,
    _CHAPTER_DIR / "enforcement-checker",
    _CHAPTER_DIR / "revocation-cascade",
    _CHAPTER_DIR / "procurement-case",
):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from cascade import (  # noqa: E402
    CompletedWork,
    EnforcementPoint,
    InFlightWork,
    MandateTree,
    new_action_decision,
    revoke_mandate,
)
from checker import check_action, decision_matches_replay, replay_decision  # noqa: E402
from procurement import (  # noqa: E402
    DEMO_SIGNING_KEY,
    MANDATE_CAP_CENTS,
    ONTOLOGY_VERSION,
    build_procurement_case,
    propose_order,
)

from common.evidence import evidence_bundle_errors  # noqa: E402
from common.records import (  # noqa: E402
    DecisionRecord,
    Intent,
    Mandate,
    Ontology,
    ProposedAction,
    format_money,
)

HOST = "127.0.0.1"
PORT = 8765

DISCLAIMER = (
    "This code works and is tested, but do not put it directly into "
    "production. Before production use, adapt it to your environment "
    "and do security testing, performance testing, and integration "
    "testing. The signing key used on this page is a demo key printed "
    "in the book; never use it outside these examples."
)

OUTCOME_LABELS = {
    "allow": "Allow",
    "deny": "Deny",
    "ask_a_person": "Ask a person",
}

# The largest amount the page accepts, in dollars. The limit keeps
# a typing mistake from producing a meaningless decision record.
MAX_AMOUNT_DOLLARS = Decimal("100000000")

# Fixed times for the cascade panel, matching the cascade demo, so
# every reader sees the same trace.
CASCADE_REVOKED_AT = "2026-12-19T12:00:00Z"
CASCADE_RECEIVED_AT = "2026-12-19T12:05:00Z"
CASCADE_CHECKED_AT = "2026-12-19T12:30:00Z"
CONFLICTING_ONTOLOGY_VERSION = "procurement-ontology-2027.01"


class BadInput(ValueError):
    """Browser input the page cannot turn into a record."""


def dollars_to_cents(value: Any, field: str) -> int:
    """Convert a dollar amount from the page to integer cents.

    Accepts a number or a string such as ``"61,400"`` or
    ``"18400.50"``. Raises ``BadInput`` with a plain-language
    message for anything else, for negative amounts, and for
    amounts with more than two decimal places.
    """
    if isinstance(value, bool) or value is None:
        raise BadInput(f"{field} must be a dollar amount, for example 18400.")
    text = str(value).strip().replace(",", "").replace("$", "")
    if not text:
        raise BadInput(f"{field} must be a dollar amount, for example 18400.")
    try:
        dollars = Decimal(text)
    except InvalidOperation:
        raise BadInput(
            f"{field} must be a dollar amount, for example 18400."
        ) from None
    if not dollars.is_finite():
        raise BadInput(f"{field} must be a finite dollar amount.")
    if dollars < 0:
        raise BadInput(f"{field} must not be negative.")
    if dollars > MAX_AMOUNT_DOLLARS:
        raise BadInput(
            f"{field} must be at most "
            f"{format_money(int(MAX_AMOUNT_DOLLARS) * 100)} on this page."
        )
    cents = dollars * 100
    if cents != cents.to_integral_value():
        raise BadInput(f"{field} must have at most two decimal places.")
    return int(cents)


def _require_bool(payload: dict[str, Any], field: str, default: bool) -> bool:
    """Read a boolean field from a request payload."""
    value = payload.get(field, default)
    if not isinstance(value, bool):
        raise BadInput(f"{field} must be true or false.")
    return value


def _decision_summary(decision: DecisionRecord) -> dict[str, Any]:
    """The fields every panel shows for one checker decision."""
    return {
        "outcome": decision.outcome,
        "outcome_label": OUTCOME_LABELS[decision.outcome],
        "reason_codes": list(decision.reason_codes),
        "reasons": list(decision.reasons),
        "decision_id": decision.decision_id,
        "decided_at": decision.decided_at,
        "checker_version": decision.checker_version,
        "input_hashes": dict(decision.input_hashes),
        "input_versions": copy.deepcopy(decision.input_versions),
    }


def procurement_decision(payload: dict[str, Any]) -> dict[str, Any]:
    """Panel 1: propose one order under a mandate cap.

    Builds the Chapter 1 running case, replaces the mandate cap
    with the cap from the page when it differs, and calls
    ``procurement.propose_order``. The checker makes the decision;
    the result carries the decision record and the signed evidence
    bundle so the page can show, verify, replay, and download them.
    """
    amount_cents = dollars_to_cents(payload.get("amount"), "Order amount")
    cap_cents = dollars_to_cents(payload.get("cap"), "Mandate cap")
    if cap_cents <= 0:
        raise BadInput("Mandate cap must be more than $0.00.")
    case = build_procurement_case()
    if cap_cents != case.mandate.max_amount_cents:
        case = replace(
            case, mandate=replace(case.mandate, max_amount_cents=cap_cents)
        )
    result = propose_order(
        case,
        order_id=f"order-ui-{amount_cents}",
        amount_cents=amount_cents,
        counterparty_id="supplier-001",
        description="Components for the January production run.",
        decision_id=f"decision-ui-{amount_cents}-{cap_cents}",
    )
    summary = _decision_summary(result.decision)
    summary.update(
        {
            "amount_cents": amount_cents,
            "amount": format_money(amount_cents),
            "cap_cents": cap_cents,
            "cap": format_money(cap_cents),
            "ask_threshold": format_money(cap_cents * 90 // 100),
            "agent_id": case.identity.agent_id,
            "principal_id": case.principal.principal_id,
            "mandate_id": case.mandate.mandate_id,
            "decision": result.decision.to_dict(),
            "evidence_bundle": result.evidence_bundle,
            "bundle_hash": result.evidence_bundle["bundle_hash"],
            "signature_present": "signature" in result.evidence_bundle,
        }
    )
    return summary


def verify_bundle(payload: dict[str, Any]) -> dict[str, Any]:
    """Check an evidence bundle's hashes and demo-key signature."""
    bundle = payload.get("evidence_bundle")
    if not isinstance(bundle, dict):
        raise BadInput("Send the evidence bundle to verify.")
    errors = evidence_bundle_errors(bundle, signing_key=DEMO_SIGNING_KEY)
    return {"verified": not errors, "errors": errors}


def replay(payload: dict[str, Any]) -> dict[str, Any]:
    """Replay a decision record and compare it with the original."""
    decision = payload.get("decision")
    if not isinstance(decision, dict):
        bundle = payload.get("evidence_bundle")
        if isinstance(bundle, dict):
            decision = bundle.get("decision")
    if not isinstance(decision, dict):
        raise BadInput("Send the decision record to replay.")
    try:
        record = DecisionRecord.from_dict(decision)
        replayed = replay_decision(record)
        matches = decision_matches_replay(record)
    except (KeyError, TypeError, ValueError) as error:
        raise BadInput(
            f"The decision record cannot be replayed: {error}"
        ) from None
    return {
        "matches": matches,
        "original_outcome": record.outcome,
        "original_outcome_label": OUTCOME_LABELS[record.outcome],
        "replayed_outcome": replayed.outcome,
        "replayed_outcome_label": OUTCOME_LABELS[replayed.outcome],
        "reason_codes": list(replayed.reason_codes),
        "reasons": list(replayed.reasons),
        "input_hashes_match": replayed.input_hashes == record.input_hashes,
    }


def checker_decision(payload: dict[str, Any]) -> dict[str, Any]:
    """Panel 2: one checker decision from pinned inputs you control.

    The mandate cap stays at the running case's $25,000. The page
    controls the order amount, the intent ceiling (blank means the
    intent states no ceiling), whether a session-context snapshot
    is pinned, and whether the pinned ontology version matches the
    version the policy expects.
    """
    amount_cents = dollars_to_cents(payload.get("amount"), "Order amount")
    ceiling_value = payload.get("intent_ceiling")
    if ceiling_value is None or (
        isinstance(ceiling_value, str) and not ceiling_value.strip()
    ):
        intent_ceiling_cents: Optional[int] = None
    else:
        intent_ceiling_cents = dollars_to_cents(
            ceiling_value, "Intent ceiling"
        )
    session_value = payload.get("session_context", "present")
    if session_value not in ("present", "absent"):
        raise BadInput('session_context must be "present" or "absent".')
    ontology_value = payload.get("ontology", "match")
    if ontology_value not in ("match", "conflict"):
        raise BadInput('ontology must be "match" or "conflict".')

    case = build_procurement_case()
    action = ProposedAction(
        action_id="order-ui-checker",
        action_type="purchase_order",
        amount_cents=amount_cents,
        currency="USD",
        counterparty_id="supplier-001",
        description="Components for the January production run.",
    )
    intent = Intent(
        intent_id="intent-order-ui-checker",
        mandate_id=case.mandate.mandate_id,
        action_id=action.action_id,
        action_type=action.action_type,
        purpose="Buy components from supplier-001 for January production.",
        amount_limit_cents=intent_ceiling_cents,
    )
    ontology = case.ontology
    if ontology_value == "conflict":
        ontology = Ontology(
            ontology_id=case.ontology.ontology_id,
            version=CONFLICTING_ONTOLOGY_VERSION,
            terms=case.ontology.terms,
        )
    decision = check_action(
        identity=case.identity,
        mandate=case.mandate,
        lineage=(),
        action=action,
        intent=intent,
        objective=case.objective,
        session_context=(
            case.session_context if session_value == "present" else None
        ),
        ontology=ontology,
        policy=case.policy,
        decision_id="decision-ui-checker",
        decided_at="2026-12-19T12:00:00Z",
    )
    summary = _decision_summary(decision)
    summary.update(
        {
            "amount_cents": amount_cents,
            "amount": format_money(amount_cents),
            "cap_cents": MANDATE_CAP_CENTS,
            "cap": format_money(MANDATE_CAP_CENTS),
            "intent_ceiling_cents": intent_ceiling_cents,
            "intent_ceiling": (
                format_money(intent_ceiling_cents)
                if intent_ceiling_cents is not None
                else None
            ),
            "session_context": session_value,
            "ontology": ontology_value,
            "ontology_version": ontology.version,
            "expected_ontology_version": ONTOLOGY_VERSION,
            "decision": decision.to_dict(),
        }
    )
    return summary


def _cascade_mandate(
    mandate_id: str,
    parent: Optional[str] = None,
    disposition: str = "abort",
) -> Mandate:
    """One mandate in the cascade panel's tree (same as the demo)."""
    return Mandate(
        mandate_id=mandate_id,
        principal_id="principal-operations-director",
        agent_id="agent-procurement-01",
        allowed_actions=("purchase_order",),
        max_amount_cents=MANDATE_CAP_CENTS,
        valid_from="2026-12-01T00:00:00Z",
        valid_until="2027-01-31T23:59:59Z",
        parent_mandate_id=parent,
        in_flight_disposition=disposition,
    )


def cascade_state(payload: dict[str, Any]) -> dict[str, Any]:
    """Panel 3: the mandate tree, before or after revocation.

    The page sends two booleans: whether the parent mandate has
    been revoked, and whether the enforcement point has received
    the revocation. The tree is rebuilt on every request, then
    ``cascade.revoke_mandate`` and ``cascade.new_action_decision``
    produce the report and the new-action decision the page shows.
    """
    revoked = _require_bool(payload, "revoked", False)
    receipt_received = _require_bool(payload, "receipt_received", True)

    tree = MandateTree(
        [
            _cascade_mandate("mandate-root", disposition="abort"),
            _cascade_mandate(
                "mandate-buying", parent="mandate-root", disposition="complete"
            ),
            _cascade_mandate(
                "mandate-shipping",
                parent="mandate-root",
                disposition="compensate",
            ),
            _cascade_mandate(
                "mandate-buying-eu",
                parent="mandate-buying",
                disposition="abort",
            ),
        ]
    )
    in_flight_work = [
        InFlightWork("work-draft", "mandate-root", "Draft order."),
        InFlightWork("work-open", "mandate-buying", "Open order."),
        InFlightWork(
            "work-shipment", "mandate-shipping", "Booked shipment."
        ),
    ]
    completed_work = [
        CompletedWork(
            "work-confirmed",
            "mandate-buying",
            completed_at="2026-12-19T10:00:00Z",
            description="Order placed and confirmed by supplier.",
        )
    ]

    report = None
    if revoked:
        report = revoke_mandate(
            tree,
            "mandate-root",
            revoked_at=CASCADE_REVOKED_AT,
            reason="Budget withdrawn by the operations director.",
            in_flight_work=in_flight_work,
            completed_work=completed_work,
        )

    affected = set(report.affected_mandate_ids) if report else set()
    depths = {
        "mandate-root": 0,
        "mandate-buying": 1,
        "mandate-buying-eu": 2,
        "mandate-shipping": 1,
    }
    nodes = []
    for mandate_id in (
        "mandate-root",
        "mandate-buying",
        "mandate-buying-eu",
        "mandate-shipping",
    ):
        mandate = tree.get_mandate(mandate_id)
        if not revoked:
            status, status_label = "active", "Active"
        elif mandate_id == "mandate-root":
            status, status_label = "revoked", "Revoked"
        elif mandate_id in affected:
            status, status_label = "authority_lost", "Authority lost"
        else:  # pragma: no cover - every node is in the subtree
            status, status_label = "active", "Active"
        nodes.append(
            {
                "mandate_id": mandate_id,
                "parent_mandate_id": mandate.parent_mandate_id,
                "depth": depths[mandate_id],
                "in_flight_disposition": mandate.in_flight_disposition,
                "max_amount": format_money(mandate.max_amount_cents),
                "revoked_at": mandate.revoked_at,
                "status": status,
                "status_label": status_label,
            }
        )

    if report is not None:
        outcomes = {
            outcome.work_id: outcome
            for outcome in report.in_flight_outcomes
        }
        in_flight = [
            {
                "work_id": work.work_id,
                "mandate_id": work.mandate_id,
                "description": work.description,
                "disposition": outcomes[work.work_id].disposition,
                "required_action": outcomes[work.work_id].required_action,
                "applied": True,
            }
            for work in in_flight_work
        ]
        completed = [
            {
                "work_id": item.work_id,
                "mandate_id": item.mandate_id,
                "completed_at": item.completed_at,
                "revocation_recorded_at": item.revocation_recorded_at,
                "stands": True,
            }
            for item in report.completed_work_standing
        ]
    else:
        in_flight = [
            {
                "work_id": work.work_id,
                "mandate_id": work.mandate_id,
                "description": work.description,
                "disposition": tree.get_mandate(
                    work.mandate_id
                ).in_flight_disposition,
                "required_action": (
                    "Running. The stated disposition applies only if "
                    "the mandate is revoked."
                ),
                "applied": False,
            }
            for work in in_flight_work
        ]
        completed = [
            {
                "work_id": work.work_id,
                "mandate_id": work.mandate_id,
                "completed_at": work.completed_at,
                "revocation_recorded_at": None,
                "stands": True,
            }
            for work in completed_work
        ]

    point = EnforcementPoint("point-orders")
    received_at = None
    if revoked and receipt_received:
        point.receive_revocation("mandate-root", CASCADE_RECEIVED_AT)
        received_at = CASCADE_RECEIVED_AT
    new_action = new_action_decision(
        tree,
        "mandate-buying-eu",
        at_time=CASCADE_CHECKED_AT,
        enforcement_point=point,
    )

    return {
        "revoked": revoked,
        "receipt_received": receipt_received,
        "revoked_at": CASCADE_REVOKED_AT if revoked else None,
        "checked_at": CASCADE_CHECKED_AT,
        "tree": nodes,
        "report": report.to_dict() if report is not None else None,
        "in_flight": in_flight,
        "completed": completed,
        "enforcement_point": {
            "enforcement_point_id": point.enforcement_point_id,
            "received_at": received_at,
        },
        "new_action": new_action.to_dict(),
    }


# One entry per JSON endpoint: path -> function taking the payload.
API_ROUTES = {
    "/api/procurement": procurement_decision,
    "/api/procurement/verify": verify_bundle,
    "/api/procurement/replay": replay,
    "/api/checker": checker_decision,
    "/api/cascade": cascade_state,
}


def handle_api(
    method: str, path: str, payload: Any
) -> tuple[int, dict[str, Any]]:
    """Route one API request; returns ``(status, JSON-ready dict)``.

    Kept separate from the HTTP handler so tests can exercise every
    endpoint without binding a port.
    """
    if path == "/api/health":
        if method != "GET":
            return 405, {"error": "Use GET for /api/health."}
        return 200, {"status": "ok", "chapter": 1}
    handler = API_ROUTES.get(path)
    if handler is None:
        return 404, {"error": f"No endpoint at {path}."}
    if method != "POST":
        return 405, {"error": f"Use POST for {path}."}
    if not isinstance(payload, dict):
        return 400, {"error": "Send a JSON object."}
    try:
        return 200, handler(payload)
    except BadInput as error:
        return 400, {"error": str(error)}
    except (KeyError, TypeError, ValueError) as error:
        return 400, {"error": f"That input cannot be used: {error}"}


def render_page() -> str:
    """Return the single-page UI as one HTML document.

    All CSS and JavaScript are inline and the page loads nothing
    from the network, so it works offline. Colours match the book
    design: cream background, navy headings, clay accent.
    """
    return _PAGE.replace("__DISCLAIMER__", DISCLAIMER)


_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chapter 1 — Why Agents Need Their Own Identity · Agent Identity code</title>
<style>
  :root{
    --cream:#faf6ec; --cream-deep:#f3ead7; --card:#fffdf7;
    --navy:#1b2a3a; --navy-soft:#2c4258; --ink:#26313d;
    --muted:#6b6a5e; --clay:#b4552d; --clay-dark:#96431f;
    --line:#e4d8bf; --line-soft:#eee3cb;
    --allow:#2e7d4f; --allow-bg:#e7f3ea;
    --deny:#b23a2e; --deny-bg:#fbeae6;
    --ask:#9a6a12; --ask-bg:#fbf0d3;
    --radius:18px;
    --shadow:0 1px 2px rgba(27,42,58,.05),0 10px 30px rgba(27,42,58,.07);
  }
  *{box-sizing:border-box}
  html{scroll-behavior:smooth}
  body{margin:0;background:var(--cream);color:var(--ink);
    font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,
    "Helvetica Neue",Arial,sans-serif;}
  h1,h2,h3{font-family:Georgia,"Times New Roman",serif;color:var(--navy);
    line-height:1.15;margin:0}
  a{color:var(--clay-dark)}
  .wrap{max-width:1080px;margin:0 auto;padding:0 20px 56px}
  header.hero{padding:52px 0 8px}
  .eyebrow{letter-spacing:.16em;text-transform:uppercase;font-size:12px;
    font-weight:700;color:var(--clay);margin:0 0 12px}
  h1{font-size:clamp(32px,5vw,50px);font-weight:700;max-width:18ch}
  .lede{font-size:18px;color:var(--navy-soft);max-width:68ch;margin:16px 0 0}
  .chips{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 0;padding:0;list-style:none}
  .chips li{background:var(--card);border:1px solid var(--line);
    border-radius:999px;padding:5px 13px;font-size:13px;color:var(--navy-soft)}
  nav.panels{display:flex;flex-wrap:wrap;gap:10px;margin:28px 0 6px}
  nav.panels a{display:inline-flex;align-items:center;gap:9px;text-decoration:none;
    background:var(--navy);color:#fdf9ee;border-radius:999px;
    padding:9px 17px 9px 10px;font-weight:600;font-size:14.5px}
  nav.panels a:hover{background:var(--navy-soft)}
  nav.panels .num{display:inline-grid;place-items:center;width:24px;height:24px;
    border-radius:50%;background:var(--clay);color:#fff;font-size:13px}
  .howto{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:26px 0 4px}
  .howto div{background:var(--cream-deep);border:1px solid var(--line-soft);
    border-radius:14px;padding:14px 16px;font-size:14.5px}
  .howto strong{display:block;color:var(--navy);margin-bottom:3px}
  section.panel{background:var(--card);border:1px solid var(--line);
    border-radius:var(--radius);box-shadow:var(--shadow);
    padding:30px 32px;margin:26px 0;scroll-margin-top:18px}
  .panel-head{display:flex;gap:16px;align-items:flex-start;margin-bottom:6px}
  .panel-num{flex:none;display:grid;place-items:center;width:42px;height:42px;
    border-radius:50%;background:var(--clay);color:#fff;
    font-family:Georgia,serif;font-size:20px;font-weight:700;margin-top:2px}
  h2{font-size:27px}
  .panel-sub{color:var(--muted);margin:4px 0 0;max-width:72ch}
  .teach{background:var(--cream);border-left:4px solid var(--clay);
    border-radius:0 12px 12px 0;padding:13px 17px;margin:18px 0;
    font-size:15px;color:var(--navy-soft)}
  .teach strong{color:var(--navy)}
  .presets{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:16px 0 4px}
  .presets span{font-size:13px;font-weight:700;letter-spacing:.06em;
    text-transform:uppercase;color:var(--muted);margin-right:2px}
  button{font:inherit;cursor:pointer;border-radius:10px;border:1px solid transparent;
    padding:10px 18px;font-weight:600;font-size:15px;transition:background .15s}
  button:focus-visible,input:focus-visible,select:focus-visible,
  summary:focus-visible{outline:3px solid rgba(180,85,45,.45);outline-offset:2px}
  button.primary{background:var(--clay);color:#fff}
  button.primary:hover{background:var(--clay-dark)}
  button.secondary{background:var(--navy);color:#fdf9ee}
  button.secondary:hover{background:var(--navy-soft)}
  button.ghost{background:transparent;border-color:var(--line);color:var(--navy)}
  button.ghost:hover{background:var(--cream)}
  button.chip{background:var(--cream);border-color:var(--line);
    color:var(--navy);padding:7px 14px;border-radius:999px;font-size:14px}
  button.chip:hover{border-color:var(--clay);color:var(--clay-dark)}
  button:disabled{opacity:.45;cursor:not-allowed}
  .fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));
    gap:16px;margin:16px 0}
  label.field{display:block;font-weight:600;color:var(--navy);font-size:14.5px}
  label.field .hint{display:block;font-weight:400;color:var(--muted);
    font-size:13px;margin-top:2px}
  input[type=number],input[type=text],select{width:100%;margin-top:7px;
    font:inherit;padding:11px 13px;border:1px solid var(--line);
    border-radius:10px;background:#fff;color:var(--ink)}
  .money{position:relative}
  .money::before{content:"$";position:absolute;left:13px;bottom:11px;color:var(--muted)}
  .money input{padding-left:28px}
  .actions{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0 4px}
  .result{margin-top:20px}
  .outcome{border-radius:14px;padding:18px 20px;border:1px solid}
  .outcome.allow{background:var(--allow-bg);border-color:#bcdcc6}
  .outcome.deny{background:var(--deny-bg);border-color:#f0c4bb}
  .outcome.ask_a_person{background:var(--ask-bg);border-color:#ecd9a3}
  .outcome .verdict{font-family:Georgia,serif;font-size:26px;font-weight:700}
  .outcome.allow .verdict{color:var(--allow)}
  .outcome.deny .verdict{color:var(--deny)}
  .outcome.ask_a_person .verdict{color:var(--ask)}
  .outcome .summary{color:var(--navy-soft);margin-top:2px}
  .outcome ul{margin:10px 0 0;padding-left:20px}
  .codes{margin-top:10px;display:flex;flex-wrap:wrap;gap:6px}
  .codes code{background:rgba(27,42,58,.08);border-radius:6px;
    padding:2px 8px;font-size:12.5px;color:var(--navy)}
  .checkline{border-radius:12px;padding:13px 16px;margin-top:14px;
    border:1px solid var(--line);background:var(--cream);font-size:15px}
  .checkline.ok{border-color:#bcdcc6;background:var(--allow-bg)}
  .checkline.bad{border-color:#f0c4bb;background:var(--deny-bg)}
  .checkline strong{color:var(--navy)}
  .checkline ul{margin:6px 0 0;padding-left:20px}
  details{margin-top:16px;border:1px solid var(--line-soft);
    border-radius:12px;background:#fff}
  summary{cursor:pointer;padding:12px 16px;font-weight:600;color:var(--navy)}
  pre{margin:0;padding:16px;overflow:auto;max-height:420px;
    background:var(--navy);color:#f3ead7;border-radius:0 0 12px 12px;
    font:12.5px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
  table{width:100%;border-collapse:collapse;margin-top:14px;font-size:14.5px}
  th{text-align:left;color:var(--navy);border-bottom:2px solid var(--line);
    padding:8px 10px 8px 0}
  td{border-bottom:1px solid var(--line-soft);padding:8px 10px 8px 0;
    vertical-align:top}
  td code{font-size:12px;word-break:break-all;color:var(--navy-soft)}
  .pill{display:inline-block;border-radius:999px;padding:2px 11px;
    font-size:12.5px;font-weight:700}
  .pill.active{background:var(--allow-bg);color:var(--allow)}
  .pill.revoked{background:var(--deny-bg);color:var(--deny)}
  .pill.authority_lost{background:var(--ask-bg);color:var(--ask)}
  .pill.disp{background:var(--cream-deep);color:var(--navy-soft)}
  .tree{margin:18px 0 6px}
  .node{display:flex;flex-wrap:wrap;gap:10px;align-items:center;
    background:var(--cream);border:1px solid var(--line-soft);
    border-radius:12px;padding:11px 15px;margin:8px 0}
  .node .id{font-weight:700;color:var(--navy);
    font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14.5px}
  .node .meta{color:var(--muted);font-size:13.5px}
  .toggle{display:flex;gap:12px;align-items:flex-start;background:var(--cream);
    border:1px solid var(--line-soft);border-radius:12px;padding:14px 16px;margin-top:16px}
  .toggle input{width:20px;height:20px;margin-top:2px;accent-color:var(--clay)}
  .toggle label{font-weight:600;color:var(--navy)}
  .toggle .hint{display:block;font-weight:400;color:var(--muted);font-size:13.5px}
  .error{border-radius:12px;padding:13px 16px;margin-top:16px;
    background:var(--deny-bg);border:1px solid #f0c4bb;color:var(--deny)}
  footer{margin-top:34px;border-top:2px solid var(--line);padding-top:22px;
    color:var(--navy-soft);font-size:14.5px}
  footer h2{font-size:19px;margin-bottom:8px}
  footer p{max-width:78ch;margin:0 0 10px}
  @media (max-width:760px){
    .howto{grid-template-columns:1fr}
    section.panel{padding:22px 18px}
    header.hero{padding-top:34px}
  }
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <p class="eyebrow">Agent Identity · Chapter 1 · Interactive code</p>
    <h1>Why Agents Need Their Own Identity</h1>
    <p class="lede">Three runnable use cases from Chapter 1. Change the
    numbers, break the inputs, revoke the parent mandate — every result
    on this page comes from the real code in this repository, decided by
    the deterministic checker, with evidence you can verify and replay.</p>
    <ul class="chips">
      <li>Python standard library only</li>
      <li>No external assets — works offline</li>
      <li>Runs on your machine only (127.0.0.1)</li>
      <li>Same pinned inputs, same decision, every time</li>
    </ul>
    <nav class="panels" aria-label="Chapter 1 panels">
      <a href="#procurement"><span class="num">1</span>Procurement case</a>
      <a href="#checker"><span class="num">2</span>Enforcement checker</a>
      <a href="#cascade"><span class="num">3</span>Revocation cascade</a>
    </nav>
    <div class="howto">
      <div><strong>1 · Pick a preset or type your own values</strong>
        Each panel starts with the book's numbers already filled in.</div>
      <div><strong>2 · Run it</strong>
        The model proposes; the checker decides allow, deny, or ask a person.</div>
      <div><strong>3 · Check the evidence</strong>
        Open the decision record and bundle, verify the hashes, replay the decision.</div>
    </div>
  </header>

  <section class="panel" id="procurement">
    <div class="panel-head"><div class="panel-num">1</div><div>
      <h2>The procurement running case</h2>
      <p class="panel-sub">The operations director gives a procurement
      agent a mandate with a cap on one purchase order. The agent
      proposes an order; the checker decides.</p>
    </div></div>
    <div class="teach"><strong>What this teaches:</strong> a mandate is
      permission with stated limits. An order over the cap is denied, an
      order at or above 90% of the cap asks a person, and every decision —
      allowed or denied — leaves a signed evidence bundle a reader can
      verify without trusting the agent.</div>
    <div class="presets"><span>Try</span>
      <button type="button" class="chip" data-procurement-preset="61400,25000">$61,400 order · $25,000 cap → denied</button>
      <button type="button" class="chip" data-procurement-preset="18400,25000">$18,400 order · $25,000 cap → allowed</button>
      <button type="button" class="chip" data-procurement-preset="23000,25000">$23,000 order · $25,000 cap → ask a person</button>
    </div>
    <div class="fields">
      <label class="field" for="proc-amount">Order amount
        <span class="hint">What the agent proposes to spend on one purchase order.</span>
        <span class="money"><input id="proc-amount" type="number" min="0" step="any" value="61400"></span>
      </label>
      <label class="field" for="proc-cap">Mandate cap
        <span class="hint">The largest amount the principal approved for one order.</span>
        <span class="money"><input id="proc-cap" type="number" min="0" step="any" value="25000"></span>
      </label>
    </div>
    <div class="actions">
      <button type="button" class="primary" id="proc-run">Propose order and run the checker</button>
    </div>
    <div class="result" id="proc-result" aria-live="polite"></div>
    <div class="actions">
      <button type="button" class="secondary" id="proc-verify" disabled>Verify evidence bundle</button>
      <button type="button" class="secondary" id="proc-replay" disabled>Replay decision</button>
      <button type="button" class="ghost" id="proc-tamper" disabled>Tamper with a copy, then verify</button>
      <button type="button" class="ghost" id="proc-download" disabled>Download bundle JSON</button>
    </div>
    <div id="proc-checks" aria-live="polite"></div>
    <details id="proc-decision-box" hidden>
      <summary>Decision record (JSON)</summary><pre id="proc-decision"></pre>
    </details>
    <details id="proc-bundle-box" hidden>
      <summary>Evidence bundle (JSON) — decision, pinned inputs, hashes, signature</summary>
      <pre id="proc-bundle"></pre>
    </details>
  </section>

  <section class="panel" id="checker">
    <div class="panel-head"><div class="panel-num">2</div><div>
      <h2>The enforcement checker</h2>
      <p class="panel-sub">The model proposes. A deterministic checker
      decides from pinned inputs only: identity, mandate, proposed
      action, intent, objective, session-context snapshot, ontology
      version, and policy version. The mandate cap here is $25,000.</p>
    </div></div>
    <div class="teach"><strong>What this teaches:</strong> missing or
      conflicting inputs escalate to a person — the checker never guesses
      and never treats a missing input as approval. An intent may narrow
      permission with a lower ceiling, but it may never widen it. Deny
      beats ask-a-person; ask-a-person beats allow.</div>
    <div class="presets"><span>Try</span>
      <button type="button" class="chip" data-checker-preset="agree">All inputs agree → allow</button>
      <button type="button" class="chip" data-checker-preset="widen">Intent claims a $40,000 ceiling → deny</button>
      <button type="button" class="chip" data-checker-preset="narrow">Intent ceiling $10,000, order $18,400 → deny</button>
      <button type="button" class="chip" data-checker-preset="nosession">No session snapshot → ask a person</button>
      <button type="button" class="chip" data-checker-preset="ontology">Ontology version conflict → ask a person</button>
    </div>
    <div class="fields">
      <label class="field" for="chk-amount">Order amount
        <span class="hint">Against the $25,000 mandate cap; 90% or more asks a person.</span>
        <span class="money"><input id="chk-amount" type="number" min="0" step="any" value="18400"></span>
      </label>
      <label class="field" for="chk-ceiling">Intent ceiling (optional)
        <span class="hint">The ceiling the agent states for this one action. Leave blank for none.</span>
        <span class="money"><input id="chk-ceiling" type="number" min="0" step="any" placeholder="No ceiling stated"></span>
      </label>
      <label class="field" for="chk-session">Session-context snapshot
        <span class="hint">Recorded session state pinned with the decision.</span>
        <select id="chk-session">
          <option value="present" selected>Present and authenticated</option>
          <option value="absent">Missing — not pinned</option>
        </select>
      </label>
      <label class="field" for="chk-ontology">Ontology version
        <span class="hint">Domain definitions the action terms carry.</span>
        <select id="chk-ontology">
          <option value="match" selected>Matches policy (procurement-ontology-2026.12)</option>
          <option value="conflict">Conflicts (procurement-ontology-2027.01 pinned)</option>
        </select>
      </label>
    </div>
    <div class="actions">
      <button type="button" class="primary" id="chk-run">Run the checker</button>
    </div>
    <div class="result" id="chk-result" aria-live="polite"></div>
    <div id="chk-hashes"></div>
    <details id="chk-decision-box" hidden>
      <summary>Decision record (JSON) — every pinned input, hash, and version</summary>
      <pre id="chk-decision"></pre>
    </details>
  </section>

  <section class="panel" id="cascade">
    <div class="panel-head"><div class="panel-num">3</div><div>
      <h2>The revocation cascade</h2>
      <p class="panel-sub">Mandates form a tree. The root mandate was
      delegated to buying and shipping, and buying delegated again to a
      European buying mandate. Each mandate states in advance what
      happens to work already running if it is revoked.</p>
    </div></div>
    <div class="teach"><strong>What this teaches:</strong> revoking a
      parent mandate removes authority from every sub-mandate. Completed
      work stands. In-flight work follows its pre-stated disposition —
      abort, complete, or compensate. New actions are denied from the
      moment each enforcement point receives the revocation, and the gap
      before receipt is reported, not hidden. Continuation needs a new
      mandate from a still-valid principal; authority is never inherited
      silently.</div>
    <div class="tree" id="cascade-tree" aria-live="polite"></div>
    <div class="toggle">
      <input type="checkbox" id="cascade-receipt" checked>
      <label for="cascade-receipt">Enforcement point point-orders has received the revocation
        <span class="hint">Received 2026-12-19 12:05 UTC, five minutes after revocation.
        Untick it to see the receipt gap: the point cannot deny on the basis of a
        revocation it has not received yet, and the result says so plainly.</span>
      </label>
    </div>
    <div class="actions">
      <button type="button" class="primary" id="cascade-revoke">Revoke parent mandate (mandate-root)</button>
      <button type="button" class="ghost" id="cascade-reset" disabled>Reset the tree</button>
    </div>
    <div class="result" id="cascade-result" aria-live="polite"></div>
    <div id="cascade-detail"></div>
  </section>

  <footer>
    <h2>Disclaimer — read before production use</h2>
    <p>__DISCLAIMER__</p>
    <p>Chapter 1 code: <code>chapter01/enforcement-checker/</code>,
    <code>chapter01/revocation-cascade/</code>,
    <code>chapter01/procurement-case/</code>, shared records in
    <code>common/</code>. Instructions, presets, and expected results are
    in <code>chapter01/README.md</code>. Run the tests with
    <code>python3 -m unittest discover</code> from the repository root.</p>
  </footer>
</div>
<script>
"use strict";
const $ = (id) => document.getElementById(id);
function esc(value){
  return String(value).replace(/[&<>"']/g, (c) => (
    {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
async function postJSON(path, payload){
  const response = await fetch(path, {
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify(payload)
  });
  const data = await response.json().catch(() => ({}));
  if(!response.ok) throw new Error(data.error || ("Request failed: " + response.status));
  return data;
}
function showError(el, error){
  el.innerHTML = '<div class="error" role="alert">' + esc(error.message) + "</div>";
}
function outcomeHTML(data, summary){
  const reasons = data.reasons.map((r) => "<li>" + esc(r) + "</li>").join("");
  const codes = data.reason_codes.map((c) => "<code>" + esc(c) + "</code>").join("");
  return '<div class="outcome ' + esc(data.outcome) + '">' +
    '<div class="verdict">' + esc(data.outcome_label) + "</div>" +
    (summary ? '<div class="summary">' + esc(summary) + "</div>" : "") +
    "<ul>" + reasons + "</ul>" +
    '<div class="codes">' + codes + "</div></div>";
}

/* Panel 1: procurement case */
let lastProcurement = null;
async function runProcurement(){
  const result = $("proc-result");
  try{
    const data = await postJSON("/api/procurement", {
      amount: $("proc-amount").value, cap: $("proc-cap").value});
    lastProcurement = data;
    result.innerHTML = outcomeHTML(data,
      "Order " + data.amount + " under a " + data.cap + " mandate cap " +
      "(ask-a-person line: " + data.ask_threshold + "). Agent " +
      data.agent_id + ", mandate " + data.mandate_id + ".");
    $("proc-decision").textContent = JSON.stringify(data.decision, null, 2);
    $("proc-bundle").textContent = JSON.stringify(data.evidence_bundle, null, 2);
    $("proc-decision-box").hidden = false;
    $("proc-bundle-box").hidden = false;
    $("proc-checks").innerHTML = "";
    ["proc-verify","proc-replay","proc-tamper","proc-download"]
      .forEach((id) => { $(id).disabled = false; });
  }catch(error){ showError(result, error); }
}
function checkLine(ok, title, detail, errors){
  const list = (errors && errors.length)
    ? "<ul>" + errors.map((e) => "<li>" + esc(e) + "</li>").join("") + "</ul>" : "";
  return '<div class="checkline ' + (ok ? "ok" : "bad") + '"><strong>' +
    esc(title) + "</strong> " + esc(detail) + list + "</div>";
}
$("proc-run").addEventListener("click", runProcurement);
document.querySelectorAll("[data-procurement-preset]").forEach((button) => {
  button.addEventListener("click", () => {
    const [amount, cap] = button.dataset.procurementPreset.split(",");
    $("proc-amount").value = amount; $("proc-cap").value = cap;
    runProcurement();
  });
});
$("proc-verify").addEventListener("click", async () => {
  try{
    const data = await postJSON("/api/procurement/verify",
      {evidence_bundle: lastProcurement.evidence_bundle});
    $("proc-checks").innerHTML = checkLine(data.verified,
      data.verified ? "Evidence bundle verified." : "Evidence bundle failed verification.",
      "Input hashes, bundle hash, and the demo-key signature were checked " +
      "without trusting the agent. Bundle hash " +
      lastProcurement.bundle_hash.slice(0, 16) + "…",
      data.errors);
  }catch(error){ showError($("proc-checks"), error); }
});
$("proc-replay").addEventListener("click", async () => {
  try{
    const data = await postJSON("/api/procurement/replay",
      {decision: lastProcurement.decision});
    $("proc-checks").innerHTML = checkLine(data.matches,
      data.matches ? "Replay matches." : "Replay does not match.",
      "Re-running the checker on the pinned inputs reproduced the " +
      data.replayed_outcome_label.toLowerCase() + " decision, its reasons, " +
      "and its input hashes (hashes match: " + data.input_hashes_match + ").");
  }catch(error){ showError($("proc-checks"), error); }
});
$("proc-tamper").addEventListener("click", async () => {
  try{
    const copy = JSON.parse(JSON.stringify(lastProcurement.evidence_bundle));
    copy.pinned_inputs.action.amount_cents = 100;
    copy.decision.pinned_inputs.action.amount_cents = 100;
    const data = await postJSON("/api/procurement/verify", {evidence_bundle: copy});
    $("proc-checks").innerHTML = checkLine(!data.verified,
      data.verified ? "Tampered copy verified — that must not happen."
                    : "Tampering detected, as expected.",
      "The copy claims the order was $1.00. The hashes and signature no " +
      "longer match the contents, so verification fails:",
      data.errors);
  }catch(error){ showError($("proc-checks"), error); }
});
$("proc-download").addEventListener("click", () => {
  const blob = new Blob(
    [JSON.stringify(lastProcurement.evidence_bundle, null, 2) + "\\n"],
    {type:"application/json"});
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "evidence-bundle.json";
  link.click();
  URL.revokeObjectURL(link.href);
});

/* Panel 2: enforcement checker */
async function runChecker(){
  const result = $("chk-result");
  try{
    const data = await postJSON("/api/checker", {
      amount: $("chk-amount").value,
      intent_ceiling: $("chk-ceiling").value,
      session_context: $("chk-session").value,
      ontology: $("chk-ontology").value});
    result.innerHTML = outcomeHTML(data,
      "Order " + data.amount + " · cap " + data.cap + " · intent ceiling " +
      (data.intent_ceiling || "none stated") + " · session snapshot " +
      data.session_context + " · ontology " + data.ontology_version + ".");
    const rows = Object.keys(data.input_hashes).sort().map((name) =>
      "<tr><td>" + esc(name) + "</td><td><code>" +
      esc(data.input_hashes[name]) + "</code></td></tr>").join("");
    $("chk-hashes").innerHTML =
      "<table><thead><tr><th>Pinned input</th><th>SHA-256 hash cited in the decision record</th></tr></thead>" +
      "<tbody>" + rows + "</tbody></table>";
    $("chk-decision").textContent = JSON.stringify(data.decision, null, 2);
    $("chk-decision-box").hidden = false;
  }catch(error){ showError(result, error); }
}
$("chk-run").addEventListener("click", runChecker);
const checkerPresets = {
  agree:    {amount:"18400", ceiling:"",      session:"present", ontology:"match"},
  widen:    {amount:"18400", ceiling:"40000", session:"present", ontology:"match"},
  narrow:   {amount:"18400", ceiling:"10000", session:"present", ontology:"match"},
  nosession:{amount:"18400", ceiling:"",      session:"absent",  ontology:"match"},
  ontology: {amount:"18400", ceiling:"",      session:"present", ontology:"conflict"}
};
document.querySelectorAll("[data-checker-preset]").forEach((button) => {
  button.addEventListener("click", () => {
    const preset = checkerPresets[button.dataset.checkerPreset];
    $("chk-amount").value = preset.amount;
    $("chk-ceiling").value = preset.ceiling;
    $("chk-session").value = preset.session;
    $("chk-ontology").value = preset.ontology;
    runChecker();
  });
});

/* Panel 3: revocation cascade */
let cascadeRevoked = false;
function renderCascade(data){
  $("cascade-tree").innerHTML = data.tree.map((node) =>
    '<div class="node" style="margin-left:' + (node.depth * 34) + 'px">' +
    '<span class="id">' + esc(node.mandate_id) + "</span>" +
    '<span class="pill ' + esc(node.status) + '">' + esc(node.status_label) + "</span>" +
    '<span class="meta">cap ' + esc(node.max_amount) +
    " · in-flight disposition: " + esc(node.in_flight_disposition) +
    (node.parent_mandate_id ? " · parent " + esc(node.parent_mandate_id) : " · root mandate") +
    "</span></div>").join("");
  const action = data.new_action;
  const gap = action.reason_code === "revocation_not_yet_received";
  const verdictClass = action.allowed ? (gap ? "ask_a_person" : "allow") : "deny";
  const verdict = action.allowed
    ? (gap ? "New action passes — receipt gap" : "New action allowed")
    : "New action denied";
  $("cascade-result").innerHTML =
    '<div class="outcome ' + verdictClass + '">' +
    '<div class="verdict">' + esc(verdict) + "</div>" +
    '<div class="summary">Checked at ' + esc(data.checked_at) +
    " under mandate-buying-eu, at enforcement point " +
    esc(data.enforcement_point.enforcement_point_id) +
    (data.enforcement_point.received_at
      ? " (revocation received " + esc(data.enforcement_point.received_at) + ")"
      : " (revocation not received)") + ".</div>" +
    "<ul><li>" + esc(action.reason) + "</li></ul>" +
    '<div class="codes"><code>' + esc(action.reason_code) + "</code></div></div>";
  const flightRows = data.in_flight.map((work) =>
    "<tr><td>" + esc(work.work_id) + "<br><span class=\\"meta\\">" +
    esc(work.description) + "</span></td><td>" + esc(work.mandate_id) +
    '</td><td><span class="pill disp">' + esc(work.disposition) +
    "</span></td><td>" + esc(work.required_action) + "</td></tr>").join("");
  const doneRows = data.completed.map((work) =>
    "<tr><td>" + esc(work.work_id) + "</td><td>" + esc(work.mandate_id) +
    "</td><td>" + esc(work.completed_at) + "</td><td>" +
    (work.revocation_recorded_at
      ? "Stands. Revocation recorded at " + esc(work.revocation_recorded_at) + "."
      : "Stands.") + "</td></tr>").join("");
  $("cascade-detail").innerHTML =
    "<h3 style=\\"margin-top:22px\\">Work already running</h3>" +
    "<table><thead><tr><th>Work</th><th>Mandate</th><th>Stated disposition</th><th>What happens</th></tr></thead>" +
    "<tbody>" + flightRows + "</tbody></table>" +
    "<h3 style=\\"margin-top:22px\\">Completed work</h3>" +
    "<table><thead><tr><th>Work</th><th>Mandate</th><th>Completed at</th><th>Standing</th></tr></thead>" +
    "<tbody>" + doneRows + "</tbody></table>" +
    (data.report
      ? '<div class="checkline"><strong>Revocation report:</strong> ' +
        esc(data.report.revoked_mandate_id) + " revoked at " +
        esc(data.report.revoked_at) + " — " + esc(data.report.reason) +
        " Mandates that lose authority: " +
        esc(data.report.affected_mandate_ids.join(", ")) +
        ". Continuation requires a new mandate from a still-valid " +
        "principal; nothing is inherited silently.</div>"
      : "");
  $("cascade-revoke").disabled = data.revoked;
  $("cascade-reset").disabled = !data.revoked;
}
async function runCascade(){
  try{
    const data = await postJSON("/api/cascade", {
      revoked: cascadeRevoked,
      receipt_received: $("cascade-receipt").checked});
    renderCascade(data);
  }catch(error){ showError($("cascade-result"), error); }
}
$("cascade-revoke").addEventListener("click", () => {
  cascadeRevoked = true; runCascade();
});
$("cascade-reset").addEventListener("click", () => {
  cascadeRevoked = false; runCascade();
});
$("cascade-receipt").addEventListener("change", runCascade);

/* Show the book's numbers as soon as the page opens. */
runProcurement();
runChecker();
runCascade();
</script>
</body>
</html>
"""


MAX_BODY_BYTES = 1_000_000


class UIRequestHandler(BaseHTTPRequestHandler):
    """Serve the page and the JSON endpoints on localhost.

    All decisions are made by ``handle_api`` and the Chapter 1
    modules behind it. This handler only moves bytes: it reads a
    bounded JSON body, calls ``handle_api``, and writes the reply
    with headers that keep the page self-contained.
    """

    server_version = "AgentIdentityChapter1UI/1.0"

    def _send(
        self, status: int, body: bytes, content_type: str
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'unsafe-inline'; "
            "style-src 'unsafe-inline'; img-src 'none'; "
            "connect-src 'self'; base-uri 'none'; "
            "form-action 'self'",
        )
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        self._send(
            status,
            json.dumps(payload).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._send(
                200,
                render_page().encode("utf-8"),
                "text/html; charset=utf-8",
            )
        elif path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
        elif path.startswith("/api/"):
            status, payload = handle_api("GET", path, {})
            self._send_json(status, payload)
        else:
            self._send_json(404, {"error": f"No page at {path}."})

    do_HEAD = do_GET

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_json(
                413, {"error": "Request body is too large."}
            )
            return
        raw = self.rfile.read(length) if length else b""
        try:
            payload = json.loads(raw.decode("utf-8")) if raw else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Send a JSON object."})
            return
        status, result = handle_api("POST", path, payload)
        self._send_json(status, result)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the terminal quiet apart from the start-up lines."""
        sys.stderr.write(
            "%s - %s\n" % (self.address_string(), format % args)
        )


def main(argv: Optional[list[str]] = None) -> None:
    """Start the Chapter 1 UI server until Ctrl-C."""
    parser = argparse.ArgumentParser(
        description=(
            "Interactive web UI for the Chapter 1 use cases of "
            "Agent Identity. Standard library only; works offline."
        )
    )
    parser.add_argument(
        "--host",
        default=HOST,
        help=(
            "Address to bind (default %(default)s, your own "
            "machine only). Changing this exposes the page to "
            "other machines."
        ),
    )
    parser.add_argument(
        "--port",
        type=int,
        default=PORT,
        help="Port to listen on (default %(default)s).",
    )
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), UIRequestHandler)
    print(
        "Chapter 1 interactive UI — Why Agents Need Their Own Identity",
        flush=True,
    )
    print(f"Open http://{args.host}:{args.port} in your browser.", flush=True)
    print("Press Ctrl-C to stop.", flush=True)
    print(f"Disclaimer: {DISCLAIMER}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
