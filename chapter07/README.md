# Chapter 7 — How Attackers Abuse Agent Identity

Status: outline only. The chapter outline is in this Google Doc: [Chapter 7 outline](https://docs.google.com/document/d/1HbQZG55oCnn2xWTy1Y6mAaXRvqiRKFM8okHcIKfZVqM/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 7.1 Three attacks on the procurement agent (800 words)
- 7.2 How we test attacks in this chapter (1,200 words)
- 7.3 Attacks on names and credentials (1,400 words)
- 7.4 Attacks on mandates (1,400 words)
- 7.5 Attacks on the checker (1,400 words)
- 7.6 Attacks on evidence and payments (1,200 words)
- 7.7 Hidden agents and stopping an agent under attack (1,200 words)
- 7.8 How strong is each safety level? (800 words)
- 7.9 What you take from this chapter (600 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases that show identity abuse attempts and the check that stops each one. Every case is defensive: it demonstrates the attack against the book's own records and the denial or escalation that follows.

- An agent proposing actions under another agent's mandate, denied by the identity and mandate binding checks.
- An intent record that tries to widen permission beyond the mandate cap, denied even when the proposed amount is small.
- A forged or tampered evidence bundle, detected by hash and signature verification.
- A revoked mandate presented again at an enforcement point, denied from receipt, with the pre-receipt gap shown honestly.
- Stale or mismatched session context used to carry an action past the checker, escalated instead of guessed.
- Silent inheritance after revocation — a new mandate hung below revoked authority — refused until a still-valid principal issues a fresh mandate.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter07/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
