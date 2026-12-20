# Agent Identity — Code

Working code for *Agent Identity* by Ken Huang (Springer proposal, 10 chapters). This repository is [github.com/appsec2008/agent-identity](https://github.com/appsec2008/agent-identity). The book's master index, linking the questionnaire and every chapter document, is [Agent Identity — Master Index](https://docs.google.com/document/d/1OaXmvvy8TlUl09cTSHTxOR30uJS_UWS_eaFu6yt9L4A/edit).

The book argues that agents need identities of their own: a principal gives an agent a mandate with stated limits, a deterministic checker decides each proposed action from pinned inputs, and every decision leaves evidence that a reader can verify and replay. This repository holds the code that demonstrates those ideas. Every listing is real, runnable Python using only the standard library. There is nothing to install.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.

## Single source of truth

- The Google Docs are the source of truth for the book text.
- This repository is the source of truth for the code.
- The two are cross-linked: each chapter row below links to its code folder and, once the chapter text exists, to its Google Doc. Chapters 1 and 2 are written and linked. Chapters 3–10 exist as outline Google Docs, linked below; their text follows after the author's review of Chapter 2.

## Chapters

| Chapter | Title | Code | Book text |
| --- | --- | --- | --- |
| 1 | Why Agents Need Their Own Identity | [chapter01/](chapter01/README.md) | [Google Doc](https://docs.google.com/document/d/1CwYefw-OIWarfJlDh8SEqwCyb75m-RLvrCi0tjDMfy8/edit) |
| 2 | Creating, Managing, and Retiring Agent Identities | [chapter02/](chapter02/README.md) | [Chapter 2 Google Doc](https://docs.google.com/document/d/1XHizXmNFZNaH6Xm47BM2wlEkqLEiUtFgs6ikmlARRMA/edit) |
| 3 | Naming Agents and Finding Them | [chapter03/](chapter03/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1RYhpVV_KDulUAkQqF0h5nel3Ml099HVT8GfmL5GTvKA/edit) |
| 4 | Proving an Agent Is Who It Claims to Be | [chapter04/](chapter04/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1GaptG5BAFGOyzRR3UdoMyqIH5UjkhjzNaxb4sHbrFgE/edit) |
| 5 | Giving Agents Limited Permission to Act for People | [chapter05/](chapter05/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1nuf7z6k00nEDRBdLdhR7HixgKhWyrkOZS1dMWahXkWU/edit) |
| 6 | Letting Agents Work Across Companies | [chapter06/](chapter06/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1_8lqOtqrrd9EQoJJFOIUgdmHZ93GrjyoPu6O6MRt1OU/edit) |
| 7 | How Attackers Abuse Agent Identity | [chapter07/](chapter07/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1HbQZG55oCnn2xWTy1Y6mAaXRvqiRKFM8okHcIKfZVqM/edit) |
| 8 | Laws, Rules, and Evidence in the United States, Europe, and China | [chapter08/](chapter08/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1In4ck_EzxoM9fp8xXjwMn1pmwdDuA1gSh5lPiOZYHps/edit) |
| 9 | Payments, Liability, and Who Bears the Loss | [chapter09/](chapter09/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1PaNELjY3ZBjm5dW_Ok3iVQTMtD2el8tGs6DL6pb7nc0/edit) |
| 10 | Building Agent Identity in Your Organisation | [chapter10/](chapter10/README.md) | [Outline Google Doc](https://docs.google.com/document/d/1aZcB9chpFQ9ue64C-KXSSGgcIKhG3Jhr4poH6TZekeo/edit) |

Chapter 1 code has three use cases:

| Use case | What it shows |
| --- | --- |
| [chapter01/enforcement-checker/](chapter01/enforcement-checker/README.md) | The model proposes, the deterministic checker decides allow, deny, or ask-a-person from pinned inputs. Missing or conflicting inputs escalate. An intent may narrow permission, never widen it. Decision records replay exactly. |
| [chapter01/revocation-cascade/](chapter01/revocation-cascade/README.md) | Revoking a parent mandate removes authority from every sub-mandate. New actions are denied from receipt at each enforcement point. In-flight work follows its pre-stated abort, complete, or compensate disposition. Completed work stands. Continuation needs a new mandate. |
| [chapter01/procurement-case/](chapter01/procurement-case/README.md) | The running case end to end: a $25,000 mandate cap, a $61,400 order denied with a signed evidence bundle written to JSON, and an $18,400 order allowed. |

## Try Chapter 1 in your browser

Every use case gets an interactive web UI so readers can test the ideas, not only read them. Chapter 1's UI is ready; each later chapter's UI arrives with its code. The UI uses only the Python standard library, loads nothing from the network, and binds to your own machine only.

From the repository root:

```bash
python3 chapter01/ui/server.py
```

Then open <http://127.0.0.1:8765> in a browser. Press Ctrl-C in the terminal to stop the server. If port 8765 is taken, add `--port 8766` and open that port instead.

The page has one panel per Chapter 1 use case, and every result comes from the real code in this repository:

| Panel | What to try | Expected result |
| --- | --- | --- |
| 1 · Procurement case | $61,400 order, $25,000 cap | **Deny** — over the mandate cap. Then verify the evidence bundle and replay the decision; both checks pass. Tamper with a copy and verification fails. |
| 1 · Procurement case | $18,400 order, $25,000 cap | **Allow** — inside the mandate. |
| 1 · Procurement case | $23,000 order, $25,000 cap | **Ask a person** — at or above 90% of the cap. |
| 2 · Enforcement checker | Intent ceiling $40,000; or no session snapshot; or ontology conflict | Widening intent is **denied**; missing or conflicting inputs **ask a person** instead of guessing. Reason codes and pinned-input hashes are shown. |
| 3 · Revocation cascade | Revoke the parent mandate, then untick enforcement-point receipt | Sub-mandates lose authority, in-flight work follows its stated disposition, completed work stands, and the new-action check shows the receipt gap plainly. |

Full instructions are in [chapter01/README.md](chapter01/README.md).

Chapter 2 code has four use cases:

| Use case | What it shows |
| --- | --- |
| [chapter02/agent-registration/](chapter02/agent-registration/README.md) | Registration under a principal, sponsor, and operator, with a versioned, hash-chained identity record. Duplicate, clone, missing-person, and retired-identifier attempts are each rejected with their own reason code. |
| [chapter02/lifecycle/](chapter02/lifecycle/README.md) | Created, approved, active, suspended, revoked, retired — each move with its authorised actor. Revocation and retirement are one-way; a successor inherits records, never live authority. |
| [chapter02/orphan-detection/](chapter02/orphan-detection/README.md) | Every orphan agent listed with each missing or inactive responsible record named, and the sponsor handover that clears a finding. |
| [chapter02/revocation-budget/](chapter02/revocation-budget/README.md) | The declared 3600-second (60-minute) revocation bound divided across publication, propagation, cache lifetime, and child expiry, then judged against measured drill times. A scope downgrade counts as a revocation event. |

## Try Chapter 2 in your browser

From the repository root:

```bash
python3 chapter02/ui/server.py
```

Then open <http://127.0.0.1:8765> in a browser (stop the Chapter 1 UI first, or add `--port 8766`). The page has one panel per Chapter 2 use case, and every result comes from the real code:

| Panel | What to try | Expected result |
| --- | --- | --- |
| 1 · Registration | Duplicate, clone, missing sponsor, retired identifier presets | Each **rejected** with its own reason code; a new catalogue agent registers in the created state. |
| 2 · Lifecycle | Full lifecycle; revoked agent tries to return | Created to retired in six record versions; the revoked return is **rejected** — revocation is one-way. |
| 3 · Orphan detection | Sponsor leaves + legacy agent | Three findings, each missing record named; naming a new sponsor clears the procurement agent's finding. |
| 4 · Revocation budget | The book's budget, supplier-portal drill | Budget fits (3000 of 3600 seconds); the drill **fails** at 4000 seconds, 400 over the bound. |

Full instructions are in [chapter02/README.md](chapter02/README.md).

Chapters 3–10 currently contain a README each, describing the planned use cases for that chapter. Code lands in those folders when the chapter text lands, so the code always matches the printed chapter. No placeholder code is kept in the repository.

## Run the tests

From the repository root:

```bash
python3 -m unittest discover
```

Python 3.10 or later is enough. No packages need to be installed.

## Run the demos

From the repository root:

```bash
python3 chapter01/enforcement-checker/demo.py
python3 chapter01/revocation-cascade/demo.py
python3 chapter01/procurement-case/demo.py
python3 chapter01/ui/server.py   # then open http://127.0.0.1:8765
python3 chapter02/agent-registration/demo.py
python3 chapter02/lifecycle/demo.py
python3 chapter02/orphan-detection/demo.py
python3 chapter02/revocation-budget/demo.py
python3 chapter02/ui/server.py   # then open http://127.0.0.1:8765
```

The procurement demo writes its evidence bundle to `chapter01/procurement-case/evidence-bundle.json` and then verifies the bundle hashes and signature and replays the decision.

## Layout

```text
common/       Shared library: records, canonical JSON and SHA-256
              hashing, HMAC signing, evidence bundles.
chapter01/    Chapter 1 use cases, one folder per use case,
              plus ui/ — the interactive web UI (one panel
              per use case).
chapter02/    Chapter 2 use cases (registration, lifecycle,
              orphan detection, revocation budget), plus ui/.
...
chapter10/    Chapter 10 planned use cases (README only for now).
AGENTS.md     Guide for any coding agent working in this repository.
```

Shared code lives in `common/` so chapters do not redefine the same records. Chapter code imports from `common/`; run everything from the repository root so those imports resolve.

## Conventions the code follows

- Money is an integer number of cents: `2500000` means $25,000.00. Integers avoid rounding differences between runs.
- Timestamps are ISO 8601 strings with a time zone, passed in by the caller. The checker reads no clock and uses no randomness, so the same pinned inputs always produce the same decision.
- Comments and documentation use plain language and no metaphor. Names say what things are.
- Every use case gets a panel in its chapter's interactive web UI (`chapterNN/ui/server.py`, standard library only, no external assets, bound to 127.0.0.1), and every README carries the production disclaimer above.
- Demo signing keys are printed in the code and labelled as demo keys. They must never be used in production.

## License

MIT. See [LICENSE](LICENSE).
