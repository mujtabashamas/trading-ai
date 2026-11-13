# Install guide

You need Claude Code and Python 3. Nothing else: no Node, no TradingView, no broker connection.

1. **Unzip** the package into the folder you will start Claude Code in.
2. **Run the installer** from the unzipped folder: `./install.sh`. It copies the two agents and the `/desk` command into `.claude/` and creates `trading-crew/profile/trader-profile.md` from the template.
3. **Fill in your profile.** Open `trading-crew/profile/trader-profile.md`. Marshal takes every limit from the table in that file: trades a day, stop at profit, stop at loss, losses in a row, cool-down, risk per trade, lot cap, dollars per point per lot, lot step and your timezone offset from UTC. `profile/sample-profile.md` is a filled-in fictional example.
4. **Start Claude Code** in that folder (restart it if it was already running).
5. **Try it with the sample data:** copy `trading-crew/workspace/sample-journal.csv` over `trading-crew/workspace/journal.csv`, then say `Mentor, weekly review`. Put your own trades back before real use.
6. **Use it:** `Marshal, where does my day stand?`, `Marshal, lot for an 8 point stop`, `Mentor, log my trade: sold 0.02 at 3912, stopped at 3921 for -18`.

## Where things live
- `trading-crew/workspace/journal.csv`: your trades, one row each. Mentor writes it; you can edit it by hand.
- `trading-crew/workspace/risk-state.md`: Marshal's latest state.
- `trading-crew/workspace/daily/`: Mentor's day notes.

## If something fails
- *Agents not found*: you did not restart Claude Code after step 2.
- *Marshal says the journal looks empty*: your trades are not in `journal.csv`. Ask Mentor to log them.
- *Times look wrong*: journal times are UTC. A row dated after now is flagged.

## Uninstall
Delete `.claude/agents/{marshal,mentor}.md` and `.claude/commands/desk.md`. Your journal and notes stay in `trading-crew/workspace/`.
