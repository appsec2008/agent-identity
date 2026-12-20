# Chapter 2 Use Case — Agent Registration

Book text: Chapter 2, "Creating, Managing, and Retiring Agent Identities" — [outline Google Doc](https://docs.google.com/document/d/1dalgwi_9z8mWKkCazyCw52109JAF1Bk2-S6QK5ipA-w/edit)

## What this teaches

Before an agent acts, four records exist: the accountable principal who gives permission (the operations director), the sponsor who owns the purpose (Priya Nair, Procurement Lead), the operator who runs the agent (the Platform Team), and the agent's own identity record. The record is versioned from its first day, and each version carries the hash of the version before it, so a silent edit breaks the chain. Registration states the purpose and declares the revocation budget (3600 seconds, 60 minutes, in the running case), and it gives the agent no authority: approval and activation are separate lifecycle steps.

Three look-alikes are rejected with different reason codes, so a reader can tell them apart: a duplicate submission (`duplicate_registration`), a clone claiming the same identifier from another workload or a new identifier with the same principal, purpose, and workload (`clone_rejected`), and reuse of a retired identifier (`retired_id_reused`). A registration naming a principal, sponsor, or operator with no record — or a person who has left — is rejected before any identity is created.

## Files

| File | Contents |
| --- | --- |
| `registry.py` | `IdentityRegistry`, `AgentRegistration`, `RegistrationDecision`, `RegistryEvent`, `build_case_registry`. The registry the other Chapter 2 use cases build on. |
| `test_registry.py` | Tests for registration, missing and departed people, duplicate and clone rejection, retired-identifier reuse, and the version hash chain. |
| `demo.py` | Registers the procurement agent, then submits a duplicate, two clones, and a registration with no sponsor record. |

## Run

From the repository root:

```bash
python3 chapter02/agent-registration/demo.py
python3 -m unittest discover
```

Expected result: the demo prints the registered agent in the created state, four rejections with their reason codes, and `History chain verifies: True`. The test run ends with `OK`.

## Try it in the browser

From the repository root, run `python3 chapter02/ui/server.py`, open <http://127.0.0.1:8765>, and use **Panel 1 · Agent registration**. Try the presets: register a new catalogue agent (accepted, created state), duplicate submission, clone with the same identifier, clone with a new identifier, sponsor with no record, and reuse of a retired identifier. Each result names its reason code and shows the record behind it. Full instructions are in [../README.md](../README.md).

## Disclaimer — read before production use

This code works and is tested, but do not put it directly into production. Before production use, adapt it to your environment and do security testing, performance testing, and integration testing. In particular, replace the demo signing keys printed in the book with keys your organisation manages, connect the checker to your real identity, mandate, and evidence stores, and test revocation delivery to every enforcement point under your own load and failure conditions. The registry in this chapter is a local simulation with invented example records; it connects to no real company directory or identity provider.
