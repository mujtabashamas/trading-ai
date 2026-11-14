# Install guide

Plan for about 15 to 30 minutes the first time. Most of it is filling in your profile.

## Before you start
You need two things installed. Check them in a terminal (on a Mac, open the **Terminal** app):
- **Claude Code.** Run `claude --version`. If it says "command not found", install it from Anthropic: https://claude.com/claude-code
- **Python 3.** Run `python3 --version`. If it is missing, install it from https://www.python.org/downloads/

Nothing else: no Node, no TradingView, no broker connection.

## Steps
1. **Unzip the package.** It creates a folder named `trading-desk-crew-risk-journal-0.1.0`.
2. **Open a terminal in that folder.** In the Terminal app type `cd ` (with a space), drag the `trading-desk-crew-risk-journal-0.1.0` folder onto the window, and press Enter.
3. **Run the installer:** `./install.sh` (if it says "permission denied", run `bash install.sh`). It copies the two agents and the `/desk` command into `.claude/` inside this folder, creates `trading-crew/profile/trader-profile.md` from the template, and runs the scripts' own tests.
4. **Fill in your profile.** Open `trading-crew/profile/trader-profile.md` in any text editor. The section "Limits Marshal uses" is a table. Change the **Value** column to your own numbers (plain numbers only). The Note column marks which values are proposed defaults; they stay on until you change them. `trading-crew/profile/sample-profile.md` is a filled-in fictional example.
5. **Start Claude Code from this same folder:** in the terminal, still in `trading-desk-crew-risk-journal-0.1.0`, type `claude`. If you start it anywhere else it will not find the agents.
6. **Try the sample data without touching your own journal:** say `Mentor, weekly review of trading-crew/workspace/sample-journal.csv`.
7. **Use it for real:** `Marshal, where does my day stand?`, `Marshal, lot for an 8 point stop`, `Mentor, log my trade: sold 0.02 at 3912, stopped at 3921 for -18`.

## Where things live
- `trading-crew/workspace/journal.csv`: your trades, one row each. Mentor writes it; you can edit it by hand. Back it up now and then.
- `trading-crew/workspace/risk-state.md`: Marshal's latest state (only a record; Marshal re-checks every time).
- `trading-crew/workspace/daily/`: Mentor's day notes.

## If something fails
- *Agents or `/desk` not found*: Claude Code was not started from the `trading-desk-crew-risk-journal-0.1.0` folder.
- *Marshal reports an error about a value*: a number in the profile table is not a plain number (no units or words), or a loss limit has a minus sign. Fix the Value column.
- *Marshal says the journal looks empty*: your trades are not in `journal.csv`. Ask Mentor to log them.
- *Times look wrong*: journal times are UTC. The tz offset in the profile (hours to add to UTC for your local time) decides where your day starts. A row dated after now is flagged.

## Uninstall
Delete `.claude/agents/marshal.md`, `.claude/agents/mentor.md` and `.claude/commands/desk.md`. Your journal and notes stay in `trading-crew/workspace/`.
