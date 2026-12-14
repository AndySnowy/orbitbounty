# Stellar Hacks: Full Orbit — DoraHacks submission text (ready to paste)

Deadline: **29 Dec 2026, 20:00 UTC** (30 Dec 03:00 WIB).
Repo state at the deadline is what gets judged — push final code before then.
Winner payee verification (Didit government photo ID + selfie, tax forms
within 14 days) is only needed if placed in the top 10.

---

## Title

OrbitBounty — trustless bounty escrow on Stellar, no custodian, no contract

## Description (paste into DoraHacks)

OrbitBounty locks a bounty reward on Stellar so neither side has to trust
the other — or a platform holding the money.

A bounty is a native Stellar claimable balance with two claimants: the
worker (unconditional predicate — can claim at any time) and the sponsor
(NOT before_absolute_time(deadline) — can reclaim only after the deadline,
and only if the worker never claimed). The ledger itself enforces the
escrow. There is no custodian, no backend, and no custom contract to
audit. The bounty description is bound to the funding transaction as a
SHA-256 hash memo, so anyone can verify a receipt matches the promised
work without the description touching the chain, and anyone can audit a
live bounty read-only from Horizon.

Why claimable balances instead of a Soroban contract? The escrow policy is
exactly two claim predicates. Native claimable balances deliver
ledger-enforced escrow with zero contract risk and zero deployment cost,
and the recipient needs no trustline for native XLM.

Live on Stellar testnet, both paths proven:

- Worker claim: 25 XLM bounty funded in tx
  82da8ea29402137d844792eb1d643128568ee95346afe20ea7a136430662d4f1,
  claimed by the worker in tx
  b7560f77fe4d731b89837f8d9a4b558fe9b3b4ae97e037ceecc842d3c460973c
  (claimable balance
  00000000bf5b2be171e3d4108a6c47235de9e7010dab6a7f59a4af969454c6428245059a).
- Sponsor reclaim: 10 XLM bounty funded in tx
  16fa05b02053e2a86d7ed05ebbc1ee52334e97881011cd374ae3430ef1465a7a;
  an early reclaim before the deadline was rejected on-chain, and the
  reclaim after the deadline succeeded in tx
  a5ef882c39353f653017b3fb05dd69e985306a10688ec3ed335e0bb79b67cf3b.

One-command demo (Python 3.10+, no API keys, no real funds — the code
hard-refuses non-testnet passphrases):

    pip install -r requirements.txt
    python demo.py

It creates two throwaway testnet accounts, friendbot-funds them, posts a
25 XLM bounty, verifies the escrow from Horizon, claims it as the worker,
prints stellar.expert links, and writes proof.json. Unit tests:
`python -m unittest discover -s tests -v` (8 tests, no network).

Honest limitations: testnet-only by design for this submission; native
XLM only; one worker / one deadline / all-or-nothing (milestones = post
several bounties); the escrow guarantees the money exists and cannot be
clawed back early — it does not judge delivery.

## Repo link

<REPLACE with public GitHub repo URL under AndySnowy, e.g.
https://github.com/AndySnowy/orbitbounty>

## Demo / verification for judges

- Run: `pip install -r requirements.txt && python demo.py`
- Or verify the recorded testnet proof in `proof.json` /
  `proof-reclaim.json` on stellar.expert (testnet) using the tx hashes
  above. No live hosted link — the demo is fully self-contained.

## Remaining user steps (do NOT skip)

1. Create a **public** GitHub repo under **AndySnowy** (suggested name:
   `orbitbounty`), push everything in `~/workspace/stellar-hacks/`
   **except `.venv/`** (already in .gitignore). Confirm the repo is public
   and README renders with the proof links.
2. Replace the repo-link placeholder above with the real URL.
3. Register on DoraHacks for "Stellar Hacks: Full Orbit" and submit
   before **29 Dec 2026 20:00 UTC** using the title/description above.
   Stop and report if registration asks for any fee, deposit, or ID
   up front (winner verification is post-prize only).
4. Do not push breaking changes after submitting; repo state at the
   deadline is judged. Any improvement must keep `python demo.py`
   working end-to-end.
5. Only if placed top-10: complete Didit ID + selfie verification and
   tax forms within 14 days (KTP acceptance unconfirmed — check in-flow;
   stop if passport-only).
