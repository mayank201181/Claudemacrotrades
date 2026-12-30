"""Synthetic tests only. No research outcomes or public data downloads."""

from io import BytesIO
import json

import numpy as np
import pandas as pd
import pytest

from . import external as ex


def issue_table(days):
    levels = np.repeat(np.arange(1, 8, dtype=float)[None, :], len(days), axis=0)
    table = pd.DataFrame(levels, index=days, columns=ex.HORIZONS)
    table["published_utc"] = days.tz_localize("UTC") + pd.Timedelta(hours=15)
    return table


def test_revision_uses_identical_six_calendar_dates():
    days = pd.date_range("2015-01-01", periods=5)
    sample = issue_table(days)
    # Remove the old first and new final dates from the comparison. The
    # two seven-day totals alone would imply a revision of +40 HDD.
    sample.loc[days[0], "d0"] = 60
    sample.loc[days[1], ex.HORIZONS] = [2, 3, 4, 5, 6, 7, 100]
    revised = ex.revisions(sample, "synthetic")
    assert revised.loc[days[1], "value"] == 0
    assert revised.loc[days[1], "total"] == 127
    assert revised.loc[days[1], "known"] == days[1]
    # A future publication cannot change the first available revision.
    pd.testing.assert_frame_equal(ex.revisions(sample.head(2), "synthetic"), revised.head(1))


def test_missing_weekend_or_partial_bulletin_breaks_pair():
    days = pd.date_range("2015-01-01", periods=8)
    sample = issue_table(days)
    assert days[3].weekday() == 6
    sample = sample.drop(days[3])
    sample.loc[days[6], "d6"] = -9999
    out = ex.revisions(sample, "synthetic")
    assert out.index.tolist() == [days[1], days[2], days[5]]
    assert out.value.eq(-6).all()


def test_noaa_checks_actual_posting_against_daylight_saving_time():
    days = pd.to_datetime(["2017-01-05", "2017-07-05", "2017-07-06", "2017-07-07",
                           "2017-07-08", "2017-07-09", "2017-07-10"])
    sample = issue_table(days).drop(columns="published_utc")
    sample["region"] = "conus"
    sample = sample.rename_axis("issue_date").reset_index()
    archive = pd.DataFrame({
        "issue_date": days, "status": "ok", "posting": "same_day",
        "n_missing_cells": 0, "total_mismatches": 0,
        "last_modified_utc": ["2017-01-05T16:00:00Z", "2017-07-05T16:00:00Z",
                              "2017-07-06T14:00:00Z", "2017-07-07T14:00:00Z",
                              "2017-07-08T14:00:00Z", "2017-07-09T01:00:00Z",
                              "2017-07-10T15:59:59Z"],
    })
    archive.loc[2, "posting"] = "batch_rewrite"
    archive.loc[3, "n_missing_cells"] = 1
    archive.loc[4, "total_mismatches"] = 1
    assert ex.us_issues(sample, archive).index.tolist() == [days[0], days[6]]


def test_europe_forecast_requires_archive_before_noon_and_matching_dates(monkeypatch):
    pins = {"20190102": ("2019-01-02T14:00:00Z", "synthetic")}
    monkeypatch.setattr(ex, "GEFS_SNAPSHOTS", pins)
    issue = dict(model="GEFS", run_id="20190102_00", members=10,
                 fetched_utc="2019-01-02T12:00:00Z",
                 dates=list(pd.date_range("2019-01-02", periods=7).strftime("%Y-%m-%d")),
                 hdd_mean=[10] * 7)

    def parse():
        return ex.european_issues({"gefs_20190102": json.dumps(issue)})

    assert parse().d6.iloc[0] == 10
    pins["20190102"] = ("2019-01-02T17:00:00Z", "synthetic")
    with pytest.raises(ValueError, match="GEFS"):
        parse()
    pins["20190102"] = ("2019-01-02T14:00:00Z", "synthetic")
    issue["dates"][0] = "2019-01-01"
    with pytest.raises(ValueError, match="GEFS"):
        parse()


def test_observed_week_requires_seven_contiguous_days_and_applies_lag():
    days = pd.date_range("2010-01-01", periods=15)
    series = pd.Series(10., index=days).drop(days[7])
    observed = ex._week(series, 3, "synthetic")
    assert observed.index.tolist() == [days[6], days[14]]
    assert observed.value.eq(70).all()
    assert observed.known.iloc[0] == days[9]
    last = pd.Series(1., index=pd.date_range(ex.CUT - pd.Timedelta(days=10), ex.CUT))
    assert ex._week(last, 3, "synthetic").known.max() == ex.CUT


def test_noaa_station_membership_and_floor_before_averaging():
    days = pd.date_range("2010-01-01", periods=9)
    raw = {}
    for (symbol, code), temp in zip(ex.STATIONS.items(), [55., 45., 75.]):
        sample = pd.DataFrame(dict(date=days, tmin=temp - 1, tmax=temp + 1, station_id=code))
        if symbol == "FRA":
            sample.loc[0, "tmin"] = 70  # inverted extremes
        if symbol == "AMS":
            sample = sample.iloc[:-1]  # unreported day
        buf = BytesIO()
        sample.to_parquet(buf)
        raw[symbol] = buf.getvalue()
    result = ex.station_hdd(raw)
    assert result.index.tolist() == [days[7]]
    assert result.value.iloc[0] == 70
    raw["AMS"] = raw["CDG"]
    with pytest.raises(ValueError, match="Station"):
        ex.station_hdd(raw)


def test_gie_does_not_backfill_and_preserves_first_captured_quote(monkeypatch):
    days = pd.date_range("2009-01-01", periods=3200)
    friday = days[days.weekday == 4][-1]
    key = f"{friday:%Y%m%d}"
    published = (friday + pd.Timedelta(days=2)).strftime("%Y-%m-%dT10:00:00Z")
    pins = {key: (published, "synthetic")}
    monkeypatch.setattr(ex, "GIE_SNAPSHOTS", pins)
    check = pd.Series(50., index=days, name="full").rename_axis("gasDayStart")
    values = check.to_list()
    values[1] = None
    data = {"countries": {"EU": {"start": "2009-01-01", "values": values}}}
    raw = {"eu_check": check.to_csv().encode(), "eu": json.dumps(data)}
    values[days.get_loc(friday)] = 49.
    data["updated"] = published
    raw["gie_" + key] = json.dumps(data)
    out = ex.storage(raw)
    assert days[1] not in out.index
    assert out.loc[friday, "value"] == 49
    assert out.loc[friday, "known"] == friday + pd.Timedelta(days=3)
    pins[key] = ((friday + pd.Timedelta(days=4)).strftime("%Y-%m-%dT00:00:00Z"), "synthetic")
    with pytest.raises(ValueError, match="timestamp"):
        ex.storage(raw)


def test_singapore_units_date_previous_week_and_independent_reconciliation(monkeypatch):
    dates = pd.date_range("2018-02-08", periods=3, freq="W-THU")
    monkeypatch.setattr(ex, "SG_RELEASES", dates)
    raw = {}
    descriptions = ["为2100万桶，上周为2050万桶", "减少400000桶，至2060万桶",
                    "增加10万桶，至2080万桶"]
    for day, description in zip(dates, descriptions):
        text = f"新加坡企业发展局：截至2月{day.day-1}日，新加坡燃料油库存{description}。"
        raw[f"sg_{day:%Y%m%d}"] = f"datetime,content\n{day:%Y-%m-%d} 16:00:00,{text}\n".encode()
    out = ex.singapore(raw)
    assert out.value.tolist() == [21000., 20600.]  # third row inconsistent
    assert out.known.tolist() == list(dates[:2])
    assert ex._sg_quote(text, dates[1], dates[1]) is None
    assert ex._sg_quote(text.replace("燃料油", "轻质馏分油"), dates[2], dates[2]) is None
    assert ex._sg_quote(text.replace("2080", "208"), dates[2], dates[2]) is None


def test_pinned_sources_and_archive_integrity(tmp_path):
    for url in ex.sources().values():
        assert url.startswith(ex.GH)
        assert len(url.split("/")[5]) == 40
    with pytest.raises(ValueError, match="digest"):
        ex.freight({"bdti": b"test", "bdti_manifest": '{"BDTI.csv": {"sha256": "other"}}'})
    with pytest.raises(FileNotFoundError):
        ex.load(tmp_path, offline=True)


def test_freight_requires_explicit_route_unit_and_positive_weekday():
    days = pd.bdate_range("2010-01-01", periods=1010)
    bdti = b"Date,Close\n2010-01-01,2\n"
    digest = ex.sha256(bdti.replace(b"\n", b"\r\n")).hexdigest()
    routes = pd.DataFrame(dict(label="TANK_VLCC_USG_THAILAND", unit="usd", date=days, rate=1))
    more = pd.DataFrame([
        ["TANK_AFRAMAX_USG_UKCM", "ws", "2010-01-04", 7],
        ["TANK_AFRAMAX_USG_UKCM", "tce", "2010-01-04", 5],
        ["TANK_AFRAMAX_USG_UKCM", "ws", "2010-01-05", 0],
        ["TANK_AFRAMAX_USG_UKCM", "ws", "2010-01-09", 9],
        ["LNG_BROKER_TCE_US_GULF_TO_EUROPE", "usd", "2010-01-04", 13],
    ], columns=routes.columns)
    more["date"] = pd.to_datetime(more["date"])
    raw = {
        "bdti": bdti,
        "bdti_manifest": json.dumps({"BDTI.csv": {"rows": 1, "sha256": digest}}),
        "broker": pd.concat([routes, more]).to_csv(index=False).encode(),
        "vlcc_check": pd.DataFrame(dict(date=days, lumpsum_usd_million=1)).to_csv(index=False).encode(),
    }
    f = ex.freight(raw)
    assert f["aframax"].value.tolist() == [7]
    assert f["aframax"].known.iloc[0] == pd.Timestamp("2010-01-05")
    assert f["lng_freight"].known.iloc[0] == pd.Timestamp("2010-01-08")
    assert f["vlcc"].shape == (1010, 3)


def test_cpc_rejects_forecast_file_from_different_day():
    record = dict(url="/daily_forecasts_7day/2010/01/02/UtilityGas.Heating.txt",
                  status=200, sha256="example", last_modified_utc="2010-01-02T14:00:00Z")
    raw = {"us_manifest": json.dumps(record).encode()}
    table = pd.DataFrame([dict(issue_date=pd.Timestamp("2010-01-01"), http_status=200,
                               sha256="example", last_modified_utc="2010-01-02T14:00:00Z")])
    with pytest.raises(ValueError, match="receipt mismatch"):
        ex._us_check(raw, None, table)
