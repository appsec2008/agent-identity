# Chapter 2 Interactive Web UI

Book text: Chapter 2, "Creating, Managing, and Retiring Agent Identities" — [outline Google Doc](https://docs.google.com/document/d/1dalgwi_9z8mWKkCazyCw52109JAF1Bk2-S6QK5ipA-w/edit)

One browser panel per Chapter 2 use case, so readers can test the ideas instead of only reading them. Every result comes from the real code in this repository: the server imports `registry.py`, `lifecycle.py`, `orphans.py`, and `budget.py` from the sibling use-case folders and the shared records from `common/`. It reimplements no rule.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions. The registry in this chapter is a local simulation with invented example records; it connects to no real company directory or identity provider.

The same disclaimer appears in the page footer.

## Run it

From the repository root:

```bash
python3 chapter02/ui/server.py
```

Then open <http://127.0.0.1:8765> in a browser. Press Ctrl-C in the terminal to stop the server. If port 8765 is already in use, use `python3 chapter02/ui/server.py --port 8766` and open <http://127.0.0.1:8766>.

- Python 3.10 or later, standard library only (`http.server`). Nothing to install.
- No external assets: all CSS and JavaScript are inline in the page, so it works offline.
- The server binds to `127.0.0.1` by default, so the page is reachable only from your own machine. `--host` can change the bind address; doing so exposes the page to other machines, so leave it alone unless you mean it.
- The server keeps no state between requests. Each request rebuilds the case registry from the values the page sends, so results are repeatable and the handler functions are testable without binding a port.

## What to try

Full instructions with expected results are in [../README.md](../README.md). The short version:

| Panel | Try this | Expected result |
| --- | --- | --- |
| 1 · Registration | Duplicate, clone, missing sponsor, retired identifier presets | Each **rejected** with its own reason code; registering a new catalogue agent is accepted in the created state. |
| 2 · Lifecycle | Full lifecycle preset | Created to retired in six record versions; the operator's restart of the suspended agent is refused. |
| 2 · Lifecycle | Revoked agent tries to return | **Rejected** (`illegal_transition`); revocation is one-way. |
| 3 · Orphan detection | Sponsor leaves + legacy agent | Three findings, each missing record named; naming a new sponsor clears the procurement agent's finding. |
| 4 · Revocation budget | The book's budget, supplier-portal drill | Budget fits (3000 of 3600 seconds); the drill **fails** at 4000 seconds, 400 over the bound. |

## Files

| File | Contents |
| --- | --- |
| `server.py` | The whole UI: `render_page` (single-page HTML, cream background, navy headings, clay accent), `handle_api` (JSON endpoint routing, testable without a port), one handler function per panel (`registration_decision`, `lifecycle_run`, `orphan_run`, `budget_run`), and the localhost HTTP server. |
| `test_ui.py` | Smoke tests: page rendering, every endpoint's expected outcome, and bad-input handling. |

## Endpoints

The page talks to these JSON endpoints on the same origin. They exist for the page; the tests call them through `handle_api` directly.

| Endpoint | Purpose |
| --- | --- |
| `GET /` | The single-page UI. |
| `GET /api/health` | `{"status": "ok", "chapter": 2}`. |
| `POST /api/registration` | `{scenario, agent_id, purpose, workload_id}` → accepted or rejected, reason code, record. |
| `POST /api/lifecycle` | `{scenario}` → each move's outcome, the lifecycle trace, history verification. |
| `POST /api/orphans` | `{sponsor_left, principal_retired, ...}` → the orphan findings and any sponsor handover. |
| `POST /api/budget` | `{declared_bound_seconds, stage seconds, drill seconds, event_kind}` → budget verdict and drill verdict. |

Bad input returns a plain-language `400` error the page shows to the reader; it never crashes the server.
