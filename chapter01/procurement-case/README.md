# Chapter 1 Use Case — The Procurement Running Case

Book text: Chapter 1, "Why Agents Need Their Own Identity" — [Google Doc](https://docs.google.com/document/d/1CwYefw-OIWarfJlDh8SEqwCyb75m-RLvrCi0tjDMfy8/edit)

The running case from Chapter 1, end to end. A principal (the operations director) gives a procurement agent a mandate with a $25,000 cap on one purchase order. The agent proposes a $61,400 order. The deterministic checker denies it, and the denial produces a signed evidence bundle — decision record, every pinned input, the hash of each input, a bundle hash, and a signature — written to JSON. A second order for $18,400, inside the cap, is allowed.

This module wires the shared records and the enforcement checker together. It adds no decision rules of its own.

The signing key is a demo key printed in the code so readers can verify the demo bundle. It must never be used in production.

## Files

| File | Contents |
| --- | --- |
| `procurement.py` | `build_procurement_case`, `propose_order`, `run_procurement_case`, `write_evidence_bundle`, and the running-case amounts `MANDATE_CAP_CENTS`, `LARGE_ORDER_CENTS`, `WITHIN_CAP_ORDER_CENTS`. |
| `test_procurement.py` | Tests for the denied $61,400 order, the allowed $18,400 order, evidence bundle verification, tamper detection, and replay. |
| `demo.py` | Prints the plain-language trace and writes `evidence-bundle.json` next to itself, then verifies and replays the denial. |

## Run

From the repository root:

```bash
python3 chapter01/procurement-case/demo.py
python3 -m unittest discover
```

## Try it in the browser

From the repository root, run `python3 chapter01/ui/server.py`, open <http://127.0.0.1:8765>, and use **Panel 1 · The procurement running case**. Try the presets: a $61,400 order under the $25,000 cap (deny), an $18,400 order (allow), and a $23,000 order (ask a person — at or above 90% of the cap). After each run, verify the evidence bundle, replay the decision, download the bundle JSON, or tamper with a copy of the bundle and watch verification fail. Full instructions are in [../README.md](../README.md).

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
