# C62: does the weekly chart add anything to a daily turn

31 Dec 2026. Codex in three parts (a results, b lags and options, c independent recount and attacks), 53 markets since 2000. The main tables of a and b were
counted again with `check_a.py` and `check_b.py`, written without reading Codex's code: P1 to P6, the 25/175 control, P11, P12 and the follow rates match to
the last printed digit. Brief: `astra_tasks/C62_daily_against_weekly_2026-12-31.md`. The price panel is not stored here; `a/code` rebuilds it.

- The weekly 5/35 trend and the daily 25/175 average carry the same sign on 98.1% of daily turns. No test beats both daily controls.
- Turns with the weekly trend, 20 sessions: about zero after costs. Turns against it: minus 0.45 average daily moves.
- Weekly momentum follows a contrary daily turn in 20 sessions 54.5% of the time, 54.2% on like days without a turn. 36.6% of mid-week weekly turns are gone by Friday.
- Options: range and touch odds differ by frames only through volatility and distance from the 20-day average.
- Yields since 2019 are the one class where turns against the trend lost heavily, mostly down-turns in yield in a rising trend. The daily average shows it as well.
