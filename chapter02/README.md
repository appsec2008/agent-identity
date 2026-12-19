# Chapter 2 — Creating, Managing, and Retiring Agent Identities

Status: outline only. The chapter outline is in this Google Doc: [Chapter 2 outline](https://docs.google.com/document/d/1dalgwi_9z8mWKkCazyCw52109JAF1Bk2-S6QK5ipA-w/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 2.1 Registering the procurement agent (1,000 words)
- 2.2 Who is responsible for this agent (1,400 words)
- 2.3 What the registration record contains (1,600 words)
- 2.4 The states an agent identity passes through (1,500 words)
- 2.5 When the person in charge leaves (1,500 words)
- 2.6 How fast revocation must take effect (1,400 words)
- 2.7 Retiring an agent and handing over its work (800 words)
- 2.8 What you take from this chapter (800 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases for the identity life cycle, building on the `AgentIdentity` record and the checker in Chapter 1:

- Creating an agent identity under a principal, with the identity record versioned from its first day so later changes are visible rather than silent.
- Changing an identity over time — display name, status, and principal link — with each change producing a new version and a record of who approved it.
- Suspending an identity so the Chapter 1 checker denies new actions while the record and its evidence remain readable.
- Retiring an identity at the end of its work: no new mandates, running mandates handled under their stated dispositions, and the retired record kept for later evidence checks.
- Showing that a retired or suspended identity cannot be brought back by reusing its identifier; a returning agent receives a fresh identity record.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter02/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
