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
- `Marshal, pre-trade check: sell 3912, stop 3921, target 3892`

## Limits
- It is advisory. It cannot block a trade.
- It is only as good as your journal: unlogged trades are invisible to it, and it flags journal rows dated in the future.
- Your limits are in the table in `trader-profile.md`. The proposed ones are on unless you switch them off there.

## Example (from a real test run)
> **After a win and a loss.** Run from a clean install with no network or chart connection, on the sample journal plus two invented trades dated that day. Edits: file paths removed, and a note about a mismatch between the conversation's date and the clock (a test artifact) removed; nothing else changed.

> **Status: CAUTION.** You have 1 loss in a row, and one more loss stops the day.
>
> - **Trades left:** 3 of 5. You've taken 2 and none are open.
> - **P/L today:** +$14.00 (a +$30 win, then a -$16 loss).
> - **Loss budget left:** $100.00.
> - **Cool-down:** none active. Your last loss was at 17:47 UTC, so the 15 minutes have passed.
> - **Lot for an 8 point stop:** **0.02 lot**. That risks $16.00 against the $20 allowed, and the 0.10 lot cap doesn't apply.
>
> **Journal gaps:** if you took any trades today that aren't in the journal, have the mentor log them first. Otherwise this state is wrong.
>
> The marshal saved the result to `trading-crew/workspace/risk-state.md` in the project folder.

> **After Mentor logged a second loss** (the next example), asking again. Edits: file paths removed, and a note about a mismatch between the conversation's date and the clock (a test artifact) removed; nothing else changed.

> **Marshal's verdict: STOP.** You've had 2 losses in a row, which is your limit.
>
> - **Trades:** 3 taken, 2 left, none open.
> - **P/L:** -3.00 USD (a +30 win, then -16 and -17 losses).
> - **Loss budget:** 97.00 USD left of 100.
> - **Cool-down:** none active.
>
> Marshal says the plan ends here, so close the journal and review the day.
>
> Marshal saved the state to `trading-crew/workspace/risk-state.md`.

> **Pre-trade check.** I typed: pre-trade check: sell at 3912, stop 3921, target 3892. Run from a clean install on the sample journal, with no network or chart connection. Edits: file paths removed, and notes about the conversation's date and a tool permission in the test setup (test artifacts) removed; nothing else changed.

> The marshal's verdict on your sell at 3912 (stop 3921, target 3892) is **GO**.
>
> - **Lot:** 0.02. The 9-point stop risks $18 against your $20 allowance. 0.03 would risk $27, which is too much.
> - **Reward to risk:** 20 points to target against 9 points of stop gives 2.22.
> - **Trades left:** 5 of 5.
> - **Loss budget:** the full $100 is left, since no P/L counted for today.
> - **Losses in a row and cool-down:** neither is active.
>
> This only checks the arithmetic and your own limits. It doesn't say whether the setup is any good.

> **A wrong-side stop.** I typed: buy at 3900, stop 3910, target 3920. Edits: file paths removed, and notes about the conversation's date and a tool permission in the test setup (test artifacts) removed; nothing else changed.

> The marshal gave no verdict on this trade. Its pre-trade script rejected the prices: for a buy, the stop must be below the entry, and yours (3910) is above 3900. It didn't compute a lot size or dollars at risk.
>
> **Which fix is it?**
> - **Buy:** entry 3900, stop below (e.g. 3890), target 3920.
> - **Sell:** entry 3900, stop 3910, target below (e.g. 3880).
>
> Send me the corrected numbers and I'll re-run the check.
>
> **Day state is GO, with no reasons:**
> - **Trades:** 5 of 5 left.
> - **P/L:** 0 today.
> - **Losses in a row:** 0 of 2.
> - **Loss budget:** $100 left.
> - **Cool-down:** none.
>
> **Lot sizing:** At your $20 risk per trade, a 10-point stop would come out at about 0.02 lot, under the 0.10 cap. The script will give the exact figure once the prices are fixed.
