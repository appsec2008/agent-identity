"""Interactive web UI for the Chapter 2 use cases.

Run from the repository root:

    python3 chapter02/ui/server.py

Then open http://127.0.0.1:8765 in a browser. Press Ctrl-C in the
terminal to stop the server.

The page has one panel per Chapter 2 use case:

1. Agent registration: register an agent under a principal,
   sponsor, and operator, then try a duplicate, two kinds of
   copy, a missing sponsor record, and a retired identifier.
2. Lifecycle: run the agent through created, approved, active,
   suspended, and retired; try skipping approval, returning a
   revoked agent to active, retiring without confirmations, and
   handing over to a successor.
3. Orphan detection: make the sponsor leave, retire the
   principal, delete records, import a legacy agent, and read the
   orphan list with each missing record named. Then name a new
   sponsor and watch the finding clear.
4. Revocation budget: divide a declared bound across publication,
   propagation, cache lifetime, and child expiry, then judge
   measured drill times against it.

Every panel calls the real Chapter 2 code. This module imports
``registry``, ``lifecycle``, ``orphans``, and ``budget`` from the
sibling use-case folders; it reimplements no rule. The only logic
here is turning browser input into records, calling the use-case
functions, and turning their results into JSON and HTML.

Standard library only (``http.server``), no external assets, works
offline. The server binds to 127.0.0.1 by default. It keeps no
state between requests: each request rebuilds the case registry
from the values the page sends, which keeps every result
repeatable and makes the handler functions testable without
binding a port (see ``test_ui.py``).

Disclaimer: this code works and is tested, but do not put it
directly into production. Before production use, adapt it to your
environment and do security testing, performance testing, and
integration testing. The registry on this page is a local
simulation with invented example records; it connects to no real
company directory or identity provider.
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

_HERE = Path(__file__).resolve().parent
_CHAPTER_DIR = _HERE.parent
_REPO_ROOT = _CHAPTER_DIR.parent
for _path in (
    _REPO_ROOT,
    _CHAPTER_DIR / "agent-registration",
    _CHAPTER_DIR / "lifecycle",
    _CHAPTER_DIR / "orphan-detection",
    _CHAPTER_DIR / "revocation-budget",
):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from budget import (  # noqa: E402
    DrillMeasurement,
    RevocationBudget,
    calculate_budget,
    judge_drill,
)
from lifecycle import (  # noqa: E402
    can_act,
    lifecycle_trace,
    register_successor,
    transition,
)
from orphans import assign_new_sponsor, find_orphans  # noqa: E402
from registry import (  # noqa: E402
    AgentRegistration,
    build_case_registry,
)

from common.records import Sponsor  # noqa: E402

HOST = "127.0.0.1"
PORT = 8765

DISCLAIMER = (
    "This code works and is tested, but do not put it directly "
    "into production. Before production use, adapt it to your "
    "environment and do security testing, performance testing, "
    "and integration testing. The registry on this page is a "
    "local simulation with invented example records; it connects "
    "to no real company directory or identity provider."
)

AGENT = "agent-procurement-01"
PRINCIPAL = "principal-operations-director"
REVOCATION_OWNER = "revocation-owner-operations-manager"
SPONSOR = "sponsor-procurement-lead"
OPERATOR = "operator-platform-team"
CASE_PURPOSE = "Place purchase orders for production components."
CASE_WORKLOAD = "workload-procurement-service"


class BadInput(ValueError):
    """Browser input the page cannot turn into a record."""


def _text(payload: dict[str, Any], field: str, default: str) -> str:
    """Read a short text field, or fall back to the case value."""
    value = payload.get(field, default)
    if not isinstance(value, str) or not value.strip():
        raise BadInput(f"{field} must be non-empty text.")
    if len(value) > 200:
        raise BadInput(f"{field} must be at most 200 characters.")
    return value.strip()


def _bool(payload: dict[str, Any], field: str) -> bool:
    """Read a boolean field from a request payload."""
    value = payload.get(field, False)
    if not isinstance(value, bool):
        raise BadInput(f"{field} must be true or false.")
    return value


def _seconds(payload: dict[str, Any], field: str) -> int:
    """Read a whole number of seconds, 0 to 86,400."""
    value = payload.get(field)
    if isinstance(value, bool) or value is None:
        raise BadInput(f"{field} must be a whole number of seconds.")
    try:
        seconds = int(str(value).strip())
    except ValueError:
        raise BadInput(
            f"{field} must be a whole number of seconds."
        ) from None
    if seconds < 0 or seconds > 86400:
        raise BadInput(
            f"{field} must be between 0 and 86,400 seconds."
        )
    return seconds


def _choice(
    payload: dict[str, Any], field: str, allowed: tuple[str, ...]
) -> str:
    """Read a field that must be one of the named choices."""
    value = payload.get(field)
    if value not in allowed:
        raise BadInput(
            f"{field} must be one of: {', '.join(allowed)}."
        )
    return str(value)


def _activate_case_agent(registry) -> None:
    """Approve and activate the case agent through the real code."""
    transition(
        registry, AGENT, "approved", actor_id=SPONSOR,
        actor_role="sponsor", at_time="2026-12-20T10:00:00Z",
        reason="Purpose, operator, and budget checked.",
        security_checks_passed=True,
    )
    transition(
        registry, AGENT, "active", actor_id=OPERATOR,
        actor_role="operator", at_time="2026-12-20T11:00:00Z",
        reason="Workload started.",
    )


# -- Panel 1: registration --------------------------------------------


def registration_decision(payload: dict[str, Any]) -> dict[str, Any]:
    """Panel 1: one registration attempt against the case registry.

    The case agent is already registered. The scenario chooses the
    attempt: a genuinely new agent, a duplicate, a copy claiming
    the identity from another workload, a copy under a new
    identifier, a sponsor with no record, or reuse of a retired
    identifier.
    """
    scenario = _choice(
        payload,
        "scenario",
        (
            "register_new",
            "duplicate",
            "clone_same_id",
            "clone_new_id",
            "missing_sponsor",
            "retired_id_reuse",
        ),
    )
    agent_id = _text(payload, "agent_id", AGENT)
    purpose = _text(payload, "purpose", CASE_PURPOSE)
    workload_id = _text(payload, "workload_id", CASE_WORKLOAD)
    registry = build_case_registry()
    sponsor_id = SPONSOR
    if scenario == "register_new":
        if agent_id == AGENT:
            agent_id = "agent-catalogue-01"
        if purpose == CASE_PURPOSE:
            purpose = "Keep the supplier catalogue current."
        if workload_id == CASE_WORKLOAD:
            workload_id = "workload-catalogue-service"
    elif scenario == "clone_same_id":
        agent_id = AGENT
        if workload_id == CASE_WORKLOAD:
            workload_id = "workload-attacker-copy"
    elif scenario == "clone_new_id":
        if agent_id == AGENT:
            agent_id = "agent-procurement-copy"
        purpose = CASE_PURPOSE
        workload_id = CASE_WORKLOAD
    elif scenario == "missing_sponsor":
        sponsor_id = "sponsor-nobody"
        if agent_id == AGENT:
            agent_id = "agent-catalogue-01"
    elif scenario == "retired_id_reuse":
        _activate_case_agent(registry)
        transition(
            registry, AGENT, "retired", actor_id=PRINCIPAL,
            actor_role="principal",
            at_time="2027-06-01T09:00:00Z",
            reason="Work ended.", credentials_destroyed=True,
            mandates_terminated=True,
            principal_decision_confirmed=True,
            finance_confirmed_open_work_closed=True,
        )
        agent_id = AGENT
        purpose = "A different purpose entirely."
        workload_id = "workload-new-service"
    decision = registry.register_agent(
        agent_id=agent_id,
        display_name="Procurement Agent",
        principal_id=PRINCIPAL,
        sponsor_id=sponsor_id,
        operator_id=OPERATOR,
        purpose=purpose,
        workload_id=workload_id,
        revocation_budget_seconds=3600,
        at_time="2027-06-03T09:00:00Z",
    )
    result = decision.to_dict()
    result["scenario"] = scenario
    result["existing_agent"] = registry.agent(AGENT).to_dict()
    return result


# -- Panel 2: lifecycle -------------------------------------------------


def _step(registry, label, decision, agent_id=AGENT):
    record = registry.agent(agent_id)
    return {
        "move": label,
        "accepted": decision.accepted,
        "reason_code": decision.reason_code,
        "reason": decision.reason,
        "state_after": record.state if record else "",
        "version": record.version if record else None,
        "can_act": can_act(record) if record else False,
    }


def lifecycle_run(payload: dict[str, Any]) -> dict[str, Any]:
    """Panel 2: run one lifecycle scenario and return its trace."""
    scenario = _choice(
        payload,
        "scenario",
        (
            "full_lifecycle",
            "skip_approval",
            "revoked_return",
            "retire_unconfirmed",
            "successor",
        ),
    )
    registry = build_case_registry()
    steps = []

    def move(to_state, actor_id, actor_role, at, reason, **kwargs):
        decision = transition(
            registry, AGENT, to_state, actor_id=actor_id,
            actor_role=actor_role, at_time=at, reason=reason,
            **kwargs,
        )
        steps.append(_step(registry, f"Move to {to_state}",
                           decision))
        return decision

    if scenario == "skip_approval":
        move("active", OPERATOR, "operator",
             "2026-12-20T09:30:00Z", "Skip approval and start.")
    elif scenario == "full_lifecycle":
        move("approved", SPONSOR, "sponsor",
             "2026-12-20T10:00:00Z", "Checked and approved.",
             security_checks_passed=True)
        move("active", OPERATOR, "operator",
             "2026-12-20T11:00:00Z", "Workload started.")
        move("suspended", SPONSOR, "sponsor",
             "2027-01-05T09:00:00Z", "Prices under review.")
        move("active", OPERATOR, "operator",
             "2027-01-06T09:00:00Z", "Operator tries to restart.")
        move("active", SPONSOR, "sponsor",
             "2027-01-06T10:00:00Z", "Review finished.")
        move("retired", PRINCIPAL, "principal",
             "2027-06-01T09:00:00Z", "Replacement ready.",
             credentials_destroyed=True, mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
    elif scenario == "revoked_return":
        _activate_case_agent(registry)
        move("revoked", REVOCATION_OWNER, "revocation_owner",
             "2027-02-01T09:00:00Z",
             "Mandate withdrawn after the excess order.")
        move("active", OPERATOR, "operator",
             "2027-02-02T09:00:00Z", "Try to bring it back.")
        move("retired", OPERATOR, "operator",
             "2027-02-03T09:00:00Z", "Close the record.",
             credentials_destroyed=True, mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
    elif scenario == "retire_unconfirmed":
        _activate_case_agent(registry)
        move("retired", PRINCIPAL, "principal",
             "2027-06-01T09:00:00Z", "Retire it now.")
        move("retired", PRINCIPAL, "principal",
             "2027-06-01T10:00:00Z",
             "Credentials destroyed; mandates terminated.",
             credentials_destroyed=True, mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
    elif scenario == "successor":
        _activate_case_agent(registry)
        move("retired", PRINCIPAL, "principal",
             "2027-06-01T09:00:00Z", "Replacement ready.",
             credentials_destroyed=True, mandates_terminated=True,
             principal_decision_confirmed=True,
             finance_confirmed_open_work_closed=True)
        decision = register_successor(
            registry, AGENT,
            new_agent_id="agent-procurement-02",
            display_name="Procurement Agent",
            workload_id=CASE_WORKLOAD,
            evidence_record_ids=("evidence-bundle-order-61400",),
            at_time="2027-06-02T09:00:00Z",
        )
        steps.append({
            "move": "Register successor agent-procurement-02",
            "accepted": decision.accepted,
            "reason_code": decision.reason_code,
            "reason": decision.reason,
            "state_after": (
                decision.record.state if decision.record else ""
            ),
            "version": (
                decision.record.version if decision.record else None
            ),
            "can_act": False,
            "live_authority_inherited": (
                decision.live_authority_inherited
            ),
            "requires_new_mandate": decision.requires_new_mandate,
            "inherited_record_ids": list(
                decision.inherited_record_ids
            ),
        })
    return {
        "scenario": scenario,
        "steps": steps,
        "trace": lifecycle_trace(registry, AGENT),
        "history_verifies": registry.verify_history(AGENT),
        "final_record": registry.agent(AGENT).to_dict(),
    }


# -- Panel 3: orphans ---------------------------------------------------


def orphan_run(payload: dict[str, Any]) -> dict[str, Any]:
    """Panel 3: break responsible records and list the orphans."""
    registry = build_case_registry()
    _activate_case_agent(registry)
    if _bool(payload, "sponsor_left"):
        registry.set_sponsor_status(SPONSOR, "left")
    if _bool(payload, "sponsor_record_deleted"):
        registry.remove_sponsor_record(SPONSOR)
    if _bool(payload, "principal_retired"):
        registry.set_principal_status(PRINCIPAL, "retired")
    if _bool(payload, "operator_left"):
        registry.set_operator_status(OPERATOR, "left")
    if _bool(payload, "include_legacy"):
        registry.import_legacy_agent(
            AgentRegistration(
                agent_id="agent-legacy-07",
                display_name="Legacy Reporting Agent",
                principal_id="principal-gone",
                sponsor_id="sponsor-gone",
                operator_id=OPERATOR,
                purpose="Produce the weekly report.",
                workload_id="workload-legacy-reporting",
                revocation_budget_seconds=3600,
                state="active",
                created_at="2025-03-01T09:00:00Z",
                updated_at="2025-03-01T09:00:00Z",
            )
        )
    findings_before = [f.to_dict() for f in find_orphans(registry)]
    handover = None
    if _bool(payload, "assign_new_sponsor"):
        registry.add_sponsor(
            Sponsor(
                sponsor_id="sponsor-operations-manager",
                display_name="Daniel Osei, Operations Manager",
                team="Operations",
            )
        )
        handover = assign_new_sponsor(
            registry, AGENT, "sponsor-operations-manager",
            at_time="2027-02-10T09:00:00Z",
        ).to_dict()
    findings = [f.to_dict() for f in find_orphans(registry)]
    return {
        "findings_before_handover": findings_before,
        "findings": findings,
        "orphan_count": len({f["agent_id"] for f in findings}),
        "handover": handover,
    }


# -- Panel 4: revocation budget -----------------------------------------


def budget_run(payload: dict[str, Any]) -> dict[str, Any]:
    """Panel 4: calculate a budget and judge one drill against it."""
    bound = _seconds(payload, "declared_bound_seconds")
    if bound <= 0:
        raise BadInput(
            "declared_bound_seconds must be more than 0."
        )
    budget = RevocationBudget(
        declared_bound_seconds=bound,
        publication_seconds=_seconds(payload, "publication_seconds"),
        propagation_seconds=_seconds(payload, "propagation_seconds"),
        cache_lifetime_seconds=_seconds(
            payload, "cache_lifetime_seconds"
        ),
        child_expiry_seconds=_seconds(
            payload, "child_expiry_seconds"
        ),
    )
    event_kind = _choice(
        payload,
        "event_kind",
        ("full_revocation", "scope_downgrade"),
    )
    measurement = DrillMeasurement(
        enforcement_point_id=_text(
            payload, "enforcement_point_id",
            "point-supplier-portal",
        ),
        publication_seconds=_seconds(
            payload, "drill_publication_seconds"
        ),
        propagation_seconds=_seconds(
            payload, "drill_propagation_seconds"
        ),
        cache_lifetime_seconds=_seconds(
            payload, "drill_cache_lifetime_seconds"
        ),
        child_expiry_seconds=_seconds(
            payload, "drill_child_expiry_seconds"
        ),
        event_kind=event_kind,
    )
    return {
        "budget": budget.to_dict(),
        "verdict": calculate_budget(budget).to_dict(),
        "drill": judge_drill(budget, measurement).to_dict(),
        "measured_stages": measurement.stage_seconds(),
    }


# -- Routing --------------------------------------------------------------


_POST_ROUTES = {
    "/api/registration": registration_decision,
    "/api/lifecycle": lifecycle_run,
    "/api/orphans": orphan_run,
    "/api/budget": budget_run,
}


def handle_api(
    method: str, path: str, payload: Optional[dict[str, Any]] = None
) -> tuple[int, dict[str, Any]]:
    """Route one API request; testable without binding a port."""
    if path == "/api/health":
        if method != "GET":
            return 405, {"error": "Use GET for /api/health."}
        return 200, {"status": "ok", "chapter": 2}
    handler = _POST_ROUTES.get(path)
    if handler is None:
        return 404, {"error": f"No such endpoint: {path}"}
    if method != "POST":
        return 405, {"error": f"Use POST for {path}."}
    try:
        return 200, handler(payload or {})
    except BadInput as error:
        return 400, {"error": str(error)}
    except (ValueError, KeyError) as error:
        return 400, {"error": str(error)}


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
<title>Chapter 2 — Creating, Managing, and Retiring Agent
Identities · Agent Identity code</title>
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
  .pill.created,.pill.approved{background:var(--cream-deep);
    color:var(--navy-soft)}
  .pill.suspended{background:var(--ask-bg);color:var(--ask)}
  .pill.retired{background:#e8e2d2;color:var(--muted)}
  .checkrow{display:flex;flex-wrap:wrap;gap:10px 22px;margin:14px 0}
  .checkrow label{display:flex;gap:8px;align-items:center;
    font-weight:600;color:var(--navy);font-size:14.5px}
  .checkrow input{width:19px;height:19px;accent-color:var(--clay)}
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <p class="eyebrow">Agent Identity · Chapter 2 · Interactive code</p>
    <h1>Creating, Managing, and Retiring Agent Identities</h1>
    <p class="lede">Four runnable use cases from Chapter 2. Register
    the procurement agent under a principal, a sponsor, and an
    operator; move it through its lifecycle; find the agents nobody
    owns; and test the declared revocation budget with a drill.
    Every result comes from the real code in this repository.</p>
    <ul class="chips">
      <li>Principal: Operations Director</li>
      <li>Sponsor: Priya Nair, Procurement Lead</li>
      <li>Operator: Platform Team</li>
      <li>Declared revocation budget: 3600 seconds (60 minutes)</li>
    </ul>
    <nav class="panels">
      <a href="#registration"><span class="num">1</span>Registration</a>
      <a href="#lifecycle"><span class="num">2</span>Lifecycle</a>
      <a href="#orphans"><span class="num">3</span>Orphan detection</a>
      <a href="#budget"><span class="num">4</span>Revocation budget</a>
    </nav>
    <div class="howto">
      <div><strong>Start with a preset.</strong> Each panel opens with
      the book's case already run. Preset buttons load the scenarios
      the chapter describes.</div>
      <div><strong>Then break it.</strong> Submit a copy, skip
      approval, make the sponsor leave, stretch the cache. The
      rejection names its reason code.</div>
      <div><strong>Read the record.</strong> Every panel shows the
      versioned record or trace behind the result, so you can check
      the claim against the evidence.</div>
    </div>
  </header>

  <section class="panel" id="registration">
    <div class="panel-head"><div class="panel-num">1</div><div>
      <h2>Agent registration</h2>
      <p class="panel-sub">The procurement agent
      (<code>agent-procurement-01</code>) is already registered in
      the created state. Try to register it again, copy it, or
      register a new agent.</p></div></div>
    <div class="teach"><strong>What this proves:</strong>
    registration needs a principal, a sponsor, an operator, and a
    stated purpose, and it gives the agent no authority. A
    duplicate, a copy, and a reused retired identifier are each
    rejected with their own reason code.</div>
    <div class="presets"><span>Presets</span>
      <button class="chip" data-reg="register_new">Register a new
      catalogue agent</button>
      <button class="chip" data-reg="duplicate">Duplicate
      submission</button>
      <button class="chip" data-reg="clone_same_id">Copy, same
      identifier</button>
      <button class="chip" data-reg="clone_new_id">Copy, new
      identifier</button>
      <button class="chip" data-reg="missing_sponsor">Sponsor with
      no record</button>
      <button class="chip" data-reg="retired_id_reuse">Reuse a
      retired identifier</button>
    </div>
    <div class="fields">
      <label class="field">Agent identifier
        <span class="hint">The identifier the attempt claims.</span>
        <input type="text" id="reg-agent-id"
          value="agent-procurement-01"></label>
      <label class="field">Stated purpose
        <span class="hint">What the sponsor says the agent is
        for.</span>
        <input type="text" id="reg-purpose"
          value="Place purchase orders for production components.">
      </label>
      <label class="field">Workload
        <span class="hint">Where this claimant runs.</span>
        <input type="text" id="reg-workload"
          value="workload-procurement-service"></label>
    </div>
    <div class="actions">
      <button class="primary" id="reg-run">Run the selected
      registration attempt</button>
    </div>
    <div class="result" id="reg-result"></div>
  </section>

  <section class="panel" id="lifecycle">
    <div class="panel-head"><div class="panel-num">2</div><div>
      <h2>Lifecycle, retirement, and the successor</h2>
      <p class="panel-sub">Created, approved, active, suspended,
      revoked, retired. Each move names who may trigger it, and
      every move writes a new version of the record.</p></div></div>
    <div class="teach"><strong>What this proves:</strong> only an
    active agent may act; revocation and retirement are one-way;
    and a successor inherits records, never live authority.</div>
    <div class="presets"><span>Presets</span>
      <button class="chip" data-life="full_lifecycle">Full
      lifecycle to retirement</button>
      <button class="chip" data-life="skip_approval">Skip
      approval</button>
      <button class="chip" data-life="revoked_return">Revoked agent
      tries to return</button>
      <button class="chip" data-life="retire_unconfirmed">Retire
      without confirmations</button>
      <button class="chip" data-life="successor">Hand over to a
      successor</button>
    </div>
    <div class="result" id="life-result"></div>
  </section>

  <section class="panel" id="orphans">
    <div class="panel-head"><div class="panel-num">3</div><div>
      <h2>Orphan detection</h2>
      <p class="panel-sub">The procurement agent is active. Break
      the records of the people answerable for it and read the
      orphan list, with each missing record named.</p></div></div>
    <div class="teach"><strong>What this proves:</strong> when the
    sponsor leaves or a record is deleted, the agent keeps running
    and nobody named answers for it — until the check lists it and
    a new sponsor takes over.</div>
    <div class="presets"><span>Presets</span>
      <button class="chip" data-orphan="healthy">Everyone
      present</button>
      <button class="chip" data-orphan="sponsor_left">Sponsor
      leaves</button>
      <button class="chip" data-orphan="legacy">Sponsor leaves +
      legacy agent</button>
      <button class="chip" data-orphan="handover">Sponsor leaves,
      then a new sponsor takes over</button>
    </div>
    <div class="checkrow">
      <label><input type="checkbox" id="orph-sponsor-left">
        Sponsor has left</label>
      <label><input type="checkbox" id="orph-sponsor-deleted">
        Sponsor record deleted</label>
      <label><input type="checkbox" id="orph-principal-retired">
        Principal retired</label>
      <label><input type="checkbox" id="orph-operator-left">
        Operator has left</label>
      <label><input type="checkbox" id="orph-legacy">
        Import a legacy agent</label>
      <label><input type="checkbox" id="orph-handover">
        Name a new sponsor</label>
    </div>
    <div class="actions">
      <button class="primary" id="orph-run">Run the orphan
      check</button>
    </div>
    <div class="result" id="orph-result"></div>
  </section>

  <section class="panel" id="budget">
    <div class="panel-head"><div class="panel-num">4</div><div>
      <h2>Revocation budget and drill</h2>
      <p class="panel-sub">The sponsor declared a 3600-second (60-minute) bound
      at registration. Divide it across the four stages, then judge
      measured drill times against it.</p></div></div>
    <div class="teach"><strong>What this proves:</strong> the four
    stages add up for the slowest enforcement point, and a bound
    no drill has met is a claim, not a measurement. A scope
    downgrade is judged against the same bound.</div>
    <div class="presets"><span>Presets</span>
      <button class="chip" data-budget="case">The book's budget,
      supplier-portal drill</button>
      <button class="chip" data-budget="passing">A drill that
      passes</button>
      <button class="chip" data-budget="over">A budget over its
      bound</button>
      <button class="chip" data-budget="downgrade">Scope downgrade
      drill</button>
    </div>
    <div class="fields">
      <label class="field">Declared bound (seconds)
        <input type="number" id="bud-bound" value="3600" min="1">
      </label>
      <label class="field">Publication (seconds)
        <input type="number" id="bud-publication" value="300"
          min="0"></label>
      <label class="field">Propagation (seconds)
        <input type="number" id="bud-propagation" value="900"
          min="0"></label>
      <label class="field">Cache lifetime (seconds)
        <input type="number" id="bud-cache" value="1200" min="0">
      </label>
      <label class="field">Child expiry (seconds)
        <input type="number" id="bud-child" value="600" min="0">
      </label>
      <label class="field">Drill event
        <select id="bud-event">
          <option value="full_revocation">Full revocation</option>
          <option value="scope_downgrade">Scope downgrade</option>
        </select></label>
    </div>
    <div class="fields">
      <label class="field">Drill: publication measured
        <input type="number" id="drill-publication" value="250"
          min="0"></label>
      <label class="field">Drill: propagation measured
        <input type="number" id="drill-propagation" value="1200"
          min="0"></label>
      <label class="field">Drill: cache measured
        <input type="number" id="drill-cache" value="2100" min="0">
      </label>
      <label class="field">Drill: child expiry measured
        <input type="number" id="drill-child" value="450" min="0">
      </label>
    </div>
    <div class="actions">
      <button class="primary" id="bud-run">Calculate the budget
      and judge the drill</button>
    </div>
    <div class="result" id="bud-result"></div>
  </section>

  <footer>
    <h2>Disclaimer — read before production use</h2>
    <p>__DISCLAIMER__</p>
    <p>Chapter 2 code: <code>chapter02/agent-registration/</code>,
    <code>chapter02/lifecycle/</code>,
    <code>chapter02/orphan-detection/</code>, and
    <code>chapter02/revocation-budget/</code>. Run the demos and
    tests from the repository root; see
    <code>chapter02/README.md</code>.</p>
  </footer>
</div>
<script>
"use strict";
const $ = (id) => document.getElementById(id);
function esc(value) {
  return String(value).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;",
    "'": "&#39;"}[c]));
}
async function postJSON(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Request failed.");
  return data;
}
function verdictHTML(ok, title, reason, code) {
  const cls = ok ? "allow" : "deny";
  return `<div class="outcome ${cls}"><div class="verdict">` +
    `${esc(title)}</div><div class="summary">${esc(reason)}</div>` +
    `<div class="codes"><code>${esc(code)}</code></div></div>`;
}
function showError(el, error) {
  el.innerHTML = `<div class="error">${esc(error.message)}</div>`;
}
function jsonDetails(label, value) {
  return `<details><summary>${esc(label)}</summary><pre>` +
    `${esc(JSON.stringify(value, null, 2))}</pre></details>`;
}

/* Panel 1: registration */
let regScenario = "duplicate";
async function runRegistration() {
  const el = $("reg-result");
  try {
    const data = await postJSON("/api/registration", {
      scenario: regScenario,
      agent_id: $("reg-agent-id").value,
      purpose: $("reg-purpose").value,
      workload_id: $("reg-workload").value,
    });
    let html = verdictHTML(
      data.accepted,
      data.accepted ? "Registered" : "Rejected",
      data.reason, data.reason_code);
    if (data.record) {
      html += jsonDetails("Registration record (JSON)", data.record);
    }
    html += jsonDetails(
      "Existing procurement agent record (JSON)",
      data.existing_agent);
    el.innerHTML = html;
  } catch (error) { showError(el, error); }
}
document.querySelectorAll("[data-reg]").forEach((button) => {
  button.addEventListener("click", () => {
    regScenario = button.dataset.reg;
    runRegistration();
  });
});
$("reg-run").addEventListener("click", runRegistration);

/* Panel 2: lifecycle */
async function runLifecycle(scenario) {
  const el = $("life-result");
  try {
    const data = await postJSON("/api/lifecycle",
      {scenario: scenario});
    let html = "<table><thead><tr><th>Move</th><th>Outcome</th>" +
      "<th>State after</th><th>May act?</th><th>Reason</th></tr>" +
      "</thead><tbody>";
    for (const step of data.steps) {
      html += `<tr><td>${esc(step.move)}</td>` +
        `<td><span class="pill ${step.accepted ? "active" :
          "revoked"}">${step.accepted ? "Accepted" :
          "Rejected"}</span><br><code>${esc(step.reason_code)}` +
        `</code></td>` +
        `<td><span class="pill ${esc(step.state_after)}">` +
        `${esc(step.state_after)}</span> v${esc(step.version)}` +
        `</td><td>${step.can_act ? "Yes, under a mandate" :
          "No"}</td><td>${esc(step.reason)}</td></tr>`;
    }
    html += "</tbody></table>";
    html += `<div class="checkline ${data.history_verifies ?
      "ok" : "bad"}"><strong>History chain:</strong> ` +
      `${data.history_verifies ? "every record version hashes " +
        "to the next; no silent edit." : "broken."}</div>`;
    html += jsonDetails("Lifecycle trace (JSON)", data.trace);
    html += jsonDetails("Final record (JSON)", data.final_record);
    el.innerHTML = html;
  } catch (error) { showError(el, error); }
}
document.querySelectorAll("[data-life]").forEach((button) => {
  button.addEventListener("click", () =>
    runLifecycle(button.dataset.life));
});

/* Panel 3: orphans */
function orphanPayload() {
  return {
    sponsor_left: $("orph-sponsor-left").checked,
    sponsor_record_deleted: $("orph-sponsor-deleted").checked,
    principal_retired: $("orph-principal-retired").checked,
    operator_left: $("orph-operator-left").checked,
    include_legacy: $("orph-legacy").checked,
    assign_new_sponsor: $("orph-handover").checked,
  };
}
function findingsHTML(findings) {
  if (!findings.length) {
    return `<div class="checkline ok"><strong>No orphan ` +
      `agents.</strong> Every agent has a principal, a sponsor, ` +
      `and an operator on record.</div>`;
  }
  let html = "<table><thead><tr><th>Orphan agent</th>" +
    "<th>Missing record</th><th>Why it matters</th>" +
    "<th>Fix</th></tr></thead><tbody>";
  for (const f of findings) {
    html += `<tr><td><code>${esc(f.agent_id)}</code><br>` +
      `<span class="pill ${esc(f.state)}">${esc(f.state)}</span>` +
      `</td><td>${esc(f.missing_role)} ` +
      `<code>${esc(f.missing_record_id)}</code><br><code>` +
      `${esc(f.reason_code)}</code></td>` +
      `<td>${esc(f.reason)}</td>` +
      `<td>${esc(f.recommended_action)}</td></tr>`;
  }
  return html + "</tbody></table>";
}
async function runOrphans() {
  const el = $("orph-result");
  try {
    const data = await postJSON("/api/orphans", orphanPayload());
    let html = "";
    if (data.handover) {
      html += `<div class="checkline ${data.handover.accepted ?
        "ok" : "bad"}"><strong>Sponsor handover:</strong> ` +
        `${esc(data.handover.reason)}</div>`;
      html += "<h3>Orphans after the handover</h3>";
    }
    html += findingsHTML(data.findings);
    el.innerHTML = html;
  } catch (error) { showError(el, error); }
}
const orphanPresets = {
  healthy: {},
  sponsor_left: {sponsor_left: true},
  legacy: {sponsor_left: true, include_legacy: true},
  handover: {sponsor_left: true, assign_new_sponsor: true},
};
document.querySelectorAll("[data-orphan]").forEach((button) => {
  button.addEventListener("click", () => {
    const preset = orphanPresets[button.dataset.orphan];
    $("orph-sponsor-left").checked = !!preset.sponsor_left;
    $("orph-sponsor-deleted").checked = false;
    $("orph-principal-retired").checked = false;
    $("orph-operator-left").checked = false;
    $("orph-legacy").checked = !!preset.include_legacy;
    $("orph-handover").checked = !!preset.assign_new_sponsor;
    runOrphans();
  });
});
$("orph-run").addEventListener("click", runOrphans);

/* Panel 4: revocation budget */
function budgetPayload() {
  return {
    declared_bound_seconds: $("bud-bound").value,
    publication_seconds: $("bud-publication").value,
    propagation_seconds: $("bud-propagation").value,
    cache_lifetime_seconds: $("bud-cache").value,
    child_expiry_seconds: $("bud-child").value,
    event_kind: $("bud-event").value,
    enforcement_point_id: "point-supplier-portal",
    drill_publication_seconds: $("drill-publication").value,
    drill_propagation_seconds: $("drill-propagation").value,
    drill_cache_lifetime_seconds: $("drill-cache").value,
    drill_child_expiry_seconds: $("drill-child").value,
  };
}
async function runBudget() {
  const el = $("bud-result");
  try {
    const data = await postJSON("/api/budget", budgetPayload());
    const v = data.verdict, d = data.drill, b = data.budget;
    let html = verdictHTML(
      v.within_bound,
      v.within_bound ? "Budget fits the bound" :
        "Budget over the bound",
      v.reason,
      `total ${v.total_seconds}s · bound ` +
      `${v.declared_bound_seconds}s · headroom ` +
      `${v.headroom_seconds}s`);
    html += "<table><thead><tr><th>Stage</th>" +
      "<th>Allocated</th><th>Drill measured</th></tr></thead>" +
      "<tbody>";
    const stages = [
      ["publication", b.publication_seconds],
      ["propagation", b.propagation_seconds],
      ["cache_lifetime", b.cache_lifetime_seconds],
      ["child_expiry", b.child_expiry_seconds],
    ];
    for (const [stage, allocated] of stages) {
      const measured = data.measured_stages[stage];
      html += `<tr><td><code>${esc(stage)}</code></td>` +
        `<td>${allocated} seconds</td>` +
        `<td>${measured} seconds` +
        `${measured > allocated ?
          ` <span class="pill revoked">over by ` +
          `${measured - allocated}s</span>` : ""}</td></tr>`;
    }
    html += "</tbody></table>";
    html += verdictHTML(
      d.passed,
      d.passed ? "Drill passed" : "Drill failed",
      d.reason,
      `measured ${d.measured_total_seconds}s · bound ` +
      `${d.declared_bound_seconds}s · overrun ` +
      `${d.overrun_seconds}s`);
    el.innerHTML = html;
  } catch (error) { showError(el, error); }
}
const budgetPresets = {
  case: {bound: 3600, pub: 300, prop: 900, cache: 1200, child: 600,
    event: "full_revocation", dpub: 250, dprop: 1200, dcache: 2100,
    dchild: 450},
  passing: {bound: 3600, pub: 300, prop: 900, cache: 1200, child: 600,
    event: "full_revocation", dpub: 200, dprop: 675, dcache: 1000,
    dchild: 400},
  over: {bound: 3600, pub: 300, prop: 1350, cache: 2400, child: 600,
    event: "full_revocation", dpub: 250, dprop: 1200, dcache: 2100,
    dchild: 450},
  downgrade: {bound: 3600, pub: 300, prop: 900, cache: 1200,
    child: 600, event: "scope_downgrade", dpub: 250, dprop: 1200,
    dcache: 2100, dchild: 450},
};
document.querySelectorAll("[data-budget]").forEach((button) => {
  button.addEventListener("click", () => {
    const p = budgetPresets[button.dataset.budget];
    $("bud-bound").value = p.bound;
    $("bud-publication").value = p.pub;
    $("bud-propagation").value = p.prop;
    $("bud-cache").value = p.cache;
    $("bud-child").value = p.child;
    $("bud-event").value = p.event;
    $("drill-publication").value = p.dpub;
    $("drill-propagation").value = p.dprop;
    $("drill-cache").value = p.dcache;
    $("drill-child").value = p.dchild;
    runBudget();
  });
});
$("bud-run").addEventListener("click", runBudget);

/* Open with the book's case already run in every panel. */
runRegistration();
runLifecycle("full_lifecycle");
$("orph-sponsor-left").checked = true;
$("orph-legacy").checked = true;
runOrphans();
runBudget();
</script>
</body>
</html>
"""


class UIRequestHandler(BaseHTTPRequestHandler):
    """Serve the page and the JSON endpoints on localhost."""

    server_version = "AgentIdentityChapter2UI/1.0"

    def _send(
        self, status: int, body: bytes, content_type: str
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        self._send(
            status,
            json.dumps(payload).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def do_GET(self) -> None:  # noqa: N802 - http.server naming
        path = urlparse(self.path).path
        if path == "/":
            self._send(
                200,
                render_page().encode("utf-8"),
                "text/html; charset=utf-8",
            )
        elif path.startswith("/api/"):
            status, payload = handle_api("GET", path)
            self._send_json(status, payload)
        else:
            self._send_json(404, {"error": f"No such page: {path}"})

    def do_POST(self) -> None:  # noqa: N802 - http.server naming
        path = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("payload must be a JSON object")
        except (ValueError, UnicodeDecodeError):
            self._send_json(
                400, {"error": "Request body must be a JSON object."}
            )
            return
        status, result = handle_api("POST", path, payload)
        self._send_json(status, result)

    def log_message(self, format: str, *args: Any) -> None:
        """Keep the terminal quiet; results are on the page."""


def main(argv: Optional[list[str]] = None) -> None:
    """Start the Chapter 2 UI server on 127.0.0.1:8765."""
    parser = argparse.ArgumentParser(
        description="Chapter 2 interactive web UI."
    )
    parser.add_argument("--host", default=HOST)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer(
        (args.host, args.port), UIRequestHandler
    )
    print(
        f"Chapter 2 UI at http://{args.host}:{args.port} "
        "(Ctrl-C to stop)"
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
