# Chapter 2 — Creating, Managing, and Retiring Agent Identities

Book text: [Chapter 2. Creating, Managing, and Retiring Agent Identities](https://docs.google.com/document/d/1XHizXmNFZNaH6Xm47BM2wlEkqLEiUtFgs6ikmlARRMA/edit). This code implements the registration, lifecycle, orphan-detection, and revocation-budget use cases the chapter names, through the running case: the manufacturer registers the procurement agent properly — accountable principal, sponsor, operator, stated purpose, and a declared 3600-second (60-minute) revocation budget — before the agent spends anything.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions. The registry in this chapter is a local simulation with invented example records; it connects to no real company directory or identity provider.

## What this chapter teaches

- An agent is registered before it acts, under three named people: the accountable principal who gives permission, the sponsor who owns the purpose, and the operator who runs the agent. The registration record states the purpose and declares the revocation budget, is versioned from its first day, and chains each version to the hash of the version before it. Registration gives the agent no authority.
- A duplicate registration, a copy claiming the identity, and reuse of a retired identifier are three different failures, rejected with three different reason codes.
- The identity passes through created, approved, active, suspended, revoked, and retired. Each move names who may trigger it, and every move writes a new record version with its actor and time. Only an active agent may act. Revocation and retirement are one-way, retirement requires the principal's decision, finance confirmation that open work is closed, credentials destroyed, and mandates terminated to be confirmed, and a successor inherits records without live authority.
- When the sponsor leaves or a responsible record is deleted, the agent becomes an orphan: still running, with nobody named answerable for it. The orphan check lists every orphan with each missing record named, and naming a new sponsor is recorded as a new record version.
- The declared revocation bound is divided across publication, propagation, cache lifetime, and child expiry, and the four stages add up for the slowest enforcement point. A drill then tests the claim with measured times. A scope downgrade counts as a revocation event and must meet the same bound.

## The use cases

| Use case | Folder | What it shows |
| --- | --- | --- |
| Agent registration | [agent-registration/](agent-registration/README.md) | Principal, sponsor, and operator records; a versioned, hash-chained identity record; duplicate, copy, missing-person, and retired-identifier rejection. |
| Lifecycle | [lifecycle/](lifecycle/README.md) | Created to retired with named actors, one-way revocation, retirement confirmations, and a successor that inherits records, never live authority. |
| Orphan detection | [orphan-detection/](orphan-detection/README.md) | Every orphan agent listed with each missing or inactive record named, and the sponsor handover that clears a finding. |
| Revocation budget | [revocation-budget/](revocation-budget/README.md) | The 3600-second (60-minute) bound divided across four stages (3000 seconds, 600 headroom), judged against measured drill times. |
| Interactive web UI | [ui/](ui/README.md) | One browser panel per use case, calling the real code above. Copy the agent, skip approval, make the sponsor leave, stretch the cache. |

Shared records, hashing, signing, and evidence bundles live in [`../common/`](../common/). Chapter 2 adds `Sponsor` and `Operator` records, principal status, and the six lifecycle states there, so later chapters reuse them. Python 3.10 or later is enough; there is nothing to install. Run everything from the repository root so the imports resolve.

## Run the tests

```bash
python3 -m unittest discover
```

Expected result: every test passes (`OK`), including the UI smoke tests in `ui/test_ui.py`, which exercise the page and every API endpoint through the handler functions without binding a port.

## Run the demos

```bash
python3 chapter02/agent-registration/demo.py
python3 chapter02/lifecycle/demo.py
python3 chapter02/orphan-detection/demo.py
python3 chapter02/revocation-budget/demo.py
```

Each demo prints a plain-language trace. The lifecycle demo prints the trace with one row per record version, from created to retired, then the successor handover. The orphan demo lists every orphan agent with the missing record named, before and after a new sponsor takes over.

## Run the interactive UI

From the repository root:

```bash
python3 chapter02/ui/server.py
```

Then open <http://127.0.0.1:8765> in a browser. Press Ctrl-C in the terminal to stop the server.

- The UI uses only the Python standard library (`http.server`). There is nothing to install and the page loads nothing from the network, so it works offline.
- The server binds to `127.0.0.1`, so the page is reachable only from your own machine. If port 8765 is already in use, start it on another port with `python3 chapter02/ui/server.py --port 8766` and open <http://127.0.0.1:8766>.
- Every panel calls the real code in this chapter — `registry.py`, `lifecycle.py`, `orphans.py`, and `budget.py`. The page reimplements no rule, so what you see is what the tests test.
- The page opens with the book's case already run: a duplicate registration rejected, the full lifecycle trace, the orphan list after the sponsor leaves, and the budget with its failing drill.

## What to try, and what you should see

### Panel 1 — Agent registration

The procurement agent is already registered. Use the presets, or edit the identifier, purpose, and workload and run the selected attempt.

| Try this | Expected result |
| --- | --- |
| Register a new catalogue agent | **Registered**, created state, record version 1. Registration gives it no authority; the sponsor must still approve it. |
| Duplicate submission | **Rejected**, `duplicate_registration`: the same identifier with the same principal, purpose, and workload. The existing record stands. |
| Copy, same identifier | **Rejected**, `clone_rejected`: the identifier is claimed from a different workload. One identifier names one agent. |
| Copy, new identifier | **Rejected**, `clone_rejected`: a live agent already holds this principal, purpose, and workload. |
| Sponsor with no record | **Rejected**, `missing_sponsor_record`: nobody named owns the purpose, so no identity is created. |
| Reuse a retired identifier | **Rejected**, `retired_id_reused`: the identifier belonged to a retired agent and is never reused. |

### Panel 2 — Lifecycle, retirement, and the successor

| Try this | Expected result |
| --- | --- |
| Full lifecycle to retirement | Created → approved → active → suspended → active → retired, versions 1 to 6. The operator's attempt to restart the suspended agent is refused (`actor_not_authorised_for_transition`); only the sponsor can. The history chain verifies. |
| Skip approval | **Rejected**, `illegal_transition`: the sponsor must approve before the operator can activate. |
| Revoked agent tries to return | **Rejected**, `illegal_transition`: revocation is one-way. The record can still be retired to close it. |
| Retire without confirmations | First **rejected**, `retirement_confirmations_missing`; with the principal's decision, finance confirmation, credentials destroyed, and mandates terminated confirmed, retirement is accepted and both times are in the record. |
| Hand over to a successor | `agent-procurement-02` registered in the created state, inheriting the evidence and history records, with live authority inherited: **no**, and a new mandate required: **yes**. |

### Panel 3 — Orphan detection

The procurement agent is active. Use the presets or the checkboxes, then run the orphan check.

| Try this | Expected result |
| --- | --- |
| Everyone present | **No orphan agents.** Every agent has a principal, a sponsor, and an operator on record. |
| Sponsor leaves | One finding: `agent-procurement-01`, sponsor record `sponsor-procurement-lead`, `sponsor_left`, with the fix named. |
| Sponsor leaves + legacy agent | Three findings: the procurement agent's departed sponsor, plus the legacy agent's missing principal and sponsor records, each named. |
| Sponsor leaves, then a new sponsor takes over | The handover is recorded as a new record version and the finding clears; the agent's state and authority did not change. |
| Principal retired + operator left | Two findings, `principal_record_retired` and `operator_left`, each with its fix. |

### Panel 4 — Revocation budget and drill

The declared bound is 3600 seconds (60 minutes). The allocations and the drill measurements are both editable.

| Try this | Expected result |
| --- | --- |
| The book's budget, supplier-portal drill | **Budget fits**: 300 + 900 + 1200 + 600 = 3000 seconds, 600 headroom. **Drill failed**: 250 + 1200 + 2100 + 450 = 4000 seconds, 400 over the bound; propagation and cache lifetime overran their allocations. |
| A drill that passes | **Drill passed** at 205 seconds, every stage inside its allocation. |
| A budget over its bound | **Budget over the bound**: 4650 seconds against 3600, with cache lifetime named as the largest stage the seconds must come from. |
| Scope downgrade drill | Judged against the same 3600-second bound and **fails** the same way: the old wider permission must stop working within the bound. |
| Shorten the drill cache to 1200 seconds | The drill total falls to 3100 seconds and passes — the fix the chapter points at. |

## Troubleshooting

- **"Address already in use"** — another copy of the server (or another program) is on port 8765. Stop it with Ctrl-C in its terminal, or start this one with `--port 8766` and open that port.
- **The page does not load** — confirm the server is still running in the terminal and that you opened <http://127.0.0.1:8765>, not a search box. The server prints the exact address when it starts.
- **Import errors** — run the command from the repository root, exactly as shown above. The chapter code imports the shared library from `common/` at the root.
- **A result surprises you** — open the record or trace JSON in the panel and read the versions, actors, and reason codes. The same values in the demos and tests produce the same outcome, because the code reads no clock and uses no randomness.

## Files

| File | Contents |
| --- | --- |
| `agent-registration/registry.py` | `IdentityRegistry`, `AgentRegistration`, `build_case_registry`: registration, duplicate and copy rejection, version history. |
| `lifecycle/lifecycle.py` | `transition`, `can_act`, `register_successor`, `lifecycle_trace`: the state machine and successor inheritance. |
| `orphan-detection/orphans.py` | `find_orphans`, `assign_new_sponsor`: the orphan list and the sponsor handover. |
| `revocation-budget/budget.py` | `RevocationBudget`, `calculate_budget`, `judge_drill`: budget arithmetic and drill verdicts. |
| `ui/server.py` | The interactive web UI: page, JSON endpoints, and the localhost server. Imports the four modules above; reimplements no rule. |
| `ui/test_ui.py` | UI smoke tests: page rendering and every endpoint's expected outcome. |
| `*/demo.py`, `*/test_*.py` | A plain-language demo and tests in each use-case folder. |
