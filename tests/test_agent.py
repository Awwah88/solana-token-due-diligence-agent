"""Tests for the Solana Token Due-Diligence Agent (demo mode, no key).

Run:  python3 -m pytest tests/ -q     (or: python3 tests/test_agent.py)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import run
from analysis import analyse
from coingecko_client import CoinGeckoClient, CoinGeckoError, FixtureClient


def test_demo_jup_is_farm():
    report, mode, _ = run("JUP", demo=True)
    assert report.symbol == "JUP"
    assert report.verdict == "FARM", report.verdict_reasons
    assert "demo" in mode


def test_demo_bob_is_skip_or_avoid():
    report, _, _ = run("bob", demo=True)
    assert report.verdict in ("SKIP", "AVOID"), report.verdict_reasons


def test_demo_by_address():
    report, _, how = run("JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", demo=True)
    assert report.symbol == "JUP"
    assert "address" in how


def test_demo_unknown_token_errors():
    try:
        run("NOTAREALTOKEN", demo=True)
    except CoinGeckoError:
        return
    raise AssertionError("expected CoinGeckoError")


def test_live_without_key_errors_cleanly():
    client = CoinGeckoClient(api_key="", plan="analyst")
    assert client.base_url == "https://pro-api.coingecko.com/api/v3"
    try:
        client.token("JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN")
    except CoinGeckoError as exc:
        assert "COINGECKO_API_KEY" in str(exc)
        return
    raise AssertionError("expected CoinGeckoError")


def test_auth_headers_by_plan():
    analyst = CoinGeckoClient(api_key="x", plan="analyst")
    demo = CoinGeckoClient(api_key="x", plan="demo")
    assert analyst._header == "x-cg-pro-api-key"
    assert demo._header == "x-cg-demo-api-key"
    assert demo.base_url == "https://api.coingecko.com/api/v3"


def test_honeypot_is_avoid():
    client = FixtureClient()
    addr = "A3H3i6NApqJhuW17dXV6jdfKcJPmrRdz9dyAufWBXqnD"
    info = client.token_info(addr)
    info["data"]["attributes"]["is_honeypot"] = "yes"
    report = analyse(client.token(addr), info, client.token_pools(addr))
    assert report.verdict == "AVOID"


def test_every_fact_has_source():
    report, _, _ = run("JUP", demo=True)
    assert report.facts and all(src.startswith("GET /") for _, _, src in report.facts)
    assert all(c.source.startswith("GET /") for c in report.checks)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"{len(tests)} tests passed")
