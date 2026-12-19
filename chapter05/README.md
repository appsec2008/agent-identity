# Chapter 5 — Giving Agents Limited Permission to Act for People

Status: outline only. The chapter outline is in this Google Doc: [Chapter 5 outline](https://docs.google.com/document/d/1nuf7z6k00nEDRBdLdhR7HixgKhWyrkOZS1dMWahXkWU/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 5.1 A sub-agent tries to raise its own limit (1,000 words)
- 5.2 Why older ways of giving permission fail (1,500 words)
- 5.3 What the mandate says, and how it only gets narrower (2,000 words)
- 5.4 Letting an agent act across applications (2,000 words)
- 5.5 Other OAuth tools that help, and their limits (1,500 words)
- 5.6 AAuth: a new approach still being designed (1,500 words)
- 5.7 Moving a mandate between different systems (1,000 words)
- 5.8 When to ask a person before the agent acts (800 words)
- 5.9 What you take from this chapter (700 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases for limited permission, extending the mandate, intent, and objective records and the checker rules from Chapter 1:

- Writing a mandate with stated limits — allowed actions, amount cap, validity period, and in-flight disposition — and checking proposals against each limit.
- Delegating in steps: a child mandate that narrows its parent's limits, and the checker's refusal when a child mandate tries to widen them.
- Intent records that narrow permission for one action, and the denial of an intent that tries to widen it.
- Ask-a-person thresholds in practice: amounts near the cap, missing context, and conflicting records escalating to the principal with the evidence attached.
- A spend-authority envelope over a period, so several allowed actions cannot together exceed what the principal approved.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter05/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
