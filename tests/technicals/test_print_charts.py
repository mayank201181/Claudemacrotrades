"""A distribution chart uses the actual private trade sample, independently of A51 bars."""

import pandas as pd
import pytest

from technicals.chart_archive import print_sessions, print_windows


def test_print_envelope_outliers_and_missing_sessions(tmp_path):
    dates = pd.bdate_range("2001-03-05", periods=10)
    rows = []
    for i, day in enumerate(dates):
        n = [1, 4, 0, 9, 5, 3, 0, 3, 4, 2][i]
        # Both the first trade and the close can be outside the unweighted
        # 10th/90th percentiles. Three trades can leave no close. All numbers
        # are synthetic.
        values = [i + 8, i + 4, i + 2, i - 3] if n >= 3 and i != 5 else [None] * 4
        rows.append([day.date().isoformat(), *values, n])
    frame = pd.DataFrame(rows, columns=["date", "open", "high", "low", "close", "prints"])
    directory = tmp_path / "sdr-chart"
    directory.mkdir()
    path = directory / "TEST.csv"
    frame.to_csv(path, index=False)
    d = [[s, None, None, None, close] for s, _, _, _, close, _ in rows if close is not None]
    bars = {"D": d, "W": [["2001-03-09", None, None, None, d[2][-1]]]}
    sessions = print_sessions(tmp_path, "TEST", bars, "2001-03-16")
    assert sessions["D"] == rows[1:]
    assert sessions["W"][0] == ["2001-03-09", 9, 8, 3, 1, 18]
    # Last session of this week failed the threshold, so the A51 week stays blank.
    assert sessions["W"][1] == ["2001-03-16", None, None, None, None, 3 + 4]
    assert print_windows(d, sessions["D"])["ALL"] == [0, rows[1][0]]
    frame.loc[2, "close"] = 0.5
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="gap"):
        print_sessions(tmp_path, "TEST", bars, "2001-03-16")
    assert print_sessions(tmp_path, "TEST", {"D": [], "W": []}, "") == {"D": [], "W": []}


def test_print_window_uses_calendar_cutoff_including_trailing_gaps():
    days = pd.bdate_range("2001-01-02", "2001-03-30").strftime("%Y-%m-%d").tolist()
    sessions = [[day, None, None, None, None, 0] for day in days]
    native = [[day, None, None, None, 1.] for day in days[:20]]
    windows = print_windows(native, sessions)
    assert windows["1M"] == [len(native), "2001-02-28"]
