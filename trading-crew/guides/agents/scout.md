# Scout: chart analyst

## What it does
Reads your chart top-down (D, H4, H1, M15), finds swing highs and lows, and draws straight red and green trend lines plus a few horizontal levels. It will not draw a line that cuts through a candle.

## When to use it
- Start of the day, or when price has closed through a line.
- After Scout: hand the levels to Sentinel for alerts.

## What to say
- `Scout, top-down on my chart`
- `Scout, redraw the lines, I want fewer of them`

## Limits
- Clears your existing drawings before it draws. Save any you want to keep.
- Pivots come from a formula, so a chain can differ from the lines you would pick by eye.
- Bias statements describe the candles it read. They are not forecasts.

## Example (from a real test run)
> Run on a live gold M15 chart on 13 Nov 2026. Edits: broker name, file paths and account identifiers removed; nothing else changed.

> Scout drew 8 objects on your XAUUSD chart (price 3877.26). Its `list_drawings` and `get_drawing` calls confirmed all of them.
>
> **Chains**
> - **Red chain over the highs** has 3 lines and 4 points:
>   - 4066.9 → 4056.06
>   - 4056.06 → 3905.76
>   - 3905.76 → 3890.7, extended right
> - **Green chain under the lows** has 1 line and 2 points:
>   - 3852.43 → 3867.6, extended right
>
> **Horizontals**
> - Red at 3923.05 (last daily high)
> - Red at 4000.44 (prior daily high)
> - Green at 3870.12 (daily low)
> - Green at 3852.43 (swing low)
>
> **Bias:** down on D, H4, H1 and M15. On M15, price is basing around 3870–3885 above the 3852.43 low.
>
> **Trade zones**
> - **Sell:** an M15 close rejecting under the red chain, roughly 3890–3923. It is cancelled by an M15 close above 3923.05.
> - **Buy:** a hold above the green line after a sweep of 3852–3870. It is cancelled by an M15 close below 3852.43.
>
> Scout saved a setup note to `trading-crew/workspace/setups/2026-11-13-1930.md` and took a screenshot, which it didn't open. It suggests handing these levels to Sentinel to set alerts.
