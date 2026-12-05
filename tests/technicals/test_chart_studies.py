"""Checks for the private projection of A51 readings, plotted levels and events."""
import numpy as np
import pandas as pd
import pytest

from technicals.chart_studies import build_chart_studies
from technicals.indicators import CATALOG, latest


def bars(n=360):
    t = np.arange(n)
    close = 100 + 0.01 * t + 3 * np.sin(t / 7) + np.cos(t / 15)
    return pd.DataFrame({"high": close + 2, "low": close - 2, "close": close},
                        index=pd.bdate_range("2019-01-01", periods=n))


def test_all_studies_use_a51_readings_and_exact_bar_positions():
    frame = bars()
    studies = build_chart_studies(frame, "D")
    assert set(studies) == {info["id"] for info in CATALOG}
    for i in (0, 48, 199, 281, 359):
        published = latest(frame.iloc[: i + 1], "D")
        for key, study in studies.items():
            assert study["reading"][i] == published[key]["reading"]
            markers = [flag for flag, indices in study["events"].items() if i in indices]
            assert markers == published[key]["flags"]
            assert all(len(values) == len(frame) for values in study["lines"].values())


def test_channels_use_prior_donchian_window_and_visible_cloud():
    frame = bars()
    i = 310
    frame.iloc[i, frame.columns.get_loc("high")] += 80
    studies = build_chart_studies(frame, "D")
    for period in (20, 55):
        chart = studies[f"donchian{period}"]
        prior = frame.iloc[i - period:i]
        assert chart["lines"]["upper"][i] == pytest.approx(prior.high.max(), abs=1e-8)
        assert chart["lines"]["lower"][i] == pytest.approx(prior.low.min(), abs=1e-8)
        assert i in chart["events"]["new_high"]
    old = frame.iloc[i - 26 - 51 : i - 26 + 1]
    assert studies["ichimoku"]["lines"]["cloud_b"][i] == pytest.approx((old.high.max() + old.low.min()) / 2)
    for i in (0, 20, 76):
        assert studies["ichimoku"]["lines"]["cloud_b"][i] is None


def test_close_only_preserves_ma_lines_and_crosses_when_reading_is_missing():
    frame = bars()
    frame[["high", "low"]] = None
    studies = build_chart_studies(frame, "D")
    ma = studies["sma535"]
    assert all(value is None for value in ma["reading"])
    assert ma["lines"]["sma35"][-1] == pytest.approx(frame.close.iloc[-35:].mean())
    assert ma["events"]["cross_up"]
    assert all(value is None for value in studies["sar"]["lines"]["sar"])
    assert all(all(v is None for v in line) for line in studies["keltner"]["lines"].values())
    assert studies["ema2050"]["lines"]["ema20"][-1] is not None
    assert studies["td"]["events"]["buy9"] and studies["td"]["events"]["sell9"]
    assert not studies["td"]["events"]["buy13"] and not studies["td"]["events"]["sell13"]
    empty = build_chart_studies(None, "D")
    for key, data in studies.items():
        assert empty[key] == {"reading": [], "lines": {k: [] for k in data["lines"]},
                              "events": {k: [] for k in data["events"]}}


def test_release_validation_checks_null_readings_and_their_independent_flags():
    from technicals.chart_studies import validate_published_frame

    frame = bars()
    frame[["high", "low"]] = np.nan
    initial = build_chart_studies(frame, "D")
    t = initial["sma535"]["events"]["cross_up"][-1]
    frame = frame.iloc[: t + 1]
    published = latest(frame, "D")
    rows = {sid: {"D": [c["reading"], c["state"], c["flags"]]} for sid, c in published.items()}
    studies = build_chart_studies(frame, "D")
    assert rows["sma535"]["D"][0] is None
    assert rows["sma535"]["D"][2] == ["cross_up"]
    assert validate_published_frame(studies, rows, "D", "SYNTHETIC") == len(CATALOG)
    rows["sma535"]["D"][2] = []
    with pytest.raises(ValueError, match="sma535"):
        validate_published_frame(studies, rows, "D", "SYNTHETIC")
    rows["sma535"]["D"][2] = ["cross_up"]
    rows["sma535"]["D"][0] = 0
    with pytest.raises(ValueError, match="sma535"):
        validate_published_frame(studies, rows, "D", "SYNTHETIC")
    assert validate_published_frame(build_chart_studies(None, "D"), rows, "D", "SYNTHETIC") == 0
