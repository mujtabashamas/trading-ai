# Marshal: day-level risk manager

## What it does
Holds your day to your own limits: trades a day, stop at profit, stop at loss, losses in a row, cool-down after a loss, risk per trade and lot cap. Says GO, CAUTION or STOP, and gives the lot size for a stop distance. Every number comes from a tested script reading your journal, not from the model.

## When to use it
- Before every trade.
- After every closed trade.
- At the start and end of the day.

## What to say
- `Marshal, where does my day stand?`
- `Marshal, lot for an 8 point stop`

## Limits
- It is advisory. It cannot block a trade.
- It is only as good as your journal: unlogged trades are invisible to it, and it flags journal rows dated in the future.
- Your limits are in the table in `trader-profile.md`. The proposed ones are on unless you switch them off there.

## Example (from a real test run)
> Run against the sample journal plus three invented trades dated that day (a win, then two losses). Edits: broker name, file paths and account identifiers removed; nothing else changed.

> **Marshal says STOP.** You've taken 2 losses in a row, which is your limit of 2.
>
> - **Trades:** 3 of 5 used. Nothing is open.
> - **P/L today:** -$3.00 (+30, -16, -17).
> - **Loss budget:** $97 of $100 left.
> - **Cool-down:** none active.
> - **Lot for an 8 point stop:** 0.02. That risks $16, against your $20 allowed.
>
> By your own rules, the day's plan ends here. Marshal suggests closing the journal and reviewing the day. All three trades are already logged.
>
> Marshal is advisory only and doesn't block trades. It also wrote the day's state to `trading-crew/workspace/risk-state.md`.
