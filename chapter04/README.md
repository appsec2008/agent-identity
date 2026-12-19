# Chapter 4 — Proving an Agent Is Who It Claims to Be

Status: outline only. The chapter outline is in this Google Doc: [Chapter 4 outline](https://docs.google.com/document/d/1GaptG5BAFGOyzRR3UdoMyqIH5UjkhjzNaxb4sHbrFgE/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 4.1 A copied credential is rejected (1,000 words)
- 4.2 What a credential must prove (1,500 words)
- 4.3 Giving workloads their own credentials with SPIFFE (2,000 words)
- 4.4 Are agents just workloads? (1,500 words)
- 4.5 Using OAuth tokens safely (1,500 words)
- 4.6 Checking the software the agent runs (1,500 words)
- 4.7 Measuring how fast revocation reaches everyone (1,000 words)
- 4.8 What you take from this chapter (1,000 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases for proving an agent's identity, building on the signing helpers in [`../common/`](../common/) and the session-context snapshot the Chapter 1 checker already requires:

- Issuing a credential to an agent identity and verifying a signed statement from that agent, with tampered statements failing verification.
- Binding a session to an identity: how an authenticated session-context snapshot is produced, and why the checker denies actions from a session that was not authenticated.
- Checking a credential's validity period and status at decision time, so an expired or revoked credential escalates or denies instead of passing silently.
- Rotating an agent's signing key without changing its identity, and showing which signatures verify under the old and new keys.
- Recording proof results in the decision evidence, so a later reader can see how identity was proven for each action.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md).

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter04/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
