---
description: Run the Trading Crew on gold: Scout (lines), Sentinel (alerts), Warden (if a trade is named), Mentor (note)
---

Run the Trading Crew in order. Follow `trading-crew/README.md` and `trading-crew/profile/trader-profile.md`. $ARGUMENTS

1. **Scout** (agent `scout`): top-down analysis of gold, redraw the lines on the M15 chart, save the setup note.
2. **Sentinel** (agent `sentinel`): from Scout's levels, refresh the alerts (drift check first), log them in `docs/alerts-log.csv`.
3. **Warden** (agent `warden`): only if the arguments name a trade the trader is thinking of. Return the verdict. If no trade is named, skip and say so.
4. **Mentor** (agent `mentor`): short note on today's state from the journal, if any trades were logged.

Between stages show a one-line status (Scout done, Sentinel waiting, and so on). No agent places a trade. Gold only. End with a short summary: bias, the key levels, the alerts set, and the next thing to watch.
