"""Checks deskpack's weekday freshness label (9 Dec 2026). No network. Run: python3 -I test_deskpack_fresh.py"""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deskpack as dp

D = dt.date
cases = [  # as_of, today, want
    ("2026-12-08", D(2026, 12, 9), "FRESH"),               # previous weekday
    ("2026-12-09", D(2026, 12, 9), "FRESH"),               # same day
    ("2026-12-07", D(2026, 12, 9), "STALE by 1 weekday"),  # two calendar days old: the old rule said FRESH
    ("2026-12-04", D(2026, 12, 7), "FRESH"),               # Friday file on Monday (3 calendar days)
    ("2026-12-04", D(2026, 12, 8), "STALE by 1 weekday"),  # Friday file on Tuesday
    ("2026-12-04", D(2026, 12, 6), "FRESH"),               # Friday file on Sunday
    ("2026-12-01", D(2026, 12, 9), "STALE by 5 weekdays"),
    ("2026-12-08T22:40:00Z", D(2026, 12, 9), "FRESH"),
    # 25 December and 1 January are no session: the file of the 24th is current until the 28th has closed (22 Dec 2026)
    ("2026-12-24", D(2026, 12, 26), "FRESH"),
    ("2026-12-24", D(2026, 12, 28), "FRESH"),
    ("2026-12-24", D(2026, 12, 29), "STALE by 1 weekday"),
    ("2026-12-23", D(2026, 12, 28), "STALE by 1 weekday"),
    ("2026-12-31", D(2027, 1, 4), "FRESH"),
    ("2026-12-31", D(2027, 1, 5), "STALE by 1 weekday"),
    (None, D(2026, 12, 9), "STALE (no as-of date)"),
]
fails = [f"{a} on {t}: got {dp.fresh_label(a, t)!r}, want {w!r}" for a, t, w in cases if dp.fresh_label(a, t) != w]
# Tokyo and mainland China trade on Christmas Day: without that bar the row is late (Codex, PR #875)
fails += [f"{a} on {t}: {dp.fresh_label('2026-12-24', t, a)!r}" for a, t, w in (
    ("NKY", D(2026, 12, 26), "STALE by 1 weekday"), ("CSI300", D(2026, 12, 28), "STALE by 1 weekday"), ("SPX", D(2026, 12, 28), "FRESH"),
    ("NKY", D(2026, 12, 29), "STALE by 2 weekdays")) if dp.fresh_label("2026-12-24", t, a) != w]
old = lambda a, t: "FRESH" if dp.age_days(a, t) is not None and dp.age_days(a, t) <= 3 else "STALE"
if old("2026-12-07", D(2026, 12, 9)) != "FRESH":
    fails.append("the old rule no longer reproduces the bug this test documents")
print("FAILED: " + "; ".join(fails) if fails else "test_deskpack_fresh: all checks passed")
sys.exit(1 if fails else 0)
