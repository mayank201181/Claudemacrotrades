"""Offline checks for the Asia flows supplement."""
import base64
import csv
import gzip
import json
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pytest

from asiaflows import build
from asiaflows import history as h


def test_seed_stops_before_live_and_does_not_repair_a_gap():
    flow = h.join_rows("kr_foreign_kospi", [("2019-01-02", 1., "2019-01-02")], "Naver")
    assert len(flow.days) == 3464
    assert h.iso(flow.days[0]) == "2005-01-03"
    assert np.isnan(flow.values).sum() == 13
    assert flow.values[0] == 96.85
    assert h.iso(flow.days[-2]) == "2018-12-28"
    day = h.iso(flow.days[-2])
    overlap = h.join_rows("kr_foreign_kospi", [(day, None, day)], "Naver")
    assert len(overlap.days) == 3463 and np.isnan(overlap.values[-1])
    gap = h.join_rows("kr_foreign_kospi", [("2019-01-03", 1., "2019-01-03")], "Naver")
    assert h.iso(gap.days[-2]) == "2019-01-02" and np.isnan(h.window(gap.values, 5)[0][-1])
    with pytest.raises(ValueError):
        h.join_rows("test", [(day, 1, "2001-01-01")], "test")


@pytest.mark.parametrize("weekly,span,minimum,width", [(False, 250, 120, 5), (True, 52, 30, 4)])
def test_scale_before_window_and_limited_to_trailing_slots(weekly, span, minimum, width):
    values = [1.] * (minimum + width - 1) + [-3.] * width
    amounts, size = h.window(values, width, weekly)
    assert np.isnan(size[-2]) and size[-1] == 3
    assert amounts[-1] == -3 * width
    more = h.window(values + [1e6] * 10, width, weekly)
    np.testing.assert_equal(more[1][:len(size)], size)
    assert h.window([1e6] + [1] * (span + width - 1) + [-3] * width, width, weekly)[1][-1] == 3
    values[width] = None
    assert np.isnan(h.window(values, width, weekly)[1][-1])
    assert np.isnan(h.window([0] * (minimum + width) + [1] * width, width, weekly)[1][-1])


@pytest.mark.parametrize("freq", list(h.WINDOWS))
def test_sums_match_tab_and_no_window_can_jump_a_missing_report(freq):
    values = [round((i % 23 - 11) / 17, 2) for i in range(576)]
    values[311] = None
    for w in h.WINDOWS[freq]:
        sums, size = h.window(values, w, freq == "weekly")
        np.testing.assert_equal(sums, np.asarray(build.rolling(values, w), dtype=float))
        assert np.isnan(size[311:311+w]).all()
        assert np.isfinite(size[311+w])


def test_prior_only_same_side_midrank_and_minimum():
    a = np.array([1.] * 90 + [-1.] * 20 + [-2.] * 20 + [-4.] * 20 + [-2.])
    assert h.percentile(a, a) == (50, 60)
    assert h.percentile(a, a, 91) == (None, 59)
    assert h.percentile(-a, -a) == (50, 60)
    ratio = np.full(len(a), 1.)
    ratio[-1] = 1.01
    assert h.percentile(ratio, a) == (100, 60)
    ratio[-2] = np.nan
    assert h.percentile(ratio, a) == (None, 59)
    a[-1] = 0
    assert h.percentile(a, a) == (None, 0)


def test_exact_edges_disjoint_times_and_episode_peaks():
    sizes = np.array([.1, .5, 1, 2, 3] * 2 + [0., np.nan])
    a = np.array([-1.] * 5 + [1.] * 5 + [0., 1.])
    assert h.bands(a, sizes).tolist() == [*range(10), -1, -1]
    assert h.separate([0, 1, 4, 5, 8, 9, 14], 5).tolist() == [0, 5, 14]
    a = np.array([-1., -1., 1., -1., 1., -1., 1.])
    assert h.episodes(a, np.array([2., 3., 4., 3., .4, 5., 10.]), 3) == [[5, 4, 0, 5], [2, 1, 2, 2]]
    assert h.episodes(a, np.array([2., 3., 4., 3., .4, .1, 10.]), 3) == [[2, 1, 2, 2], [1, 3, 0, 3]]


def tab_rows(spec, count=90):
    """Real tab aggregation and publication dates, with synthetic flows."""
    src = spec["src"]
    start = {"kospi": "2019-01-02", "kosdaq": "2019-01-02", "nsdl": "2023-12-29",
             "twse": "2024-01-02", "mof": "2023-01-07"}.get(src, "2026-01-01")
    first = date.fromisoformat(start)
    days = [first + timedelta(days=i) for i in range(count * 8)]
    if src == "mof":
        days = days[::7]
    elif src == "nsdl":
        days = [d for d in days if h.context._open(d, "XNSE")]
    else:
        days = [d for d in days if d.weekday() < 5]
    rows = [(str(d), None if i == count - 35 else round(((i * 17) % 43 - 21) / 3, 2))
            for i, d in enumerate(days[:count])]
    panel = dict(build.stats(spec, rows, {}, days[count]), id=spec["id"])
    reports = {str(days[i + int(src == "nsdl")]): {spec["key"]: value} for i, (_, value) in enumerate(rows)}
    return panel, dict(raw={src: reports}, closed_days={})


@pytest.mark.parametrize("spec", build.SERIES, ids=lambda x: x["id"])
def test_complete_tab_parity_and_reject_same_day_revision(spec):
    panel, state = tab_rows(spec)
    flow = h.live_flows(spec, panel, state, {})
    for w, key in zip((1, panel["n_short"], panel["n_mid"], panel["n_long"]),
                      ("last", "sum_short", "sum_mid", "sum_long")):
        assert h.number(h.window(flow.values, w)[0][-1], 2) == panel[key]
    assert (panel["sum_long"] is None) == (spec["freq"] == "daily")
    with pytest.raises(ValueError, match="totals"):
        h.live_flows(spec, dict(panel, sum_mid=panel["sum_mid"] + .01), state, {})


def test_source_and_coverage_for_every_historical_prefix():
    paths = list(h.SEED.glob("*.csv"))
    assert sum(path.stat().st_size for path in paths) < 1_500_000
    assert set(h.REFERENCE) == {s["id"] for s in build.SERIES}
    expected = {
        "kr_foreign_kospi": ("2005-01-03", 3463, 13), "kr_foreign_kosdaq": ("2005-01-03", 3463, 13),
        "kr_retail_kospi": ("2009-03-23", 2419, 0), "kr_inst_kospi": ("2009-03-23", 2419, 0),
        "tw_foreign": ("2004-05-03", 4851, 396), "in_fpi_equity": ("2009-12-31", 3453, 80),
        "in_fpi_debt": ("2021-04-01", 677, 11),
    }
    assert {p.stem for p in paths} == set(expected)
    for path in paths:
        with path.open() as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames == ["date", "usd_mn", "known", "source"]
            rows = list(reader)
        assert (rows[0]["date"], len(rows), sum(not r["usd_mn"] for r in rows)) == expected[path.stem]
        assert all(a["date"] < b["date"] for a, b in zip(rows, rows[1:]))
        assert all(h.ordinal(r["date"]) <= h.ordinal(r["known"]) and r["source"] in h.SOURCES for r in rows)
        # The newest observation of the seed may later be replaced by the live backfill.
        end = rows[-1]
        f = h.join_rows(path.stem, [(end["date"], -99., end["known"])], "Live")
        assert len(f.days) == len(rows) and f.values[-1] == -99.


def test_gates_venues_and_late_november_reconciliation():
    assert h.published("ph", "2026-12-21") == h.published("ph", "2026-12-25") == "2026-12-25"
    assert h.published("nsdl", "2026-12-23", "2026-12-24") == "2026-12-24"
    with pytest.raises(ValueError):
        h.published("nsdl", "2026-12-23", "2026-12-23")
    assert h.published("mof", "2026-12-19") == "2026-12-24"
    assert h.published("mof", "2026-05-02") == "2026-05-14"  # Golden Week
    assert h.published("ksd", "2026-11-26") == "2026-12-01"
    f = h.join_rows("test", [(d, 1., h.published("ksd", d)) for d in ("2026-11-26", "2026-11-27")], "KSD")
    assert [h.iso(x) for x in f.known] == ["2026-12-01"] * 2


def timeline(n, start="2022-01-01"):
    return np.arange(h.ordinal(start), h.ordinal(start) + n)


def test_first_strictly_later_close_next_two_and_five_and_currency_sign():
    d = timeline(14)
    tape = h.Tape({h.iso(k): float(i * i) for i, k in enumerate(d)}, "yield")
    # The figure dated d0 came out on d2. Enter d3, never d0 or d2.
    for horizon in (2, 5):
        move = tape.after(d[[2, -1]], horizon)
        assert move.start[0] == 3 and move.end[0] == 3 + horizon
        assert move.value[0] == (3 + horizon) ** 2 - 9
        assert np.isnan(move.value[1])
    values = {h.iso(k): np.exp(i / 100) for i, k in enumerate(d)}
    assert h.Tape(values, "fx").after(d[:1], 2).value[0] == pytest.approx(-2.)
    during, _ = tape.during(d[[5]], d[[1]], False)
    assert during.value[0] == 24
    missing = h.Tape({k: x for k, x in values.items() if k != h.iso(d[5])})
    assert np.isnan(missing.during(d[[5]], d[[1]], False)[0].value[0])
    assert missing.during(d[[5]], d[[1]], True)[0].value[0] == pytest.approx(3.)


def test_noon_and_new_york_never_mix_or_use_incomplete_closes():
    d = timeline(15, "2024-03-06")
    fx = h.currency_tape({h.iso(k): 11. + i for i, k in enumerate(d[:7])},
                         {h.iso(k): 25. + i for i, k in enumerate(d[7:])})
    assert h.iso(fx.days[7]) == h.NY_START
    assert h.iso(fx.available[0]) == "2024-03-20"
    move = fx.after(d[[2, 3, 4, 5, 6]], 2)
    assert np.isfinite(move.value).tolist() == [True, True, False, False, True]
    assert np.isnan(fx.during(d[[7]], d[[6]], False)[0].value[0])
    assert h.price_cut(datetime(2026, 7, 1, 20, 59, tzinfo=timezone.utc)) == date(2026, 6, 30)
    assert h.price_cut(datetime(2026, 7, 1, 21, tzinfo=timezone.utc)) == date(2026, 7, 1)
    assert h.price_cut(datetime(2026, 1, 2, 21, 59, tzinfo=timezone.utc)) == date(2026, 1, 1)


def test_match_is_earlier_ordinary_in_the_same_move_bucket_and_era():
    d = timeline(230)
    a = np.ones(len(d))
    assert np.flatnonzero(h.ordinary(a))[0] == 60
    assert np.flatnonzero(h.ordinary(a, weekly=True))[0] == 52
    z = np.ones(len(d))
    i = 180
    assert h.match(d, d - 1, z, a)[i] == i - 45
    assert h.match(d, d - 60, z, a)[i] == i - 61
    a[135] = 55.  # outside the earlier middle half
    z[134] = 1.51  # outside the caliper
    z[133] = .5
    z[60:133] = -.8
    assert h.match(d, d - 1, z, a)[i] == 133
    z[i], z[133] = .26, .25
    assert h.match(d, d - 1, z, a)[i] == -1
    z[i], z[133] = 2., 1.99
    assert h.match(d, d - 1, z, a)[i] == -1
    split = timeline(230, "2018-08-01")
    assert h.match(split, split - 1, np.ones(len(d)), a)[i] == -1
    old = np.r_[d[:140], d[140:] + 1462]
    assert h.match(old, old - 1, np.ones(len(d)), a)[i] == -1


def test_verdict_has_both_cost_and_paired_interval_filters():
    a = np.ones(20)
    assert h.verdict(a[:9], -a[:9], .1) is None
    assert h.verdict(a, 0 * a, 1.) == "none"
    assert h.verdict(a, 0 * a, .99) == "higher"
    assert h.verdict(-a, 0 * a, .99) == "lower"
    assert h.verdict(np.r_[a[:11], -a[:9]], a * 0, .01) == "none"


def sample_flow(n=370, weekly=False):
    d = timeline(n * (7 if weekly else 1), "2021-01-02")[::7 if weekly else 1]
    a = np.random.default_rng(46).normal(size=n).round(2)
    a[::29] = -8.
    return h.Flows(d, d + (5 if weekly else 0), a, ["Fixture"])


def sample_tapes(days):
    days = np.arange(days[0] - 30, days[-1] + 2)
    change = np.random.default_rng(99).normal(0, .01, size=len(days)).cumsum()
    return tuple(h.Tape({h.iso(day): float(np.exp(x) * base) for day, x in zip(days, change)}, kind)
                 for base, kind in [(432165.78, "index"), (789765.45, "fx")])


def test_advancing_time_never_changes_known_scores_or_matches():
    f = sample_flow()
    before = h.Study(f, 5, False, *sample_tapes(f.days), .2)
    assert (before.pair[:300] >= 0).any()
    f.values[300:] = 9999.
    # A different future tape and flows must not change any earlier pairing.
    ix, fx = sample_tapes(f.days[:300])
    after = h.Study(f, 5, False, ix, fx, .2)
    np.testing.assert_equal(before.pair[:300], after.pair[:300])
    np.testing.assert_equal(before.size[:300], after.size[:300])
    hit = np.flatnonzero(before.pair >= 0)
    assert np.all(before.gate[before.pair[hit]] <= before.gate[hit] - 45)
    assert np.all(before.gate[before.pair[hit]] < before.flow.days[hit - 5])
    values = np.ones(len(f.days))
    # Even a valid ordinary match may not supply a result that was not yet known.
    assert len(before.paired(hit, values, f.days + 2000)[0]) == 0


def test_following_reports_start_after_publication_and_batch_once():
    f = sample_flow(180)
    f.known[:5] = f.days[4]
    f.values[:10] = [4., 3., 2., 1., 4., 1., 1., 1., 1., 1.]
    v, known = h.following(f, f.known)
    assert v[:5].tolist() == [5.] * 5 and known[0] == f.days[9]
    study = h.Study(f, 1, False, *sample_tapes(f.days), .2)
    row = study.summary(np.arange(5), 10)
    assert (row["days"], row["share"], row["times"]) == (5, 50, 5)
    assert row["ix"][1][2] == row["fx"][2][2] == row["same"][0] == 1
    assert row["same"][1] == 100
    f.values[9] = np.nan
    assert np.isnan(h.following(f, f.known)[0][0])


def test_weekly_chart_uses_the_actual_market_day_and_bond_units():
    f = sample_flow(130, weekly=True)
    d = np.arange(f.days[0] - 30, f.days[-1])
    trading = [x for x in d if date.fromordinal(int(x)).weekday() < 5]
    market = h.Tape({h.iso(x): float(i) for i, x in enumerate(trading)}, "yield")
    spec = next(s for s in build.SERIES if s["id"] == "jp_nonres_bonds")
    doc = h.detail(spec, f, market, None)
    assert doc["unit"] == "bp" and set(doc["windows"]) == {"1", "4", "13"}
    assert doc["chart"]["index"] == "CRV_JP_GOV_10Y"
    assert doc["windows"]["4"]["during"] == [20, None]
    assert doc["windows"]["1"]["events"]
    for event in doc["windows"]["1"]["events"]:
        assert h.ordinal(event[16]) == h.ordinal(event[0]) - 1
    equity = next(s for s in build.SERIES if s["id"] == "in_fpi_equity")
    assert h.detail(equity, sample_flow(100), None, None)["unit"] == "%"


def unpack(data):
    obj = json.loads(data)
    if "gzip" in obj:
        return json.loads(gzip.decompress(base64.b64decode(obj["gzip"])))
    return obj


def test_lookbacks_file_size_and_no_daily_level_arrays():
    flow = sample_flow(5450)
    doc = h.detail(build.SERIES[0], flow, *sample_tapes(flow.days))
    blob = h.encode(doc)
    assert len(blob) <= 100_000 and unpack(blob) == doc
    assert len(h.json_bytes(h.rank(doc))) < 1400
    forbidden = {"price", "level", "levels", "open", "high", "low", "close", "ohlc", "bars", "path", "tape"}

    def check(obj):
        if isinstance(obj, dict):
            assert forbidden.isdisjoint(obj)
            for value in obj.values():
                check(value)
        elif isinstance(obj, list):
            for value in obj:
                check(value)
        elif isinstance(obj, (float, int)):
            assert np.isfinite(obj) and abs(obj) < 10000
    check(unpack(blob))
    assert h.iso(h.anniversary(h.ordinal("2024-02-29"), 1)) == "2023-02-28"
    for width, window in doc["windows"].items():
        assert set(window["looks"]) == set(h.LOOKBACKS)
        assert window["looks"]["20Y"] == window["looks"]["Max"]
        assert window["looks"]["1Y"]["all"]["days"] in (365, 366)
        assert window["looks"]["Max"]["all"]["days"] == len(flow.days) - int(width)
        assert window["events"] == sorted(window["events"], reverse=True)
        for e in window["events"]:
            assert e[3] >= 2 and e[1] <= e[0] < doc["as_of"]
            if e[4] > 1:
                assert len(e) == 20 and e[18] <= e[1] <= e[0] <= e[19] < doc["as_of"]
            else:
                assert len(e) in (16, 18)
        assert h.rank(doc)["windows"][width]["pct"]["Max"] == window["looks"]["Max"]["pct"]
    with pytest.raises(ValueError, match="100 KB"):
        h.encode(dict(id="test", as_of=doc["as_of"], many=list(range(60000))))


def test_price_links_cannot_be_reassembled_from_adjacent_or_interleaved_events():
    d = timeline(70)
    tape = h.Tape({h.iso(k): float(i) for i, k in enumerate(d)}, "yield")
    # Two interleaved paths of alternate closes. No single move is a one-day return.
    moves = tape.after(d, 2)
    for k in range(60):
        assert tape.disclose(moves, k) == 2
    assert tape.disclose(tape.after(d, 5), 0) is None
    assert all(not set(range(k, k + 21)) <= group for k, group in tape.links.items())
    assert tape.disclose(moves, -1) is None


def test_failed_source_retains_dated_file_and_updates_independent_ranks(tmp_path, monkeypatch):
    spec = next(s for s in build.SERIES if s["id"] == "kr_res_us_equity")
    panel, state = tab_rows(spec)
    panel["hist"]["v"][-35] = 1.
    panel["sum_long"] = round(sum(panel["hist"]["v"][-60:]), 2)
    key = spec["id"]
    old = h.detail(spec, sample_flow(91), None, None)
    carry = {"flows_history/" + key + ".json": h.encode(old),
             "flows_rank.json": h.json_bytes(dict(version=1, lines={key: h.rank(old)}))}
    monkeypatch.setattr(h, "previous", lambda name, git: carry[name])
    h.restore(tmp_path, True)
    blank = h.Markets({}, {}, {}, {})
    edition = {"series": [panel]}
    h.publish(tmp_path, edition, state, blank)
    path = tmp_path / "flows_history" / (key + ".json")
    assert path.read_bytes() == carry["flows_history/" + key + ".json"]
    rank = json.loads((tmp_path / "flows_rank.json").read_bytes())["lines"][key]
    assert rank["as_of"] == panel["as_of"] and rank["windows"]["60"]["sum"] == panel["sum_long"]
    # Also on the first run, known flows survive a missing benchmark.
    fresh = tmp_path / "first"
    h.publish(fresh, edition, state, blank)
    new = unpack((fresh / "flows_history" / path.name).read_bytes())
    assert new["as_of"] == panel["as_of"] and new["index_first"] is None
    assert new["windows"]["5"]["looks"]["Max"]["all"]["ix"][2] == [None, None, 0, None, None, 0, None]
    ix, fx = sample_tapes(h.live_flows(spec, panel, state, {}).days)
    h.publish(tmp_path, edition, state, h.Markets({}, {"SPX": ix}, {"KRW": fx}, {"KRW": "Fixture"}))
    assert unpack(path.read_bytes())["as_of"] == panel["as_of"]
    assert set(h.filenames()) == {"flows_rank.json"} | {f"flows_history/{s['id']}.json" for s in build.SERIES}


def test_market_outage_is_local_to_failed_input(monkeypatch):
    now = datetime(2026, 12, 26, 1, tzinfo=timezone.utc)
    def get(name, cut):
        if name == "KOSDAQ":
            raise TimeoutError
        return h.Tape({"2026-12-24": 1.})
    def unavailable(*args):
        raise TimeoutError
    monkeypatch.setattr(h, "index_tape", get)
    monkeypatch.setattr(h, "noon_rates", unavailable)
    monkeypatch.setattr(h, "bid_closes", unavailable)
    monkeypatch.setattr(h, "fx_inputs", lambda *args: ({"2026-12-24": 1.}, {"2026-12-24": 1.}))
    markets = h.load_markets(now)
    assert set(markets.indices) == set(h.REFERENCE.values()) - {"KOSDAQ"}
    assert set(markets.currencies) == {"VND", "PHP"}
    assert len(markets.conversions) == 7
    monkeypatch.setattr(h, "noon_rates", lambda: {"JPY": {"2000-01-03": -1.}, "KRW": {"2000-01-03": 1.}})
    assert set(h.load_markets(now).currencies) == {"VND", "PHP", "KRW"}


def test_asian_closes_can_be_complete_before_the_new_york_day():
    at = datetime(2026, 12, 22, 10, 20, tzinfo=timezone.utc)
    assert h.price_cut(at, "KOSPI") == at.date()
    assert h.price_cut(at, "NIFTY") == at.date() - timedelta(days=1)
    assert h.price_cut(at, "SPX") == h.price_cut(at) == at.date() - timedelta(days=1)


def test_archive_holiday_and_single_print_yield(monkeypatch):
    def data(symbol, cut, hourly):
        if hourly:
            assert symbol == "PSEI.PS"
            zone = "Asia/Manila"
            days = ["2023-04-24T13:30", "2023-04-24T14:30"]
            q = {"close": [20., 21.]}
        else:
            assert symbol == "^TNX"
            zone = "America/Chicago"
            days = ["2023-04-20T07:20", "2023-04-21T07:20", "2023-04-24T07:20", "2023-04-25T07:20"]
            q = {"close": [1., 1., 1.02, 1.02], "volume": [0] * 4,
                 "high": [1., 1., 1.02, 1.05], "low": [1., 1., 1.02, 1.]}
        stamps = [datetime.fromisoformat(d).replace(tzinfo=h.ZoneInfo(zone)).timestamp() for d in days]
        return dict(meta=dict(exchangeTimezoneName=zone, instrumentType="INDEX"),
                    timestamp=stamps, indicators=dict(quote=[q]))
    monkeypatch.setattr(h, "yahoo", data)
    monkeypatch.setattr(h, "records", lambda url: [
        dict(Date="04/21/2023", Price="10", High="10", Low="10"),
        dict(Date="04/20/2023", Price="10", High="12", Low="9")])
    ix = h.index_tape("PSEI", date(2023, 4, 25))
    assert list(map(h.iso, ix.days)) == ["2023-04-20", "2023-04-24"]
    assert ix.group[0] != ix.group[1]  # no returns across vendors
    assert ix.level[-1] == pytest.approx(100 * np.log(21.))
    ten = h.index_tape("US10Y", date(2023, 4, 25))
    assert list(map(h.iso, ten.days)) == ["2023-04-20", "2023-04-24", "2023-04-25"]
    assert ten.level.tolist() == [100., 102., 102.]
    assert h.index_tape("US10Y", date(2023, 4, 21)).level.tolist() == [100.]


def test_india_yield_uses_only_a_valid_original_vintage(monkeypatch):
    def series(url):
        if url == h.ARCHIVES["IN10"]:
            return [dict(Date="2026-09-25", Close="1.2")]
        if "revisions" in url:
            return [dict(period=d, old_vintage="2026-11-03", old_value="1.3",
                         new_vintage=v, new_value="1.4") for d, v in days]
        return [dict(period=d, vintage=v, value="1.4", note="benchmark test") for d, v in days]
    days = [("2026-11-02", "2026-11-04"), ("2026-11-30", "2026-12-01")]
    monkeypatch.setattr(h, "records", series)
    ix = h.india_yield(date(2026, 12, 1))
    assert ix.level.tolist() == [120., 130., 140.]
    assert [h.iso(x) for x in ix.available] == ["2026-09-25", "2026-11-03", "2026-12-01"]
    assert h.india_yield(date(2026, 11, 30)).level.tolist() == [120., 130.]


def test_fx_alias_retry_is_bounded_and_validates_instrument(monkeypatch):
    calls = []
    meta = {"symbol": "USDJPY=X", "dataGranularity": "1h"}

    class Response:
        def __init__(self, url, **kwargs):
            calls.append(url)
            self.status_code = 503 if len(calls) == 1 else 200
            assert not kwargs["allow_redirects"] and kwargs["timeout"]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def iter_content(self, size):
            yield h.json_bytes({"chart": {"result": [{"meta": meta}]}})

    monkeypatch.setattr(h.requests, "get", Response)
    assert h.yahoo("JPY=X", date(2026, 12, 25), True)["meta"] == meta
    assert len(calls) == 2 and calls[0].replace("/JPY=X?", "/USDJPY=X?") == calls[1]
    meta["symbol"] = "USDKRW=X"
    with pytest.raises(ValueError, match="instrument"):
        h.yahoo("JPY=X", date(2026, 12, 25), True)
    calls.clear()

    def offline(url, **kwargs):
        calls.append(url)
        raise h.requests.Timeout

    monkeypatch.setattr(h.requests, "get", offline)
    with pytest.raises(h.requests.Timeout):
        h.fetch("https://example.invalid/")
    assert len(calls) == 2
