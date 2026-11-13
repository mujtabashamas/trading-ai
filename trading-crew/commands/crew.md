---
description: Run the Trading Desk Crew on your chart. Modes: morning, check, close, full (default full). Example: /crew morning
---

Run the Trading Desk Crew. Follow `trading-crew/README.md` and `trading-crew/profile/trader-profile.md`. Mode and notes: $ARGUMENTS (no mode = full).

You are the desk head: you run the stages in order, show a one-line status between them (for example "Scout done, Sentinel working, Warden waiting"), pass each stage's output to the next, and stop to ask the trader before anything that changes their chart or alerts in a way they did not ask for. No agent places a trade. Work only on the instrument in the trader profile.

**morning**: start of the trading day.
1. Scout (agent `scout`): top-down analysis, redraw lines, save the setup note.
2. Sentinel (agent `sentinel`): refresh alerts from Scout's levels, delete spent ones, log them.
3. Mentor (agent `mentor`): read yesterday's journal and daily note and name any carry-over lesson.
4. Marshal (agent `marshal`): state today's limits from the profile and the starting state (normally GO).
Finish with: bias, the key levels, alerts set, today's limits, and the next thing to watch.

**check**: midday or after an alert fires.
1. Sentinel: `list_fires`, report what fired and the current state of the alerts.
2. Scout: has price closed through any drawn line? If so, say which lines are now invalid and offer to redraw.
3. Marshal (agent `marshal`): the day's state now. If it says STOP, report that and skip Warden.
4. Warden (agent `warden`): only if the trader names a trade they are thinking of and Marshal did not say STOP. Return the verdict. Otherwise skip and say so.

**close**: end of the trading day.
1. Mentor: log any trades the trader reports.
   Marshal: final state of the day against the limits (including any "traded past STOP"). Mentor then writes the day note and takes a `screenshot` of the chart.
2. Quant (agent `quant`): only if the trader asks a measurement question. Otherwise skip.
3. Sentinel: delete spent and stale alerts, log the deletions.

**full**: morning, then check (include Warden if a trade was named), then a short Mentor note.

End every run with a short summary and what you did not do (for example "no trade named, Warden skipped"). Report failures plainly, for example if TradingView was not reachable.
