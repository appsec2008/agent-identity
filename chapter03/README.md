# Chapter 3 — Naming Agents and Finding Them

Status: outline only. The chapter outline is in this Google Doc: [Chapter 3 outline](https://docs.google.com/document/d/1RYhpVV_KDulUAkQqF0h5nel3Ml099HVT8GfmL5GTvKA/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 3.1 A copy of the agent tries to fool the supplier (900 words)
- 3.2 What an agent's name must do (1,300 words)
- 3.3 Naming agents through a domain name (1,500 words)
- 3.4 Other ways to name and find agents (1,400 words)
- 3.5 Naming agents in web requests (1,400 words)
- 3.6 How a name registry can go wrong (1,300 words)
- 3.7 Choosing a naming method for the procurement agent (1,200 words)
- 3.8 What you take from this chapter (1,000 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases for naming agents and finding them again, building on the identity records from Chapters 1 and 2:

- Registering an agent under a stable name and identifier, with the registration record stating the principal behind the agent.
- Resolving a name to the current identity record, including its status and version, so a caller never acts on a stale copy.
- Handling name changes and duplicate names without breaking existing mandates that cite the agent identifier.
- Listing the agents a principal is responsible for, and finding every mandate issued to one agent.
- Showing what a lookup must return when an agent is suspended or retired, so discovery never presents a dead identity as available for work.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter03/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
