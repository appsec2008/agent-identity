# Chapter 8 — Laws, Rules, and Evidence in the United States, Europe, and China

Status: outline only. The chapter outline is in this Google Doc: [Chapter 8 outline](https://docs.google.com/document/d/1In4ck_EzxoM9fp8xXjwMn1pmwdDuA1gSh5lPiOZYHps/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 8.1 A disputed charge is settled by the evidence (1,000 words)
- 8.2 The evidence record that settles a dispute (1,800 words)
- 8.3 The rules in the United States (1,600 words)
- 8.4 The rules in Europe (1,600 words)
- 8.5 The rules in China (1,800 words)
- 8.6 Using one design in all three places (1,400 words)
- 8.7 Who approves what inside the company (1,200 words)
- 8.8 Rebuilding the disputed charge from the evidence (900 words)
- 8.9 What you take from this chapter (700 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases for producing evidence that holds up under different rules, in the book's discussion order: the United States first, then Europe, then China. The code demonstrates evidence mechanics; it does not state legal conclusions, which belong to the chapter text.

- Assembling an evidence bundle for one decision — pinned inputs, hashes, versions, signature — and verifying it without trusting the producer.
- Replaying a decision record months later and reproducing the outcome, reasons, and input hashes exactly.
- Keeping records for a stated retention period, with the mandate, objective, ontology, and policy versions needed to interpret them still attached.
- Showing the same agent action under three rule sets, with the checker policy version pinned per regime and conflicting requirements escalating to a person.
- Recording who approved an ask-a-person decision, so human approval is evidence rather than a memory.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter08/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
