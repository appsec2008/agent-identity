# AGENTS.md — Guide for Coding Agents

This repository holds the working code for *Agent Identity* by Ken Huang. Read this file before changing anything. It applies to any coding agent pointed at this repository, and to human contributors.

## Where truth lives

- Book text: the Google Docs. Chapter 1 is at https://docs.google.com/document/d/1CwYefw-OIWarfJlDh8SEqwCyb75m-RLvrCi0tjDMfy8/edit . Chapter 2 is written at https://docs.google.com/document/d/1XHizXmNFZNaH6Xm47BM2wlEkqLEiUtFgs6ikmlARRMA/edit . Chapters 3–10 exist as outline Google Docs, linked from the root README table, and their text is in preparation. Do not invent document links. Add a link to the README table only when the document exists.
- Code: this repository. When chapter text and code disagree, the chapter text states the intended behaviour; fix the code and its tests to match, and say in the commit message which chapter passage you followed.
- Cross-link both ways: chapter code folders link to the chapter Google Doc once it exists, and the chapter text names the code folder and module names exactly as they appear here. Public function and class names are printed in the book, so renaming one is a book change, not a refactor. Do not rename public API without updating the chapter text in the same change.

## Repository layout and chapter ownership

- One folder per chapter: `chapter01/` to `chapter10/`.
- Inside a chapter, one subfolder per use case, named in plain words with hyphens, for example `chapter01/enforcement-checker/`.
- Each use-case folder holds the implementation module, its tests (`test_*.py`), a `demo.py` that prints a plain-language trace, a `README.md`, and an `__init__.py` (required so `python3 -m unittest discover` from the root finds the tests).
- Each chapter with code also holds `ui/` — the chapter's interactive web UI (`ui/server.py`, `ui/test_ui.py`, `ui/README.md`, `ui/__init__.py`), one panel per use case, so readers can test every use case in a browser. Chapter 1's UI is the pattern: `python3 chapter01/ui/server.py`, then open http://127.0.0.1:8765. The UI imports the real use-case modules and reimplements no decision rule; standard library only (`http.server`), no external assets or CDN, works offline, binds to 127.0.0.1 by default, clean single-page design matching the book (cream background, navy `#1B2A3A` headings, clay accent), preset scenarios with expected results, and handler functions testable without binding a port.
- Every README (repository, chapter, use case, UI) and the UI footer carry the production disclaimer: the code works and is tested, but do not put it directly into production; before production use, adapt it to your environment and do security testing, performance testing, and integration testing. Chapter READMEs are full instructions: what the chapter teaches, how to run the code and the UI, what to try, and the expected results. A chapter without code yet keeps its planned-use-case README, states that its UI arrives with the chapter code, and still carries the disclaimer.
- Shared code lives in `common/`: records (`Principal`, `Sponsor`, `Operator`, `AgentIdentity`, `Mandate`, `Intent`, `Objective`, `SessionContext`, `Ontology`, `Policy`, `DecisionRecord`), lifecycle states and person statuses, canonical JSON and SHA-256 hashing, HMAC signing, and evidence bundles. Chapters import from `common/`; never copy a shared record into a chapter folder. If two chapters need the same new helper, put it in `common/` with tests.
- A chapter folder owns its use cases. Do not change another chapter's code to make your chapter work; extend `common/` instead, keeping existing behaviour intact.

## Conventions

- Python 3, standard library only. No third-party packages, no network calls, no reading the clock, no randomness in decision code. Timestamps and identifiers are passed in by the caller so every run is repeatable.
- Money is an integer number of cents. Timestamps are ISO 8601 strings with a time zone.
- Plain language everywhere: names, docstrings, comments, README files, demo output, and error messages say what things are and what happened. No metaphor. No machine-language titles. A reader must understand each sentence on first read.
- Every module has a docstring that states what it demonstrates and which book idea it implements. Every public function and class has a docstring.
- Real working code only. No placeholder functions, no stub files, no TODO code kept in the tree. If a use case is not written yet, its chapter README says so in words; do not create empty code files for it.
- Demo signing keys are labelled as demo keys in code and output. Never commit a real key or secret.

## Deterministic checker rules (do not weaken)

Chapter 1 sets rules that later chapters build on:

- The model proposes; a deterministic checker decides `allow`, `deny`, or `ask_a_person` from pinned inputs only: identity, mandate and lineage, proposed action, intent record for one action, objective record (mission plus task goal), session-context snapshot, ontology version, policy version.
- Missing or conflicting inputs deny or escalate to a person. The checker never guesses, never fills in a missing value, and never treats a missing input as approval.
- An intent may narrow permission, never widen it. Delegation may narrow permission, never widen it.
- Deny beats ask-a-person; ask-a-person beats allow. All findings are recorded with stable reason codes and plain-language reasons.
- Every decision record cites every input and version, stores the full pinned inputs, and replays exactly: re-running the checker on the pinned inputs reproduces outcome, reasons, and input hashes.
- Revocation: sub-mandates lose parent authority; new consequential actions are denied from receipt at each enforcement point, and the gap before receipt is reported, not hidden; completed actions stand with the revocation time recorded; in-flight work follows the disposition stated in its mandate (`abort`, `complete`, or `compensate`); continuation requires a new mandate from a still-valid principal, with no silent inheritance or re-delegation under revoked authority.

If a change would weaken any of these, stop and raise it with the author instead of landing it.

## Tests

- Every use case ships tests that cover the behaviour the chapter claims, including the failure and escalation paths, not only the allowed path.
- Run the full suite from the repository root before and after any change:

  ```bash
  python3 -m unittest discover
  ```

- Run every demo you touched and read the output as a reader would:

  ```bash
  python3 chapter01/enforcement-checker/demo.py
  python3 chapter01/revocation-cascade/demo.py
  python3 chapter01/procurement-case/demo.py
  python3 chapter02/agent-registration/demo.py
  python3 chapter02/lifecycle/demo.py
  python3 chapter02/orphan-detection/demo.py
  python3 chapter02/revocation-budget/demo.py
  ```

- UI smoke tests live in `chapterNN/ui/test_ui.py` and run with the suite: the page renders with one panel per use case and the disclaimer footer, loads nothing from the network, and every API endpoint returns the chapter's expected decisions through the handler functions, without binding a port. When you change a panel, also start the server briefly and check the page and endpoints over HTTP.

- Tests and demos insert the repository root and their own folder into `sys.path` at the top, because use-case folder names contain hyphens and cannot be imported with dotted names. Follow the same pattern in new use cases. Run everything from the repository root.
- A change is done when the full suite passes, the demos print correct plain-language traces, and the README files still describe what the code does.

## Adding a chapter's code when its text lands

1. Read the chapter Google Doc first. List the claims the chapter makes that code can demonstrate. Code demonstrates the text; it does not invent new claims.
2. Choose use cases that match the chapter's examples and running case. Keep amounts, names, and limits identical to the text.
3. Create one subfolder per use case under the chapter folder, following the layout above. Reuse `common/` records; extend `common/` only when the chapter needs a record or helper that later chapters will also use, and add tests for the extension.
4. Write the implementation, then tests for every claimed behaviour including deny and ask-a-person paths, then a demo that prints a plain-language trace a reader can follow without reading the code.
5. Build the chapter UI in `chapterNN/ui/` following the Chapter 1 pattern: one professionally designed panel per use case calling the real modules, preset scenarios, plain-language instructions on the page, and the disclaimer in the footer. Add UI smoke tests.
6. Replace the chapter README's planned-use-cases list with full instructions: what the chapter teaches, the real use cases and files, how to run the tests, demos, and UI, what to try, and the expected results, plus the production disclaimer. Add the UI pointer and disclaimer to each use-case README. Add the chapter Google Doc link to the chapter README and to the root README table, and the chapter's UI command and presets to the root README.
7. Run the full test suite and all demos from the repository root, and start the UI server briefly to check the page and endpoints over HTTP. Report the test count and results, the demo outputs, and the exact public API names, so the chapter listings can cite them accurately.
