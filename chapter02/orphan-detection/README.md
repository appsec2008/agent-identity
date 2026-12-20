# Chapter 2 Use Case — Orphan Detection

Book text: Chapter 2, "Creating, Managing, and Retiring Agent Identities" — [outline Google Doc](https://docs.google.com/document/d/1dalgwi_9z8mWKkCazyCw52109JAF1Bk2-S6QK5ipA-w/edit)

## What this teaches

An agent becomes an orphan when the record of a person answerable for it goes missing or stops being active: the sponsor leaves the company, the principal record is retired, a directory entry is deleted, the operating team dissolves. The agent keeps running and nobody named answers for its purpose, its permission, or its revocation.

`find_orphans` lists every orphan agent with each missing or inactive record named — one finding per record a person must replace, with the reason and the fix in plain words. Retired agents are not orphans: their work has ended and their records are kept for evidence. Finding an orphan is not the fix, so `assign_new_sponsor` records the common fix — a new sponsor takes over the purpose — as a new version of the agent record, leaving the old sponsor visible in the earlier versions and the agent's state and authority untouched.

## Files

| File | Contents |
| --- | --- |
| `orphans.py` | `find_orphans`, `orphan_agent_ids`, `OrphanFinding`, `assign_new_sponsor`. |
| `test_orphans.py` | Tests for a departed sponsor, deleted records, a retired principal, a legacy import, retired agents not counting as orphans, and the sponsor handover. |
| `demo.py` | Activates the procurement agent, makes its sponsor leave, imports a legacy agent with missing records, prints the orphan list, then hands the agent to a new sponsor. |

## Run

From the repository root:

```bash
python3 chapter02/orphan-detection/demo.py
python3 -m unittest discover
```

Expected result: the demo prints no orphans at first, then three findings (the legacy agent's missing principal and sponsor, the procurement agent's departed sponsor), and after the handover only the legacy agent remains. The test run ends with `OK`.

## Try it in the browser

From the repository root, run `python3 chapter02/ui/server.py`, open <http://127.0.0.1:8765>, and use **Panel 3 · Orphan detection**. Try the presets: everyone present, sponsor leaves, sponsor leaves plus the legacy agent, and sponsor leaves then a new sponsor takes over. The checkboxes let you break each record yourself. Full instructions are in [../README.md](../README.md).

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions. The registry in this chapter is a local simulation with invented example records; it connects to no real company directory or identity provider.
