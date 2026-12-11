# Demo video script (≤3 minutes) — Solana Token Due-Diligence Agent

Cara rekam (buat Agus): rekam layar HP/PC, tampilkan terminal, baca naskah Inggris di bawah pelan-pelan. Tidak harus sempurna. Total target 2:30.

## 0:00–0:25 — Problem
Tampilkan: judul proyek / README.
Baca: "Every day, hundreds of new tokens launch on Solana. Most retail users cannot tell a real project from a rug pull in the first five minutes. I built an agent that does that first check for you, using CoinGecko data."

## 0:25–1:10 — Established token (JUP)
Jalankan: `python3 agent.py JUP --demo` (atau live tanpa --demo kalau key terpasang).
Baca: "Give it a ticker. It resolves the token on Solana, then pulls price, liquidity, holders, and security flags from CoinGecko's onchain endpoints. Jupiter: 824 thousand holders, mint and freeze authority revoked, GT score 89.6. Verdict: FARM, score 103. Every figure cites the endpoint it came from — nothing is invented."

## 1:10–1:55 — Risky token (bob)
Jalankan: `python3 agent.py bob --demo`.
Baca: "Now a one-day-old Pump.fun token that was trending. Liquidity is only 14 thousand dollars, volume is 209 times the liquidity, price up 307 percent in a day. The agent flags the wash pattern and the brand-new pool. Verdict: AVOID, score minus 5."

## 1:55–2:30 — How it works + close
Tampilkan: bagian README "How CoinGecko API is used" dan "How Solana is used".
Baca: "Under the hood: CoinGecko onchain search, token info, pools, and OHLCV endpoints on the Solana network, plus category comparables. It runs with zero dependencies, has a demo mode with saved real responses, and never fabricates a number — missing data is reported as no data. Thank you."

## Checklist sebelum upload
- [ ] Video ≤3:00, suara jelas
- [ ] Tidak ada API key terlihat di layar
- [ ] Upload (YouTube unlisted / Loom), link siap buat submission Superteam
