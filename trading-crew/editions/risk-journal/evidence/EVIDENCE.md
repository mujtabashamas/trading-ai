# Evidence: what was tested, what went wrong, what is still limited

Version 0.1.0, tested 14 Nov 2026 on macOS. This is the author's own testing, not an independent audit.

## What was run
| Layer | What | Result |
|---|---|---|
| Risk script (`risk-check.py`) | 19 unit tests: limits, streaks, cool-down, timezone day boundary, lot sizing, future-dated rows, and the sample journal | all pass; deliberately breaking the script made 3 tests fail, so the tests can fail |
| Journal review (`journal-review.py`) | 7 tests against numbers worked out by hand | all pass |
| Clean install | The release zip unzipped into an empty folder, installed with its own `install.sh`, profile and journal filled in as a buyer would | works; the installer runs the scripts' own tests on the buyer's machine |
| No connections | Both agents run from that folder with **no MCP server configured at all** and only file and Python tools allowed | works, which confirms the edition needs no chart, broker or network connection |
| Full flow | Marshal said CAUTION after a win and a loss; Mentor logged a second loss; Marshal then said STOP (two losses in a row); Mentor ran a weekly review | all correct; outputs are in `guides/agents/` |
| Release checks | The builder refuses to build if it finds personal strings, any chart or tool reference, unfinished placeholders, or failing tests | passes |

## What went wrong in testing, and what changed
- **Mentor guessed the time.** Asked to log a trade "about 15 minutes ago", it estimated the time from a timezone guess and did not read its row back. Now it must take the current UTC time from the clock (or ask), and read the saved line back. Re-tested: it used the real time and showed the saved row.
- **A journal row dated in the future would have been counted silently.** Marshal now flags it as a warning.
- **An early release layout would not have worked for a buyer**, and some agent text held the author's personal rules and paths. Fixed in the shared build; this edition's builder checks for them.
- **A stale state file.** In the full-flow test, Mentor noticed that Marshal's saved state file disagreed with the journal and said so instead of trusting it. Marshal re-runs its script each time, so the file is only a record.

## Still limited
- **It is only as good as the journal.** Trades that are not logged are invisible. Marshal says so, but cannot find them.
- **It is advisory.** It cannot stop you trading past STOP.
- **Agent answers are model output.** The numbers (limits, lot, review figures) come from scripts, but the wording and any observation beyond them are the model's. Check anything that matters.
- **Tested on macOS with a gold journal.** Other instruments need their own point value and lot step in the profile.
- **Nothing here shows it improves trading results.** It keeps you inside your own rules; it makes no claim about profit.
