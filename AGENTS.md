# AGENTS.md — run instructions for judges/agents

## Setup

```bash
pip install -r requirements.txt   # stellar-sdk==17.0.2, Python 3.10+
```

No environment variables or API keys are needed for the demo.
Optional env vars for the CLI: `SPONSOR_SECRET`, `WORKER_SECRET`
(Stellar **testnet** secrets only; the code refuses mainnet passphrases).

## One-command demo

```bash
python demo.py
```

Creates two throwaway testnet accounts, friendbot-funds them, locks a
25 XLM bounty in a claimable balance, verifies it read-only from Horizon,
claims it as the worker, prints stellar.expert testnet links, and writes
`proof.json` (public keys + tx hashes only).

## Tests

```bash
python -m unittest discover -s tests -v
```

## Layout

- `orbitbounty/core.py` — pure logic: validation, claimant predicates,
  description hash, predicate rendering (unit-tested, no network)
- `orbitbounty/cli.py` — Horizon/friendbot I/O, async submit + poll,
  `demo` / `post` / `claim` / `verify` / `new-account` commands
- `demo.py` — one-command entry point
- `proof.json`, `proof-reclaim.json` — live testnet proof records
