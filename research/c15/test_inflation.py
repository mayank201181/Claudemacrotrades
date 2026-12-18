"""Synthetic checks for CPI vintages, publication clocks and the Fed cycle."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.c15 import inflation as inf


def test_cpi_boundaries_and_expiry():
    assert [inf.band(x) for x in (-1, 1.99, 2, 4, 4.01, np.nan)] == [
        "below2", "below2", "2to4", "2to4", "above4", None]
    with pytest.raises(ValueError):
        inf.band(np.inf)
    days = pd.date_range("2020-01-01", periods=10)
    ledger = pd.DataFrame(dict(key="US", release=days[[0, 2, 5]], expires=days[[8, 8, 9]],
                               label=["below2", None, "above4"]))
    observed = inf.daily(ledger, days).US.fillna("").tolist()
    # Strictly after release. A genuinely unavailable YoY clears the old state.
    assert observed == ["", "below2", "below2", "", "", "", "above4", "above4", "above4", ""]
    with pytest.raises(ValueError, match="duplicate"):
        inf.daily(pd.concat([ledger, ledger]), days)


def test_alfred_uses_the_base_known_on_first_publication():
    panel = pd.DataFrame({
        "realtime_start": pd.to_datetime(["2021-02-12", "2021-03-11", "2020-02-07", "2021-02-12"]),
        "date": pd.to_datetime(["2021-01-01", "2020-01-01", "2020-01-01", "2020-01-01"]),
        "value": [103., 120., 95., 100.],
    })
    assert inf.alfred_first(panel) == {pd.Period("2021-01"): (pd.Timestamp("2021-02-12"), 3.)}
    panel.loc[3, "value"] = np.nan
    assert inf.alfred_first(panel) == {}


@pytest.mark.parametrize("freq,start,periods", [("M", "2019-01", 13), ("Q", "2019Q1", 5)])
def test_oecd_requires_calendar_year_ago_in_same_eligible_edition(freq, start, periods):
    refs = pd.period_range(start, periods=periods, freq=freq)
    last = refs[-1].asfreq("M")
    panels = []
    # The reference month itself is too early. A late revision cannot change classification.
    for lag, base in [(0, 80.), (1, 100.), (2, 101.), (3, 120.)]:
        panels.append(pd.DataFrame(dict(TIME_PERIOD=refs.astype(str), EDITION=int((last+lag).strftime("%Y%m")),
                                        OBS_VALUE=[base] + [100.] * (periods-2) + [104.])))
    x = pd.concat(panels)
    assert inf.vintages(x, freq) == {last: ((last+1).end_time.normalize(), 4.)}
    assert inf.vintages(x.drop(index=0), freq) == {}
    assert inf.vintages(x.drop(index=periods-2), freq) == {}
    assert inf.vintages(panels[-1], freq) == {}
    x.loc[x.index == periods-1, "OBS_VALUE"] = 70.
    assert inf.vintages(x, freq) == {}


def test_older_releases_cannot_replace_an_updated_reference():
    # Selected month 1 arrives at its assumed day 75, by which time the month 2
    # panel already shows month 2. A batch edition contributes its newest print.
    earlier = pd.Period("2020-01")
    date = pd.Timestamp("2020-03-31")
    lag = pd.Series({earlier: 1.})
    states = inf.local_tape("DE", None, lag, {earlier+1: (date, 5.)})
    assert len(states) == 1 and states[0]["reference"] == "2020-02"
    assert states[0]["label"] == "above4" and states[0]["source"] == "OECD"
    states = inf.local_tape("DE", None, lag, {earlier: (date, 1.), earlier+1: (date, 3.)})
    assert len(states) == 1 and states[0]["label"] == "2to4"
    states = inf.local_tape("DE", None, lag, {})
    assert states[0]["release"] == earlier.end_time.normalize() + 75 * inf.DAY
    assert inf.local_tape("NZ", None, lag, {}) == []  # no use of intra-quarter fills


def test_no_change_to_earlier_dates_when_foreign_print_added():
    releases = pd.DataFrame(dict(event=["GB_CPI", "GB_CPI", "JP_CPI", "CA_CPI"],
                                 release_local_date=["2020-05-12", "2020-06-12", "2020-06-15", "2020-06-16"],
                                 actual=[1., 5., 3., 0.1], level_unit="percent",
                                 actual_basis="calendar_first_proxy"))
    lag = pd.Series({pd.Period("2020-01"): 2., pd.Period("2020-03"): 4.})
    states = inf.local_tape("GB", releases, lag, {})
    assert sorted(row["source"] for row in states) == ["C03", "C03", "ONS"]
    days = pd.date_range("2020-04-01", "2020-09-01")
    first = inf.daily(pd.DataFrame(inf.local_tape("GB", releases.iloc[:1], lag, {})), days)
    updated = inf.daily(pd.DataFrame(states), days)
    pd.testing.assert_frame_equal(first.loc[:"2020-06-12"], updated.loc[:"2020-06-12"])
    assert updated.GB.loc["2020-06-13"] == "above4" and pd.isna(updated.GB.iloc[-1])
    assert inf.local_tape("IN", releases, lag, {}) == []
    assert inf.local_tape("JP", releases, lag, {})[0]["source"] == "BIS"


def _table(year, changes):
    rows = "".join(f"<tr><td>{d}</td><td>{inc}</td><td>{dec}</td><td>...</td></tr>"
                   for d, inc, dec in changes)
    return f"<h4>{year}</h4><tbody>{rows}</tbody>"


def test_fed_uses_announcement_day_including_emergencies_and_hold_timeout():
    html = (_table(2004, [("December 14", 25, 0)]) +
            _table(2008, [("January 22", 0, 75), ("October 8", 0, 50)]) +
            _table(2020, [("March 4<a>*</a>", 0, 50), ("March 16", 0, 100)]) +
            _table(2022, [("March 17", 25, 0)]))
    calendar = pd.DataFrame(dict(bank="Fed", action=["hold", "hike", "hold"],
                                 date=["2020-04-29", "2022-03-16", "2022-05-05"]))
    ledger = pd.DataFrame(inf.fed_changes(html, calendar))
    states = inf.daily(ledger, pd.date_range("2020-03-01", "2023-01-01")).fed
    assert states.loc["2020-03-03"] == "holding"
    assert states.loc["2020-03-04":"2020-12-15"].eq("cutting").all()
    assert states.loc["2020-12-16":"2022-03-16"].eq("holding").all()
    assert states.loc["2022-03-17":"2022-12-16"].eq("hiking").all()
    assert states.loc["2022-12-17"] == "holding"
    with pytest.raises(ValueError, match="matching"):
        inf.fed_changes(html.replace("March 17", "March 18"), calendar)
    with pytest.raises(ValueError, match="Unmatched"):
        inf.fed_changes(html, calendar.query("action == 'hold'"))


def test_bis_accepts_only_monthly_yoy_and_public_status(tmp_path):
    frame = pd.DataFrame(dict(REF_AREA=["XM", "XM", "XM"], TIME_PERIOD=["2020-01", "2020-02", "2020"],
                              FREQ=["M", "M", "A"], UNIT_MEASURE=771, UNIT_MULT=0, OBS_CONF="F",
                              OBS_STATUS=["A", "M", "A"], OBS_VALUE=[2., np.nan, 3.]))
    path = tmp_path / "data.csv"
    frame.to_csv(path, index=False)
    rates = inf.bis_rates(path)
    assert rates.shape == (2, 1) and rates.EA.iloc[0] == 2. and pd.isna(rates.EA.iloc[1])
    for key, invalid in (("UNIT_MEASURE", 628), ("OBS_CONF", "C"), ("OBS_STATUS", "B")):
        frame.assign(**{key: invalid}).to_csv(path, index=False)
        with pytest.raises(ValueError, match="BIS"):
            inf.bis_rates(path)


def test_source_halts_on_redirect_or_changed_pin(tmp_path, monkeypatch):
    def unavailable(url, timeout, allow_redirects):
        assert url == inf.SOURCES["macro_cpi_events.csv"] and not allow_redirects
        return SimpleNamespace(status_code=307)
    monkeypatch.setattr(inf.requests, "get", unavailable)
    with pytest.raises(OSError, match="307"):
        inf.inputs(tmp_path, tmp_path, fetch=True)
    (tmp_path / "macro_cpi_events.csv").write_text("new file")
    with pytest.raises(ValueError, match="Changed input"):
        inf.inputs(tmp_path, tmp_path, fetch=False)


def test_replay_archive_rejects_early_use_and_shifted_dates(tmp_path, monkeypatch):
    monkeypatch.setattr(inf, "COUNTRIES", ["US", "DE"])
    monkeypatch.setattr(inf, "START", "2020-03-30")
    monkeypatch.setattr(inf, "AS_OF", "2020-04-03")
    path = tmp_path / "inflation_events.csv.gz"
    event = pd.DataFrame([
        ("fed", "2020-03-15", "2020-12-16", "cutting", "Fed", "2020-03-16", ""),
        ("US", "2020-04-01", "2020-06-03", "below2", "CPIAUCNS", "", "2020-03"),
        ("DE", "2020-03-31", "2020-05-31", "2to4", "OECD", "", "2020-01"),
    ], columns=["key", "release", "expires", "label", "source", "effective", "reference"])
    event.to_csv(path, index=False)
    file = tmp_path / "inflation.csv.gz"
    panel = pd.DataFrame(dict(date=pd.date_range(inf.START, inf.AS_OF), fed="cutting",
                              US=["", "", "", "below2", "below2"], DE=["", "", "2to4", "2to4", "2to4"]))
    panel.to_csv(file, index=False)
    assert inf.verify(tmp_path) == {"fed": 5, "US": 2, "DE": 3}
    panel.assign(US="below2").to_csv(file, index=False)
    with pytest.raises(ValueError, match="Daily regime"):
        inf.verify(tmp_path)
    panel.to_csv(file, index=False)
    event.loc[2, "release"] = "2020-03-30"
    event.to_csv(path, index=False)
    with pytest.raises(ValueError, match="clock"):
        inf.verify(tmp_path)
