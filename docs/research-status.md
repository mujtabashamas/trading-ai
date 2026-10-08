# First strategy research pass

**Status: exploratory only. No strategy is approved for live use.** The results below are a first chronological split of the current candidate rules; there was no parameter tuning. Cost scenarios are basis-point stress inputs, not broker fee quotes. The app uses `GC=F` for Gold research, not the user's eventual XAUUSD CFD.

## Method

- Data window: Binance USDⓈ-M ZECUSDT from 2024-01-01 to 2026-09-23; Yahoo Finance GC=F Gold from 2024-09-26 for 1h/4h and 2026-07-26 for 15m.
- Split: first 70% chronological candles for training description; final 30% reserved as a holdout, with a 96-bar embargo after the boundary so positions cannot carry across from training. No parameters were tuned on either split.
- Signal at completed bar close; entry at next bar open. Gold's session filter uses candle close time, when the setup becomes known. Gold 4h candles aggregate only four consecutive hourly bars, dropping partial blocks around exchange closures. A same-bar stop/target collision resolves to the stop. Stops and targets come from the strategy's ATR rules.
- Position risk set to 1% of equity at the initial stop. Price gaps can exceed that risk. Costs are subtracted as user-specified round-trip basis points of notional.
- The engine does not model margin/liquidation, broker contract multipliers, partial fills, Gold CFD swap, ZEC funding, exact spreads, or market impact. Results do not establish future performance.

## Holdout snapshots

| Instrument / timeframe | Holdout trades | Win rate | Expectancy at 0 bps | Expectancy at 5 bps | Read |
|---|---:|---:|---:|---:|---|
| ZEC 5m + 1h filter | 364 | 37.9% | +0.127R | +0.077R | Holdout stayed positive in this cost scenario, but training was only +0.034R before costs and −0.023R at 5 bps; zero-cost training drawdown was 45.43% at 1% risk/trade. Training expectancy shifted from −0.114R (2024) to +0.202R (2025). |
| ZEC 15m + 4h filter | 140 | 46.4% | +0.333R | +0.304R | Holdout was positive; training was negative at −0.130R (−0.157R at 5 bps). Treat the reversal as a regime-dependence warning. |
| ZEC 1h | 189 | 40.2% | +0.184R | +0.168R | Holdout was positive, but the training split was nearly flat at +0.009R and had profit factor below 1. Results depend strongly on market regime. |
| Gold 15m | 18 | 33.3% | −0.005R | −0.176R | Training: 43 trades, +0.153R before costs and −0.016R at 5 bps. Too few holdout trades; Yahoo intraday coverage is about 60 days. |
| Gold 1h | 53 | 39.6% | +0.203R | +0.131R | Training: 163 trades, +0.033R before costs and −0.087R at 5 bps. Holdout is only the later 2026 period. |
| Gold 4h | 12 | 25.0% | −0.256R | −0.290R | Training: 30 trades, +0.078R before costs and +0.036R at 5 bps. Complete-bar resampling and the split embargo leave a small, negative holdout. |

`R` is one initial stop-distance of risk. The 5 bps scenario is a sensitivity input, not a claim about Binance or any CFD broker. Compounded account returns are intentionally omitted from this comparison because the basis-point cost and contract sizing assumptions are not broker calibrated.

### Calendar-year context

- ZEC 5m training: 398 trades in 2024 at −0.114R, then 353 trades in 2025 at +0.202R. Holdout: 37 trades in late 2025 at +0.274R and 327 in 2026 at +0.110R.
- ZEC 15m training expectancy was negative in both 2024 (−0.225R) and 2025 (−0.050R); the 140-trade holdout was concentrated in 2026 (+0.307R).
- ZEC 1h training was +0.047R in 2024 and −0.025R in 2025; its +0.184R holdout mostly represents 2026.
- Gold holdouts fall within the later 2026 data window. They are not independent multi-year validation. Gold 4h now has 2,469 complete UTC-aligned bars after partial hourly blocks were removed.

The yearly split reinforces that attractive holdout expectancy can reflect the market period. The rolling quarterly walk-forward results below add multiple test periods, but still provide only seven ZEC and four Gold folds.

## Exit-distance sensitivity (1h)

A predeclared 3×3 grid varied stop distance to 75%, 100%, and 125% of the current strategy's baseline, and target distance to 80%, 100%, and 120%. Entry rules were held fixed. All metrics below include a 5 bps illustrative round-trip cost; this is exit-risk sensitivity only, not entry-parameter testing.

| Instrument | Train expectancy range | Holdout expectancy range | Read |
|---|---:|---:|---|
| ZEC 1h | −0.026R to +0.037R | +0.068R to +0.184R | All nine holdout variants were positive; training remains close to breakeven, so a stable edge is not established. |
| Gold 1h GC=F | −0.087R to +1.016R | +0.010R to +0.178R | Training changes sharply with small exit adjustments while holdout gains remain modest. This is strong sensitivity/overfit risk. |

The 70/30 holdout has now been viewed across both timeframe and exit-distance comparisons. The fixed-rule rolling results below have also been inspected. Do not tune rules against either report; further changes require future data or another protocol defined before its test results are examined. Machine-readable grids are in the ignored `backtest-results/sensitivity/` folder on this machine.

## Rolling walk-forward (1h)

I also ran a fixed-rule rolling study. Each fold trains on the preceding 365 days and tests on the next calendar quarter; folds do not overlap in test time. A 96-bar embargo separates the split. Entry rules and baseline exits were not retuned in any fold. The 1h timeframe provides the only reasonably comparable current history for both products, but these samples remain shorter than ideal.

At 5 bps, ZEC had 399 test trades across 7 folds, approximately +0.056R per trade weighted across folds, and 4/7 positive folds. At 10 bps the pooled expectancy was approximately +0.040R, still only 4/7 positive. Gold had 91 test trades across 4 folds, approximately +0.001R at 5 bps with 2/4 positive folds; at 10 bps it was approximately −0.115R with 1/4 positive. Pooled figures are weighted from fold summaries rounded to 0.001R.

| Product | Test period | Training expectancy @5 bps | Test trades | Test expectancy @5 bps | Test expectancy @10 bps |
|---|---|---:|---:|---:|---:|
| ZECUSDT | 2024-12-31–2025-03-30 | +0.036R | 60 | +0.080R | +0.063R |
| ZECUSDT | 2025-03-31–2025-06-29 | +0.028R | 54 | −0.235R | −0.252R |
| ZECUSDT | 2025-06-30–2025-09-29 | +0.030R | 61 | −0.013R | −0.032R |
| ZECUSDT | 2025-09-30–2025-12-29 | +0.037R | 61 | −0.095R | −0.104R |
| ZECUSDT | 2025-12-30–2026-03-29 | −0.031R | 54 | +0.430R | +0.415R |
| ZECUSDT | 2026-03-30–2026-06-29 | +0.049R | 54 | +0.192R | +0.178R |
| ZECUSDT | 2026-06-30–2026-09-23 | +0.133R | 55 | +0.056R | +0.037R |
| Gold GC=F | 2025-09-26–2025-12-26 | −0.077R | 27 | −0.134R | −0.357R |
| Gold GC=F | 2025-12-26–2026-03-26 | −0.096R | 21 | +0.337R | +0.279R |
| Gold GC=F | 2026-03-26–2026-06-26 | −0.002R | 22 | +0.062R | −0.010R |
| Gold GC=F | 2026-06-26–2026-09-23 | +0.004R | 21 | −0.225R | −0.307R |

Neither strategy passes a robustness gate: ZEC changes sign materially by quarter, and Gold is near flat when pooled at 5 bps and degrades at 10 bps. Quarterly samples are not statistically independent, Gold remains a futures proxy, and actual trading costs may exceed these scenarios. The same training windows overlap by design; the test windows do not. No live use is justified.

Machine-readable fold results are in ignored `backtest-results/walk-forward/`; reproduce them with `bots/gold-zec/walk_forward.py`.

## Decision and next research steps

- Keep all three strategy modules labeled as hypotheses; do not route them to any broker.
- ZEC trend performance changes with regime and timeframe. Continue with separate breakout/trend/range attribution and test more independent market periods before changing thresholds.
- Gold's 1h holdout is positive under the illustrative 5 bps cost, but its training period is negative under that cost. The 15m holdout is weak and 4h is negative. Avoid treating one later market period as validation; gather more comparable data and evaluate proxy-vs-CFD divergence before revising its rules.
- Use `bots/gold-zec/data/history.py` and `bots/gold-zec/backtest.py` to preserve chronological windows and record actual product costs when available.
- Connect TradingView broker data later, then compare symbol, feed timestamps, spread, and contract multiplier before treating Gold research as XAUUSD research.
