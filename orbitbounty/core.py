"""OrbitBounty core logic — pure, network-free, unit-tested.

A bounty is a native Stellar *claimable balance* with two claimants:

* the worker, with an unconditional predicate (can claim at any time), and
* the sponsor, with ``NOT before_absolute_time(deadline)`` (can only
  reclaim after the deadline, and only if the worker never claimed).

The ledger itself enforces both rules. There is no custodian, no backend
and no custom contract to audit: if the worker claims first the balance is
gone; if the deadline passes unclaimed the sponsor can take it back.
The bounty description is bound to the funding transaction as a SHA-256
hash memo, so anyone can check that a receipt matches the promised work
without the description ever touching the chain.
"""

from __future__ import annotations

import hashlib
import re
from decimal import Decimal, InvalidOperation

from stellar_sdk import ClaimPredicate, Claimant

# Hard guard: this tool is testnet-only by design. Refusing mainnet here
# means a leaked demo secret can never move real funds through this code.
TESTNET_PASSPHRASE = "Test SDF Network ; September 2015"
HORIZON_TESTNET = "https://horizon-testnet.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"

_PUBLIC_KEY_RE = re.compile(r"^G[A-Z2-7]{55}$")


def assert_testnet(passphrase: str) -> None:
    if passphrase != TESTNET_PASSPHRASE:
        raise ValueError(
            "OrbitBounty is testnet-only: refusing non-testnet network passphrase."
        )


def validate_public_key(key: str, label: str = "public key") -> str:
    key = key.strip()
    if not _PUBLIC_KEY_RE.match(key):
        raise ValueError(f"invalid Stellar {label}: {key!r}")
    return key


def validate_amount(amount: str) -> str:
    """Return the canonical XLM amount string, or raise ValueError."""
    try:
        value = Decimal(str(amount))
    except InvalidOperation:
        raise ValueError(f"invalid amount: {amount!r}") from None
    if value <= 0:
        raise ValueError("amount must be greater than zero")
    # Stellar amounts carry at most 7 decimal places (1 stroop = 1e-7 XLM).
    if -value.as_tuple().exponent > 7:
        raise ValueError("amount has more than 7 decimal places (below 1 stroop)")
    if value > Decimal("922337203685.4775807"):
        raise ValueError("amount exceeds the maximum Stellar amount")
    return format(value.normalize(), "f")


def description_hash(description: str) -> bytes:
    """SHA-256 of the bounty description, used as the funding tx hash memo."""
    if not description.strip():
        raise ValueError("description must not be empty")
    return hashlib.sha256(description.encode("utf-8")).digest()


def bounty_claimants(worker: str, sponsor: str, deadline_epoch: int) -> list[Claimant]:
    """The two claimants that encode the whole escrow policy."""
    validate_public_key(worker, "worker public key")
    validate_public_key(sponsor, "sponsor public key")
    if worker == sponsor:
        raise ValueError("worker and sponsor must be different accounts")
    if int(deadline_epoch) <= 0:
        raise ValueError("deadline must be a positive unix timestamp")
    return [
        # Worker: claimable at any time.
        Claimant(
            destination=worker,
            predicate=ClaimPredicate.predicate_unconditional(),
        ),
        # Sponsor: reclaimable only once the deadline has passed.
        Claimant(
            destination=sponsor,
            predicate=ClaimPredicate.predicate_not(
                ClaimPredicate.predicate_before_absolute_time(int(deadline_epoch))
            ),
        ),
    ]


def predicate_summary(predicate: dict) -> str:
    """Human-readable rendering of a Horizon claim-predicate object."""
    if not predicate:
        return "unknown"
    if predicate.get("unconditional"):
        return "any time (unconditional)"
    if "not" in predicate:
        inner = predicate["not"]
        epoch = inner.get("abs_before_epoch") or inner.get("before_absolute_time")
        if epoch:
            return f"only at/after unix {epoch} (deadline reclaim)"
        return f"NOT ({predicate_summary(inner)})"
    epoch = predicate.get("abs_before_epoch") or predicate.get("before_absolute_time")
    if epoch:
        return f"only before unix {epoch}"
    rel = predicate.get("rel_before") or predicate.get("before_relative_time")
    if rel:
        return f"only within {rel}s of creation"
    if "and" in predicate:
        return " AND ".join(predicate_summary(p) for p in predicate["and"])
    if "or" in predicate:
        return " OR ".join(predicate_summary(p) for p in predicate["or"])
    return str(predicate)


def explorer_tx_url(tx_hash: str) -> str:
    return f"https://stellar.expert/explorer/testnet/tx/{tx_hash}"


def explorer_account_url(public_key: str) -> str:
    return f"https://stellar.expert/explorer/testnet/account/{public_key}"
