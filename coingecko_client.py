"""CoinGecko API client for the Solana Token Due-Diligence Agent.

Live mode talks to the CoinGecko API:
  - Analyst / paid plans: https://pro-api.coingecko.com/api/v3
    with header ``x-cg-pro-api-key``
  - Demo plan:            https://api.coingecko.com/api/v3
    with header ``x-cg-demo-api-key``

The key is read from the COINGECKO_API_KEY environment variable and is
never printed or written to disk by this code.

Demo mode (FixtureClient) serves saved sample responses from ./fixtures
so judges can run the agent end to end without a key. The fixtures were
captured on 2026-12-11 from the GeckoTerminal public API, which is
CoinGecko's onchain data layer and returns the same schema as the
CoinGecko onchain endpoints. See fixtures/CAPTURED.md.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

NETWORK = "solana"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


class CoinGeckoError(RuntimeError):
    """Raised when the CoinGecko API returns an error or is unreachable."""


class CoinGeckoClient:
    """Thin client over the CoinGecko onchain + coins endpoints we use."""

    def __init__(self, api_key: str | None = None, plan: str | None = None):
        self.api_key = api_key if api_key is not None else os.environ.get("COINGECKO_API_KEY", "")
        self.plan = (plan or os.environ.get("COINGECKO_PLAN", "analyst")).lower()
        if self.plan in ("analyst", "lite", "pro", "enterprise"):
            self.base_url = "https://pro-api.coingecko.com/api/v3"
            self._header = "x-cg-pro-api-key"
        else:
            self.base_url = "https://api.coingecko.com/api/v3"
            self._header = "x-cg-demo-api-key"
        self.mode = f"live ({self.plan} plan)"

    # -- transport -----------------------------------------------------
    def _get(self, path: str, params: dict | None = None) -> dict:
        if not self.api_key:
            raise CoinGeckoError(
                "COINGECKO_API_KEY is not set. Export it, or run with --demo "
                "to use the saved sample responses."
            )
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(
            url,
            headers={"accept": "application/json", self._header: self.api_key},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:300]
            raise CoinGeckoError(f"CoinGecko API HTTP {exc.code} for {path}: {body}") from exc
        except urllib.error.URLError as exc:
            raise CoinGeckoError(f"CoinGecko API unreachable for {path}: {exc.reason}") from exc

    # -- endpoints -----------------------------------------------------
    def search_pools(self, query: str) -> dict:
        """GET /onchain/search/pools — find pools by name, symbol or address."""
        return self._get("/onchain/search/pools", {"query": query, "network": NETWORK})

    def token(self, address: str) -> dict:
        """GET /onchain/networks/solana/tokens/{address}?include=top_pools"""
        return self._get(f"/onchain/networks/{NETWORK}/tokens/{address}",
                         {"include": "top_pools"})

    def token_info(self, address: str) -> dict:
        """GET /onchain/networks/solana/tokens/{address}/info

        Metadata, categories, GT score, holder distribution and the
        mint/freeze authority + honeypot flags.
        """
        return self._get(f"/onchain/networks/{NETWORK}/tokens/{address}/info")

    def token_pools(self, address: str) -> dict:
        """GET /onchain/networks/solana/tokens/{address}/pools"""
        return self._get(f"/onchain/networks/{NETWORK}/tokens/{address}/pools")

    def pool_ohlcv_day(self, pool_address: str, limit: int = 30) -> dict:
        """GET /onchain/networks/solana/pools/{pool}/ohlcv/day"""
        return self._get(
            f"/onchain/networks/{NETWORK}/pools/{pool_address}/ohlcv/day",
            {"limit": limit},
        )

    def trending_pools(self) -> dict:
        """GET /onchain/networks/solana/trending_pools"""
        return self._get(f"/onchain/networks/{NETWORK}/trending_pools")

    def category_markets(self, category_id: str, per_page: int = 10) -> dict:
        """GET /coins/markets?category=... — same-category comparables.

        Only meaningful when the token is listed on CoinGecko and has a
        category. Returns a list (not a dict) from the API.
        """
        return self._get("/coins/markets", {
            "vs_currency": "usd",
            "category": category_id,
            "order": "market_cap_desc",
            "per_page": per_page,
            "page": 1,
        })


# Demo registry: symbol/address -> fixture file prefix.
_DEMO_TOKENS = {
    "jup": "jup",
    "jupyiwryjfskupihA7hkeR8VUtAeFoSYbKedZNsDvCN".lower(): "jup",
    "bob": "bob",
    "a3h3i6napqjhuW17dXV6jdfKcJPmrRdz9dyAufWBXqnD".lower(): "bob",
}
_DEMO_ADDRESSES = {
    "jup": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
    "bob": "A3H3i6NApqJhuW17dXV6jdfKcJPmrRdz9dyAufWBXqnD",
}


class FixtureClient:
    """Same interface as CoinGeckoClient, backed by saved sample responses."""

    mode = "demo (saved sample responses, captured 2026-12-11)"

    def _load(self, name: str) -> dict:
        path = FIXTURES_DIR / name
        if not path.exists():
            raise CoinGeckoError(
                f"Demo fixture {name} not found. Demo mode only covers the "
                "sample tokens JUP and bob; use a live API key for others."
            )
        return json.loads(path.read_text(encoding="utf-8"))

    def _prefix(self, address: str) -> str:
        prefix = _DEMO_TOKENS.get(address.lower())
        if not prefix:
            raise CoinGeckoError(
                "Demo mode only covers the sample tokens JUP and bob; "
                "use a live API key for other tokens."
            )
        return prefix

    def search_pools(self, query: str) -> dict:
        if query.lower() == "jup":
            return self._load("search_jup.json")
        prefix = _DEMO_TOKENS.get(query.lower())
        if prefix:
            # Reuse the token fixture's top pools as search results.
            token = self._load(f"{prefix}_token.json")
            return {"data": token.get("included", [])}
        raise CoinGeckoError(
            "Demo mode only covers the sample tokens JUP and bob; "
            "use a live API key for other tokens."
        )

    def token(self, address: str) -> dict:
        return self._load(f"{self._prefix(address)}_token.json")

    def token_info(self, address: str) -> dict:
        return self._load(f"{self._prefix(address)}_info.json")

    def token_pools(self, address: str) -> dict:
        return self._load(f"{self._prefix(address)}_pools.json")

    def pool_ohlcv_day(self, pool_address: str, limit: int = 30) -> dict:
        # Only the JUP top pool was captured; never attach its candles
        # to a different token.
        if pool_address != "C8Gr6AUuq9hEdSYJzoEpNcdjpojPZwqG5MtQbeouNNwg":
            raise CoinGeckoError("no OHLCV fixture for this pool")
        return self._load("jup_ohlcv_day.json")

    def trending_pools(self) -> dict:
        return self._load("solana_trending_pools.json")

    def category_markets(self, category_id: str, per_page: int = 10) -> dict:
        raise CoinGeckoError("category comparables need a live API key")
