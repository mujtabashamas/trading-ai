# Mentor: journal and reviewer

## What it does
Logs your trades into the journal, writes the end-of-day note against your limits, and does the weekly review of your history: lot size, trade after a loss, overtrading days, planned versus actual stop. States the sample size behind every number.

## When to use it
- After each trade (to log it).
- End of day.
- Once a week.

## What to say
- `Mentor, log my trade: sold 0.02 at 3912, stopped at 3921 for -18`
- `Mentor, weekly review`

## Limits
- It records only what you tell it or what broker exports show.
- Small samples prove nothing. It says so.
- It cannot link an alert to a trade unless the trade is in the journal.

## Example (from a real test run)
> Run on the sample journal (fictional) plus three invented trades dated that day. Edits: broker name, file paths and account identifiers removed; nothing else changed.

> **Weekly review, week ending 2026-11-13** (15 closed trades, a small sample)
>
> **Gap:** The journal has no rows for Nov 6 to 12. Did you not trade, or not log? Tell me which.
>
> **Results**
> - Net is **+$73**, with 7 wins and 8 losses (46.7% win rate).
> - The average win is +$30.86 and the average loss is -$17.88. Break-even needs a 36.7% win rate.
> - By day: Nov 2 +$44, Nov 3 -$2, Nov 4 -$6, Nov 5 +$40, Nov 13 -$3.
> - Outcomes after a loss and after a win look the same.
> - 11 of the 15 trades were "bounce rejection". The other setups are too few to compare.
>
> **Rule adherence**
> - Daily trade and P&L limits were respected.
> - The cool-down was respected. The shortest gap was 25 minutes.
> - The two-loss stop worked on Nov 13 and held the day at -$3.
> - On Nov 4 you took a 0.03-lot trade risking $24, above your $20 limit. It lost -$24.
> - On Nov 5 a loss came in at -$22 against $16 planned.
> - Both of those trades are logged "followed plan: yes", and so is every other row. The field isn't telling you anything.
>
> **Small-stop plan:** I can't tell if it cut your average loss. Every logged stop is 8 points and the profile has no start date for the plan.
>
> **Alerts:** Two alerts fired on Nov 13, and neither led to a logged trade. No journal row carries an alert id, and `alerts-log.csv` is empty.
>
> **Changes to make**
> 1. Cap lot size at what $20 allows, which is 0.02 lot at an 8-point stop. Mark any trade over that as "followed plan: no". Log why the Nov 5 loss reached -$22, for example slippage.
> 2. Log the alert id on every entry.
>
> No trades were placed or changed.
