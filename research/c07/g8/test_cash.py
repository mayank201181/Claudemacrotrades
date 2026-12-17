"""G8-16. Synthetic trades only, amounts at source in KRW or TWD."""
import datetime as dt
from types import SimpleNamespace

import pytest

from asiaflows import build as b, sources as s
from scripts.deskpack import deskpack

TODAY = dt.date.fromisoformat(str(20261217))
D = dt.timedelta(days=1)


def legs(scale=1):
    rows = []
    for c in s.INST_CODES + ("7100", "8000", "9000", "9001"):
        d = {"9000": 3, "9001": -1, "7100": -2}.get(c, 0)
        rows.append(dict(investorGubun=c, buyPrice=(10 + d)*scale*10**8, sellPrice=10*scale*10**8,
                         diffValue=d*scale*10**8))
    return rows


def test_gross_legs_and_venue_break(monkeypatch):
    assert s.naver_cash(legs()) == 120
    for bad in [legs()[:-1], legs() + legs()[:1], [dict(legs()[0], buyPrice=None)] + legs()[1:],
                [dict(legs()[0], buyPrice=1)] + legs()[1:]]:
        assert s.naver_cash(bad) is None
    first = dt.date.fromisoformat(s.NXT_START)
    def page(url, **kw):
        nxt = "NXT" in url
        rows = [dict(bizdate=f"{first+k*D:%Y%m%d}", netAmounts=legs(2 if nxt else 1))
                for k in ((0,) if nxt else (-1, 0, 1))] if "startIdx=0" in url else []
        return SimpleNamespace(json=lambda: dict(content=rows))
    monkeypatch.setattr(s, "get", page)
    monkeypatch.setattr(s.time, "sleep", lambda t: None)
    r = s.naver_bulk("KOSPI", str(first-D))
    cash, _ = b.collect_cash({"kospi": r}, TODAY)
    assert cash["kospi"] == {str(first-D):120, str(first):360}
    assert r[str(first)]["foreign"] == 6 and r[str(first+D)]["foreign"] is None
    assert "_cash" not in str(r)


def test_no_gaps_or_cross_venue_ranks():
    first = dt.date.fromisoformat(s.NXT_START)
    dates = [str(first + k*D) for k in range(-6, 6)]
    raw = {d: dict(foreign=-1 if i < 6 else 1) for i, d in enumerate(dates)}
    cash = {d: 10 for d in dates}
    cash[dates[-1]] = 60
    before, after = b.cash_share("kosdaq", dates, raw, cash)
    assert before["windows"][1]["pct"] == 50 and before["windows"][1]["valid"] == 2
    w = after["windows"][1]
    assert w["possible"] == 2 and w["share"] == .05 and w["pct"] == 25
    for missing in [None, 0, -1, float("inf"), .1]:
        cash[dates[-2]] = missing
        w = b.cash_share("kosdaq", dates, raw, cash)[1]["windows"][1]
        assert w["valid"] == 0 and w["share"] is w["pct"] is None


def test_twse_scope_foreign_dealers_and_calendar(monkeypatch):
    notes = ["Statistics cover regular, Odd-lot, After-hour Fixed Price, and Block trading, but exclude Auction and Tender offers."]
    doc = dict(stat="OK", date=f"{TODAY:%Y%m%d}", hints="(NT$,Share)", notes=notes,
               fields=["Date","Trade Volume","Trade Value"],
               data=[[f"{TODAY:%Y/%m/%d}","100","1,000"],[f"{TODAY+D:%Y/%m/%d}","100","999"]])
    monkeypatch.setattr(s, "get", lambda *a, **kw: SimpleNamespace(json=lambda: doc))
    assert s.twse_cash(TODAY) == {str(TODAY):1000}
    doc["notes"] = ["Other scope"]
    with pytest.raises(ValueError):
        s.twse_cash(TODAY)
    foreign = dict(stat="OK", hints="(NT$)", notes=notes, fields=["Item","Total Buy","Total Sell","Difference"],
                   data=[[s.TWSE_FOREIGN+"(Foreign Dealers excluded)", "7","2","5"],["Foreign Dealers","1","3","-2"]])
    assert s.parse_twse(foreign) == dict(foreign=3,foreign_dealers=-2,_scope=True,_floor=8)
    assert "_scope" not in s.parse_twse(dict(foreign, notes=[]))
    wrong = notes[0].replace("cover", "do not cover")
    assert "_scope" not in s.parse_twse(dict(foreign, notes=[wrong]))


def test_digest_needs_fresh_identical_sessions(monkeypatch):
    now = dt.datetime.combine(TODAY, dt.time(9), b.SGT)
    dates = [str(TODAY-i*D) for i in reversed(range(10))]
    groups = b.cash_share("twse", dates, {d:{"foreign":-1} for d in dates}, {d:200 for d in dates})
    panel = dict(id="tw_foreign", cash_share=groups, as_of=dates[-1], expected=dates[-1], overdue=0,
                 cash_expires_at=(now+dt.timedelta(hours=1)).isoformat())
    monkeypatch.setattr(deskpack, "get", lambda *a, **kw: dict(built_at=str(now), series=[panel]))
    assert f"TWSE {TODAY} -0.500% (pct 50.0, n=6)" in deskpack.asia_cash(TODAY, now)
    assert not deskpack.asia_cash(TODAY, now+dt.timedelta(hours=1))
    assert "%" not in deskpack.asia_cash(TODAY, now + D)
    panel["overdue"] = 1
    assert not deskpack.asia_cash(TODAY, now)


def test_publish_local_ratio_separate_from_dollar_conversion(monkeypatch):
    days = [str(d) for d in b.weekdays(TODAY-10*D, TODAY)]
    raw = {"twse":{d:dict(foreign=-1_000_000, _scope=True, _floor=12_000_000) for d in days},
           "kospi":{d:dict(foreign=1, _cash=100) for d in days}}
    fx = {"TWD":dict.fromkeys(days, 5), "KRW":dict.fromkeys(days, 100)}
    specs = [s for s in b.SERIES if s["id"] in ("kr_foreign_kospi", "tw_foreign")]
    monkeypatch.setattr(b, "SERIES", specs)
    monkeypatch.setattr(b, "expected_asof", lambda *a:TODAY)
    monkeypatch.setattr(b, "fetch_all", lambda *a:(raw, {}, [], fx, {}, {}))
    monkeypatch.setattr(b.time, "sleep", lambda *a:None)
    monkeypatch.setattr(s, "twse_cash", lambda _:dict.fromkeys(days, 20_000_000))
    doc, state, _ = b.build({}, TODAY)
    kr, tw = doc["series"]
    assert kr["sum_short"] == 5 and kr["cash_share"][0]["windows"][1]["share"] == .01
    assert tw["sum_short"] == -1 and tw["cash_share"][0]["windows"][1]["share"] == -.05
    assert state["twse_verified"] == days and not state["fx"]
    assert all(k not in str(state) for k in ("_cash", "_scope", "_floor", "20000000"))


def test_twse_cash_bound_withdrawal_and_verified_carry(monkeypatch):
    d = str(TODAY)
    prev = {}
    market = {d: 5000, str(TODAY-D): 4000}
    monkeypatch.setattr(s, "twse_cash", lambda _:market)
    monkeypatch.setattr(b.time, "sleep", lambda *a:None)
    raw = {"twse": {d:dict(foreign=1, _scope=True, _floor=3200)}}
    cash, _ = b.collect_cash(raw, TODAY, prev)
    assert cash["twse"] == {d: 5000, str(TODAY-D):None} and d in prev
    raw["twse"][d]["_scope"] = True
    assert b.collect_cash(raw, TODAY, prev)[0]["twse"][d] == 5000
    for row in [dict(foreign=1, _scope=True), dict(foreign=1, _scope=True, _floor=3200)]:
        market[d] = 5
        assert b.collect_cash({"twse":{d:row}}, TODAY, prev)[0]["twse"][d] is None
    monkeypatch.setattr(b, "START", TODAY)
    raw["twse"][d]["_scope"] = True
    monkeypatch.setattr(b, "now_sgt", lambda:dt.datetime.combine(TODAY, dt.time(22), b.SGT))
    b.per_day("twse", raw["twse"], set(), TODAY, lambda _:None)
    assert "_scope" not in raw["twse"][d]


@pytest.mark.parametrize("venue", ["KRX", "NXT", "both"])
def test_missing_trading_day_cannot_become_holiday(monkeypatch, venue):
    days = list(b.weekdays(TODAY-10*D, TODAY))
    hole = days[-3]
    def page(url, **kw):
        items = [dict(bizdate=f"{d:%Y%m%d}", netAmounts=legs())
                 for d in days if not (d==hole and (venue in url or venue=="both"))]
        return SimpleNamespace(json=lambda:dict(content=items if "startIdx=0" in url else []))
    monkeypatch.setattr(s, "get", page)
    monkeypatch.setattr(s.time, "sleep", lambda t:None)
    rows = s.naver_bulk("KOSPI", str(days[0]))
    if venue != "both":
        assert rows[str(hole)]["foreign"] is None
    cash = b.collect_cash({"kospi":rows}, TODAY)[0]["kospi"]
    dates = b.cash_days("kospi", sorted((d,1) for d in cash), cash)
    assert str(hole) in dates
    assert b.cash_share("kospi", dates, rows, cash)[0]["windows"][1]["share"] is None


def test_publication_clock_skips_weekend_and_holiday():
    for src in ("kospi", "kosdaq", "twse"):
        expected = TODAY+D
        closed = {str(expected+3*D)}
        t = dt.datetime.fromisoformat(b.next_cash_print(src, expected, closed))
        assert t.date() == expected+4*D
        assert b.expected_asof(src, t-dt.timedelta(seconds=1), closed) == expected
        assert b.expected_asof(src, t, closed) == t.date()


def test_twse_typhoon_closures_are_not_missing_cash_days():
    for d in (TODAY.replace(month=7,day=10), TODAY.replace(month=10,day=23)):
        rows = [(str(d-D),1), (str(d+3*D),1)]
        assert b.cash_days("twse", rows, {}) == [str(d-D), str(d+3*D)]
        assert str(d) in b.cash_days("twse", rows, {str(d):None})
