# Evidence: what was tested, what went wrong, what is still limited

Version 0.1.0, tested 13 to 14 Nov 2026 on macOS with TradingView Desktop and a live gold (XAUUSD) M15 chart. This is the author's own testing, not an independent audit.

## What was run
| Layer | What | Result |
|---|---|---|
| Risk script (`risk-check.py`) | 23 unit tests: limits, streaks, cool-down, timezone day boundary, lot sizing, future-dated rows | all pass; deliberately breaking the script made 3 tests fail, so the tests can fail |
| Journal review (`journal-review.py`) | 8 tests against numbers worked out by hand | all pass |
| Session stats (`session-stats.py`) | 3 tests | all pass |
| Tool server (`trading-crew-mcp`) | 12 unit tests (pivots, chain checks, call queue, connection errors) | all pass |
| Tool server, live | 23 checks against a real chart: reads, history, drawing, alert create / edit / delete with read-back, wrong-side refusals, screenshot, and a final check that the account's alerts and drawings are exactly as they were | all pass |
| Clean install | The release zip unzipped into an empty folder, installed with its own `install.sh`, profile and journal filled in as a buyer would | works |
| Agents, end to end | All six agents run from that clean folder against the live chart, each as a separate headless Claude Code run | all six produce a correct, honest answer; examples are in `guides/agents/` |

## What went wrong in testing, and what changed
These are real failures found by running the package. Each was fixed and re-tested.
- **Agents stalled for tens of minutes.** Scout and Sentinel fired several chart calls at once; parallel timeframe switches left the chart on the wrong timeframe and calls timed out. Now every chart call goes through one queue, each call has a time limit, and a failed read still restores the timeframe. After the fix Scout took about 70 to 85 seconds and Sentinel about one to four minutes.
- **Scout drew too many tiny lines, and one line cut a candle.** Hand-picked pivots cut candles; my own hand-check missed one the tool caught. A new `suggest_chain` tool now finds a clean chain in code, and `draw_chain` still refuses any line that cuts a candle.
- **Quant retyped 300 candles by hand and saw only a short history.** It now saves exact data with `save_candles` and the loader pulls the full history (about 11,000 M15 bars).
- **Sentinel deleted alerts it had not been asked to delete when it could not finish its job, and could overwrite its own log.** Deleting now only follows a completed refresh, and logs are appended, never overwritten. It also has no clock, so it takes the time from the latest candle.
- **A journal row dated in the future would have been counted silently.** Marshal now flags it.
- **The first release zip would not have worked for a buyer.** Its folder layout did not match the paths in the agents, and several agents contained the author's personal rules and file paths. Both fixed; the release builder now checks for personal strings, unfinished placeholders and failing tests, and refuses to build if any is found.
- **A level was mislabelled with the wrong date** by Scout in one run. The prompt now says to name a date only if it is worked out from candle times.
- **One timeframe switch left the chart scrolled to the wrong place** when two clients used the chart at once. Documented as a limit (one client at a time) and prevented inside the server by the queue.

- **Marshal could be misled by a date in the conversation** (found while testing the Risk and Journal edition, shared code). It once ran the script with a made-up clock and said GO on a day that was really a STOP. Marshal must now never use `--now`, and the script marks any overridden clock as "NOT the real day". The unaided install test and its documentation fixes were run on that edition, not on this one; this edition's install guide received the same fixes but has not had its own unaided test.
- **Script rough edges:** negative or zero limits and a zero stop distance are now rejected with a plain message; `journal-review.py` has help text and reports a missing file.

## Still limited
- **It is only tested on gold M15 on macOS.** Other instruments need their own point value in the profile.
- **It depends on TradingView's internal page calls**, which can change in any update. The live self-test shows quickly what broke.
- **Agent answers are model output.** In one run Quant mis-sorted two rows of its own summary table; the numbers in its file were right. Check any number that matters against the script output.
- **No agent has a news tool**, by design. They say "not checked".
- **Alert fire history is short** on TradingView's side, so old fires may be missing.
- **`create_alert` once reported a fetch error although the alert had been created.** The agent checked the list instead of retrying, which avoided a duplicate, and reads are now retried inside the server. Writes are not retried automatically.
- **Nothing here shows the tools improve trading results.** The package keeps you inside your own rules and checks your own numbers; it makes no claim about profit.
