"""Parsers and statistics of the Asia flows tab (asiaflows/). Offline: fixtures are trimmed copies of the
publishers' own layouts as read on 16 Dec 2026."""
import datetime as dt
import io
import json
import pathlib
import re
import sys

import pytest

from asiaflows import build as B
from asiaflows import sources as S


def test_num():
    assert S.num("1,234.5") == 1234.5
    assert S.num("(110.97)") == -110.97
    assert S.num("+16,974") == 16974
    assert S.num("-") is None


def test_twse_foreign_includes_dealers():
    j = {"stat": "OK", "data": [
        ["Securities Investment Trust Companies", "1", "2", "-1,000"],
        ["Foreign Investors include Mainland Area Investors(Foreign Dealers excluded)", "9", "8", "55,664,051"],
        ["Foreign Dealers", "0", "0", "100"], ["Total", "0", "0", "0"]]}
    v = S.parse_twse(j)
    assert v["foreign"] == 55664151 and v["trusts"] == -1000
    assert S.parse_twse({"stat": "很抱歉，沒有符合條件的資料!"}) is None


NSDL = """<td>01-Dec-2026</td><td>Equity</td><td>Stock Exchange</td><td>79313.60</td><td>69439.69</td><td>9873.91</td>
<td>1066.64</td><td>Rs.92.5699</td><td>Primary market &amp; others</td><td>283.46</td><td>11.28</td><td>272.18</td><td>29.40</td>
<td>Sub-total</td><td>79597.06</td><td>69450.97</td><td>10146.09</td><td>1096.04</td>
<td>Debt-General Limit</td><td>Sub-total</td><td>78.06</td><td>230.85</td><td>(152.79)</td><td>(16.51)</td>
<td>Debt-FAR</td><td>Sub-total</td><td>541.22</td><td>5427.29</td><td>(4886.07)</td><td>(527.82)</td>
<td>Hybrid</td><td>Sub-total</td><td>27.46</td><td>142.56</td><td>(115.10)</td><td>(12.43)</td>
<td>Total</td><td>80417.36</td><td>75362.71</td><td>5054.65</td><td>546.03</td>
<td>Total for December</td><td>Equity</td><td>Sub-total</td><td>1</td><td>1</td><td>999999</td><td>99999</td>
<td>Total</td><td>1</td><td>1</td><td>1</td><td>99999</td>
<td>01-Dec-2026</td><td>Index Futures</td><td>9025.00</td>"""


def test_nsdl_parse_skips_month_total():
    r = S.parse_nsdl(NSDL)
    assert list(r) == ["2026-12-01"]
    v = r["2026-12-01"]
    assert v["equity"] == 1096.04 and round(v["debt"], 2) == -544.33 and v["total"] == 546.03


MOF = ("period,a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,q,r,s,t,u,v\n"
       '2025．12．28〜1．3,"1,000 ",900 ,100 ,0,0,-50 ,0,0,0,0,0,0,0,"-2,608 ",0,0,"19,403 ",0,0,0,0,0\n'
       '2026．11．29〜12．5,"44,776 ","37,950 ","6,826 ","105,171 ","113,067 ","-7,896 ",0,0,0,0,0,0,0,"-2,608 ",0,0,"19,403 ",0,0,0,0,0\n')


def test_mof_parse_and_year_cross():
    r = S.parse_mof(MOF)
    assert sorted(r) == ["2026-01-03", "2026-12-05"]
    assert r["2026-12-05"] == dict(res_equity=6826, res_bonds=-7896, nonres_equity=-2608, nonres_bonds=19403)


def test_usd_conversion_and_stats():
    fx = {"KRW": {f"2026-01-{d:02d}": 1400.0 for d in range(1, 31)}, "TWD": {"2026-01-01": 32.0}}
    raw = {"kospi": {f"2026-01-{d:02d}": {"foreign": 100.0} for d in range(2, 31)},
           "twse": {"2026-01-02": {"foreign": 3.2e9}}}
    spec = next(s for s in B.SERIES if s["id"] == "kr_foreign_kospi")
    rows = B.to_usd(spec, raw, fx)
    assert rows[0][1] == round(100 * 100 / 1400, 2)            # 100 x 100m KRW at 1400 = USD 7.14m
    tw = B.to_usd(next(s for s in B.SERIES if s["id"] == "tw_foreign"), raw, fx)
    assert tw == [("2026-01-02", 100.0)]                         # TWD 3.2bn at 32 = USD 100m
    st = B.stats(spec, rows, fx, dt.date(2026, 1, 31))
    assert st["streak"] == len(rows) and st["sum_mid"] == round(20 * rows[0][1], 2)


def test_expected_print_and_overdue():
    at = lambda *a: dt.datetime(*a, tzinfo=B.SGT)  # noqa: E731
    wed_eve, wed_noon = at(2026, 12, 16, 20, 0), at(2026, 12, 16, 12, 0)
    assert B.expected_asof("kospi", wed_eve, set()) == dt.date(2026, 12, 16)
    assert B.expected_asof("kospi", wed_noon, set()) == dt.date(2026, 12, 15)
    # Codex P1: Monday's data on Wednesday evening is two sessions behind, no grace period.
    assert B.overdue("kospi", "2026-12-14", dt.date(2026, 12, 16), set()) == 2
    assert B.overdue("kospi", "2026-12-16", dt.date(2026, 12, 16), set()) == 0
    # A venue holiday is not expected (Christmas, Friday 25 Dec 2026), nor a day the job found closed.
    assert B.expected_asof("kospi", at(2026, 12, 25, 20, 0), set()) == dt.date(2026, 12, 24)
    assert B.expected_asof("twse", wed_eve, {"2026-12-16"}) == dt.date(2026, 12, 15)
    # MOF: published Thursday for the week ending the Saturday before.
    assert B.expected_asof("mof", wed_eve, set()) == dt.date(2026, 12, 5)
    assert B.expected_asof("mof", at(2026, 12, 17, 10, 0), set()) == dt.date(2026, 12, 12)
    assert B.overdue("mof", "2026-12-05", dt.date(2026, 12, 12), set()) == 1


def test_stale_fx_does_not_convert_new_flows():
    # Codex P1: FX ending a month earlier must not convert a new flow; the series stops at the last convertible day.
    fx = {"KRW": {"2026-11-16": 1400.0}}
    raw = {"kospi": {"2026-11-17": {"foreign": 100.0}, "2026-12-16": {"foreign": 100.0}}}
    spec = next(s for s in B.SERIES if s["id"] == "kr_foreign_kospi")
    assert [d for d, _ in B.to_usd(spec, raw, fx)] == ["2026-11-17"]


def test_fx_uses_completed_ny_close_only():
    """Codex P1 16 Dec: only completed 17:00 New York closes convert flows; the unfinished session is left out."""
    import datetime as dt
    from asiaflows.sources import completed_fx, NY

    def ts(y, m, d, h):
        return int(dt.datetime(y, m, d, h, tzinfo=NY).timestamp())

    daily = {"meta": {"exchangeTimezoneName": "Europe/London"},
             "timestamp": [int(dt.datetime(2026, 12, d, tzinfo=dt.timezone.utc).timestamp()) for d in (14, 15, 16)],
             "indicators": {"quote": [{"open": [1300.0, 1310.0, 1320.0]}]}}
    hourly = {"timestamp": [ts(2026, 12, 15, 15), ts(2026, 12, 15, 16), ts(2026, 12, 16, 16)],
              "indicators": {"quote": [{"close": [1333.0, 1335.0, 1399.0]}]}}
    now = dt.datetime(2026, 12, 16, 12, 30, tzinfo=NY)          # 16 Dec session not finished
    fx = completed_fx(daily, hourly, now)
    assert fx["2026-12-15"] == 1335.0                           # the 16:00-17:00 NY bar close
    assert "2026-12-16" not in fx                               # live quote never used
    assert fx["2026-12-14"] == 1310.0                           # before the hourly history: next-day open proxy


def test_today_skipped_before_cutoff(monkeypatch):
    """Codex P1 16 Dec: an intraday partial session is never stored before the venue's publication cutoff."""
    import datetime as dt
    from asiaflows import build as B

    morning = dt.datetime(2026, 12, 16, 9, 50, tzinfo=B.SGT)
    monkeypatch.setattr(B, "now_sgt", lambda: morning)
    monkeypatch.setattr(B, "START", dt.date(2026, 12, 14))
    monkeypatch.setattr(B.time, "sleep", lambda s: None)
    seen = []
    raw = {"2026-12-16": {"foreign": 9.0}}
    B.per_day("kospi", raw, set(), morning.date(), lambda d: seen.append(d) or {"foreign": 1.0})
    assert dt.date(2026, 12, 16) not in seen and "2026-12-16" not in raw
    assert raw["2026-12-15"] == {"foreign": 1.0}


def test_missing_session_withholds_windows():
    """Codex P1 16 Dec: a hole in the history is a missing session, not a shorter window."""
    from asiaflows import build as B
    spec = dict(src="kospi", freq="daily", ccy="KRW", fx_sign=1)
    days = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-15", "2026-12-16"]
    rows, miss = B.align(spec, [(d, 1.0) for d in days], set())           # 14 Dec absent
    assert miss == 1 and ("2026-12-14", None) in rows
    st = B.stats(spec, rows, {}, None)
    assert st["sum_short"] is None and st["streak"] == 2 and st["n_obs"] == 7
    rows, miss = B.align(spec, [(d, 1.0) for d in days], {"2026-12-14"})  # a known closed day is not a hole
    assert miss == 0 and B.stats(spec, rows, {}, None)["sum_short"] == 5.0


def test_hk_vn_parsers_and_usd():
    from asiaflows import build as B, sources as S
    rows, pages = S.parse_em({"result": {"pages": 3, "data": [
        {"TRADE_DATE": "2026-12-15 00:00:00", "NET_DEAL_AMT": 7313.23}, {"TRADE_DATE": "2026-12-14 00:00:00", "NET_DEAL_AMT": None}]}})
    assert rows == {"2026-12-15": 7313.23, "2026-12-14": None} and pages == 3
    fx = {"HKD": {"2026-12-15": 7.8}, "VND": {"2026-12-15": 25000.0}}
    hk = next(s for s in B.SERIES if s["id"] == "hk_southbound")
    vn = next(s for s in B.SERIES if s["id"] == "vn_foreign")
    assert B.to_usd(hk, {"hk": {"2026-12-15": {"south": 7800.0}}}, fx) == [("2026-12-15", 1000.0)]
    assert B.to_usd(vn, {"vn": {"2026-12-15": {"foreign": -2.5e12}}}, fx) == [("2026-12-15", -100.0)]
    assert B.is_session("hk", __import__("datetime").date(2026, 10, 1), set()) is False   # China National Day


def test_naver_trend_codes():
    """KRX investor codes: foreigners 9000+9001, individuals 8000, institutions 1000-7000, 7100 left out."""
    from asiaflows.sources import parse_naver_trend
    row = {"bizdate": "20261215", "netAmounts": [
        {"investorGubun": c, "diffValue": str(int(v * 1e8))} for c, v in
        (("9000", -28246), ("9001", 213), ("8000", 16974), ("7100", 8133), ("1000", 8412), ("2000", -349),
         ("3000", -4037), ("3100", -2654), ("4000", 5), ("5000", 176), ("6000", 1372), ("7000", 0))]}
    got = parse_naver_trend({"content": [row]})["2026-12-15"]
    assert got == {"foreign": -28033.0, "personal": 16974.0, "institutional": 2925.0}


def test_bulk_null_is_gap_not_closure(monkeypatch):
    """Codex P1 16 Dec: a listed day with a null leg is a missing session; only an unlisted weekday is a closure."""
    import datetime as dt
    from asiaflows import build as B

    rows = {"2026-12-10": dict(south=1.0), "2026-12-11": dict(south=1.0), "2026-12-14": dict(south=None),
            "2026-12-15": dict(south=1.0), "2026-12-16": dict(south=1.0)}               # 9 Dec not listed
    monkeypatch.setattr(B, "BULK", {"hk": lambda since: rows})
    monkeypatch.setattr(B, "BULK_START", "2026-12-09")
    monkeypatch.setattr(B, "FX_SYM", {})
    for f in ("nsdl_fill", "ph_fill"):
        monkeypatch.setattr(B, f, lambda *a: None)
    monkeypatch.setattr(B.S, "mof_weekly", lambda: {})
    monkeypatch.setattr(B, "per_day", lambda *a: 0)
    raw, closed, *_ = B.fetch_all({}, dt.date(2026, 12, 16))
    assert closed["hk"] == ["2026-12-09"]
    spec = next(s for s in B.SERIES if s["id"] == "hk_southbound")
    fx = {"HKD": {d: 7.8 for d in rows}}
    al, miss = B.align(spec, B.to_usd(spec, raw, fx), set(closed["hk"]))
    assert miss == 1 and B.stats(spec, al, fx, None)["sum_short"] is None


def test_thin_fx_uses_last_bar_before_close_only_after_close():
    import datetime as dt
    from asiaflows.sources import completed_fx, NY

    def ts(d, h):
        return int(dt.datetime(2026, 12, d, h, tzinfo=NY).timestamp())

    daily = {"meta": {}, "timestamp": [], "indicators": {"quote": [{"open": []}]}}
    hourly = {"timestamp": [ts(15, 11), ts(15, 18), ts(16, 9)], "indicators": {"quote": [{"close": [25000.0, 25100.0, 25200.0]}]}}
    fx = completed_fx(daily, hourly, dt.datetime(2026, 12, 16, 12, 0, tzinfo=NY))
    assert fx == {"2026-12-15": 25000.0}           # 11:00 bar (no 16:00 trade); 18:00 bar ignored; 16 Dec not closed


def test_nxt_null_day_is_kept_as_gap(monkeypatch):
    """An empty NXT day must not abort the Korean refresh. The combined day becomes a gap."""
    from asiaflows import sources as S

    def page(venue, n):
        if n:
            return {"content": []}
        amt = [] if venue == "NXT" else [{"investorGubun": "9000", "diffValue": "100000000"}]
        return {"content": [{"bizdate": "20261215", "netAmounts": amt}]}

    class R:
        def __init__(self, j):
            self.j = j

        def json(self):
            return self.j

    monkeypatch.setattr(S, "get", lambda url, timeout=0: R(page("NXT" if "NXT" in url else "KRX", "startIdx=0" not in url)))
    monkeypatch.setattr(S.time, "sleep", lambda s: None)
    got = S.naver_bulk("KOSPI", "2026-01-01")["2026-12-15"]
    assert got["foreign"] is None and got["foreign_nxt"] is None


def test_pse_weekly_parse_and_freshness():
    """PSE weekly report page 1 (pypdf text): net foreign is the 7th number; a bare date line is a holiday."""
    import datetime as dt
    from asiaflows import build as B
    from asiaflows.sources import parse_pse
    text = """Point % Foreign
07-Dec-26          5,551.39    5,608.30   5,503.87     5,608.30        63.62          1.15                 337,253                      5,079,742           60.73
08-Dec-26
09-Dec-26          5,622.50    5,662.43   5,528.52     5,662.43        54.13          0.97                (109,111)                    12,665,969           69.07
07-Dec-26 436,397,545 4,181,993,485 77,668
12-Dec-26"""
    rows, closed = parse_pse(text, 2026, 50)
    assert rows == {"2026-12-07": {"foreign": 337253.0, "total": 5079742.0},
                    "2026-12-09": {"foreign": -109111.0, "total": 12665969.0}}
    assert closed == {"2026-12-08"}
    fx = {"PHP": {"2026-12-07": 50.0}}
    assert B.to_usd(next(s for s in B.SERIES if s["id"] == "ph_foreign"), {"ph": rows}, fx)[0] == ("2026-12-07", 6.75)
    wed = dt.datetime(2026, 12, 16, 12, 0, tzinfo=B.SGT)
    assert B.expected_asof("ph", wed, set()) == dt.date(2026, 12, 11)          # last Friday's posting
    fri = dt.datetime(2026, 12, 18, 20, 0, tzinfo=B.SGT)
    assert B.expected_asof("ph", fri, set()) == dt.date(2026, 12, 18)


def test_naver_null_investor_and_missing_nxt(monkeypatch):
    """Codex P1 16 Dec: a null investor amount is a gap, not a zero; a post-launch day without NXT is a gap; an
    empty NXT feed fails the source."""
    from asiaflows import sources as S
    row = {"bizdate": "20261215", "netAmounts": [{"investorGubun": "9000", "diffValue": None},
                                                  {"investorGubun": "9001", "diffValue": "0"},
                                                  {"investorGubun": "8000", "diffValue": "500000000"}]}
    got = S.parse_naver_trend({"content": [row]})["2026-12-15"]
    assert got["foreign"] is None and got["personal"] == 5.0 and got["institutional"] is None

    full = [{"investorGubun": c, "diffValue": "100000000"} for c in ("9000", "9001", "8000") + S.INST_CODES]
    krx = {"content": [{"bizdate": "20261215", "netAmounts": full}, {"bizdate": "20250102", "netAmounts": full}]}

    class R:
        def __init__(self, j):
            self.j = j

        def json(self):
            return self.j

    def fake(nxt_rows):
        def get(url, timeout=0):
            if "startIdx=0" not in url:
                return R({"content": []})
            return R(krx if "KRX" in url else {"content": nxt_rows})
        return get

    monkeypatch.setattr(S.time, "sleep", lambda s: None)
    monkeypatch.setattr(S, "get", fake([{"bizdate": "20261214", "netAmounts": full}]))
    out = S.naver_bulk("KOSPI", "2025-01-01")
    assert out["2026-12-15"]["foreign"] is None                  # NXT row missing after launch
    assert out["2025-01-02"]["foreign"] == 2.0                   # before NXT: KRX is the whole market
    monkeypatch.setattr(S, "get", fake([]))
    try:
        S.naver_bulk("KOSPI", "2025-01-01")
        raise AssertionError("empty NXT feed must fail")
    except RuntimeError:
        pass


# C17: generated dates and amounts, no request leaves the process.
DAY = dt.datetime.strptime("20261219", "%Y%m%d").date() - dt.timedelta(days=1)


def _carry():
    raw = {src: {str(DAY): {"foreign": 0.0}} for src in ("twse", "ph")}
    raw["nsdl"] = {str(DAY): {"equity": 0.0, "debt": 0.0}}
    return dict(built_at=dt.datetime.combine(DAY, dt.time(), B.SGT).isoformat(), raw=raw,
                closed_days={"twse": [], "ph": []}, nsdl_months=[], fx={}, panels={})


def test_previous_retries_timeout_and_truncated_body_before_success(monkeypatch):
    prior = _carry()
    replies = iter([TimeoutError(), b'{"raw":', json.dumps(prior).encode()])
    sleeps = []

    def fetch(request, timeout):
        assert request.full_url == B.PREV_URL and timeout > 0
        response = next(replies)
        if isinstance(response, Exception):
            raise response
        return io.BytesIO(response)

    monkeypatch.setattr(B.urllib.request, "urlopen", fetch)
    monkeypatch.setattr(B.time, "sleep", sleeps.append)
    assert B.load_previous(None) == prior
    assert len(sleeps) == 2 and 0 < sleeps[0] < sleeps[1]


def test_unreadable_carry_stops_before_build_or_writes(tmp_path, monkeypatch, capsys):
    prior = _carry()
    state = tmp_path / "asiaflows_state.json"
    state.write_text(json.dumps(prior))
    original = state.read_bytes()
    monkeypatch.setattr(sys, "argv", ["asiaflows.build", "--out", str(tmp_path)])
    monkeypatch.setattr(B, "build", lambda *_: pytest.fail("must not build without carry"))
    sleeps = []
    monkeypatch.setattr(B.time, "sleep", sleeps.append)
    for response in (b"{}", b"[]", b'{"raw":{}}', b'{"raw":{"twse":[]}}',
                     json.dumps(dict(prior, raw={"twse": prior["raw"]["twse"]})).encode()):
        sleeps.clear()
        monkeypatch.setattr(B.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(response))
        assert B.main() != 0
        assert len(sleeps) == 2 and "carry" in capsys.readouterr().err.lower()
        assert list(tmp_path.iterdir()) == [state] and state.read_bytes() == original


def test_explicit_carry_never_falls_back_to_network_or_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(B.urllib.request, "urlopen", lambda *a, **kw: pytest.fail("offline"))
    state = tmp_path / "previous.json"
    with pytest.raises(RuntimeError, match="carry"):
        B.load_previous(state)
    state.write_text("{}")
    with pytest.raises(RuntimeError, match="carry"):
        B.load_previous(state)
    state.write_text(json.dumps(_carry()))
    assert B.load_previous(state) == _carry()


def test_naver_reported_zero_survives_null_and_missing_buckets():
    codes = ("9000", "9001", "8000") + S.INST_CODES
    legs = [{"investorGubun": code, "diffValue": 0.0} for code in codes]

    def parse(amounts):
        row = {"bizdate": DAY.strftime("%Y%m%d"), "netAmounts": amounts}
        return S.parse_naver_trend({"content": [row]})[str(DAY)]

    assert parse(legs) == {"foreign": 0.0, "personal": 0.0, "institutional": 0.0}
    assert parse(legs[1:]) == {"foreign": None, "personal": 0.0, "institutional": 0.0}
    assert parse([dict(legs[0], diffValue=None), *legs[1:]]) == parse(legs[1:])
    assert parse([]) == {"foreign": None, "personal": None, "institutional": None}


@pytest.mark.parametrize("src, now, due", [
    ("kospi", "2026-12-22T19:29", "2026-12-22T19:30"),   # today's print still to come
    ("kospi", "2026-12-22T19:30", "2026-12-23T19:30"),
    ("kospi", "2026-12-24T20:00", "2026-12-28T19:30"),   # Christmas, then the weekend
    ("twse", "2026-12-22T15:59", "2026-12-22T16:30"),
    ("ph", "2026-12-22T15:59", "2026-12-25T19:00"),      # weekly, Friday evening
    ("ksd", "2026-12-24T11:59", "2026-12-24T12:00"),     # Wednesday's settlements
    ("ksd", "2026-12-25T20:00", "2026-12-26T12:00"),     # Friday's, on Saturday; KSD settles on Christmas Day
    ("ksd", "2026-12-26T12:00", "2026-12-29T12:00"),
    ("mof", "2026-12-24T08:59", "2026-12-24T09:00"),
    ("mof", "2026-12-24T09:00", "2027-01-07T09:00"),     # no release in the New Year week
    ("mof", "2027-01-07T09:00", "2027-01-15T09:00"),     # Monday holiday: Friday
])
def test_next_print_is_always_ahead_of_the_build(src, now, due):
    stamp = lambda x: dt.datetime.fromisoformat(x).replace(tzinfo=B.SGT)  # noqa: E731
    assert B.next_print(src, stamp(now), set()) == stamp(due).isoformat()


def test_flow_tables_do_not_share_the_attention_grid_class():
    # .af-grid in style.css is the Attention outcome grid (43rem, right-aligned): sharing it hid half this tab.
    page = (pathlib.Path(__file__).resolve().parents[1] / "site" / "asiaflows.js").read_text()
    assert not re.search(r"""["' ]af-(grid|toolbar|context|notice)""", page)


def test_chart_sums_follow_the_table_and_restart_each_year():
    d = [str(x) for x in B.weekdays(dt.date(2024, 1, 1), dt.date(2026, 12, 18))]
    v = [float(i % 7 - 3) for i in range(len(d))]
    spec = dict(id="x", src="nsdl", key="equity", ccy="INR", freq="daily", fx_sign=1)
    st = B.stats(spec, list(zip(d, v)), {}, dt.date(2026, 12, 18))
    h = st["hist"]
    assert {len(x) for x in h["sums"].values()} == {len(h["d"])} == {260}
    assert (h["sums"]["s5"][-1], h["sums"]["m3"][-1], h["sums"]["ytd"][-1]) == (st["sum_short"], st["sum_long"], st["ytd"])
    assert h["sums"]["y1"][-1] == sum(v[-250:]) and None not in h["sums"]["y1"]
    first = next(i for i, x in enumerate(h["d"]) if x >= "2026")
    assert h["sums"]["ytd"][first] == h["v"][first]


def test_running_ytd_never_bridges_a_gap_or_a_late_start():
    d = ["2025-06-02", "2025-06-03", "2026-01-01", "2026-01-02", "2026-01-05", "2027-01-01"]
    assert B.running_ytd(d, [1, 2, 3, None, 5, 6]) == [None, None, 3, None, None, 6]


# ---------------------------------------------------------------- Korean buying of US stocks
def _ksd_items(net, n=50):
    return [dict(isin=f"US{i:03d}", buyAmtUsd=5e6, sellAmtUsd=5e6 - net * 1e6 / n, netBuyAmtUsd=net * 1e6 / n)
            for i in range(n)]


def _ksd_page(days, shown, items):
    head = json.dumps(dict(buys=items[:25], sells=items[25:], selectedSettlementDate=shown), separators=(",", ":"))
    text = json.dumps(dict(days=[dict(date=d, items=i) for d, i in days]), separators=(",", ":")) + head
    cut = len(text) // 2                                          # Next.js streams the data in pieces
    return "".join(f"<script>self.__next_f.push([1,{json.dumps(p)}])</script>" for p in (text[:cut], text[cut:]))


def test_ksd_page_days_newest_day_and_incomplete_days():
    page = _ksd_page([("2026-12-23", _ksd_items(100)), ("2026-12-24", _ksd_items(9, 49)), ("2026-12-28", [])],
                     "2026-12-25", _ksd_items(-20))
    assert S.parse_ksd(page) == {"2026-12-23": {"net": 100.0}, "2026-12-25": {"net": -20.0}}
    bad = _ksd_items(100)
    bad[0]["netBuyAmtUsd"] = 7e6                                  # does not equal purchases less sales
    assert S.parse_ksd(_ksd_page([("2026-12-23", bad)], "2026-12-23", bad)) == {}
    with pytest.raises(ValueError):
        S.parse_ksd("<html>maintenance</html>")


def test_ksd_refresh_fills_only_days_after_us_holidays(monkeypatch):
    class R:
        text = _ksd_page([("2026-12-24", _ksd_items(9)), ("2026-12-29", _ksd_items(50)), ("2026-12-30", _ksd_items(1))],
                         "2026-12-30", _ksd_items(1))
    monkeypatch.setattr(S, "get", lambda *a, **k: R)
    raw = {}
    S.ksd_us(raw, dt.date(2026, 12, 29))
    assert raw["2026-12-28"] == {"net": 0.0}                      # Friday 25 Dec: New York closed
    assert raw["2026-12-29"] == {"net": 50.0} and raw["2026-12-24"] == {"net": 9.0}
    assert "2026-12-30" not in raw and "2026-12-26" not in raw
    assert raw["2026-01-01"] == {"net": 504.35}                   # history comes from the seed


def test_ksd_day_on_show_is_listed_as_pointers_and_empty_page_is_not_an_error(monkeypatch):
    # Seen live 28-29 Dec 2026: the newest day's rows point into the two tables, and the page goes empty while a day
    # is incomplete (the day after Christmas, when nothing settled).
    rows = _ksd_items(30)
    ptr = [f"$13:1:props:children:4:props:{'buys' if i < 25 else 'sells'}:{i % 25}" for i in range(50)]
    month = _ksd_page([("2026-12-28", []), ("2026-12-29", ptr), ("2026-12-23", _ksd_items(100))], "2026-12-29", rows)
    assert S.parse_ksd(month) == {"2026-12-29": {"net": 30.0}, "2026-12-23": {"net": 100.0}}
    empty = 'self.__next_f.push([1,' + json.dumps('{"days":[],"selectedSettlementDate":"2026-12-28"}') + '])</script>'
    assert S.parse_ksd(empty) == {}
    asked = []

    def get(url, **k):
        asked.append(url)
        return type("R", (), {"text": month if "?date=" in url else empty})
    monkeypatch.setattr(S, "get", get)
    raw = {}
    S.ksd_us(raw, dt.date(2026, 12, 28))
    assert raw["2026-12-28"] == {"net": 0.0} and len(asked) == 1    # nothing missing: one page is enough
    S.ksd_us(raw, dt.date(2026, 12, 29))
    assert raw["2026-12-29"] == {"net": 30.0} and asked[-1].endswith("?date=2026-12-28")


def test_ksd_seed_is_whole():
    seed = S.ksd_seed()
    days = B.weekdays(dt.date(2026, 1, 1), dt.date(2026, 12, 25))
    assert sorted(seed) == [str(d) for d in days]
    assert round(sum(v["net"] for d, v in seed.items() if d[:7] == "2026-11"), 1) == 5550.2
    assert all(abs(seed[str(d)]["net"]) < 0.1 for d in days if S.ksd_after_us_holiday(d) and str(d) != "2026-01-01")


def test_ksd_line_is_usd_and_a_krw_outflow():
    spec = next(s for s in B.SERIES if s["src"] == "ksd")
    raw = {"ksd": {"2026-12-24": {"net": 9.0}}}
    assert B.to_usd(spec, raw, {}) == [("2026-12-24", 9.0)] and spec["fx_sign"] == -1
    assert B.expected_asof("ksd", dt.datetime(2026, 12, 26, 12, 0, tzinfo=B.SGT), set()) == dt.date(2026, 12, 25)
    assert B.bok_check({}) == ""
    assert "+5.71bn in 2026-10 after +1.10bn in 2026-09 (75th pct of months since 2026)" in B.bok_check(
        {"2026-09": {"hh": 1096.9}, "2026-10": {"hh": 5709.2}})


def test_mof_weeks_follow_the_ministrys_own_schedule():
    # www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/schedule.htm, read 31 Dec 2026:
    # release day -> last Saturday covered.
    schedule = {"2027-01-07": "2027-01-02", "2027-01-15": "2027-01-09", "2027-01-21": "2027-01-16",
                "2027-01-28": "2027-01-23", "2027-02-04": "2027-01-30", "2027-02-12": "2027-02-06",
                "2027-02-18": "2027-02-13", "2027-02-26": "2027-02-20", "2027-03-04": "2027-02-27",
                "2027-03-11": "2027-03-06", "2027-03-18": "2027-03-13", "2027-03-26": "2027-03-20",
                "2027-04-01": "2027-03-27", "2027-04-08": "2027-04-03", "2027-04-15": "2027-04-10",
                "2027-04-22": "2027-04-17", "2027-04-30": "2027-04-24", "2027-05-13": "2027-05-08",
                "2027-05-20": "2027-05-15", "2027-05-27": "2027-05-22", "2027-06-03": "2027-05-29",
                "2027-06-10": "2027-06-05", "2027-06-17": "2027-06-12", "2027-06-24": "2027-06-19",
                "2027-07-01": "2027-06-26", "2027-07-08": "2027-07-03"}
    before = dt.date(2026, 12, 19)
    assert B.expected_asof("mof", dt.datetime(2026, 12, 31, 9, 40, tzinfo=B.SGT), set()) == before
    for day, last in schedule.items():
        at = lambda h: dt.datetime.fromisoformat(f"{day}T{h}").replace(tzinfo=B.SGT)  # noqa: E731
        assert B.expected_asof("mof", at("08:59"), set()) == before
        before = dt.date.fromisoformat(last)
        assert B.expected_asof("mof", at("09:00"), set()) == before
        assert B.next_print("mof", at("08:59"), set()) == at("09:00").isoformat()
