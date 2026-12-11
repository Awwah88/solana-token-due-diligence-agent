#!/usr/bin/env python3
"""Solana Token Due-Diligence Agent — CLI entry point.

Usage:
  python3 agent.py JUP                 # by ticker (live, needs API key)
  python3 agent.py <contract-address>  # by Solana token address
  python3 agent.py JUP --demo          # saved sample data, no key needed
  python3 agent.py bob --demo --out memo.md
  python3 agent.py JUP --demo --json   # machine-readable verdict

The agent resolves the token, pulls CoinGecko onchain data (token,
token info incl. holder distribution + mint/freeze authority, pools,
daily OHLCV, trending pools, category comparables when listed), runs
a transparent red-flag checklist, and prints a memo where every
figure cites the endpoint it came from.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

from analysis import analyse
from coingecko_client import CoinGeckoClient, CoinGeckoError, FixtureClient
from memo import render

SOLANA_ADDRESS = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def resolve_address(client, query: str) -> tuple[str, str]:
    """Return (token_address, how) for a ticker or address input."""
    if SOLANA_ADDRESS.match(query):
        return query, "address given directly"
    results = client.search_pools(query).get("data", [])
    candidates = []
    for pool in results:
        rel = pool.get("relationships", {})
        base_id = (rel.get("base_token", {}).get("data", {}) or {}).get("id", "")
        attrs = pool.get("attributes", {})
        name = attrs.get("name", "")
        symbol = name.split("/")[0].strip()
        reserve = float(attrs.get("reserve_in_usd") or 0)
        address = base_id.split("_", 1)[-1] if "_" in base_id else base_id
        candidates.append((symbol, address, reserve, name))
    exact = [c for c in candidates if c[0].lower() == query.lower()]
    pool = exact or candidates
    if not pool:
        raise CoinGeckoError(f"No Solana pools found for '{query}' via search.")
    pool.sort(key=lambda c: c[2], reverse=True)
    symbol, address, reserve, name = pool[0]
    return address, f"resolved via /onchain/search/pools -> {name} (liquidity ${reserve:,.0f})"


def run(query: str, demo: bool) -> tuple[object, str, str]:
    client = FixtureClient() if demo else CoinGeckoClient()
    address, how = resolve_address(client, query)

    token_resp = client.token(address)
    info_resp = client.token_info(address)
    pools_resp = client.token_pools(address)

    ohlcv_resp = None
    pools = pools_resp.get("data", [])
    if pools:
        top_pool = max(
            pools,
            key=lambda p: float(p.get("attributes", {}).get("reserve_in_usd") or 0),
        )
        try:
            ohlcv_resp = client.pool_ohlcv_day(top_pool["attributes"]["address"])
        except CoinGeckoError:
            ohlcv_resp = None

    trending_resp = None
    try:
        trending_resp = client.trending_pools()
    except CoinGeckoError:
        pass

    comparables = None
    info_attrs = info_resp.get("data", {}).get("attributes", {})
    category_ids = info_attrs.get("gt_category_ids") or []
    if category_ids and not demo:
        try:
            comparables = client.category_markets(category_ids[0])
        except CoinGeckoError:
            comparables = None

    report = analyse(token_resp, info_resp, pools_resp,
                     ohlcv_resp=ohlcv_resp, trending_resp=trending_resp,
                     comparables=comparables)
    return report, client.mode, how


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Solana Token Due-Diligence Agent (CoinGecko API)")
    parser.add_argument("token", help="Solana token ticker (e.g. JUP) or contract address")
    parser.add_argument("--demo", action="store_true",
                        help="use saved sample responses (JUP, bob) — no API key needed")
    parser.add_argument("--out", metavar="FILE", help="also write the memo to FILE")
    parser.add_argument("--json", action="store_true",
                        help="print verdict as JSON instead of the memo")
    args = parser.parse_args(argv)

    try:
        report, mode, how = run(args.token, demo=args.demo)
    except CoinGeckoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({
            "name": report.name,
            "symbol": report.symbol,
            "address": report.address,
            "verdict": report.verdict,
            "score": report.score,
            "reasons": report.verdict_reasons,
            "mode": mode,
            "resolution": how,
        }, indent=2))
        return 0

    memo = render(report, mode)
    print(memo)
    print(f"<!-- resolution: {how} -->", file=sys.stderr)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(memo)
        print(f"memo written to {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
