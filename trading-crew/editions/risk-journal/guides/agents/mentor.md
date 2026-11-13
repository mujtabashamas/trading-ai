# Mentor: journal and reviewer

## What it does
Logs your trades into the journal, writes the end-of-day note against your limits, and does the weekly review of your history: win rate, average win and loss, lot size, trade after a loss, losses bigger than planned. States the sample size behind every number.

## When to use it
- After each trade (to log it).
- End of day.
- Once a week.

## What to say
- `Mentor, log my trade: sold 0.02 at 3912, stopped at 3921 for -18`
- `Mentor, weekly review`

## Limits
- It records only what you tell it or what a broker export shows.
- Small samples prove nothing. It says so.
- It cannot know about trades you do not tell it about.

## Example (from a real test run)
> **Logging a trade.** I typed: sold 0.02 at 3946, stopped at 3954 for -17, about 15 minutes ago. Same clean install and journal as above. Edits: file paths and the local timezone removed; nothing else changed.

> The mentor logged your trade, but it needs a check from you because `risk-state.md` already had a 19:39 trade.
>
> **Logged:** Sell XAUUSD 0.02 lots, entry 3946, stopped at 3954, result -17, setup bounce rejection.
> - **Date:** The row is dated 2026-11-13, not 11-14. Journal times are UTC, and your local time is 19:57 UTC on the 13th.
> - **Time:** I put 19:42 UTC, which is about 15 minutes before now. That is the exit time. Your entry time is unknown.
> - **Planned risk:** $16 (8 points × 0.02 lots × $100). Your reported -17 is $1 more, probably spread, slippage or commission. The cause is unknown and the row says so.
> - **Blank fields:** Target, alert id, Warden verdict and followed-plan are empty because I didn't have them.
>
> **Day status:** Three trades today were +30, -16 and -17, so the day is at -3. Your last two trades were both losses, which hits your 2-losses-in-a-row rule. `risk-state.md` says STOP, so no more trades today under your own rules.
>
> **Pattern:** All three were bounce rejection sells. Two of them, at 3950 and 3946, were near the same level.
>
> **Please check:** `risk-state.md` shows this trade at 19:39, and the journal row says 19:42. If you tell me your real entry and exit times, I'll have the row corrected.
>
> The file is `trading-crew/workspace/journal.csv`. Bash was denied, so the row was added with the file editor. The agent did not write a daily note or a weekly review.

> **Weekly review** on the same journal (invented trades). Edits: file paths and the local timezone removed; nothing else changed.

> **Weekly review, 2026-11-14**
>
> The mentor agent reviewed `trading-crew/workspace/journal.csv`, which has 15 closed trades. The counts are small, so treat everything below as a pointer, not a finding.
>
> **This week (Nov 9 to 13)**
> - Only Nov 13 has trades. There were 3 Sells with a net of -3.00 (1 win, 2 losses).
> - The journal has no entries for Nov 6 to 12. If you traded those days, they are unlogged.
> - Nov 13 ran +30, -16, -17. The second loss in a row triggered the stop-the-day rule, and `risk-state.md` shows STOP. You took no trade after it.
> - Nov 13 has some data problems:
>   - The first two trades have identical entry, stop and target (3950 / 3958 / 3934). Please check they are two real trades and not a duplicate.
>   - The third trade (19:39) has an approximate time, no target, no planned risk and no followed-plan value.
>   - Its -17 result is $1 off the -16 you would expect from 8 points × 0.02 lots, and the gap is unexplained.
>
> **All logged trades (Nov 2 to 13)**
> - Net is +73.00 over 15 trades: 7 wins and 8 losses, a 46.7% win rate.
> - The average win is +30.86 and the average loss is -17.88. The break-even win rate at that size is 36.7%.
> - The five trading days came to +44, -2, -6, +40 and -3, with 3 trades each.
> - 0.02 lots made +97 over 14 trades. The one 0.03 trade lost 24.
> - The next trade after a loss averaged +2.71, and after a win +3.14. I see no sign of tilt.
>
> **Rule adherence**
> - No day went past 3 trades (limit 5), and none came near +200 or -100. The worst day was -6.
> - The 0.10 lot cap was never exceeded.
> - Every gap between trades is longer than 15 minutes.
> - Every trade used an 8-point stop, inside your 8 to 10 point plan.
> - The agent did not check the Nov 4 sequence (loss, loss, win) against the 2-losses-in-a-row rule. The win came after the second loss, so it may be a break.
> - On Nov 4 at 09:15 you used 0.03 lots for $24 planned risk, above your $20 target. It lost -24 and is marked as following the plan. Please check that this was deliberate.
> - Of the 7 losses with a planned risk, one ran more than 10% over plan: Nov 5 at 10:10, -22 against -16, probably slippage.
>
> **Is the small-stop plan cutting the average loss?**
> The data can't say. The journal doesn't record when the plan began, and every logged trade used an 8-point stop, so there is nothing to compare against. To answer it, give me the plan start date and older trades from a broker export.
>
> **Work on next**
> 1. Fill the Nov 13 gaps: the duplicate check, the third trade's target, planned risk and followed-plan, and the $1 difference.
> 2. Keep the 0.02 lot size. If you size up again, write down why.
> 3. Log every trade, including any from Nov 6 to 12.
>
> The agent wrote no daily file and edited no journal rows.
