# Chapter 1 Use Case — The Parent-Revocation Cascade

Book text: Chapter 1, "Why Agents Need Their Own Identity" — [Google Doc](https://docs.google.com/document/d/1CwYefw-OIWarfJlDh8SEqwCyb75m-RLvrCi0tjDMfy8/edit)

Mandates form a tree: a root mandate from a principal, with sub-mandates delegated below it. Revoking a parent mandate has four consequences, and this use case models each one:

1. Every sub-mandate loses the authority it inherited from the parent. New consequential actions are denied from the moment each enforcement point receives the revocation. A point that has not received it yet reports that gap plainly.
2. Completed actions stand. The revocation report records the revocation time next to each completed item.
3. Work already running follows the disposition its mandate stated in advance: `abort` (stop the work), `complete` (let the running work finish, start nothing new), or `compensate` (undo or pay for the effects).
4. Continuation requires a new mandate from a still-valid principal. There is no silent inheritance and no re-delegation under revoked authority.

Only the revoked mandate record gains a revocation time. Sub-mandates keep their own records; they lose authority because their ancestor was revoked.

## Files

| File | Contents |
| --- | --- |
| `cascade.py` | `MandateTree`, `EnforcementPoint`, `revoke_mandate`, `new_action_decision`, `continue_with_new_mandate`, and the report and decision records. |
| `test_cascade.py` | Tests for the affected subtree, receipt timing at enforcement points, all three in-flight dispositions, completed work standing, and continuation rules. |
| `demo.py` | A printed walk through revoking a root mandate with children and a grandchild. |

## Run

From the repository root:

```bash
python3 chapter01/revocation-cascade/demo.py
python3 -m unittest discover
```

## Try it in the browser

From the repository root, run `python3 chapter01/ui/server.py`, open <http://127.0.0.1:8765>, and use **Panel 3 · The revocation cascade**. Revoke the parent mandate `mandate-root` and watch every sub-mandate lose authority, in-flight work follow its stated abort, complete, or compensate disposition, and completed work stand. Then untick the enforcement-point receipt toggle: the new-action check passes only because `point-orders` has not received the revocation yet, and the result reports that gap plainly. Reset the tree to run it again. Full instructions are in [../README.md](../README.md).

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions.
