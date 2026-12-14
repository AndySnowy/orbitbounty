# OrbitBounty — trustless bounty escrow on Stellar

Post a bounty, lock the reward on-chain, and let the ledger enforce the
rules. **No custodian, no backend, no custom contract to audit.**

OrbitBounty uses Stellar's native *claimable balances* with two claimants:

| Claimant | Predicate | Meaning |
|---|---|---|
| Worker | `unconditional` | Can claim the reward at any time |
| Sponsor | `NOT before_absolute_time(deadline)` | Can reclaim **only after the deadline**, and only if the worker never claimed |

Whoever claims first takes the balance; the other claimant's right
disappears with it. The bounty description is bound to the funding
transaction as a SHA-256 hash memo, so anyone can check that a receipt
matches the promised work without the description ever touching the chain.
Anyone can audit a live bounty read-only from Horizon — no secret needed.

Built for agent/freelancer bounties, hackathon prizes, refunds and any
"pay on delivery, refund if it never happens" flow — the exact shape of
work that today sits in a custodian's wallet or a spreadsheet.

## One-command demo (Stellar testnet, $0)

```bash
pip install -r requirements.txt
python demo.py
```

That creates two throwaway testnet accounts, funds them with friendbot,
locks a 25 XLM bounty, verifies the escrow from Horizon, has the worker
claim it, prints explorer links, and writes `proof.json`
(public keys + tx hashes only — no secrets).

Requires Python 3.10+. No environment variables, no API keys, no real
funds: the code hard-refuses any non-testnet network passphrase.

## Live testnet proof

Worker-claim path (25 XLM bounty, claimed by the worker):

- Claimable balance: `00000000bf5b2be171e3d4108a6c47235de9e7010dab6a7f59a4af969454c6428245059a`
- Funding tx: [`82da8ea2…d4f1`](https://stellar.expert/explorer/testnet/tx/82da8ea29402137d844792eb1d643128568ee95346afe20ea7a136430662d4f1)
- Claim tx: [`b7560f77…973c`](https://stellar.expert/explorer/testnet/tx/b7560f77fe4d731b89837f8d9a4b558fe9b3b4ae97e037ceecc842d3c460973c)
  (worker balance 10,000 → 10,024.99999 XLM: 25 XLM minus the claim fee)

Sponsor-reclaim path (10 XLM bounty, unclaimed past its deadline):

- Funding tx: [`16fa05b0…d1b3f978`](https://stellar.expert/explorer/testnet/tx/16fa05b02053e2a86d7ed05ebbc1ee52334e97881011cd374ae3430ef1465a7a)
- An early reclaim attempt before the deadline was **rejected on-chain**
  (failed tx `392d1eff…a4a1`); the reclaim after the deadline succeeded:
  [`a5ef882c…cf3b`](https://stellar.expert/explorer/testnet/tx/a5ef882c39353f653017b3fb05dd69e985306a10688ec3ed335e0bb79b67cf3b)

Full records: [`proof.json`](proof.json) and
[`proof-reclaim.json`](proof-reclaim.json). Re-running `python demo.py`
mints fresh proof on every run.

## CLI

```bash
# generate + friendbot-fund a testnet account (secret printed once, yours to store)
python -m orbitbounty.cli new-account

# sponsor posts a bounty (secret via env only, never argv)
SPONSOR_SECRET=S... python -m orbitbounty.cli post \
  --worker G... --amount 25 --deadline-seconds 604800 \
  --description "Ship the thing"

# anyone audits it, read-only
python -m orbitbounty.cli verify --balance-id 0000...

# worker claims (or sponsor reclaims after the deadline)
WORKER_SECRET=S... python -m orbitbounty.cli claim --balance-id 0000...
SPONSOR_SECRET=S... python -m orbitbounty.cli claim \
  --balance-id 0000... --secret-env SPONSOR_SECRET
```

Environment variables: `SPONSOR_SECRET`, `WORKER_SECRET` (testnet secrets
only). Nothing else. Secrets are never printed by post/claim/verify and
never written to disk.

## Tests

```bash
python -m unittest discover -s tests -v   # 8 tests, no network
```

Covers amount/key validation, the mainnet refusal, the exact claimant
predicate policy, description hashing and predicate rendering.

## How it works / design notes

- **Why claimable balances instead of a Soroban contract?** The escrow
  policy *is* two claim predicates. Native claimable balances give
  ledger-enforced escrow with zero contract risk, zero deployment cost,
  and the recipient doesn't even need a trustline for native XLM.
  A Soroban wrapper could add multi-milestone splits later; the core
  guarantee doesn't need it.
- **Async submission + polling.** Horizon's synchronous submit holds the
  connection until ledger inclusion, which proxies/timeouts kill
  mid-flight. OrbitBounty submits async, polls for the result, and
  **checks the `successful` flag** — a failed tx still returns HTTP 200
  from Horizon, and treating it as success is an easy, dangerous bug
  (we hit it, fixed it, and the early-reclaim rejection above is the
  regression proof).
- **Testnet-only guard.** `assert_testnet()` refuses any other network
  passphrase, so a demo secret can never move real funds through this code.
- **Description binding.** `memo = SHA-256(description)` on the funding
  tx; `description_sha256` in the proof lets a verifier recompute and
  compare without publishing the description itself.

## Limitations (honest)

- Testnet only, by design, for this submission. Mainnet use would need
  the guard lifted deliberately plus key-management hardening.
- Native XLM only (claimable balances also support issued assets with
  trustlines — a small extension).
- One worker, one deadline, all-or-nothing. Milestones = multiple
  balances, which the CLI already supports by posting several bounties.
- The worker can claim immediately, before doing the work — the escrow
  guarantees the money exists and can't be clawed back early; it does
  not judge delivery. Pair it with a delivery proof (e.g. the
  description-hash receipt) for the full flow.

## License

MIT — see [LICENSE](LICENSE).
