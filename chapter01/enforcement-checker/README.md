# Chapter 1 Use Case — The Enforcement Checker

Book text: Chapter 1, "Why Agents Need Their Own Identity" — [Google Doc](https://docs.google.com/document/d/1CwYefw-OIWarfJlDh8SEqwCyb75m-RLvrCi0tjDMfy8/edit)

The model proposes an action. A deterministic checker decides. The checker reads only pinned inputs — agent identity, mandate and lineage, proposed action, intent record for that one action, objective record (standing mission plus current task goal), session-context snapshot, domain ontology version, and policy version — and returns one outcome:

- `allow`: the action is inside the mandate and every input agrees.
- `deny`: the action breaks a clear limit, such as the mandate cap, an expired or revoked mandate, or an intent that tries to widen permission.
- `ask_a_person`: an input is missing or inputs conflict, or the amount is near the mandate limit. The checker escalates instead of guessing.

An intent may narrow permission (a lower ceiling than the mandate cap) but never widen it. A mandate may also cap the whole session (`session_max_amount_cents`): the checker adds the amount already committed in the session, from the pinned snapshot (`spent_cents`), to the proposed amount, and denies an order that takes the session total over its cap — so the chapter's $20,000 order passes with nothing committed and fails after $10,000 already counts against a $25,000 session cap. A snapshot that states no committed amount escalates to a person; an unstated total is never read as zero. Every decision produces a decision record that cites each input by hash and version and stores the full pinned inputs, so the decision can be replayed exactly.

## Files

| File | Contents |
| --- | --- |
| `checker.py` | The checker: `check_action`, `replay_decision`, `decision_matches_replay`, `CHECKER_VERSION`. |
| `test_checker.py` | Tests for allow, deny, and ask-a-person paths, intent narrowing and widening, ontology conflict, revoked ancestor, and replay. |
| `demo.py` | Eight printed cases: inside the mandate, over the cap, near the limit, missing session context, intent widening, ontology version conflict, a session total over its cap, and replay. |

## Run

From the repository root:

```bash
python3 chapter01/enforcement-checker/demo.py
python3 -m unittest discover
```

## Try it in the browser

From the repository root, run `python3 chapter01/ui/server.py`, open <http://127.0.0.1:8765>, and use **Panel 2 · The enforcement checker**. Try the presets: all inputs agree (allow), an intent claiming a $40,000 ceiling (deny — an intent may narrow permission, never widen it), an intent ceiling of $10,000 under an $18,400 order (deny — over the intent ceiling), no session-context snapshot (ask a person), and an ontology version conflict (ask a person). Each result shows the reason codes and the SHA-256 hash of every pinned input. Full instructions are in [../README.md](../README.md).

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
