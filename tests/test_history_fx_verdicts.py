"""Dimensionless synthetic perturbations only. No publisher data here."""
from datetime import date, timedelta
from threading import Lock
from types import SimpleNamespace

import pandas as pd
import pytest

from history.accuracy import Book
from history.fx_verdicts import capture, decide

KEYS = "EURGBP", "EURUSD", "GBPUSD"
DAY = "2004-09-08"
UNIT = float(len("x"))


def shift(bp):
    return UNIT * (1 + bp / 10000)


def make():
    # A recurrent directional distribution with no previous systemic shift.
    dates = [(date.fromisoformat(DAY) - timedelta(days=i)) for i in range(150, -1, -1)]
    days = [d.isoformat() for d in dates if d.weekday() < 5]
    specs = {k: dict(asset_class="FX", calendar="FX", feed="duka", second_feed="nyhour")
             for k in KEYS}
    data, evidence, other = {}, {}, {}
    for key in KEYS:
        evidence[key] = {}
        for feed in ("duka", "nyhour"):
            cut = {}
            for i, d in enumerate(days):
                bp = 1
                if key == KEYS[0] and feed == "duka":
                    bp = 8 if d == DAY else 9 if i % 5 == 0 else 2
                cut[d] = shift(bp)
            anchor = dict.fromkeys(days, UNIT)
            evidence[key][feed] = dict(o=cut.copy(), c=cut.copy(), a=anchor.copy(), b=anchor.copy())
        data[key] = dict(d=days, **{f: list(evidence[key]["duka"][f].values()) for f in "oc"})
        other[key] = evidence[key]["nyhour"]["c"].copy()
    book = Book(specs, {}, data, secondary=other, asof=DAY, full=False)
    book.fx_evidence = evidence
    return book


def change(book, key, feed, bp, field="c"):
    target = book.col(key, field) if feed == "duka" else book.secondary[key]
    target[DAY] = book.fx_evidence[key][feed][field][DAY] = shift(bp)


def verdict(book, key=KEYS[0], code="secondary", day=DAY):
    return decide(book, key, code, day, "")


@pytest.mark.parametrize("field,code", [("c", "fx_triangle_close"), ("o", "fx_triangle_open")])
def test_roll_needs_prior_same_side_recurrence_and_active_independent_tapes(field, code):
    book = make()
    assert verdict(book, code=code) == ("EXPLAINED", "fx_roll")
    early = book.data[KEYS[0]]["d"][5]
    assert verdict(book, code=code, day=early) == ("UNRESOLVED", "fx_roll_only")
    book.fx_evidence[KEYS[1]]["nyhour"][field][DAY] = None
    assert verdict(book, code=code) == ("UNRESOLVED", "fx_roll_only")
    book.meta[KEYS[2]] = {"quarantine": [{"date": DAY}]}
    assert verdict(book, code=code) == ("UNRESOLVED", "fx_unproven")


@pytest.mark.parametrize("i,reason", list(enumerate(["fx_direct", "fx_base", "fx_quote"])))
def test_single_dislocated_mark_and_flat_leg_are_unresolved(i, reason):
    book = make()
    change(book, KEYS[i], "duka", 30)
    assert verdict(book, code="fx_triangle_close") == ("UNRESOLVED", reason)
    if i:
        book.fx_evidence[KEYS[i]]["duka"]["b"][DAY] = shift(30)
        assert verdict(book, code="fx_triangle_close") == ("UNRESOLVED", "fx_stale_leg")


@pytest.mark.parametrize("feed,side", [("duka", "primary"), ("nyhour", "secondary")])
def test_secondary_party_needs_two_leg_sets_and_no_write(feed, side):
    book = make()
    change(book, KEYS[0], feed, 17)
    assert verdict(book) == ("UNRESOLVED", "fx_"+side)
    assert book.fx_evidence[KEYS[0]][feed]["c"][DAY] == shift(17)
    book.fx_evidence[KEYS[0]][feed]["b"][DAY] = shift(17)
    assert verdict(book) == ("UNRESOLVED", "fx_stale_"+side)
    book.fx_evidence[KEYS[0]][feed]["b"][DAY] = UNIT
    book.fx_evidence[KEYS[1]]["nyhour"]["c"][DAY] = None
    assert verdict(book) == ("UNRESOLVED", "fx_roll_only")


def test_secondary_carry_needs_explicit_null_and_exact_held_endpoint():
    book = make()
    key = KEYS[1]
    change(book, key, "duka", 13)
    change(book, key, "nyhour", 0)
    alt = book.fx_evidence[key]["nyhour"]
    alt["c"][DAY] = None
    assert verdict(book, key) == ("UNRESOLVED", "fx_unproven")
    alt["held"] = {DAY: True}
    assert verdict(book, key) == ("EXPLAINED", "fx_carry")
    change(book, key, "duka", 28)
    assert verdict(book, key)[0] == "UNRESOLVED"


def test_computed_cross_never_uses_shared_legs_as_proof():
    book = make()
    book.specs[KEYS[0]]["feed"] = "cross"
    change(book, KEYS[0], "duka", 0)
    change(book, KEYS[0], "nyhour", -17)
    assert verdict(book) == ("UNRESOLVED", "fx_roll_only")
    book.fx_evidence[KEYS[0]]["nyhour"]["b"][DAY] = shift(-14)
    assert verdict(book) == ("UNRESOLVED", "fx_persistent")
    book.fx_evidence[KEYS[1]]["duka"]["c"][DAY] = None
    assert verdict(book) == ("UNRESOLVED", "fx_mixed")


def test_capture_excludes_carry_and_partial_hours_and_handles_ny_roll():
    ctx = SimpleNamespace(lock=Lock(), fx_evidence={})
    ny = "America/New_York"
    stamps = pd.date_range("2004-09-05 17:00", periods=26, freq="h", tz=ny).tz_convert("UTC")
    frame = pd.DataFrame(UNIT, columns=["open", "high", "low", "close"], index=stamps)
    frame.loc[stamps[23]] = None
    capture(ctx, KEYS[0], "nyhour", frame, stamps[-2], ny)
    slot = ctx.fx_evidence[KEYS[0]]["nyhour"]
    assert set(slot["o"]) == set(slot["a"]) == set(slot["b"]) == {"2004-09-06"}
    assert slot["held"] == {"2004-09-06": True}
    assert slot["c"]["2004-09-06"] is None


@pytest.mark.parametrize("feed", ["duka", "nyhour"])
def test_daily_request_warms_previous_controls_without_emitting_them(monkeypatch, feed):
    from history import sources
    from urllib.parse import parse_qs, urlsplit

    ctx = sources.Context([], "", "", False)
    day = date.fromisoformat(DAY)
    ctx.now = pd.Timestamp(day + timedelta(days=1), tz="UTC")
    t = pd.date_range(ctx.now - pd.Timedelta(days=150), ctx.now, freq="h")
    bars = pd.DataFrame(UNIT, columns=sources.feeds.OHLC, index=t)
    sizes = []

    def download(url, *_):
        query = parse_qs(urlsplit(url).query)
        sizes.append((int(query["period2"][0]) - int(query["period1"][0])) / 3600)
        return '{"chart":{"result":[{"meta":{"dataGranularity":"60m"}}]}}'

    def hours(k, path, cut, limit):
        sizes.append(limit)
        return []

    monkeypatch.setattr(sources.feeds, "fetch", download)
    monkeypatch.setattr(sources.feeds, "duka_request", hours)
    monkeypatch.setattr(sources.feeds, "duka_frame", lambda *_: bars)
    monkeypatch.setattr(sources.feeds, "yahoo_frame", lambda *a, **kw: (bars, "UTC"))
    rows = sources._ny(ctx, KEYS[0], feed, day, day)
    assert len(sizes) == 1 and sizes[0] >= 180 * 24
    assert len(ctx.fx_evidence[KEYS[0]][feed]["c"]) > 100
    assert [r[0] for r in rows] == [DAY]


def test_secondary_roll_excludes_opposite_side_and_systematic_level_difference():
    book = make()
    key = KEYS[1]
    prior = book.fx_evidence[key]["nyhour"]["c"]
    for i, d in enumerate(prior):
        prior[d] = shift(16 if i % 5 == 0 else 2)
    change(book, key, "nyhour", 14)
    assert verdict(book, key) == ("EXPLAINED", "fx_roll")
    change(book, key, "nyhour", -14)
    assert verdict(book, key) == ("UNRESOLVED", "fx_roll_only")
    for d in prior:
        prior[d] = shift(16)
    change(book, key, "nyhour", 14)
    assert verdict(book, key) == ("UNRESOLVED", "fx_roll_only")


def test_known_bad_leg_cannot_certify_cross_or_supply_historical_controls():
    book = make()
    assert verdict(book, code="fx_triangle_close") == ("EXPLAINED", "fx_roll")
    book.breaches = {KEYS[1]: {"integrity": dict.fromkeys(book.data[KEYS[1]]["d"][:-1])}}
    assert verdict(book, code="fx_triangle_close") == ("UNRESOLVED", "fx_roll_only")
    book.breaches = {KEYS[2]: {"publisher_sample": {DAY: None}}}
    assert verdict(book, code="fx_triangle_close") == ("UNRESOLVED", "fx_unproven")
