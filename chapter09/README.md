# Chapter 9 — Payments, Liability, and Who Bears the Loss

Status: outline only. The chapter outline is in this Google Doc: [Chapter 9 outline](https://docs.google.com/document/d/1PaNELjY3ZBjm5dW_Ok3iVQTMtD2el8tGs6DL6pb7nc0/edit). No chapter prose has been drafted; drafting waits for the author's verdict on Chapter 1, and no code is kept in this folder until the chapter text lands, so the code matches the printed chapter.

## Chapter sections

- 9.1 Who pays for the charge above the limit (900 words)
- 9.2 How payment companies let agents pay today (1,500 words)
- 9.3 Setting spending limits that control risk (1,600 words)
- 9.4 Deciding who bears the loss (1,600 words)
- 9.5 How much the agent may be trusted to spend (1,500 words)
- 9.6 What an insurer will ask for (1,400 words)
- 9.7 What agent payments cost to run (1,100 words)
- 9.8 What you take from this chapter (800 words)
- 9.9 Summary: from one payment to a company-wide plan (600 words)

## Planned use cases

When the chapter text is written, this folder will hold runnable use cases that connect identity and mandate records to payment and loss, extending the procurement running case from Chapter 1:

- A payment released only against an allowed decision record, with the payment citing the decision, mandate, and evidence bundle.
- A denied order producing no payment, and an ask-a-person order waiting for recorded human approval before payment.
- Completed work standing after revocation, with the payment obligation and the revocation time recorded side by side.
- In-flight work under each disposition — abort, complete, compensate — and what each choice costs and who pays under the mandate's stated terms.
- A loss-allocation record that traces one disputed payment back through the mandate lineage to the principal who granted the authority.

Each use case will ship as its own subfolder with an implementation, tests, a demo that prints a plain-language trace, and a README, following the layout in [AGENTS.md](../AGENTS.md). Shared records will be extended in [`../common/`](../common/) rather than copied here.

## Interactive UI

The interactive web UI for this chapter arrives with the chapter code, following the Chapter 1 pattern: `python3 chapter09/ui/server.py`, then open <http://127.0.0.1:8765>. Every use case in this chapter will get its own panel on that page, calling the real code in this folder, with preset scenarios, instructions, and expected results in this README. Until the chapter text lands there is no code and no UI in this folder, so nothing here can drift from the printed chapter. To see the pattern working today, run the Chapter 1 UI: `python3 chapter01/ui/server.py`.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
