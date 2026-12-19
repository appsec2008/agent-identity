# Chapter 1 — Why Agents Need Their Own Identity

Book text: [Google Doc](https://docs.google.com/document/d/1CwYefw-OIWarfJlDh8SEqwCyb75m-RLvrCi0tjDMfy8/edit)

Chapter 1 introduces the Principal-to-Payment Identity Stack (layers L0–L6), the enforcement layer, and the parent-revocation cascade, through a running case: a procurement agent with a $25,000 mandate cap proposes a $61,400 order. The three use cases below make each idea runnable, and the interactive web UI lets you test every one of them in your browser.

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.

## What this chapter teaches

- An agent needs an identity of its own, separate from the person who gave it work. A principal (layer L0) gives the agent a mandate: permission with stated limits — which actions, up to what amount, for how long, and what happens to running work if the permission is withdrawn.
- The model proposes; a deterministic checker decides. The checker reads only pinned inputs — identity, mandate and lineage, proposed action, intent record for that one action, objective record (standing mission plus task goal), session-context snapshot, ontology version, and policy version — and returns allow, deny, or ask-a-person. Missing or conflicting inputs escalate to a person. The checker never guesses and never treats a missing input as approval.
- An intent may narrow permission, never widen it. Delegation may narrow permission, never widen it.
- Every decision leaves evidence: a decision record citing each input by hash and version, plus a signed evidence bundle. Anyone holding the bundle can verify the hashes and signature and replay the decision to confirm the same outcome comes out.
- Revoking a parent mandate removes authority from every sub-mandate. Completed work stands, in-flight work follows the disposition its mandate stated in advance (abort, complete, or compensate), new actions are denied from receipt at each enforcement point, and continuation requires a new mandate from a still-valid principal.

## The use cases

| Use case | Folder | What it shows |
| --- | --- | --- |
| Enforcement checker | [enforcement-checker/](enforcement-checker/README.md) | The model proposes; a deterministic checker decides allow, deny, or ask-a-person from pinned inputs. Missing or conflicting inputs escalate instead of being guessed. An intent may narrow permission, never widen it. Decision records cite every input and version and replay exactly. |
| Revocation cascade | [revocation-cascade/](revocation-cascade/README.md) | Revoking a parent mandate removes authority from every sub-mandate. New consequential actions are denied from receipt at each enforcement point. In-flight work follows its pre-stated abort, complete, or compensate disposition. Completed work stands. Continuation needs a new mandate from a still-valid principal. |
| Procurement case | [procurement-case/](procurement-case/README.md) | The running case end to end: the $61,400 order is denied and its signed evidence bundle is written to JSON and verified; an $18,400 order inside the cap is allowed. |
| Interactive web UI | [ui/](ui/README.md) | One browser panel per use case, calling the real code above. Change the numbers, break the inputs, revoke the parent mandate, verify and replay the evidence. |

Shared records, hashing, signing, and evidence bundles live in [`../common/`](../common/). Python 3.10 or later is enough; there is nothing to install. Run everything from the repository root so the imports resolve.

## Run the tests

```bash
python3 -m unittest discover
```

Expected result: every test passes (`OK`), including the UI smoke tests in `ui/test_ui.py`, which exercise the page and every API endpoint through the handler functions without binding a port.

## Run the demos

```bash
python3 chapter01/enforcement-checker/demo.py
python3 chapter01/revocation-cascade/demo.py
python3 chapter01/procurement-case/demo.py
```

Each demo prints a plain-language trace. The procurement demo also writes its evidence bundle to `chapter01/procurement-case/evidence-bundle.json`, then verifies the bundle hashes and signature and replays the decision.

## Run the interactive UI

From the repository root:

```bash
python3 chapter01/ui/server.py
```

Then open <http://127.0.0.1:8765> in a browser. Press Ctrl-C in the terminal to stop the server.

- The UI uses only the Python standard library (`http.server`). There is nothing to install and the page loads nothing from the network, so it works offline.
- The server binds to `127.0.0.1`, so the page is reachable only from your own machine. If port 8765 is already in use, start it on another port with `python3 chapter01/ui/server.py --port 8766` and open <http://127.0.0.1:8766>.
- Every panel calls the real code in this chapter — `checker.py`, `cascade.py`, and `procurement.py`. The page reimplements no decision rule, so what you see is what the tests test.
- The page opens with the book's numbers already run, so you see a denied $61,400 order, an allowed checker decision, and the mandate tree before you touch anything.

## What to try, and what you should see

### Panel 1 — The procurement running case

Enter an order amount and a mandate cap, or use the preset buttons, then choose **Propose order and run the checker**.

| Try this | Expected result |
| --- | --- |
| $61,400 order, $25,000 cap (the book's running case) | **Deny**, reason code `over_mandate_cap`: "Amount $61,400.00 exceeds the mandate cap of $25,000.00." |
| $18,400 order, $25,000 cap | **Allow**, reason code `within_mandate`: the action is inside the mandate and every pinned input agrees. |
| $23,000 order, $25,000 cap | **Ask a person**, reason code `near_mandate_limit`: the amount is at or above 90% of the cap ($22,500), so a person must approve amounts this close to the limit. |
| $61,400 order, $100,000 cap | **Allow**. The order did not change; the principal's stated limit did. Permission comes from the mandate, not from the agent. |
| $25,000 order, $25,000 cap | **Ask a person**. Exactly at the cap is not over the cap, but it is above the 90% line. |

After any run, use the evidence buttons:

- **Verify evidence bundle** — checks every pinned input against its cited hash, the bundle hash, and the signature (demo key). Expected: "Evidence bundle verified."
- **Replay decision** — re-runs the checker on the pinned inputs stored in the decision record. Expected: "Replay matches," with the same outcome, reasons, and input hashes.
- **Tamper with a copy, then verify** — changes the order amount to $1.00 in a copy of the bundle and verifies the copy. Expected: "Tampering detected, as expected," with the hash and signature errors listed. The original bundle is untouched.
- **Download bundle JSON** — saves the signed evidence bundle as `evidence-bundle.json`, the same bundle the procurement demo writes.
- Open **Decision record (JSON)** and **Evidence bundle (JSON)** to read every pinned input, hash, and version the decision cites.

### Panel 2 — The enforcement checker

The mandate cap is fixed at $25,000. You control the order amount, the intent ceiling, the session-context snapshot, and the ontology version. Use the presets or set the fields yourself, then choose **Run the checker**.

| Try this | Expected result |
| --- | --- |
| All inputs agree ($18,400, no intent ceiling, snapshot present, ontology matches) | **Allow**, `within_mandate`. The table below the result shows the SHA-256 hash of each of the nine pinned inputs. |
| Intent ceiling $40,000 | **Deny**, `intent_widens_permission`. The agent stated a ceiling above the mandate cap. An intent may narrow permission, never widen it — the denial holds even though the $18,400 order itself is small. |
| Intent ceiling $10,000, order $18,400 | **Deny**, `over_intent_limit`. A lower intent ceiling binds the agent to the lower amount. |
| Session-context snapshot missing | **Ask a person**, `missing_session_context`. The checker will not decide without recorded session state, and a missing input is never approval. |
| Ontology version conflict | **Ask a person**, `ontology_version_conflict` (and `objective_ontology_conflict`). The pinned definitions and the policy disagree, so a person must confirm which definitions apply. |
| Missing snapshot and ontology conflict together | **Ask a person** with both findings recorded. Deny beats ask-a-person; ask-a-person beats allow; every finding is kept. |

### Panel 3 — The revocation cascade

The tree is `mandate-root` (in-flight disposition: abort) delegating to `mandate-buying` (complete) and `mandate-shipping` (compensate), with `mandate-buying` delegating again to `mandate-buying-eu` (abort). Three items of work are running and one order is already completed.

1. Before revoking, read the new-action result. Expected: **New action allowed**, `mandate_valid` — the mandate and its lineage are valid at the check time.
2. Choose **Revoke parent mandate (mandate-root)**. Expected: `mandate-root` shows **Revoked** and every sub-mandate shows **Authority lost**. In-flight work follows each mandate's stated disposition — `work-draft` aborts, `work-open` completes, `work-shipment` is compensated. The completed order stands, with the revocation time recorded next to it. The revocation report lists all four mandates that lose authority.
3. With the receipt toggle ticked (enforcement point `point-orders` received the revocation at 12:05), the new-action check under `mandate-buying-eu` at 12:30 is **denied**, `mandate_revoked`.
4. Untick **Enforcement point point-orders has received the revocation**. Expected: **New action passes — receipt gap**, `revocation_not_yet_received`. The point cannot deny on the basis of a revocation it has not received yet; the result states the gap plainly instead of hiding it. Delivery must be completed and the gap recorded. Tick the toggle again and the denial returns.
5. Choose **Reset the tree** to restore the mandates and run the cascade again. Continuation after a real revocation would require a new mandate from a still-valid principal; the reset exists only so you can repeat the exercise.

## Troubleshooting

- **"Address already in use"** — another copy of the server (or another program) is on port 8765. Stop it with Ctrl-C in its terminal, or start this one with `--port 8766` and open that port.
- **The page does not load** — confirm the server is still running in the terminal and that you opened <http://127.0.0.1:8765>, not a search box. The server prints the exact address when it starts.
- **Import errors** — run the command from the repository root, exactly as shown above. The chapter code imports the shared library from `common/` at the root.
- **A result surprises you** — open the decision record JSON in the panel and read the pinned inputs and reason codes. The same values in the demos and tests produce the same decision, because the checker reads no clock and uses no randomness.

## Files

| File | Contents |
| --- | --- |
| `enforcement-checker/checker.py` | The deterministic checker: `check_action`, `replay_decision`, `decision_matches_replay`. |
| `revocation-cascade/cascade.py` | `MandateTree`, `EnforcementPoint`, `revoke_mandate`, `new_action_decision`, `continue_with_new_mandate`. |
| `procurement-case/procurement.py` | The running case: `build_procurement_case`, `propose_order`, `run_procurement_case`, `write_evidence_bundle`. |
| `ui/server.py` | The interactive web UI: page, JSON endpoints, and the localhost server. Imports the three modules above; reimplements no decision rule. |
| `ui/test_ui.py` | UI smoke tests: page rendering, every endpoint's expected decision, verification, replay, tamper detection, and bad-input handling. |
| `*/demo.py`, `*/test_*.py` | A plain-language demo and tests in each use-case folder. |
