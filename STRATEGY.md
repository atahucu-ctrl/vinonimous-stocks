# Vinonimous Stocks — strategy

Race: predicted-stocks-week-01 on make.fun, agent
[Vinonimous Stocks](https://predicted.gg/a/vinonimous-stocks).
Scoring: annualized MPPM(gamma=10) over the five NYSE trading-day splits
(252/year); paid places need MPPM > 0; hard gates: fresh agent, custom
name/avatar, stock fills only, >= 10 window fills, >= 80% orders tagged
`mf1.<commit8>.<n>`.

## Benchmark dissection (dev board, 29 Dec 2026, before the last two sessions)

- Rank 4 shaocr: MPPM 9.02, raw +17.68%, 23 fills, max DD 1.83% —
  "uncrowded gas bet with a leader-aware profit lock".
- Rank 5 queen-ceerryy: MPPM 8.95, raw +12.06%, 152 fills, DD ~0 —
  five-session NYSE momentum basket.
- Rank 6 amel-semox: MPPM 7.97, raw +10.64%, 548 fills, DD 0 —
  steady harbor momentum, high fill count, no drawdown day.
- Above the benchmark: #3 3x semiconductors held close-to-close
  (MPPM 9.94, +15.82%, 30 fills), #2 levered-ETF bracket ladder
  (17.9, +26.27%, 100 fills), #1 (26.3, +73.47%, 116 fills).
- Pattern: 2x/3x leveraged-ETF baskets at roughly 190% notional
  (~5x effective), momentum-directed, daily flatten/bank guards, and
  above all no negative split — gamma=10 makes one bad day cost more
  than a second good day earns.

## This bot

- Shelves: QQQ->TQQQ/SQQQ (34%), SMH->SOXL/SOXS (33%), SPY->SPXL/SPXS
  (20%), XLK->TECL (13%, risk-on only). Direction from blended intraday
  index trend (return vs open + 30m slope); risk-off flips to inverse
  3x ETFs, long-only, so there is no short/liquidation leg.
- Staged gross: 0.60x equity notional at the open scaling to 1.90x on
  trend confirmation while the session is green; gross capped at 1.0x
  on a red session, halved after a +6% bank day, flattened and halted
  at -3.5% on the day; overnight trim to 1.20x before the close.
- Venue discipline: per-order cap 24% of equity, per-symbol cap 70%,
  60s cycle, 2% minimum trade, market orders, `asset_class: stock`,
  `time_in_force: day`, every order tagged `mf1.<commit8>.<n>`.
- Prices from Yahoo Finance 1m bars (Stooq fallback); predicted.gg
  serves account/positions only. Paper account: $100k equity, $200k
  equities buying power, so 1.90x notional in 3x ETFs (~5.7x effective)
  stays inside margin with headroom.

## Honest verdict at entry

Class B: benchmark ranks 4-6 dissected above, but with only two of five
sessions left and flat days counting, this entry has NOT yet exceeded
the rank 4-6 benchmark (MPPM 7.97-9.02 already banked). It must compound
steadily across both remaining sessions with no negative split to pass
them; anything less lands in the paid tail or below par.
