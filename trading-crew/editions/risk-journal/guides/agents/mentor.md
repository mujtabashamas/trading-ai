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
> **Logging a trade.** I typed: sold 0.02 at 3946, stopped at 3954 for -17, about 15 minutes ago. Same clean install and journal. Edits: file paths removed, and a note about a mismatch between the conversation's date and the clock (a test artifact) removed; nothing else changed.

> The mentor logged your trade as the last row of `trading-crew/workspace/journal.csv`.
>
> - **Trade:** Sell 0.02 lots, entry 3946, stopped at 3954, result -17, setup bounce rejection.
> - **Time:** 19:52 on 2026-11-13. The system clock read 20:07 UTC on 11-13, so I used 15 minutes before that. You may have meant 11-14, so check the date. 19:52 is the close time. I don't have your entry time.
> - **Planned risk:** 16 (8 points × 0.02 lots × $100 per point).
> - **Result:** The stop distance works out to -16, but you gave -17. I logged -17 as you stated it. The extra $1 could be slippage or spread.
> - **Blank fields:** Target, followed-plan, alert id and Warden verdict.
>
> Two things to check:
> - **Cool-down:** The row before this one is a 17:47 stop-out. If you entered this trade within 15 minutes of that loss closing, it falls inside your cool-down. Send me both times if you want that checked.
> - **Day so far:** There are 3 trades on 11-13, net -3 (+30, -16, -17).

> **Weekly review** on the same journal (invented trades). Edits: file paths removed, and a note about a mismatch between the conversation's date and the clock (a test artifact) removed; nothing else changed.

> The mentor's weekly review is done. The journal holds 15 closed trades, net **+73.00 USD**.
>
> **Window:** the system clock reads 2026-11-13, not 11-14. The journal has no trades from 11-06 to 11-12, so the past week holds only 3 trades, all on 11-13. The other 12 are from 11-02 to 11-05.
>
> **Results (15 trades)**
> - **Win rate:** 7 wins and 8 losses (46.7%). The average win is +30.86 and the average loss is -17.88, so break-even is 36.7%.
> - **By lot size:** 0.02 lots had 14 trades and +97. The single 0.03-lot trade lost 24.
> - **Daily results:** 11-02 +44, 11-03 -2, 11-04 -6, 11-05 +40, 11-13 -3.
> - **After a win or a loss:** no visible difference, and 15 trades is too few to tell.
>
> **11-13 (3 trades):**
> - **Results:** +30, then -16, then -17, for -3 net. All three were Sells on "bounce rejection".
> - **Gaps in the third trade:** it has no target and no followed-plan value. Its 19:52 time and its result were reported by you, so they are unconfirmed.
> - **Marshal state:** STOP, because of 2 losses in a row.
>
> **Rule adherence**
> - **Daily limits and lot cap:** no day went over 3 trades (limit 5), and every lot was 0.03 or smaller (cap 0.10).
> - **Cool-down:** every entry after a loss came at least 25 minutes after the previous entry. Exit times aren't logged, so the 15-minute cool-down can't be measured exactly.
> - **Two-loss limit:** on 11-04 a third trade was entered after two straight losses. It won +34 and is marked "followed plan: yes". Whether that broke your rule is your call.
> - **Risk per trade:** that same 11-04 trade at 0.03 lots had 24 planned risk, 4 above your 20 USD figure.
> - **Loss bigger than planned:** on 11-05 a loss of -22 against 16 planned, with no reason in the journal.
>
> **Suggestions**
> 1. Keep the 8-point stop and 0.02 lots. You used them on 14 of 15 trades.
> 2. Log exit time, target and followed-plan on every row.
> 3. Decide whether a trade after 2 straight losses is allowed. Your profile says the day stops after 2 in a row.
> 4. Look at why the 11-05 stop lost 22 against 16 planned. It could be slippage, but the journal doesn't say.
>
> **Question:** what date did your plan start? Your profile has no start date, so I can't say whether the plan is working on trades since it began. Until then, all 15 trades are pooled.
>
> No journal rows were changed and no trades were placed.
