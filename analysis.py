"""Due-diligence analysis: facts, red-flag checks, and a verdict.

Every figure in the output carries the endpoint it came from. If the
API does not provide a field, the check is reported as "no data"
instead of guessing.

Verdict scale (for airdrop farming / interacting with a token, not
financial advice):
  FARM  - passes diligence; established, liquid, authorities revoked
  WATCH - usable with caution; some yellow flags
  SKIP  - too thin / too concentrated / too new for the reward on offer
  AVOID - hard red flags (honeypot, live mint/freeze authority on a
          small token, near-zero liquidity)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _f(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class Check:
    name: str
    status: str  # PASS / WARN / FAIL / NO DATA
    detail: str
    source: str


@dataclass
class Report:
    name: str
    symbol: str
    address: str
    facts: list[tuple[str, str, str]] = field(default_factory=list)  # label, value, source
    checks: list[Check] = field(default_factory=list)
    pools: list[dict] = field(default_factory=list)
    trending_context: list[dict] = field(default_factory=list)
    comparables: list[dict] = field(default_factory=list)
    score: int = 0
    verdict: str = "SKIP"
    verdict_reasons: list[str] = field(default_factory=list)


def _fmt_usd(v: float | None) -> str:
    if v is None:
        return "no data"
    if abs(v) >= 1_000_000_000:
        return f"${v / 1e9:,.2f}B"
    if abs(v) >= 1_000_000:
        return f"${v / 1e6:,.2f}M"
    if abs(v) >= 1_000:
        return f"${v / 1e3:,.1f}K"
    return f"${v:,.2f}"


def analyse(token_resp: dict, info_resp: dict, pools_resp: dict,
            ohlcv_resp: dict | None = None,
            trending_resp: dict | None = None,
            comparables: list | None = None) -> Report:
    tok = token_resp.get("data", {}).get("attributes", {})
    info = info_resp.get("data", {}).get("attributes", {})
    pools = [p.get("attributes", {}) for p in pools_resp.get("data", [])]
    pools.sort(key=lambda p: _f(p.get("reserve_in_usd")) or 0, reverse=True)

    report = Report(
        name=tok.get("name") or info.get("name") or "unknown",
        symbol=tok.get("symbol") or info.get("symbol") or "?",
        address=tok.get("address") or info.get("address") or "",
        pools=pools[:5],
    )

    price = _f(tok.get("price_usd"))
    fdv = _f(tok.get("fdv_usd"))
    mcap = _f(tok.get("market_cap_usd"))
    liquidity = _f(tok.get("total_reserve_in_usd"))
    volume24 = _f((tok.get("volume_usd") or {}).get("h24"))
    holders = info.get("holders") or {}
    holder_count = holders.get("count")
    dist = holders.get("distribution_percentage") or {}
    top10 = _f(dist.get("top_10"))
    gt_score = _f(info.get("gt_score"))

    src_token = "GET /onchain/networks/solana/tokens/{address}"
    src_info = "GET /onchain/networks/solana/tokens/{address}/info"

    report.facts = [
        ("Price", f"${price:,.6f}" if price is not None else "no data", src_token),
        ("Market cap", _fmt_usd(mcap), src_token),
        ("FDV", _fmt_usd(fdv), src_token),
        ("Total DEX liquidity (all pools)", _fmt_usd(liquidity), src_token),
        ("24h DEX volume", _fmt_usd(volume24), src_token),
        ("Holders", f"{holder_count:,}" if holder_count else "no data", src_info),
        ("Top 10 holders share",
         f"{top10:.1f}%" if top10 is not None else "no data", src_info),
        ("GT score", f"{gt_score:.1f}/100" if gt_score is not None else "no data", src_info),
        ("CoinGecko listed",
         f"yes ({info.get('coingecko_coin_id')})" if info.get("coingecko_coin_id")
         else "no", src_info),
        ("Categories", ", ".join(info.get("categories") or []) or "none", src_info),
    ]

    checks: list[Check] = []
    score = 0

    def add(name, status, detail, source, points):
        nonlocal score
        checks.append(Check(name, status, detail, source))
        score += points

    # --- authority / honeypot hard flags ------------------------------
    mint = (info.get("mint_authority") or "unknown").lower()
    freeze = (info.get("freeze_authority") or "unknown").lower()
    honeypot = (info.get("is_honeypot") or "unknown").lower()
    if honeypot == "yes":
        add("Honeypot", "FAIL", "API flags this token as a honeypot", src_info, -100)
    elif honeypot == "no":
        add("Honeypot", "PASS", "not flagged as honeypot", src_info, 5)
    else:
        add("Honeypot", "NO DATA", "API reports honeypot status as unknown", src_info, 0)

    for label, value in (("Mint authority", mint), ("Freeze authority", freeze)):
        if value == "no":
            add(label, "PASS", "revoked (cannot mint/freeze)", src_info, 10)
        elif value == "yes":
            add(label, "FAIL", "still active — supply/balances can be changed by the authority",
                src_info, -25)
        else:
            add(label, "NO DATA", f"API value: {value}", src_info, 0)

    # --- liquidity ------------------------------------------------------
    if liquidity is None:
        add("Liquidity", "NO DATA", "total_reserve_in_usd missing", src_token, 0)
    elif liquidity >= 1_000_000:
        add("Liquidity", "PASS", f"{_fmt_usd(liquidity)} across pools", src_token, 20)
    elif liquidity >= 100_000:
        add("Liquidity", "PASS", f"{_fmt_usd(liquidity)} across pools", src_token, 12)
    elif liquidity >= 25_000:
        add("Liquidity", "WARN", f"thin: {_fmt_usd(liquidity)} across pools", src_token, 2)
    else:
        add("Liquidity", "FAIL", f"very thin: {_fmt_usd(liquidity)} across pools", src_token, -20)

    if fdv and liquidity:
        ratio = liquidity / fdv
        if ratio >= 0.05:
            add("Liquidity / FDV", "PASS", f"{ratio:.1%} of FDV is in DEX liquidity", src_token, 10)
        elif ratio >= 0.01:
            add("Liquidity / FDV", "WARN", f"only {ratio:.1%} of FDV is in DEX liquidity", src_token, 0)
        elif liquidity >= 100_000:
            # Large listed tokens trade mostly on CEXs; a small DEX/FDV
            # ratio alone is not a red flag there.
            add("Liquidity / FDV", "WARN",
                f"{ratio:.2%} of FDV in DEX liquidity (large token; most volume may be on CEXs)",
                src_token, 0)
        else:
            add("Liquidity / FDV", "FAIL", f"only {ratio:.2%} of FDV is in DEX liquidity — exit would crash price",
                src_token, -15)

    if volume24 and liquidity:
        churn = volume24 / liquidity
        if churn >= 50:
            add("Volume churn", "FAIL",
                f"24h volume is {churn:.0f}x total liquidity — wash-trading pattern",
                src_token, -15)
        elif churn >= 10:
            add("Volume churn", "WARN",
                f"24h volume is {churn:.0f}x total liquidity — unusually hot",
                src_token, -5)
        else:
            add("Volume churn", "PASS",
                f"24h volume is {churn:.1f}x total liquidity", src_token, 5)

    # --- holder concentration ------------------------------------------
    if top10 is None:
        add("Holder concentration", "NO DATA", "holder distribution missing", src_info, 0)
    elif top10 <= 40:
        add("Holder concentration", "PASS", f"top 10 hold {top10:.1f}%", src_info, 15)
    elif top10 <= 65:
        add("Holder concentration", "WARN", f"top 10 hold {top10:.1f}%", src_info, 3)
    else:
        add("Holder concentration", "FAIL", f"top 10 hold {top10:.1f}% — a few wallets control supply",
            src_info, -15)

    if holder_count:
        if holder_count >= 50_000:
            add("Holder count", "PASS", f"{holder_count:,} holders", src_info, 10)
        elif holder_count >= 5_000:
            add("Holder count", "PASS", f"{holder_count:,} holders", src_info, 5)
        elif holder_count >= 500:
            add("Holder count", "WARN", f"only {holder_count:,} holders", src_info, 0)
        else:
            add("Holder count", "FAIL", f"only {holder_count:,} holders", src_info, -10)

    # --- GT score / verification ---------------------------------------
    if gt_score is not None:
        if gt_score >= 80:
            add("GT score", "PASS", f"{gt_score:.1f}/100", src_info, 15)
        elif gt_score >= 60:
            add("GT score", "WARN", f"{gt_score:.1f}/100", src_info, 5)
        else:
            add("GT score", "FAIL", f"{gt_score:.1f}/100", src_info, -10)
    if info.get("gt_verified"):
        add("GT verified", "PASS", "metadata verified on GeckoTerminal", src_info, 5)
    else:
        add("GT verified", "WARN", "metadata not verified", src_info, 0)
    if info.get("coingecko_coin_id"):
        add("CoinGecko listing", "PASS", f"listed as {info['coingecko_coin_id']}", src_info, 10)
    else:
        add("CoinGecko listing", "WARN", "not listed on CoinGecko (onchain-indexed only)", src_info, 0)

    # --- pool age / activity --------------------------------------------
    if pools:
        oldest = min((p.get("pool_created_at") or "9999") for p in pools)
        try:
            created = datetime.fromisoformat(oldest.replace("Z", "+00:00"))
            age_days = (datetime.now(timezone.utc) - created).days
            if age_days >= 180:
                add("Oldest top pool age", "PASS", f"{age_days} days ({oldest[:10]})",
                    "GET /onchain/networks/solana/tokens/{address}/pools", 10)
            elif age_days >= 30:
                add("Oldest top pool age", "WARN", f"{age_days} days ({oldest[:10]})",
                    "GET /onchain/networks/solana/tokens/{address}/pools", 3)
            else:
                add("Oldest top pool age", "FAIL", f"only {age_days} days ({oldest[:10]}) — brand new",
                    "GET /onchain/networks/solana/tokens/{address}/pools", -10)
        except ValueError:
            add("Oldest top pool age", "NO DATA", f"unparseable date {oldest}",
                "GET /onchain/networks/solana/tokens/{address}/pools", 0)

        top = pools[0]
        tx24 = (top.get("transactions") or {}).get("h24") or {}
        buys, sells = tx24.get("buys"), tx24.get("sells")
        if buys is not None and sells:
            add("Top pool 24h buys/sells", "PASS" if buys >= sells else "WARN",
                f"{buys} buys / {sells} sells on {top.get('name')}",
                "GET /onchain/networks/solana/tokens/{address}/pools", 0)
        chg = _f((top.get("price_change_percentage") or {}).get("h24"))
        if chg is not None:
            status = "PASS" if abs(chg) <= 20 else ("WARN" if abs(chg) <= 50 else "FAIL")
            add("Top pool 24h price change", status, f"{chg:+.1f}%",
                "GET /onchain/networks/solana/tokens/{address}/pools",
                5 if status == "PASS" else (-10 if status == "FAIL" else 0))

    # --- price history ---------------------------------------------------
    if ohlcv_resp:
        candles = (ohlcv_resp.get("data", {}).get("attributes", {})
                   .get("ohlcv_list") or [])
        if len(candles) >= 2:
            closes = [c[4] for c in candles if len(c) >= 5]
            if closes and closes[0]:
                change = (closes[-1] / closes[0] - 1) * 100
                report.facts.append((
                    f"Price change, last {len(closes)} daily candles (top pool)",
                    f"{change:+.1f}%",
                    "GET /onchain/networks/solana/pools/{pool}/ohlcv/day",
                ))

    # --- market context --------------------------------------------------
    if trending_resp:
        for p in trending_resp.get("data", [])[:5]:
            a = p.get("attributes", {})
            report.trending_context.append({
                "name": a.get("name"),
                "reserve_in_usd": _f(a.get("reserve_in_usd")),
                "fdv_usd": _f(a.get("fdv_usd")),
            })
    if comparables:
        for c in comparables[:5]:
            report.comparables.append({
                "name": c.get("name"),
                "symbol": (c.get("symbol") or "").upper(),
                "market_cap": c.get("market_cap"),
                "total_volume": c.get("total_volume"),
            })

    report.checks = checks
    report.score = score

    hard_fail = any(c.status == "FAIL" and c.name in
                    ("Honeypot", "Mint authority", "Freeze authority") for c in checks)
    if hard_fail and score < 40:
        report.verdict = "AVOID"
    elif score >= 80:
        report.verdict = "FARM"
    elif score >= 45:
        report.verdict = "WATCH"
    elif score >= 10:
        report.verdict = "SKIP"
    else:
        report.verdict = "AVOID"

    report.verdict_reasons = [
        f"{c.name}: {c.detail}" for c in checks if c.status in ("FAIL", "WARN")
    ][:5] or ["all checks passed"]
    return report
