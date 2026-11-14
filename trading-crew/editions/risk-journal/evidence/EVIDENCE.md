# Evidence: what was tested, what went wrong, what is still limited

Version 0.1.0, tested 14 Nov 2026 on macOS. This is the author's own testing, not an independent audit.

## What was run
| Layer | What | Result |
|---|---|---|
| Risk script (`risk-check.py`) | 23 unit tests: limits, streaks, cool-down, timezone day boundary, lot sizing, future-dated rows, rejected bad values, the clock override, and the sample journal | all pass; deliberately breaking the script made 3 tests fail, so the tests can fail |
| Pre-trade check (`pre-trade.py`) | 12 tests: lot and dollars from the stop, reward to risk, wrong-side stop and target refused, stopped day, stop too wide, remaining loss budget, minimum reward to risk, lot cap, bad values | all pass |
| Rule adherence (`rule-adherence.py`) | 10 tests: every rule, day boundaries, timezone, and the sample journal (9 clean, 3 flagged, +88 and -12, worked out by hand) | all pass; breaking two rules on purpose made 8 tests fail |
| Journal review (`journal-review.py`) | 8 tests against numbers worked out by hand, plus help text and a missing-file error | all pass |
| Clean install | The release zip unzipped into an empty folder, installed with its own `install.sh`, profile and journal filled in as a buyer would | works; the installer runs the scripts' own tests on the buyer's machine |
| Unaided install | A fresh agent with no knowledge of the project installed the package using only its own guides and reported every gap | found 13 documentation problems and 4 script rough edges; all fixed (below) |
| No connections | Both agents run from that folder with **no MCP server configured at all** and only file and Python tools allowed | works, which confirms the edition needs no chart, broker or network connection |
| New features through the agents | From a clean install: Marshal ran a pre-trade check (GO, lot 0.02, $18 risk, reward to risk 2.22) and rejected a buy with its stop above the entry with a clear question; Mentor ran the rule-adherence report and matched the script's numbers | correct; outputs are in `guides/agents/` |
| Full flow | Marshal said CAUTION after a win and a loss; Mentor logged a second loss; Marshal then said STOP (two losses in a row); Mentor ran a weekly review | all correct; outputs are in `guides/agents/` |
| Release checks | The builder refuses to build if it finds personal strings, any chart or tool reference, unfinished placeholders, or failing tests | passes |

## What went wrong in testing, and what changed
- **Marshal trusted a date from the conversation over the clock, and said GO on a day that was really a STOP.** In one run the conversation named a different date than the machine's clock, and Marshal ran the script with `--now` set to that date. Now Marshal must never use `--now`, the script marks any overridden clock as "NOT the real day" and never answers plain GO, and when the dates disagree Marshal reports the script's own day and says so. Re-tested: STOP, correctly, with the mismatch noted. This was the most serious failure found.
- **Mentor guessed the time.** Asked to log a trade "about 15 minutes ago", it estimated the time and did not read its row back. Now it takes the time from the clock, treats the clock as the only source of the date, and reads the saved line back. Re-tested.
- **The install guide would have lost a new user.** The unaided test found: the zip unpacks into a nested folder and the guide never said to open a terminal and go into it; Claude Code had to be started from that folder; the profile template had no limits table although the agents read one; the "proposed defaults" were never marked; Mentor judged limits against the author's sample numbers (+$200 / -$100) instead of the profile's; two files were named in the wrong place; the timezone offset sign was never explained; step 5 would have overwritten the user's journal with sample data; and "five minutes" was optimistic (now 15 to 30). All fixed.
- **Script rough edges.** A negative loss limit (`--stop-loss -60`) was accepted and gave a wrong STOP; `--stop-points 0` gave a quiet "skip"; `journal-review.py --help` printed "No closed trades"; a wrong file path gave the same message. Now each gives a plain error. Tests added.
- **A journal row dated in the future would have been counted silently.** Marshal now flags it as a warning.
- **Soft claims in the README** ("can reduce one common cause of losses") were removed; it now says there is no evidence of improved results. Mentor no longer comments on the trader's mind (for example "tilt").
- **The seller's draft markers must not ship.** The licence draft and the "refunds to be decided" line are for the seller to finalise; the builder now refuses to build a final release while they remain.

## Still limited
- **It is only as good as the journal.** Trades that are not logged are invisible. Marshal says so, but cannot find them.
- **It is advisory.** It cannot stop you trading past STOP.
- **Agent answers are model output.** The numbers (limits, lot, review figures) come from scripts, but the wording and any observation beyond them are the model's. Check anything that matters.
- **Tested on macOS with a gold journal.** Other instruments need their own point value and lot step in the profile.
- **Nothing here shows it improves trading results.** It keeps you inside your own rules; it makes no claim about profit.
