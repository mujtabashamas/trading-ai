# Quant: measurement analyst

## What it does
Turns a claim into a number. Saves your chart's candles to a file, runs a script (session hours and ranges today), and reports with the date range, the sample size and what the result cannot show. 'No edge found' is an allowed answer.

## When to use it
- When you wonder whether a rule or a habit is supported by data.

## What to say
- `Quant, which hours move most?`

## Limits
- Descriptive, not predictive. Range is not edge.
- History depends on what TradingView loads; M15 reaches back several months.
- It will not tune settings until something looks good.

## Example (from a real test run)
> Run on the full M15 history the chart had loaded (about 4 months of gold). Edits: broker name, file paths and account identifiers removed; nothing else changed.

> The biggest moves on XAUUSD come at 12:00–15:00 UTC (17:00–20:00 local time (UTC+5 in that run)). The quant agent saved the candles with `save_candles` and ran the session stats script on them. It judged the bars to be M15 from the counts and history length but didn't check the resolution directly.
>
> The data is 10,965 bars from 2026-05-31 to 2026-11-13. Each hour has about 464–480 bars, except hour 21 (36 bars, the daily break), so ignore that one.
>
> **Top hours by average range per bar (UTC, in price points):**
>
> | UTC hour | Local hour | Avg range | Avg move |
> |---|---|---|---|
> | 13 | 18 | 13.64 | 6.96 |
> | 14 | 19 | 12.85 | 6.28 |
> | 01 | 06 | 12.05 | 6.03 |
> | 12 | 17 | 11.99 | 6.54 |
> | 15 | 20 | 9.97 | 4.84 |
> | 00 | 05 | 9.67 | 5.19 |
>
> - **Second peak:** 00:00–02:00 UTC, led by hour 01.
> - **Quietest hours:** 20:00 UTC (4.77) and 04:00 UTC (5.72).
> - **Average move vs range:** average move follows average range closely, so the same hours lead on both.
> - **Stop sizing:** the 8–10 point stops in your profile are smaller than the average range at 12:00–15:00 UTC (about 12–13.6). Check stop sizing for that window.
>
> **Limits:**
> - These are per-bar averages, so they say nothing about direction or whether any hour has an edge.
> - The sample is one period of about 4 months.
> - Medians weren't checked, so a few big news bars could be inflating the averages.
> - Month-to-month stability wasn't tested.
> - Daylight-saving shifts weren't separated out.
>
> The agent mis-sorted two rows in the lower-ranked hours of its table, but that doesn't affect the top of the ranking. The saved candles are in `trading-crew/workspace/data/chart-current.json`.
