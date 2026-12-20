# Chapter 2 Use Case — Revocation Budget and Drill

Book text: Chapter 2, "Creating, Managing, and Retiring Agent Identities" — [outline Google Doc](https://docs.google.com/document/d/1dalgwi_9z8mWKkCazyCw52109JAF1Bk2-S6QK5ipA-w/edit)

## What this teaches

At registration the sponsor declares a bound: the longest time the organisation accepts between deciding to revoke the agent and every enforcement point turning the agent away. In the running case the bound is 3600 seconds (60 minutes), divided across the four stages that consume it: publication (300 seconds), propagation (900), cache lifetime (1200), and child expiry (600). The stages run in sequence for the slowest enforcement point, so they add: 3000 seconds, leaving 600 seconds of headroom.

A budget that fits on paper is then tested by a drill. `judge_drill` compares measured stage times against the allocations and the bound, reports stage overruns even when headroom saves the total, and names the overrun when the drill fails. A scope downgrade — narrowing what the agent may do — counts as a revocation event and is judged against the same bound, because the old wider permission must stop working within it. Chapter 4 measures live mechanisms; this chapter states the method and the arithmetic those measurements must satisfy.

## Files

| File | Contents |
| --- | --- |
| `budget.py` | `RevocationBudget`, `calculate_budget`, `case_budget`, `DrillMeasurement`, `judge_drill`, `judge_drills`, `revocation_event_requires_budget`. |
| `test_budget.py` | Tests for the case arithmetic, exact fit with zero headroom, an over-bound budget, passing and failing drills, and the scope-downgrade rule. |
| `demo.py` | Prints the declared budget and its headroom, then judges four drills, slowest point first. |

## Run

From the repository root:

```bash
python3 chapter02/revocation-budget/demo.py
python3 -m unittest discover
```

Expected result: the demo prints the four allocations totalling 3000 seconds inside the 3600-second bound, then the drill verdicts — the supplier portal fails at 4000 seconds for both a full revocation and a scope downgrade, the finance point passes only on headroom, and the orders point passes cleanly. The test run ends with `OK`.

## Try it in the browser

From the repository root, run `python3 chapter02/ui/server.py`, open <http://127.0.0.1:8765>, and use **Panel 4 · Revocation budget**. Try the presets: the book's budget with the supplier-portal drill (budget fits, drill fails by 400 seconds), a drill that passes, a budget over its bound, and the scope-downgrade drill. Change the cache lifetime and watch the verdict move. Full instructions are in [../README.md](../README.md).

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions. The registry in this chapter is a local simulation with invented example records; it connects to no real company directory or identity provider.
