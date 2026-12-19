# Chapter 6 — Letting Agents Work Across Companies

Status: outline only. The chapter outline is in this Google Doc: [Chapter 6 outline](https://docs.google.com/document/d/1_8lqOtqrrd9EQoJJFOIUgdmHZ93GrjyoPu6O6MRt1OU/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 6.1 The agent calls another company, then its permission is cut (1,000 words)
- 6.2 Who checks each action before it happens (1,500 words)
- 6.3 Checking permission when agents use tools (1,500 words)
- 6.4 Checking permission when agents talk to agents (1,500 words)
- 6.5 Writing the rules the checker follows (1,500 words)
- 6.6 Sharing less information with other companies (1,200 words)
- 6.7 Making revocation work across companies (1,000 words)
- 6.8 What you take from this chapter (800 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases for agents working across company boundaries, where each side keeps its own principals, mandates, and checker:

- One company's agent presenting its identity and mandate chain to another company, and the receiving side verifying the chain before any action is checked.
- Translating limits across the boundary: the receiving checker applying its own policy and ontology version to a foreign mandate, and escalating when versions conflict.
- A cross-company purchase that stays inside both sides' limits, and one that each side's checker judges differently, with both decision records kept as evidence.
- Revocation crossing the boundary: a mandate revoked at the issuing company, receipt at the receiving company's enforcement points, and the gap before receipt reported plainly.
- Ending a cross-company arrangement: mandates retired on both sides, completed work standing, and in-flight work following its stated disposition.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter06/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
