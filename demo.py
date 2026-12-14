#!/usr/bin/env python3
"""One-command OrbitBounty demo:  python demo.py

Creates two throwaway Stellar testnet accounts, funds them with friendbot,
locks a 25 XLM bounty in a claimable balance, verifies the escrow from
Horizon, has the worker claim it, and writes proof.json.
Testnet only — no real funds, no secrets written to disk.
"""

from orbitbounty.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["demo"]))
