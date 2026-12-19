# Chapter 10 — Building Agent Identity in Your Organisation

Status: outline only. The chapter outline is in this Google Doc: [Chapter 10 outline](https://docs.google.com/document/d/1aZcB9chpFQ9ue64C-KXSSGgcIKhG3Jhr4poH6TZekeo/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 10.1 From one agent to every agent in the company (800 words)
- 10.2 Finding every agent and checking how safe it is (1,200 words)
- 10.3 Moving agents to safer identity, step by step (1,200 words)
- 10.4 Recording which standards you are betting on (1,100 words)
- 10.5 What to demand when you buy agent products (1,000 words)
- 10.6 Who owns the rules and the numbers you watch (900 words)
- 10.7 Your final checklist (800 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases that assemble the earlier chapters into one working arrangement an organisation can adopt in stages:

- A minimal starting set: one principal, one agent identity, one mandate, the Chapter 1 checker, and evidence bundles for every decision.
- Adding enforcement points where consequential actions start, with revocation receipt recorded at each point.
- Operating the identity life cycle: creating, suspending, and retiring identities without breaking mandates or evidence.
- Reviewing ask-a-person decisions and checker reason codes to tune policy thresholds with evidence instead of opinion.
- A conformance check that runs the book's rules against an organisation's own records and reports each gap in plain language.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter10/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
