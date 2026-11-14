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
- `Mentor, rule adherence`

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

> **Rule-adherence report** on the sample journal (invented trades). Edits: file paths removed, and notes about the conversation's date and a tool permission in the test setup (test artifacts) removed; nothing else changed.

> **Rule adherence report: 12 closed trades, 2026-11-02 to 2026-11-05 (4 trading days)**
>
> The profile says it is an invented example, so the journal and the profile may not belong to the same trader. The mentor scored the journal against the profile's limits anyway, because that is the only limits table present.
>
> | Rule | Limit | Result |
> |---|---|---|
> | Trades a day | 5 | No breaches (most in a day was 3) |
> | Daily loss stop | $100 | No breaches (worst day -$6) |
> | Daily profit stop | $200 | No breaches (best day +$44) |
> | Losses in a row | 2 | 1 breach |
> | Cool-down after a loss | 15 min | No breaches (the three trades that followed a loss came 25, 30 and 30 minutes later; approximate, since the journal holds one time per trade) |
> | Risk per trade | $20, 10% tolerance | 1 breach |
> | Lot cap | 0.10 | No breaches |
> | Lot size per stop | $20 / (stop points × 100) | 11 of 12 trades used 0.02; the 0.03 trade is the one that breached the risk rule |
> | Loss bigger than planned | over 10% | 1 of 6 losses |
>
> **Violations**
> - **11-04 09:15, Sell, 0.03 lots, 8-point stop:** planned risk was $24 against a $22 limit. It lost $24.
> - **11-04 12:30, Sell, 0.02 lots:** taken after two losses in a row (07:45 and 09:15), and the limit is 2. It won $34.
> - **11-05 10:10, Buy, 0.02 lots:** it lost $22 against $16 planned, which is 37.5% over. The journal doesn't say why.
>
> **Totals**
> - 9 of 12 trades (75%) followed every rule and netted +$88.
> - The 3 flagged trades netted -$12. That sample is too small to prove anything.
> - The journal overall is +$76, with 6 wins and 6 losses (50% win rate).
> - The `followed_plan` column says "yes" on all 12 rows, including the 3 flagged ones. The mentor did not edit it.
>
> **Suggestions**
> - All three flags are about size or sequence, not overtrading.
> - On 11-04 the 0.03 lot came right after a stop-out. Check whether that was deliberate, and run the lot calculation before sizing up. At 8 points it returns 0.02. Alternatively, change the risk limit in the profile if $24 is acceptable.
> - For the 11-05 10:10 loss, tell the mentor what happened (slippage, a wider fill, a typo) and it will record it.
>
> **Open questions**
> - Is "yes" in `followed_plan` correct on the flagged rows?
> - When did the plan start? Without that date, the mentor didn't assess whether the plan is working.
>
> Files are in `trading-crew/`: `workspace/journal.csv` and `profile/trader-profile.md`.
