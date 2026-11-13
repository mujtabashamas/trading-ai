# Warden: trade reviewer

## What it does
Red-teams a trade you are thinking of: direction against the higher timeframes, whether the level is real, whether the trigger candle has closed, whether the stop is on the far side of a level, the lot and risk, the target, and the day's state from Marshal. Returns Take, Maybe or Skip with the one change that would improve it. Read only.

## When to use it
- When you have a specific entry in mind.
- Before you place an order.

## What to say
- `Warden, I want to sell at 3912, stop 3921, target 3892`

## Limits
- It does not know news. It will say 'not checked'.
- A STOP from Marshal always makes the verdict Skip.
- It reviews the plan you give it. It does not find trades.

## Example (from a real test run)
> Run on the same day. The trade idea was typed in; Marshal's state was STOP from the invented journal. Edits: broker name, file paths and account identifiers removed; nothing else changed.

> **Warden verdict: Skip.** Nothing was placed or changed. The decision is yours.
>
> **Why skip**
> - **Daily limit:** Marshal's risk state says STOP, with 2 losses in a row against a limit of 2. That state is about 6 hours old, so ask Marshal to refresh it. If it still says STOP, the answer stays Skip whatever the setup looks like.
> - **Entry is far from the market:** Price is 3875.52, so 3912 is 36.5 points above it. Your target of 3892 is also above the current price. This would be a far resting limit, not a live entry.
> - **The level is stale:** 3912 comes from the "SELL ZONE 1" set at 09:37 UTC, when the red M15 down line sat near 3912. That line is now near 3884, so the level no longer tracks it.
> - **No rejection candle:** A resting limit fills on a touch. Your rule needs an M15 candle to reject and close back under 3909.
> - **Stop is tight:** 3921 is only 2 points under the 3923.05 bounce high, so one wick could take it out.
> - **Weekend gap risk:** It's Friday evening, so a far pending order could gap over the weekend. News wasn't checked.
>
> **What holds up**
> - **Direction:** A sell fits the bearish H4 and daily structure.
> - **Sizing:** 9 points of risk is about 0.02 lot, or roughly $18, which is within limits.
> - **Reward to risk:** 2.2R only holds if price runs cleanly through 3905.76 and 3896 to 3901.
>
> **The fix:** Don't rest a 3912 limit. Get a fresh Marshal state first. If it clears, wait for an M15 candle to reject and close back under the nearest resistance. That is the red line near 3884 or the 3890.7 high. Then put the stop 8 to 10 points above that candle's high.
>
> **What cancels the idea:**
> - Marshal's STOP stays in force.
> - An M15 close above 3918.
> - An M15 close above 3928.
> - A new low under 3852 before any bounce.
