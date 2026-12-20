# Chapter 2 Use Case — Lifecycle, Retirement, and the Successor

Book text: Chapter 2, "Creating, Managing, and Retiring Agent Identities" — [outline Google Doc](https://docs.google.com/document/d/1dalgwi_9z8mWKkCazyCw52109JAF1Bk2-S6QK5ipA-w/edit)

## What this teaches

An agent identity passes through created, approved, active, suspended, revoked, and retired. Each move names who may trigger it: the sponsor approves after security checks, the operator activates, the sponsor, a security officer, or the operator may suspend, the revocation owner, sponsor, or a security officer may revoke, and a suspended agent returns only when its sponsor says so. The actor must be the person the record names for that role. Every move writes a new version of the registration record with the actor, role, time, and reason, so the lifecycle trace answers who moved the agent, when, and why.

Only an active agent may act, and even then only under a mandate the Chapter 1 checker decides. Revocation and retirement are one-way: a revoked agent cannot return to active, and a retired identifier is never reused. Retirement requires four confirmations stated out loud — the principal's decision, finance confirmation that open work is closed, credentials destroyed, and mandates terminated — and the record keeps the last two times. A successor inherits the predecessor's evidence and history records under a fresh identifier, starts in the created state, and inherits no live authority: it needs its own approval, activation, and mandate, and it cannot become active while the predecessor still holds the work.

## Files

| File | Contents |
| --- | --- |
| `lifecycle.py` | `ALLOWED_TRANSITIONS`, `transition`, `can_act`, `register_successor`, `lifecycle_trace`. |
| `test_lifecycle.py` | Tests for the full trace, wrong actors, skipped approval, one-way revocation, retirement confirmations, and successor inheritance without authority. |
| `demo.py` | Runs the procurement agent through its life, refuses three bad moves, prints the lifecycle trace, registers the successor, and refuses reuse of the retired identifier. |

## Run

From the repository root:

```bash
python3 chapter02/lifecycle/demo.py
python3 -m unittest discover
```

Expected result: the demo prints each accepted and refused move, the trace with one row per record version (created to retired, versions 1 to 6), the successor inheriting two records with `live authority inherited: False`, and the retired-identifier rejection. The test run ends with `OK`.

## Try it in the browser

From the repository root, run `python3 chapter02/ui/server.py`, open <http://127.0.0.1:8765>, and use **Panel 2 · Lifecycle**. Try the presets: the full lifecycle to retirement (the operator's restart attempt is refused mid-trace), skip approval, a revoked agent trying to return, retire without confirmations, and hand over to a successor. Full instructions are in [../README.md](../README.md).

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions. The registry in this chapter is a local simulation with invented example records; it connects to no real company directory or identity provider.
