# Fixture capture notes

These JSON files are saved sample API responses used by `--demo`
mode so the agent can be run end to end without an API key.

- **Captured:** 2026-12-11 ~09:36 UTC
- **Source:** GeckoTerminal public API (`api.geckoterminal.com/api/v2`),
  CoinGecko's onchain data layer. Its response schema matches the
  CoinGecko onchain endpoints (`/onchain/networks/solana/...`) that
  live mode calls with an API key.
- **Tokens:** Jupiter (JUP,
  `JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN`) as the established
  example, and bob (`A3H3i6NApqJhuW17dXV6jdfKcJPmrRdz9dyAufWBXqnD`),
  a 1-day-old Pump.fun token that was trending at capture time, as
  the high-risk example.
- Files map 1:1 to endpoints: `*_token.json` (token + top pools),
  `*_info.json` (token info), `*_pools.json` (token pools),
  `search_jup.json` (pool search), `solana_trending_pools.json`
  (trending pools), `jup_ohlcv_day.json` (daily OHLCV, JUP top pool).

Values are a snapshot from capture time and will go stale; live mode
always fetches fresh data from the CoinGecko API.
