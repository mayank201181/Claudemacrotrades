"""Exercise the real local scanner cache format using synthetic observations."""
from datetime import date, datetime, timedelta
from io import BytesIO
import json
from threading import Event
from types import SimpleNamespace

import pytest

from attention import feeds, regime_inputs, score
from scripts.scanner import scanner
from scripts.trendlabels.trendlabels import us_holidays


NOW = datetime.fromisoformat("2026-12-18T06:30:00+08:00")
THU = date(2026, 12, 17)
DAY = timedelta(days=1)


def sessions(start, end):
    return [d for i in range((end-start).days+1) if (d := start + i*DAY).weekday() < 5
            and d not in us_holidays(d.year, equity=True)]


def cache(root, symbol, observations):
    path = root / "scanner" / "history" / (symbol + ".csv")
    scanner.write_cache(path, [(str(d), x, x+1, x-1) for d, x in observations])
    return path


@pytest.fixture
def feed(tmp_path):
    # A successful run with no scanner alerts is still a valid source of closes.
    out = tmp_path / "scanner"
    out.mkdir()
    report = feeds.extremes([], [], {}, NOW - timedelta(minutes=7))
    score.write_report(out / "attention.json", report)
    return tmp_path


def test_single_verified_symbol_contract_and_no_implicit_feeder(feed):
    assert {name: ticker for name, ticker, *_ in scanner.ASSETS if name in regime_inputs.SYMBOL.values()} == {
        "VIX": "^VIX", "SPX": "^GSPC", "DXY": "DX-Y.NYB"}
    cache(feed, "VIX", [(THU, 20)])
    # Offline mirror mode never borrows another directory's cache.
    assert regime_inputs.load(feed / "other", feed, ["vix"], NOW)("vix", NOW.date()) is None
    assert regime_inputs.load(None, None, ["vix"], NOW)("vix", NOW.date()) is None
    assert regime_inputs.load(feed, None, ["usd"], NOW)("vix", NOW.date()) is None
    assert regime_inputs.load(feed, None, ["other"], NOW)("other", NOW.date()) is None


def test_strict_prior_close_and_rounded_vix_boundaries(feed):
    days = sessions(date(2026, 12, 10), THU)
    cache(feed, "VIX", zip(days, [14.99, 14.999999, 15, 25, 25.000001, 25.01]))
    local = regime_inputs.load(feed, None, ["vix"], NOW)
    live = regime_inputs.load(None, feed, ["vix"], NOW)
    for lookup in (local, live):
        assert lookup("vix", days[0]) is None
        assert [lookup("vix", d+DAY) for d in days] == [
            "lt15", "15to25", "15to25", "15to25", "15to25", "gt25"]
        assert lookup("vix", THU) == "15to25"  # same-day spike excluded even after close
        assert lookup("vix", NOW.date() + DAY) is None
        assert lookup("vix", NOW) is None


def test_trailing_year_endpoints_and_equality_on_leap_day(feed):
    days = sessions(date(2023, 2, 28), date(2024, 3, 1))
    assert len(days[:-2]) == 252
    # Median(126 x 21, 126 x 19) = 20. Dropping the anniversary or
    # including today's 19 would flip this observation to "above".
    cache(feed, "VIX", zip(days, [21]*126 + [19]*127 + [20]))
    cache(feed, "SPX", zip(days, [125] + [100]*251 + [90, 89.99]))
    lookup = regime_inputs.load(feed, None, ("vix_med", "drawdown"), NOW)
    assert lookup("vix_med", date(2024, 3, 1)) == "below"
    assert lookup("vix_med", date(2024, 3, 2)) == "above"
    # The drawdown window excludes the high on the anniversary.
    assert lookup("drawdown", date(2024, 3, 1)) == "le10"
    assert lookup("drawdown", date(2024, 3, 2)) == "gt10"


def test_trend_uses_200_completed_sessions_including_selected_close(feed):
    days = sessions(date(2025, 12, 1), THU)[-202:]
    cache(feed, "DXY", zip(days, [120] + [100]*200 + [99]))
    usd = regime_inputs.load(feed, None, ("usd",), NOW)
    assert usd("usd", days[199]) is None
    assert usd("usd", days[200]) == "below"
    assert usd("usd", days[201]) == "above"  # equality after dropping 120
    assert usd("usd", THU + DAY) == "below"


def test_require_full_reference_history_and_no_holes(feed):
    days = sessions(date(2025, 10, 1), THU)
    for symbol, sample in (("VIX", days[-240:]), ("SPX", days[:5] + days[-210:]),
                           ("DXY", days[:150] + days[-130:])):
        cache(feed, symbol, [(d, 20) for d in sample])
    lookup = regime_inputs.load(feed, None, regime_inputs.SYMBOL, NOW)
    assert lookup("vix", THU + DAY) == "15to25"
    for family in ("drawdown", "vix_med", "usd"):
        assert lookup(family, THU + DAY) is None


def test_missing_close_holiday_weekend_and_seven_day_ceiling(feed):
    wed = date(2026, 11, 25)
    fri = wed + 2 * DAY
    cache(feed, "VIX", [(wed, 13), (fri, 28), (THU, 18)])
    lookup = regime_inputs.load(feed, None, ["vix"], NOW)
    assert lookup("vix", fri) == "lt15"  # Thanksgiving
    assert lookup("vix", fri + 3 * DAY) == "gt25"
    assert lookup("vix", fri + 4 * DAY) is None  # Monday unobserved
    assert lookup("vix", THU) is None


@pytest.mark.parametrize("problem", ["missing", "stale", "future", "partial", "wrong_day", "naive"])
def test_requires_promoted_dated_scanner_edition(feed, problem):
    cache(feed, "VIX", [(THU, 20)])
    path = feed / "scanner" / "attention.json"
    doc = json.loads(path.read_bytes())
    if problem == "missing":
        path.rename(path.with_name("candidate.json"))
    else:
        if problem == "partial":
            doc["count"] = 1
        elif problem == "wrong_day":
            doc["as_of"] = str(THU)
        else:
            built = {"stale": NOW - timedelta(hours=21), "future": NOW + DAY,
                     "naive": NOW.replace(tzinfo=None)}[problem]
            doc.update(built_at=built.isoformat(), as_of=str(built.date()))
        path.write_text(json.dumps(doc))
    assert regime_inputs.load(feed, None, ["vix"], NOW)("vix", NOW.date()) is None


@pytest.mark.parametrize("bad", [
    "2026-12-16,22,24,20",  # duplicate
    "2026-12-15,19,20,18",  # out of sequence
    "2026-12-18,19,20,18",  # future NY bar
    "2026-12-17,nan,20,18",
    "2026-12-17,0,20,0",
    "2026-12-17,28,20,18",
    "2026-12-17,19,20",
    pytest.param("x" * 500_000, id="oversized"),
])
def test_bad_tape_cannot_move_a_valid_comparison(feed, bad):
    path = cache(feed, "VIX", [(THU - DAY, 25)])
    with path.open("a") as f:
        f.write(bad + "\n")
    days = sessions(date(2026, 1, 1), THU)
    cache(feed, "DXY", [(d, 100) for d in days])
    lookup = regime_inputs.load(feed, None, ("vix", "usd"), NOW)
    assert lookup("vix", THU) is None
    assert lookup("usd", THU) == "above"


def test_during_us_session_no_unfinished_bar_even_if_stamped_today(feed):
    midday = datetime.fromisoformat("2026-12-17T12:00:00-05:00")
    report = feeds.extremes([], [], {}, midday.astimezone(regime_inputs.SGT))
    score.write_report(feed / "scanner" / "attention.json", report)
    cache(feed, "VIX", [(THU - DAY, 18), (THU, 28)])
    assert regime_inputs.load(feed, None, ["vix"], midday)("vix", NOW.date()) is None


@pytest.fixture(scope="module")
def exr():
    # Daily, all nine legs. Only SEK moves. Complete calm for 22 sessions
    # followed by a shock on Thursday, which cannot affect Thursday's state.
    first = date(2022, 12, 17)
    days = [d for i in range((THU-first).days+1) if (d := first + DAY*i).weekday() < 5
            and d not in regime_inputs._target(d.year)]
    rows = ["KEY,CURRENCY,TIME_PERIOD,OBS_VALUE,OBS_STATUS,UNIT_MULT"]
    for c in regime_inputs.FIX:
        for i, d in enumerate(days):
            x = 1
            if c == "SEK":
                x = 1.5 if d == THU else 1 if d >= days[-23] else 1 + .01*(i % 2)
            rows.append(f"EXR.D.{c}.EUR.SP00.A,{c},{d},{x},A,0")
    return ("\n".join(rows) + "\n").encode()


def test_local_fx_and_no_implicit_download(feed, exr, monkeypatch):
    calls = []
    monkeypatch.setattr(regime_inputs, "_download", lambda *args: calls.append(args))
    path = feed / "ecb" / "exr.csv"
    path.parent.mkdir()
    path.write_bytes(exr)
    lookup = regime_inputs.load(feed, None, ["fxvol"], NOW)
    assert lookup("fxvol", THU) == "bottom"
    assert lookup("fxvol", THU + DAY) == "top"
    assert lookup("fxvol", THU.replace(year=2025)) is None  # short history
    assert regime_inputs.load(None, feed, ["vix"], NOW)("fxvol", THU) is None
    assert regime_inputs.load(None, None, ["fxvol"], NOW)("fxvol", THU) is None
    assert not calls


def test_fx_policy_on_partial_fix_bad_series_and_invalid_status(feed, exr):
    path = feed / "ecb" / "exr.csv"
    path.parent.mkdir()
    path.write_bytes(exr.rsplit(b"\n", 2)[0])  # lose the SEK observation
    assert regime_inputs.load(feed, None, ["fxvol"], NOW)("fxvol", THU+DAY) is None
    for bad in (exr.replace(b"SEK.EUR", b"NOK.EUR", 1), exr.replace(b",A,0", b",A,1", 1),
                exr.replace(b",A,0", b",H,0", 1), exr + exr.splitlines()[-1]):
        path.write_bytes(bad)
        assert regime_inputs.load(feed, None, ["fxvol"], NOW)("fxvol", THU+DAY) is None


def test_three_year_tercile_interpolation_ties_and_gap_rule():
    # The two cut points of 0..660 are 220 and 440. Include ties in the middle.
    assert [regime_inputs._tercile(x, range(661)) for x in (219, 220, 440, 441)] == [
        "bottom", "middle", "middle", "top"]
    assert regime_inputs._tercile(0, range(659)) is None
    assert regime_inputs._tercile(219.5, range(660)) == "bottom"
    days = [THU + DAY*i for i in range(60) if not 23 <= i <= 33]
    stamps, rv = regime_inputs._volatility(days, list(range(len(days))))
    assert stamps[0] == days[21] and rv[:2] == [0, 0]
    assert rv[2:23] == [None]*21 and rv[23] == 0


def test_one_opt_in_ecb_request_no_lookup_traffic_and_independent_feeders(tmp_path, exr, monkeypatch):
    calls = []

    def request(url, timeout):
        calls.append((url, timeout))
        stream = BytesIO(exr)
        stream.status = 200
        return stream

    monkeypatch.setattr(regime_inputs, "build_opener", lambda handler: SimpleNamespace(open=request))
    lookup = regime_inputs.load(None, tmp_path, ["fxvol", "vix", "fxvol"], NOW)
    assert lookup("vix", THU) is None  # scanner absent
    assert lookup("fxvol", THU) == "bottom" and lookup("fxvol", THU+DAY) == "top"
    (url, timeout), = calls
    assert url == regime_inputs.EXR + "?startPeriod=2022-12-17&endPeriod=2026-12-17&format=csvdata"
    assert 0 < timeout <= regime_inputs.TIMEOUT
    assert regime_inputs._NoRedirect().redirect_request() is None


@pytest.mark.parametrize("case", ["redirect", "blocked", "too_big", "timeout"])
def test_ecb_failure_never_suppresses_scanner_or_retries(feed, monkeypatch, case, exr):
    cache(feed, "VIX", [(THU, 20)])
    calls, release, expired = [], Event(), Event()

    class Response(BytesIO):
        status = {"redirect": 302, "blocked": 403}.get(case, 200)

        def read(self, limit):
            if case == "timeout" and not release.wait(2):
                expired.set()
            return super().read(limit)

    def request(url, timeout):
        calls.append(url)
        return Response(exr)  # a parseable body must still be rejected

    if case == "too_big":
        monkeypatch.setattr(regime_inputs, "MAX_ECB", len(exr)-1)
    monkeypatch.setattr(regime_inputs, "TIMEOUT", .1)
    monkeypatch.setattr(regime_inputs, "build_opener", lambda handler: SimpleNamespace(open=request))
    try:
        lookup = regime_inputs.load(None, feed, ["vix", "fxvol"], NOW)
        assert lookup("vix", THU+DAY) == "15to25" and lookup("fxvol", THU+DAY) is None
        assert len(calls) == 1 and not expired.is_set()
    finally:
        release.set()


LATE = NOW + timedelta(hours=1)  # 18:30 New York, after Thursday's Treasury publication cutoff


@pytest.fixture(scope="module")
def par():
    # The historical file names the tenors in lower case and runs oldest
    # first. The single-year Treasury CSVs use title case and reverse order.
    files = {}
    start = date(2022, 12, 16)
    days = [d for i in range((THU-start).days+1) if (d := start + i*DAY).weekday() < 5
            and d not in regime_inputs._holidays(d.year, bonds=True)]
    for i, d in enumerate(days):
        ten = 3.5 if d == THU else 4 if d >= days[-23] else 4 + .05*(i % 2)
        segment = d.year if d.year >= 2024 else "1990-2023"
        name = f"par-yield-curve-rates-{segment}.csv"
        files.setdefault(name, []).append(f"{d:%m/%d/%Y},4.00,{ten:.2f}\n")
    return {name: (("date,2 yr,10 yr\n" + "".join(rows)) if "1990-" in name
                   else ('Date,"2 Yr","10 Yr"\n' + "".join(reversed(rows)))).encode()
            for name, rows in files.items()}


def test_official_curve_clock_21_changes_and_strict_prior_cutoff(tmp_path, par, monkeypatch):
    calls = []
    monkeypatch.setattr(regime_inputs, "_download", lambda *args: calls.append(args))
    directory = tmp_path / "treasury"
    directory.mkdir()
    for name, raw in par.items():
        (directory / name).write_bytes(raw)
    families = ("ratesvol", "curve")
    for now in (NOW, LATE):
        state = regime_inputs.load(tmp_path, None, families, now)
        assert [state(f, THU) for f in families] == ["bottom", "normal"]  # flat curve
        assert [state(f, THU+DAY) for f in families] == (
            ["top", "inverted"] if now == LATE else [None, None])
        assert state("ratesvol", THU.replace(year=2025)) is None  # short history
    assert not calls


def test_bond_holiday_missing_print_and_bad_treasury_headers(tmp_path):
    directory = tmp_path / "treasury"
    directory.mkdir()
    path = directory / "par-yield-curve-rates-2026.csv"
    header = "Date,2 Yr,10 Yr\n"
    valid = "11/10/2026,4.25,4.00\n"
    path.write_text(header + valid)
    day = date(2026, 11, 12)  # after Veterans Day
    state = regime_inputs.load(tmp_path, None, ["curve"], LATE)
    assert state("curve", day) == "inverted" and state("curve", day+DAY) is None
    for bad in ("Date,5 Yr,10 Yr\n" + valid, header + valid*2, header + valid.replace("4.00", "nan"),
                header + valid.replace("4.25", ""), header + valid.replace("/2026", "/2025")):
        path.write_text(bad)
        assert regime_inputs.load(tmp_path, None, ["curve"], LATE)("curve", day) is None


def test_provider_overlap_one_request_per_file_and_no_lookup_calls(tmp_path, exr, par, monkeypatch):
    requested = []
    ecb, treasury = Event(), Event()

    def request(url, timeout):
        requested.append(url)
        if url.startswith(regime_inputs.EXR):
            ecb.set()
            ready, raw = treasury.wait(2), exr
        else:
            treasury.set()
            ready, raw = ecb.wait(2), par[url.rsplit("/", 1)[1]]
        if not ready:  # a serial provider path would time out
            raise TimeoutError
        stream = BytesIO(raw)
        stream.status = 200
        return stream

    monkeypatch.setattr(regime_inputs, "build_opener", lambda handler: SimpleNamespace(open=request))
    state = regime_inputs.load(None, tmp_path, ["ratesvol", "curve", "ratesvol", "fxvol"], LATE)
    for _ in range(2):
        assert state("fxvol", THU) == state("ratesvol", THU) == "bottom"
        assert state("curve", THU+DAY) == "inverted"
    assert sum(url.startswith(regime_inputs.EXR) for url in requested) == 1
    assert [url for url in requested if not url.startswith(regime_inputs.EXR)] == [
        regime_inputs.TREASURY + name for name in reversed(par)]


def test_curve_alone_uses_short_window_and_no_premature_new_year_request(tmp_path, monkeypatch):
    calls = []

    def request(url, timeout):
        calls.append(url)
        stream = BytesIO(b"Date,2 Yr,10 Yr\n12/31/2026,3.75,4.00\n")
        stream.status = 200
        return stream

    monkeypatch.setattr(regime_inputs, "build_opener", lambda handler: SimpleNamespace(open=request))
    now = datetime.fromisoformat("2027-01-02T08:00:00+08:00")
    for families in ([], ["unknown"], ["vix"]):
        assert regime_inputs.load(None, tmp_path, families, now)("curve", now.date()) is None
    assert not calls
    assert regime_inputs.load(None, tmp_path, ["curve"], now)("curve", now.date()) == "normal"
    assert calls == [regime_inputs.TREASURY + "par-yield-curve-rates-2026.csv"]


@pytest.mark.parametrize("status", [302, 403, 429, 200])
def test_no_retry_or_next_segment_on_denied_or_oversize_treasury(feed, monkeypatch, status):
    cache(feed, "VIX", [(THU, 20)])
    calls = []

    def request(url, timeout):
        calls.append(url)
        stream = BytesIO(b"Date,2 Yr,10 Yr\n12/17/2026,4.25,4.00\n" + b"\n"*100_001)
        stream.status = status
        return stream

    monkeypatch.setattr(regime_inputs, "build_opener", lambda handler: SimpleNamespace(open=request))
    state = regime_inputs.load(None, feed, ["curve", "ratesvol", "vix"], LATE)
    assert state("curve", THU + DAY) is state("ratesvol", THU + DAY) is None
    assert state("vix", THU + DAY) == "15to25"
    assert calls == [regime_inputs.TREASURY + "par-yield-curve-rates-2026.csv"]
