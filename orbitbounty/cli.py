"""OrbitBounty CLI — trustless bounty escrow on Stellar testnet.

Secrets are read only from environment variables (SPONSOR_SECRET /
WORKER_SECRET), never from argv, and are never printed or written to disk.
The demo generates throwaway testnet keypairs in memory and funds them
with friendbot; proof.json contains public keys and tx hashes only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

from stellar_sdk import Asset, Keypair, Network, Server, TransactionBuilder
from stellar_sdk.client.requests_client import RequestsClient

from .core import (
    FRIENDBOT,
    HORIZON_TESTNET,
    assert_testnet,
    bounty_claimants,
    description_hash,
    explorer_account_url,
    explorer_tx_url,
    predicate_summary,
    validate_amount,
    validate_public_key,
)

PASSPHRASE = Network.TESTNET_NETWORK_PASSPHRASE
assert_testnet(PASSPHRASE)
# Testnet Horizon can be slow to confirm; give submissions room instead
# of timing out client-side while the tx may still land.
server = Server(
    HORIZON_TESTNET,
    client=RequestsClient(request_timeout=60, post_timeout=120),
)


def _get_json(url: str) -> dict:
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "orbitbounty/0.1"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # friendbot/Horizon occasionally drop conns
            last_exc = exc
            time.sleep(2 * (attempt + 1))
    raise last_exc  # type: ignore[misc]


def friendbot_fund(public_key: str) -> None:
    # Friendbot hosts occasionally drop connections; alternate between the
    # Horizon-hosted endpoint and the standalone host with backoff.
    urls = [
        f"{HORIZON_TESTNET}/friendbot?addr={public_key}",
        f"{FRIENDBOT}/?addr={public_key}",
    ]
    last_exc: Exception | None = None
    for attempt in range(6):
        try:
            _get_json(urls[attempt % len(urls)])
            return
        except Exception as exc:
            last_exc = exc
            time.sleep(5)
    raise last_exc  # type: ignore[misc]


def xlm_balance(public_key: str) -> str:
    account = server.accounts().account_id(public_key).call()
    for bal in account["balances"]:
        if bal["asset_type"] == "native":
            return bal["balance"]
    return "0"


def _submit(keypair: Keypair, build_ops, memo_hash: bytes | None = None) -> dict:
    source = server.load_account(keypair.public_key)
    builder = TransactionBuilder(
        source_account=source, network_passphrase=PASSPHRASE, base_fee=100
    )
    build_ops(builder)
    if memo_hash is not None:
        builder.add_hash_memo(memo_hash)
    tx = builder.set_timeout(180).build()
    tx.sign(keypair)
    # Async submission returns immediately; poll for the ledger result.
    # (The synchronous endpoint holds the connection until inclusion,
    # which some networks/proxies time out long before the ledger does.)
    tx_hash = tx.hash_hex()
    server.submit_transaction_async(tx)
    for _ in range(60):
        try:
            record = _get_json(f"{HORIZON_TESTNET}/transactions/{tx_hash}")
        except Exception:
            time.sleep(2)
            continue
        if not record.get("successful"):
            raise RuntimeError(
                f"transaction {tx_hash} failed on-chain "
                f"(result_xdr={record.get('result_xdr')})"
            )
        return record
    raise TimeoutError(f"transaction {tx_hash} not confirmed within 120s")


def post_bounty(
    sponsor: Keypair, worker_public: str, amount: str, deadline_epoch: int,
    description: str,
) -> dict:
    """Lock `amount` XLM in a claimable balance. Returns proof dict."""
    amount = validate_amount(amount)
    claimants = bounty_claimants(worker_public, sponsor.public_key, deadline_epoch)
    result = _submit(
        sponsor,
        lambda b: b.append_create_claimable_balance_op(
            asset=Asset.native(), amount=amount, claimants=claimants
        ),
        memo_hash=description_hash(description),
    )
    # Horizon operation records don't carry the balance id; look the new
    # balance up by claimant and match sponsor + amount.
    records = _get_json(
        f"{HORIZON_TESTNET}/claimable_balances"
        f"?claimant={worker_public}&order=desc&limit=10"
    )["_embedded"]["records"]
    match = next(
        r for r in records
        if r["sponsor"] == sponsor.public_key
        and r["amount"] == f"{float(amount):.7f}"
    )
    balance_id = match["id"]
    return {
        "balance_id": balance_id,
        "funding_tx": result["hash"],
        "amount_xlm": amount,
        "sponsor": sponsor.public_key,
        "worker": worker_public,
        "deadline_epoch": int(deadline_epoch),
        "description_sha256": description_hash(description).hex(),
    }


def claim_balance(claimer: Keypair, balance_id: str) -> dict:
    result = _submit(
        claimer, lambda b: b.append_claim_claimable_balance_op(balance_id=balance_id)
    )
    return {"claim_tx": result["hash"], "claimer": claimer.public_key}


def verify_balance(balance_id: str) -> dict:
    """Read-only: anyone can audit a bounty from Horizon, no secret needed."""
    data = _get_json(f"{HORIZON_TESTNET}/claimable_balances/{balance_id}")
    return {
        "balance_id": data["id"],
        "amount_xlm": data["amount"],
        "asset": data["asset"],
        "sponsor": data["sponsor"],
        "claimants": [
            {
                "destination": c["destination"],
                "predicate": predicate_summary(c.get("predicate", {})),
            }
            for c in data["claimants"]
        ],
        "last_modified_ledger": data["last_modified_ledger"],
    }


def _secret_from_env(name: str) -> Keypair:
    secret = os.environ.get(name, "").strip()
    if not secret:
        raise SystemExit(f"set {name} in the environment (testnet secret only)")
    return Keypair.from_secret(secret)


def cmd_demo(_args) -> int:
    print("OrbitBounty demo — Stellar TESTNET, $0, friendbot-funded\n")
    sponsor, worker = Keypair.random(), Keypair.random()
    for label, kp in (("sponsor", sponsor), ("worker ", worker)):
        friendbot_fund(kp.public_key)
        print(f"{label} {kp.public_key}")
        print(f"        {explorer_account_url(kp.public_key)}")

    amount = "25"
    deadline = int(time.time()) + 3600  # sponsor may reclaim after 1h if unclaimed
    description = "OrbitBounty demo: ship the thing, claim 25 testnet XLM"
    print(f"\nworker balance before: {xlm_balance(worker.public_key)} XLM")
    print(f"posting {amount} XLM bounty (deadline unix {deadline}) ...")
    proof = post_bounty(sponsor, worker.public_key, amount, deadline, description)
    print(f"  balance_id : {proof['balance_id']}")
    print(f"  funding tx : {proof['funding_tx']}")
    print(f"               {explorer_tx_url(proof['funding_tx'])}")

    print("\nverifying escrow from Horizon (read-only, no secret):")
    print(json.dumps(verify_balance(proof["balance_id"]), indent=2))

    print("\nworker claims ...")
    claim = claim_balance(worker, proof["balance_id"])
    print(f"  claim tx   : {claim['claim_tx']}")
    print(f"               {explorer_tx_url(claim['claim_tx'])}")
    print(f"worker balance after:  {xlm_balance(worker.public_key)} XLM")

    proof.update(claim)
    proof["network"] = "stellar-testnet"
    proof["demo_run_utc"] = datetime.now(timezone.utc).isoformat()
    with open("proof.json", "w", encoding="utf-8") as fh:
        json.dump(proof, fh, indent=2)
    print("\nwrote proof.json (public keys + tx hashes only, no secrets)")
    return 0


def cmd_post(args) -> int:
    sponsor = _secret_from_env("SPONSOR_SECRET")
    deadline = int(time.time()) + args.deadline_seconds
    proof = post_bounty(
        sponsor, validate_public_key(args.worker, "worker public key"),
        args.amount, deadline, args.description,
    )
    print(json.dumps(proof, indent=2))
    print(explorer_tx_url(proof["funding_tx"]))
    return 0


def cmd_claim(args) -> int:
    claimer = _secret_from_env(args.secret_env)
    result = claim_balance(claimer, args.balance_id)
    print(json.dumps(result, indent=2))
    print(explorer_tx_url(result["claim_tx"]))
    return 0


def cmd_verify(args) -> int:
    print(json.dumps(verify_balance(args.balance_id), indent=2))
    return 0


def cmd_new_account(_args) -> int:
    kp = Keypair.random()
    friendbot_fund(kp.public_key)
    # Secret goes to stdout exactly once so the user can store it; it is
    # a throwaway testnet key and is never written to disk by this tool.
    print(f"public : {kp.public_key}")
    print(f"secret : {kp.secret}   <-- testnet only, store it yourself")
    print(f"balance: {xlm_balance(kp.public_key)} XLM")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="orbitbounty", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("demo", help="one-command end-to-end testnet demo")

    p = sub.add_parser("post", help="post a bounty (SPONSOR_SECRET env)")
    p.add_argument("--worker", required=True, help="worker public key (G...)")
    p.add_argument("--amount", required=True, help="amount in XLM, e.g. 25")
    p.add_argument("--deadline-seconds", type=int, default=7 * 24 * 3600,
                   help="sponsor reclaim unlocks after this many seconds")
    p.add_argument("--description", required=True,
                   help="bound to the funding tx as a SHA-256 hash memo")

    p = sub.add_parser("claim", help="claim (worker) or reclaim (sponsor, after deadline)")
    p.add_argument("--balance-id", required=True)
    p.add_argument("--secret-env", default="WORKER_SECRET",
                   help="env var holding the claimer secret (default WORKER_SECRET)")

    p = sub.add_parser("verify", help="read-only audit of a bounty balance")
    p.add_argument("--balance-id", required=True)

    sub.add_parser("new-account", help="generate + friendbot-fund a testnet account")

    args = parser.parse_args(argv)
    handler = {
        "demo": cmd_demo, "post": cmd_post, "claim": cmd_claim,
        "verify": cmd_verify, "new-account": cmd_new_account,
    }[args.command]
    try:
        return handler(args)
    except Exception as exc:  # surface Horizon result codes, never secrets
        detail = getattr(exc, "extras", None) or str(exc) or repr(exc)
        print(f"error: {type(exc).__name__}: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
