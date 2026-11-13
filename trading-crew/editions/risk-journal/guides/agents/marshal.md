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
> **Before the second loss.** Run from a clean install with no network or chart connection, on the sample journal plus two invented trades dated that day (a win, then a loss). Edits: file paths and the local timezone removed; nothing else changed.

> **Verdict: CAUTION.** You have 1 loss in a row, and one more loss stops the day (the limit is 2 in a row).
>
> - **Trades:** 2 of 5 taken, 3 left, none open.
> - **P/L today:** +$14.00 (a +$30 win, then a -$16 loss).
> - **Loss budget left:** $100.00.
> - **Cool-down:** none active. Your last loss was at 17:34 UTC and the 15 minutes have passed.
> - **Lot for an 8 point stop:** 0.02 lots. That risks $16 against the $20 allowed. No lot cap applies, since the 0.10 cap isn't reached.
>
> The marshal took every limit from your trader profile. It can only check the journal, so it can't catch trades you haven't told it about. The state is saved in `trading-crew/workspace/risk-state.md`.

> **After Mentor logged a second loss** (the next example), asking again. Edits: file paths and the local timezone removed; nothing else changed.

> **Status: STOP.** You've had 2 losses in a row, and 2 is your limit.
>
> - **Trades:** 3 of 5 used, none open. The 2 remaining aren't usable while STOP is in force.
> - **P/L:** -3.00 (+30, -16, -17).
> - **Loss budget:** 97 of 100 left.
> - **Cool-down:** none active.
>
> Your last trade (sold 0.02 lots at 3946, stopped at 3954, -17) is in `journal.csv` and counted in `risk-state.md`. The marshal agent rewrote `risk-state.md`, changing the time from 19:39 to 19:42 to match the journal.
>
> **Open items for the mentor:**
> - **$1 discrepancy:** 8 points × 0.02 lots × $100 is -16, not -17. If -17 doesn't include a fee or slippage, P/L is -2.00. The state is STOP either way.
> - **Missing fields:** the row has no target, planned risk or followed-plan answer.
> - **Date mismatch:** the marshal dated everything 2026-11-13, but today is 2026-11-14. Nothing has been logged for the 14th, so the trade may belong under the 13th. Check that.
>
> The plan for the day ends here. Close the journal and review.
