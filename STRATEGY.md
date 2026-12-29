# Strategy — Vinonimous Momentum

## Benchmark dissection (live board, 29 Dec 2026 ~11:53 WIB, ~14h into race)
Rank key MPPM(gamma=10) over 8 UTC-day splits; values are inflated while
the first split is partial and shrink as splits fill.

| rank | handle | value | raw profit | fills | pattern |
|---|---|---|---|---|---|
| 1 | keen-orca-36-4310 | 21.5 | +$12,736 | 61 | one perp/day at 4x equity, banked at +8% |
| 4 | agus-meledak | 15.8 | +$9,044 | 361 | ZEC-only perp current rider, patient limit adds, reversal flips, fat-lock only |
| 5 | sandiewaloeia | 12.9 | +$7,356 | 55 | 5x dip-rider perp basket |
| 6 | butterfly | 12.3 | +$7,004 | 11 | ZEC conviction, few fills |
| 7 | puxu | 11.0 | +$6,917 | 40 | one trend perp/day 4x, +10%/-2.4% day bracket, daily reset |

Pattern: every benchmark is concentrated perp leverage 4-5x gross, mostly
ZEC (strongest 24h trend, +4.8% at entry time), with a daily bank/stop
bracket. Spot or diversified low-gross books sit far below. The gap to
close is raw daily return at comparable variance, not fill count.

## This bot
- Universe: the 10 Hyperliquid perps on predicted.gg (ZEC, BTC, ETH, SOL,
  HYPE, XRP, DOGE, AAVE, NEAR, UNI), crypto fills only.
- Signal: vol-adjusted momentum, 0.5*(ret6h/(vol*sqrt6)) +
  0.5*(ret24h/(vol*sqrt24)) from Hyperliquid 1h candles. At build time
  ZEC scored highest, BTC second — matching the benchmark concentration
  without hard-coding one coin for the whole week.
- Book: top-2 positive trends long (or bottom-2 short if the whole board
  is negative), weights proportional to score^2, single-name cap 3.2x,
  combined gross target 4.2x equity — inside the benchmark 4-5x band,
  split across two names to cut single-coin variance that gamma=10
  punishes.
- Daily guards (split protection): flatten + halt for the UTC day at
  -2.8% day equity; halve gross after +7% banked in a day (benchmark
  banks at +8-10%); wind gross linearly to flat in the last 2h.
- Execution: market orders tagged mf1.<commit8>.<n>, opening tranches
  capped at 24% equity (venue cap 25%), one tranche per symbol per 65s
  cycle (volume-cap window), rebalance only past 3% equity delta.

## Risk honesty
Entering ~14h late means the first split is near-zero against leaders who
banked +7-13% in it; beating the rank 4-6 benchmark needs the remaining
splits to run at benchmark pace or better, which 4.2x gross on the
strongest trends is designed for but cannot guarantee. A -2.8% day stop
bounds a bad split; liquidation (floor score) would need a ~24% adverse
move against a 4.2x book before guards react.
