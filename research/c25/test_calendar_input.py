"""Small public-calendar timing and orientation checks, no quotes or model data."""
import pandas as pd
import numpy as np
import pytest

if __package__:
    from . import calendar_input as cal
else:
    import calendar_input as cal


def frame(events):
    e = events.frame()
    for col in ["earliest_utc", "public_by_utc"]:
        e[col] = pd.to_datetime(e[col], utc=True)
    e["action"] = pd.to_numeric(e.action, errors="coerce")
    return e


def cuts(hour, days=4):
    return pd.date_range("2016-10-10", periods=days, tz="UTC") + pd.Timedelta(hours=hour)


def test_close_and_home_market():
    a = cal.Archive()
    a.add("US", "2016-10-11T13:30:00Z", "payrolls", "A")
    a.add("JP", "2016-10-11T04:00:00Z", "BoJ", "B", off=True, action="cut")
    a.add("EA", "2016-10-12T13:30:00Z", "CPI", "C")
    e = frame(a)
    asia = cal._attach("TOPIX", cuts(6), e, None)
    eu = cal._attach("SX5E", cuts(16), e, None)
    assert asia.event_name.tolist() == ["", "", "US payrolls", ""]
    assert asia.action_name.tolist() == ["", "JP BoJ off-cycle cut", "", ""]
    assert eu.event_name.tolist() == ["", "US payrolls", "EA CPI", ""]
    assert not eu.action.fillna(0).any()
    assert np.isnan(eu.scheduled[0]) and np.isnan(asia.action[0])


def test_close_is_inclusive_and_duplicate_date_is_not_a_second_signal():
    a = cal.Archive()
    a.add("US", "2016-10-11T20:00:00Z", "FOMC", "A", action="hike")
    a.add("US", "2016-10-11T21:00:00Z", "FOMC", "B", action="cut")
    a.add("US", "2016-10-11T20:00:01Z", "retail", "C")
    e = frame(a)
    x = cal._attach("SPX", cuts(20), e, None)
    assert x.event_name.tolist() == ["", "US FOMC", "US retail", ""]
    assert x.action_name[1] == "US FOMC hike"
    assert x.action[2] == 0


def test_uncertain_policy_and_unknown_are_not_false():
    a = cal.Archive()
    a.add("SG", "2016-10-11T15:59:59Z", "MAS", "A", action="slope", bounded=True)
    a.add("US", "2016-10-13T02:00:00Z", "FOMC", "B", action="unknown")
    e = frame(a)
    same = cal._attach("STI", cuts(21), e, None)
    split = cal._attach("STI", cuts(9), e, None)
    assert same.action_name[1] == "SG MAS slope"
    assert not split.action.fillna(0).any()
    assert np.isnan(split.action[2])
    assert np.isnan(split.action[3]) and split.scheduled[3] == 1


def test_inventory_scope_and_missing_history():
    a = cal.Archive()
    a.add("US", "2016-10-11T15:30:00Z", "EIA crude", "A")
    a.add("US", "2016-10-12T15:30:00Z", "EIA gas", "B")
    e = frame(a)
    for symbol in ["BRENT", "WTI"]:
        assert cal._attach(symbol, cuts(20), e, None).event_name[1:].tolist() == ["US EIA crude", "", ""]
    assert cal._attach("NG", cuts(20), e, None).event_name[2] == "US EIA gas"
    assert not cal._attach("SPX", cuts(20), e, None).scheduled[1:].any()
    assert cal._attach("SPX", cuts(20) - pd.Timedelta(days=365*11), e, None).scheduled.isna().all()


def test_decorate_preserves_duplicate_index_and_lags_carry(tmp_path):
    a = cal.Archive()
    a.add("EA", "2016-10-11T15:00:00Z", "ECB", "x", action="hike")
    a.frame().to_csv(tmp_path / cal.FILES[0], index=False)
    pd.DataFrame({"market": ["EUR"]*3, "asof_utc": ["2016-10-10", "2016-10-11", "2016-10-12"],
                  "carry": [1, -1, None]}).to_csv(tmp_path / cal.FILES[1], index=False)
    bars = pd.DataFrame({"market": ["EUR"]*4 + ["SPX"]*4, "close_utc": [*cuts(21), *cuts(20)]},
                        index=[1, 3, 5, 4]*2).iloc[::-1]
    result = cal.decorate(bars, tmp_path)
    pd.testing.assert_index_equal(bars.index, result.index)
    assert result.iloc[:4].carry.isna().all()
    np.testing.assert_allclose(result.iloc[4:].carry, [np.nan, -1, 1, np.nan], equal_nan=True)
    assert result.iloc[6].action == 1
    assert result.iloc[7].event_name == ""
    with pytest.raises(ValueError):
        cal.decorate(pd.concat([bars, bars.iloc[:1]]), tmp_path)


def test_rate_lag_and_expiry():
    days = pd.date_range("2001-01-01", periods=7)
    test = pd.Series([1.0, 2.0], index=[days[0], days[4]])
    np.testing.assert_allclose(cal._asof(test, days, 2), [np.nan, 1., 1., np.nan, np.nan, 2., 2.],
                               equal_nan=True)


def test_market_map():
    symbols = cal.FX + """
    US2 US5 US10 US30 DE2 DE10 UK10 JP10 AU10 BRENT WTI NG TTF GOLD SILVER COPPER VIX
    SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI
    BOVESPA DJI SOX TSX CAC SMI IBEX SENSEX SHCOMP MXX KOSDAQ AEX""".split()
    assert all("US" in cal.issuers(k) for k in symbols)
    assert cal.issuers("TTF") == {"EA", "US"}
    assert cal.issuers("JCI") == {"ID", "US"}
    assert cal.issuers("TWD") == {"TW", "US"}


def test_carry_direction_publication_and_stale_transition(tmp_path):
    from zipfile import ZipFile
    # Synthetic policy panel, no live or historical observations.
    areas = sorted({"US", "XM"} | {cal.CCY[m] for m in cal.FX if m not in {"EUR", "SGD", "TWD"}})
    rows = ["STRUCTURE,STRUCTURE_ID,ACTION,FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE,UNIT_MULT"]
    for c in areas:
        rows.append(f"dataflow,WS_CBPOL,I,D,{c},2014-03-27,{1 if c == 'US' else 2},0")
    with ZipFile(tmp_path / "rates.zip", "w") as f:
        f.writestr("mock.csv", "\n".join(rows))
    (tmp_path / "sora.csv").write_text("value_date,publication_date,sora_pct\n2014-03-26,2014-03-27,2\n")
    (tmp_path / "taiwan.csv").write_text("period,discount\n2014Q1,2\n")
    panel = cal.carry_states(tmp_path, {"2014-03-27": 2.}).set_index(["market", "asof_utc"]).carry
    start, expiry = pd.Timestamp("2014-03-28"), pd.Timestamp("2014-04-11")
    assert panel.loc[("EUR", start)] == 1
    for m in ["JPY", "SGD", "TWD"]:
        assert panel.loc[(m, start)] == -1
        assert pd.isna(panel.loc[(m, expiry)])
