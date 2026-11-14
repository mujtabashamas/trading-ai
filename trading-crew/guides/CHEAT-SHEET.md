# Cheat sheet

| You say | Who answers | What happens |
|---|---|---|
| `Scout, top-down on my chart` | Scout | Reads D, H4, H1, M15, finds swing points, redraws red and green lines, saves a setup note |
| `Sentinel, new alerts` | Sentinel | Refreshes price alerts from Scout's levels, checks every alert against its message, logs changes |
| `Marshal, where does my day stand?` | Marshal | GO / CAUTION / STOP against your limits, from your journal |
| `Marshal, lot for an 8 point stop` | Marshal | Lot size from your risk, your remaining loss budget and your lot cap |
| `Marshal, pre-trade check: sell 3912, stop 3921, target 3892` | Marshal | Risk in dollars, reward to risk, lot, and whether it fits today's limits. Numbers only |
| `Warden, I want to sell at 3912, stop 3921` | Warden | Take / Maybe / Skip with the one change that would improve it |
| `Mentor, log my trade ...` | Mentor | Adds a row to your journal |
| `Mentor, weekly review` | Mentor | Patterns in your history: lot size, trade after a loss, overtrading days, and which trades broke your own rules |
| `Quant, which hours move most?` | Quant | Saves candles, runs a script, reports with the sample size |
| `/crew morning` | Desk head | Scout, Sentinel, Mentor, Marshal |
| `/crew check` | Desk head | What fired, are the lines still valid, Marshal, Warden if you name a trade |
| `/crew close` | Desk head | Journal, day state, clean-up |

**Rules that never change:** no agent places, moves or closes a trade. You decide and click. An alert is a prompt to look, not a signal. Wait for the M15 candle close.

**Colours:** red lines connect swing highs (down trend, resistance). Green lines connect swing lows (up trend, support).

**States:** GO means inside your limits. CAUTION means a warning (cool-down, loss budget mostly used, last trade of the day). STOP means a limit was hit; the plan for the day ends.
