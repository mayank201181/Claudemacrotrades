import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "research_tab"))
from build import parse_log  # noqa: E402

LOG = """# Codex research
Intro line.

- C02 UK nowcast (run 15 Dec 00:06 SGT, verified; draft PR #489 kept): headline
  3.87% vs 3.7%.
- C01 regime signals (run 14 Dec 22:50 SGT; draft PR #479): NO EDGE.

## 2026-12-15 D01 daily scan (PR #512)
- Sample finding one.
- Second item
  continued.

## D05 week-ahead scan (Codex, 19 Dec 2026, draft PR #749; Doc x AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA)
- Sample finding three.
"""


def test_parse_log():
    runs = parse_log(LOG)
    ids = [r["id"] for r in runs]
    assert ids == ["C02", "C01", "D01", "D05"]
    assert runs[0]["date"] == "2026-12-15" and runs[0]["pr"] == [489]
    assert runs[0]["items"] == ["headline 3.87% vs 3.7%."]
    assert runs[2]["items"] == ["Sample finding one.", "Second item continued."]
    assert runs[3]["date"] == "2026-12-19" and runs[3]["kind"] == "daily scan"
    assert "AAAAAAAAAA" not in runs[3]["title"]
