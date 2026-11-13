# Changelog

## 0.1.0 (first release candidate)
- Two agents: Marshal (day-level risk) and Mentor (journal and review), and the `/desk` command.
- Scripts with 31 tests: risk limits, lot sizing and the journal review.
- Checked by an unaided install test by a fresh agent using only the package's own guides; its 13 documentation findings and 4 script rough edges are fixed (see `evidence/EVIDENCE.md`).
- No network, chart or broker connection.
- Known limits: advisory only; depends on the journal being complete; tested on macOS with a gold journal.
