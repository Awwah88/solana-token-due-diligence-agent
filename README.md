# Solana Token Due-Diligence Agent

An AI-agent-style CLI that does due diligence on any Solana token in
seconds, powered by the **CoinGecko API**. Give it a ticker or a
contract address; it resolves the token, pulls onchain market and
security data, runs a transparent red-flag checklist, and prints a
short risk memo with a verdict — **FARM / WATCH / SKIP / AVOID** —
where **every figure cites the exact CoinGecko endpoint it came
from**. No invented numbers: if the API does not provide a field,
the memo says "no data".

Built for the CoinGecko Long Tail Hackathon (Superteam Earn),
AI Agents track, December 2026.

## Why

Retail users in Indonesia (and everywhere) get pitched new Solana
tokens daily — airdrop quests, memecoins, "next 100x" calls. Checking
liquidity, holder concentration, and mint/freeze authority by hand
across three websites takes 20 minutes and still misses things. This
agent does it in one command and shows its work, so a small user can
decide whether interacting with a token is worth the risk.

## Quick start

Zero dependencies — Python 3.10+ standard library only.

```bash
git clone <this-repo>
cd coingecko-agent

# Demo mode: saved sample responses, no API key needed
python3 agent.py JUP --demo
python3 agent.py bob --demo --out memo.md
python3 agent.py JUP --demo --json

# Live mode: your CoinGecko API key
cp .env.example .env   # then put your key in .env, or export it:
export COINGECKO_API_KEY=CG-your-key-here
export COINGECKO_PLAN=analyst        # analyst | lite | pro | demo
python3 agent.py JUP
python3 agent.py DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263
```

Sample output memos are in [`samples/`](samples/):
[Jupiter (JUP) → FARM](samples/jup-memo.md) and
[bob (a 1-day-old Pump.fun token) → AVOID](samples/bob-memo.md).

Run the tests (demo mode, no key needed):

```bash
python3 tests/test_agent.py
```

## How it works

1. **Resolve** — a ticker is resolved to a Solana contract address
   via pool search, picking the exact-symbol pool with the deepest
   liquidity. Addresses are used directly.
2. **Gather** — token market data, token info (holder distribution,
   GT score, mint/freeze authority, honeypot flag), DEX pools,
   30 days of daily OHLCV for the top pool, trending Solana pools
   for market context, and same-category comparables when the token
   is listed on CoinGecko.
3. **Judge** — a rule-based checklist scores liquidity depth,
   liquidity/FDV, volume churn (wash-trading pattern), holder
   concentration and count, authority flags, GT score, verification,
   listing status, pool age, and 24h price move. The scoring is
   deliberately transparent: every check, its result, and its source
   endpoint are printed in the memo.
4. **Report** — Markdown memo (or JSON verdict with `--json`) that a
   human can read in a minute and an agent can consume downstream.

## How CoinGecko API is used

CoinGecko data is the core of the product — every number in the memo
comes from these endpoints, and the memo cites them inline:

| Endpoint | Used for |
|---|---|
| `GET /onchain/search/pools` | resolve ticker → Solana token address |
| `GET /onchain/networks/solana/tokens/{address}?include=top_pools` | price, market cap, FDV, total DEX liquidity, 24h volume |
| `GET /onchain/networks/solana/tokens/{address}/info` | holder count + distribution, GT score, mint/freeze authority, honeypot flag, categories, CoinGecko listing |
| `GET /onchain/networks/solana/tokens/{address}/pools` | top DEX pools: liquidity, volume, age, buy/sell counts, price change |
| `GET /onchain/networks/solana/pools/{pool}/ohlcv/day` | 30-day price history of the top pool |
| `GET /onchain/networks/solana/trending_pools` | market context: what is trending on Solana now |
| `GET /coins/markets?category=...` | same-category comparables for listed tokens |

Auth follows the plan: Analyst/paid plans use
`https://pro-api.coingecko.com/api/v3` with the `x-cg-pro-api-key`
header; the Demo plan uses `https://api.coingecko.com/api/v3` with
`x-cg-demo-api-key`. The key is read from the `COINGECKO_API_KEY`
environment variable only — never printed, never committed.

**Demo mode** (`--demo`) serves saved sample responses from
`fixtures/` so judges can run the full pipeline without a key. The
fixtures were captured on 2026-12-11 from the GeckoTerminal public
API — CoinGecko's onchain data layer, same response schema as the
CoinGecko onchain endpoints. See `fixtures/CAPTURED.md`. Live mode
always calls the CoinGecko API.

## How Solana is used

The agent is Solana-native: every onchain query is scoped to the
`solana` network, tokens are identified by their Solana mint
address, and the analysis is built around Solana DEX structure —
bonding-curve launchpads (Pump.fun category detection), Raydium /
Meteora / Orca pools, SOL-quoted pairs, and Solana-specific security
flags (mint authority and freeze authority on the mint account).
Holder distribution and pool reserves come from Solana onchain data
indexed by CoinGecko/GeckoTerminal.

## Verdict scale

For airdrop farming / interacting with a token — not financial advice:

- **FARM** — passes diligence; established, liquid, authorities revoked
- **WATCH** — usable with caution; yellow flags listed in the memo
- **SKIP** — too thin, concentrated, or new for the reward on offer
- **AVOID** — hard red flags (honeypot, live mint/freeze authority on
  a small token, near-zero liquidity, wash-trading volume pattern)

## Project structure

```
agent.py             CLI entry point (resolve -> gather -> judge -> report)
coingecko_client.py  CoinGecko API client + demo fixture client
analysis.py          red-flag checks, scoring, verdict
memo.py              Markdown memo renderer with per-figure citations
fixtures/            saved sample API responses for demo mode
samples/             generated sample memos (JUP, bob)
tests/               demo-mode tests, no key needed
```

## Screenshots

Established token — JUP passes diligence (FARM, score 103):

![JUP memo](docs/screenshot-jup.png)

One-day-old Pump.fun token — bob fails diligence (AVOID, score −5):

![bob memo](docs/screenshot-bob.png)

Sample memos: [samples/jup-memo.md](samples/jup-memo.md) ·
[samples/bob-memo.md](samples/bob-memo.md)

## Attribution

Market data by [CoinGecko](https://www.coingecko.com). This project
is not affiliated with CoinGecko or Superteam. Verdicts are an
automated checklist over API data, not financial advice — always
re-run against live data and do your own research before interacting
with any token.

## License

MIT
