"""A64 print availability. Fixtures are generated in private temporary storage."""
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from history import catalog, feed_tapes as tapes, forward_prints, sources, swap_curves
from vol import dtcc

NOW = datetime(2026, 12, 12, 6, tzinfo=UTC)
END = "2026-12-11"
EARLIER = "2026-11-10"


def fx_context(tape):
    return SimpleNamespace(tapes={"dtcc": tape}, tape_warnings={"dtcc": []})


def test_quiet_window_is_distinct_from_no_history_or_missing_input():
    spec = next(s for s in catalog.universe() if s["id"] == "USDJPY_IV_1M")
    old = {("USDJPY", 21): {EARLIER: 1}}
    history = fx_context(tapes._Tape(old))
    assert sources.fetch(history, spec, EARLIER, END)["primary"][0][0] == EARLIER
    for prior in (history, fx_context(tapes._Tape({}))):
        with pytest.raises(tapes.NoPrints) as err:
            sources.fetch(prior, spec, END, END)
        assert err.value.reason == "no_eligible_prints"
    for failed in ({}, tapes._Tape({}, missing_reports={END}),
                   tapes._Tape({}, missing_spots={"USDJPY"})):
        with pytest.raises(ValueError) as err:
            sources.fetch(fx_context(failed), spec, EARLIER, END)
        assert not isinstance(err.value, tapes.NoPrints)


def test_a45_dates_require_an_actual_last_print_not_a_publication_day(tmp_path):
    # Two NDOs and then one more on a later day. A third report has no
    # prints for the cell and cannot extend its life by carrying the pool.
    folder = tmp_path / "vol" / "dtcc"
    stamp = str(date.fromisoformat(END) - timedelta(days=1))
    for offset, n in enumerate((2, 1, 0)):
        day = str(date.fromisoformat(END) - timedelta(days=2-offset))
        inputs = {"USDKRW": [[i+1, 30, 1, 0] for i in range(n)]} if n else {}
        path = folder / "days" / f"{day}.json.gz"
        dtcc.gzip_json(path, dict(version=dtcc.VERSION, date=day, raw=1, atm=inputs))
        assert tapes._cached_report(path, day)
        assert not tapes._cached_report(path, EARLIER)
    assert dtcc.aggregate(tmp_path, END) == 1
    def read(gaps=(), revisions=(), outages=()):
        tape = tapes._iv_rows(tmp_path, END, NOW, set(gaps), revisions, outages)
        return tapes.observations(fx_context(tape), "dtcc", ("USDKRW", 21), EARLIER, END)
    assert list(read()) == [stamp]
    # The earlier row survives in the tape, but a missing latest input is
    # an outage, not evidence of a session without new trades.
    with pytest.raises(ValueError, match="spot input"):
        read(revisions=[END], outages=["USDKRW"])
    with pytest.raises(ValueError, match="archive"):
        read(gaps=[END])
    with pytest.raises(ValueError, match="spot input"):
        read(revisions=[stamp], outages=["USDKRW"])
    with pytest.raises(ValueError, match="archive"):
        read(gaps=[stamp])
    path = tmp_path / "vol" / "iv" / "fx_dtcc.csv"
    path.write_text(path.read_text().replace("," + stamp + "," + END, "," + END + "," + END))
    with pytest.raises(ValueError, match="print date"):
        read()


def test_restored_observations_need_same_source_bytes(tmp_path):
    old, revised = tmp_path / "prior.gz", tmp_path / "latest.gz"
    def save(path, tag, symbols):
        dtcc.gzip_json(path, dict(version=dtcc.VERSION, date=END, raw=1, source_sha256=tag,
                                  atm={s: [[1, 30, 0, 0]] for s in symbols}))
    save(old, "original", ["NZDUSD", "AUDNZD", "EURUSD"])
    save(revised, "changed", ["USDJPY"])
    affected = {"NZDUSD", "AUDNZD"}
    assert not tapes._restore_unchanged(old, revised, END, affected)
    assert set(dtcc.read_json(revised)["atm"]) == {"USDJPY"}
    save(revised, "original", ["USDJPY"])
    assert tapes._restore_unchanged(old, revised, END, affected)
    assert set(dtcc.read_json(revised)["atm"]) == {"USDJPY", *affected}


def test_wrong_report_day_cannot_become_zero_prints(monkeypatch, tmp_path):
    archive = BytesIO()
    with ZipFile(archive, "w") as z:
        z.writestr(dtcc.raw_name(EARLIER).replace(".zip", ".csv"), "mismatched")
    monkeypatch.setattr(dtcc, "weekdays", lambda cutoff: [END])
    monkeypatch.setattr(dtcc, "refresh_bars", lambda *args: {})
    monkeypatch.setattr(dtcc, "get_bytes", lambda *args, **kwargs: archive.getvalue())
    with pytest.raises(ValueError, match="Missing revision report"):
        tapes._fx(tmp_path, NOW, END, [])


def test_spot_failure_is_scoped_to_unavailable_pairs():
    t = int(NOW.timestamp()) - 86400
    symbols = ("USDJPY", "EURJPY", "EURUSD", "GBPJPY")
    bars = dict(USDJPY={t: 1}, EURUSD={t: 1}, GBPUSD={t-3600: 1})
    end = date.fromisoformat(END)
    assert tapes.missing_spots(symbols, bars, end) == {"GBPJPY"}
    bars["EURJPY"] = {t: 1}
    assert tapes.missing_spots(symbols, bars, end, ["USDJPY"]) == {"USDJPY", "GBPJPY"}


def test_a54_annual_depth_is_not_a_missing_contract(monkeypatch, tmp_path):
    key = "MYRKLIBOR3M"
    data = dict(passes=False, records=[[END, None, None, None, 1, 6]])
    monkeypatch.setattr(tapes.sdr_feed, "prepare", lambda *a, **kw: None)
    monkeypatch.setattr(tapes.sdr_feed, "_read_json", lambda path: dict(last_report=END, series={key: data}))
    def get(contract=key):
        tape = tapes._rates(tmp_path, NOW, END, [])
        ctx = SimpleNamespace(tapes={"sdr": tape})
        return tapes.observations(ctx, "sdr", contract, EARLIER, END)
    with pytest.raises(tapes.NoPrints) as err:
        get()
    assert err.value.reason == "below_depth"
    with pytest.raises(KeyError):
        get("missing")
    data["passes"] = True
    assert list(get()) == [END]
    data["records"][0][-1] = 2
    with pytest.raises(tapes.NoPrints) as err:
        get()
    assert err.value.reason == "no_eligible_prints"


def test_empty_forward_tape_or_no_spot_is_not_no_trades():
    spec = dict(symbol="USDKRW", tenor="1M", calendar="FX")
    def fetch(values):
        ctx = SimpleNamespace(full=True, once=lambda *args: (
            {("USDKRW", "1M"): values}, date.fromisoformat(END)))
        return forward_prints.fetch(ctx, spec, EARLIER, END)
    with pytest.raises(ValueError, match="hourly"):
        fetch(None)
    with pytest.raises(tapes.NoPrints) as err:
        fetch({})
    assert err.value.reason == "no_eligible_prints"
    with pytest.raises(tapes.NoPrints) as err:
        fetch({END: (1, 1, 3)})
    assert err.value.reason == "below_depth"


def test_empty_forex_archive_lacks_source_evidence(monkeypatch):
    monkeypatch.setattr(forward_prints, "_report", lambda *args:
                        dict(roots=[], trades=[], updates=[], date=END))
    day = date.fromisoformat(END)
    with pytest.raises(ValueError, match="Empty DTCC FOREX archive"):
        forward_prints._daily({}, None, day, day, lambda d: b"")


def test_swap_reference_failure_is_not_a_quiet_day():
    spec = dict(symbol="USDSOFR:2")
    check = dict(admitted=False, first_three_print_day="", depth_pass="no")
    ctx = SimpleNamespace(once=lambda *args: ({}, {spec["symbol"]: (check, {})}))
    with pytest.raises(tapes.NoPrints) as err:
        swap_curves.fetch(ctx, spec, EARLIER, END)
    assert err.value.reason == "no_eligible_prints"
    check.update(first_three_print_day=EARLIER)
    with pytest.raises(tapes.NoPrints) as err:
        swap_curves.fetch(ctx, spec, EARLIER, END)
    assert err.value.reason == "below_depth"
    check.update(depth_pass="yes")
    with pytest.raises(ValueError, match="reference"):
        swap_curves.fetch(ctx, spec, EARLIER, END)
