# Sentinel: alert manager

## What it does
Creates, edits and deletes price alerts on your account. Every alert goes on the correct side of price, is read back after saving, and its message says what the M15 candle must do before a trade is valid. Keeps a log of every change.

## When to use it
- After Scout, to refresh alerts.
- When you open a trade, for breakeven, trail, warning and danger alerts.
- To clean up fired alerts.

## What to say
- `Sentinel, new alerts`
- `Sentinel, I opened a sell at 3912, stop 3921, target 3892`

## Limits
- Alerts fire on a touch. An alert is a prompt to look, not a signal.
- It deletes only alerts it can name, one at a time, and never clears everything.
- TradingView alert history is short, so very old fires may not appear.

## Example (from a real test run)
> Run on the same chart right after Scout, using Scout's saved note. Alert ids removed. Edits: broker name, file paths and account identifiers removed; nothing else changed.

> The sentinel agent created 2 alerts and deleted 1 stale one. It ran against Scout's note `workspace/setups/2026-11-13-1930.md` (XAUUSD M15, price 3877.29).
>
> **Created**
> | Level | Direction | Id | Purpose |
> |---|---|---|---|
> | 3890.5 | up | <alert id> | Sell zone at the red M15 down line. Sell only if an M15 candle closes back under 3888, TP 3870. An M15 close above 3924 cancels the sell. |
> | 3870 | down | <alert id> | Buy zone at the daily low and the green line. Buy only if an M15 candle sweeps under and closes back above 3872, TP 3890. An M15 close under 3852 cancels the buy. |
>
> The `create_alert` call for the 3870 alert returned a fetch error. The alert did show up in `list_alerts` with the right level and message, so the agent did not retry, to avoid a duplicate.
>
> **Deleted**
> - **<alert id> (3912, up, "Sell zone 1"):** its message put the red line at about 3912, but Scout now has it at about 3890. The new 3890.5 alert replaces it.
>
> **Mismatches**
> - **Alerts log:** it had only 5 "deleted" rows and no "created" rows for the 10 older live alerts. The agent didn't backfill them because it lacked the creation details.
> - **Fire history:** `list_fires` is empty, but the log shows last-fired times for the 5 deleted alerts (the log says its times were approximate).
> - **Levels versus messages:** none of the 10 older alerts has a level that disagrees with its message.
> - **Log write:** Bash was denied, so the agent appended the 3 new rows with Edit instead.
>
> **Your call:** the agent kept the other 9 older alerts because Scout's note doesn't say they are replaced. Six of them (3948, 3965, 3987.3, 3830, 3851.5 and 4066.9) look like extra detail beyond Scout's levels. Tell me if you want any of them removed.
