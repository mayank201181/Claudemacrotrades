# D08b · Reproduction and audit

[Results](../verdicts.md) · [Protocol](design.md) · [Prior research](../prior_research.csv) · [Frozen rules](../rules.md) · [Test register](tests.csv)

The task at 5d7abe6 has SHA-256 `d4bd6ccf01a1da9dffcacbf9ccc0b2f2ec1415a7a120d1bd8f1e8c4ffa84cf8b`. The six groups logged prior work in bb1e1c20518b8e860d4dcef3f056bc9679353a78. The rules were committed byte for byte in 7ee3a1668e652eeac7ec3bcd4e01f65bdaf26834 before any analysis of outcomes. Their SHA-256 is `6e7bbc6235b8edea5ae2ce6a9d839f4c08f74909a7be31e03da7bca199012f6f`. The source was [D08 at 590753c](https://github.com/mayank201181/Claudemacrotrades/blob/590753c4ef3c796014085b8ae2d3c936c4069d47/research/d08/confirm_candidates.md).

Each item script produces a section fragment with links for the combined report. `assemble.py` publishes the evidence note at the corresponding path in the verbatim rules, rebuilds the verdict table and digest, and pools the one-sided shuffled p-values. Item notes link to the original D08 evidence. Only the full six-item run calculates Benjamini–Hochberg q-values.

Run `python code/assemble.py --check` from research/d08b for a read-only check of the complete outputs. For the interim branch add `--items` and the published item numbers. Standalone D08 code and downloads stay in an external cache. `python code/context.py /path/to/cache` checks public CFTC files, four calendars and the completed 21 December fed funds bars against the pinned D08 inputs.
