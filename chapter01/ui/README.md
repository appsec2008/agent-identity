# Chapter 1 Interactive Web UI

Book text: Chapter 1, "Why Agents Need Their Own Identity" — [Google Doc](https://docs.google.com/document/d/1CwYefw-OIWarfJlDh8SEqwCyb75m-RLvrCi0tjDMfy8/edit)

One browser panel per Chapter 1 use case, so readers can test the ideas instead of only reading them. Every result comes from the real code in this repository: the server imports `checker.py`, `cascade.py`, and `procurement.py` from the sibling use-case folders and the shared records from `common/`. It reimplements no decision rule.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions. The same disclaimer appears in the page footer.

## Run it

From the repository root:

```bash
python3 chapter01/ui/server.py
```

Then open <http://127.0.0.1:8765> in a browser. Press Ctrl-C in the terminal to stop the server. If port 8765 is already in use, use `python3 chapter01/ui/server.py --port 8766` and open <http://127.0.0.1:8766>.

- Python 3.10 or later, standard library only (`http.server`). Nothing to install.
- No external assets: all CSS and JavaScript are inline in the page, so it works offline.
- The server binds to `127.0.0.1` by default, so the page is reachable only from your own machine. `--host` can change the bind address; doing so exposes the page to other machines, so leave it alone unless you mean it.
- The server keeps no state between requests. Each request rebuilds the pinned inputs from the values the page sends, so results are repeatable and the handler functions are testable without binding a port.

## What to try

Full instructions with expected results are in [../README.md](../README.md). The short version:

| Panel | Try this | Expected result |
| --- | --- | --- |
| 1 · Procurement case | $61,400 order, $25,000 cap | **Deny** (`over_mandate_cap`). Verify the evidence bundle and replay the decision — both pass. Tamper with a copy — verification fails. |
| 1 · Procurement case | $18,400 order, $25,000 cap | **Allow** (`within_mandate`). |
| 1 · Procurement case | $23,000 order, $25,000 cap | **Ask a person** (`near_mandate_limit`, at or above 90% of the cap). |
| 2 · Enforcement checker | Intent ceiling $40,000 | **Deny** (`intent_widens_permission`). |
| 2 · Enforcement checker | No session snapshot, or ontology conflict | **Ask a person** — missing or conflicting inputs escalate; the checker never guesses. |
| 3 · Revocation cascade | Revoke the parent mandate, then untick enforcement-point receipt | Sub-mandates lose authority, in-flight work follows its stated disposition, completed work stands, and the new-action check reports the receipt gap plainly. |

## Files

| File | Contents |
| --- | --- |
| `server.py` | The whole UI: `render_page` (single-page HTML, cream background, navy headings, clay accent), `handle_api` (JSON endpoint routing, testable without a port), one handler function per panel (`procurement_decision`, `verify_bundle`, `replay`, `checker_decision`, `cascade_state`), and the localhost HTTP server. |
| `test_ui.py` | Smoke tests: the page renders with three panels and the disclaimer footer, loads nothing from the network, and every endpoint returns the book's expected decisions. |

## Endpoints

The page talks to these JSON endpoints on the same origin. They exist for the page; the tests call them through `handle_api` directly.

| Endpoint | Purpose |
| --- | --- |
| `GET /` | The single-page UI. |
| `GET /api/health` | `{"status": "ok", "chapter": 1}`. |
| `POST /api/procurement` | `{amount, cap}` in dollars → decision, decision record, signed evidence bundle. |
| `POST /api/procurement/verify` | `{evidence_bundle}` → verified or the list of errors. |
| `POST /api/procurement/replay` | `{decision}` → whether replay reproduces outcome, reasons, and hashes. |
| `POST /api/checker` | `{amount, intent_ceiling, session_context, ontology}` → decision, reason codes, pinned-input hashes. |
| `POST /api/cascade` | `{revoked, receipt_received}` → mandate tree, revocation report, in-flight dispositions, new-action decision. |

Bad input returns a plain-language `400` error the page shows to the reader; it never crashes the server.
