"""Unit tests for OrbitBounty core logic. No network: python -m unittest"""

import hashlib
import unittest

from stellar_sdk import Keypair
from stellar_sdk.xdr import ClaimPredicateType

from orbitbounty.core import (
    assert_testnet,
    bounty_claimants,
    description_hash,
    predicate_summary,
    validate_amount,
    validate_public_key,
)

WORKER = Keypair.random().public_key
SPONSOR = Keypair.random().public_key


class TestAmounts(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_amount("25"), "25")
        self.assertEqual(validate_amount("0.0000001"), "0.0000001")
        self.assertEqual(validate_amount("10.5000000"), "10.5")

    def test_invalid(self):
        for bad in ("0", "-5", "abc", "0.00000001", ""):
            with self.assertRaises(ValueError, msg=bad):
                validate_amount(bad)


class TestKeysAndNetwork(unittest.TestCase):
    def test_public_key(self):
        self.assertEqual(validate_public_key(WORKER), WORKER)
        with self.assertRaises(ValueError):
            validate_public_key("not-a-key")

    def test_mainnet_refused(self):
        assert_testnet("Test SDF Network ; September 2015")
        with self.assertRaises(ValueError):
            assert_testnet("Public Global Stellar Network ; September 2015")


class TestClaimants(unittest.TestCase):
    def test_policy(self):
        worker, sponsor = bounty_claimants(WORKER, SPONSOR, 1_800_000_000)
        self.assertEqual(worker.destination, WORKER)
        self.assertEqual(
            worker.predicate.claim_predicate_type, ClaimPredicateType.CLAIM_PREDICATE_UNCONDITIONAL
        )
        self.assertEqual(sponsor.destination, SPONSOR)
        # Sponsor predicate is NOT(before_absolute_time(deadline)).
        self.assertEqual(
            sponsor.predicate.claim_predicate_type, ClaimPredicateType.CLAIM_PREDICATE_NOT
        )
        inner = sponsor.predicate.not_predicate
        self.assertEqual(
            inner.claim_predicate_type, ClaimPredicateType.CLAIM_PREDICATE_BEFORE_ABSOLUTE_TIME
        )
        self.assertEqual(inner.abs_before, 1_800_000_000)

    def test_same_account_rejected(self):
        with self.assertRaises(ValueError):
            bounty_claimants(WORKER, WORKER, 1_800_000_000)


class TestDescriptionHash(unittest.TestCase):
    def test_hash(self):
        self.assertEqual(
            description_hash("ship it"), hashlib.sha256(b"ship it").digest()
        )
        with self.assertRaises(ValueError):
            description_hash("   ")


class TestPredicateSummary(unittest.TestCase):
    def test_summaries(self):
        self.assertIn("any time", predicate_summary({"unconditional": True}))
        self.assertIn(
            "deadline reclaim",
            predicate_summary({"not": {"abs_before_epoch": "1800000000"}}),
        )


if __name__ == "__main__":
    unittest.main()
