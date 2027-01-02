"""Deterministic COT risk-unit controls. All quotes and positions are synthetic."""
import csv
import datetime as dt
import io
import json
from types import SimpleNamespace

import pandas as pd
import pytest

from cftc_live import build, exposures as e
from cftc_live.schedule import NY, release_utc

TODAY = "2026-12-21"
OLD = "2026-12-14"
NOW = release_utc(dt.date.fromisoformat(TODAY))
DATES = [OLD, "2026-12-16", TODAY]
DIRECT = ("EUR", "GBP", "AUD", "NZD")


@pytest.mark.parametrize("day,prior,label", [
    ("2026-12-08", "2026-12-01", "Tue vs Tue"),
    ("2026-12-14", "2026-12-08", "Mon vs Tue (transition)"),
    ("2026-12-16", "2026-12-08", "Wed vs Tue (transition)"),
    (TODAY, OLD, "Mon vs Mon"),
    ("2026-12-30", "2026-12-23", "Wed vs Wed"),
    ("2027-01-04", "2026-12-28", "Mon vs Mon"),
])
def test_calendar(day, prior, label):
    assert e.comparison(day) == (prior, label)


def test_no_offday():
    with pytest.raises(ValueError):
        e.comparison("2026-12-15")


def fx_payload(c, dates):
    def timestamp(day):
        close = dt.datetime.combine(dt.date.fromisoformat(day), dt.time(17), NY)
        return int(close.timestamp()) - 3600

    # The adjacent hour is a deliberate trap. Both dates have different conversion rates.
    stamps = [v for d in dates for v in (timestamp(d), timestamp(d)+3600)]
    close = [v for i, _ in enumerate(dates) for v in (i+2., 99.)]
    quote = {"close": close, "open": close[:], "high": [v+.25 for v in close], "low": [v-.25 for v in close]}
    meta = dict(symbol=c+"USD=X" if c in DIRECT else c+"=X",
                currency="USD" if c in DIRECT else c, dataGranularity="1h",
                instrumentType="CURRENCY", regularMarketTime=stamps[-1]+3600)
    return {"chart": {"result": [{"meta": meta, "timestamp": stamps, "indicators": {"quote": [quote]}}]}}


def test_fx_orientation_and_dst():
    dates = ["2026-03-03", "2026-03-10"]
    for c in e.FX:
        payload = fx_payload(c, dates)
        stamps = payload["chart"]["result"][0]["timestamp"]
        assert stamps[2] - stamps[0] == 7*86400 - 3600
        want = [2, 3] if c in DIRECT else [1/2, 1/3]
        assert e.usd_per_ccy(payload, c, dates, NOW) == want
        if c not in DIRECT:
            payload["chart"]["result"][0]["meta"]["symbol"] = "USD"+c+"=X"
            assert e.usd_per_ccy(payload, c, dates, NOW) == want


@pytest.mark.parametrize("bad", [
    "ticker", "quote", "daily", "duplicate", "wrong hour", "stale", "forming", "short", "null",
    "nonfinite", "zero", "malformed", "flat", "negative", "wrong type",
])
def test_fx_cut_rejected(bad):
    dates = (OLD, TODAY)
    payload = fx_payload("JPY", dates)
    result = payload["chart"]["result"][0]
    m, ts, q = result["meta"], result["timestamp"], result["indicators"]["quote"][0]
    now = NOW
    if bad == "ticker":
        m["symbol"] = "JPYUSD=X"
    if bad == "quote":
        m["currency"] = "USD"
    if bad == "daily":
        m["dataGranularity"] = "1d"
    if bad == "duplicate":
        ts[1] = ts[0]
    if bad == "wrong hour":
        ts[2] -= 3600
    if bad == "stale":
        m["regularMarketTime"] = ts[2] + 3599
    if bad == "forming":
        now = dt.datetime.fromtimestamp(ts[2] + 3599, dt.timezone.utc)
    if bad == "short":
        q["open"].pop()
    if bad == "flat":
        q["high"][0] = q["low"][0] = q["close"][0]
    values = {"null": None, "nonfinite": float("nan"), "zero": 0, "malformed": 100,
              "negative": -2, "wrong type": True}
    if bad in values:
        q["close"][0] = values[bad]
    with pytest.raises(ValueError):
        e.usd_per_ccy(payload, "JPY", dates, now)


def test_eligible_maturity_face_and_symmetric_dv01():
    # A par 6% bond has a conversion factor of one. Compare to the annuity derivative.
    assert e.UST == {"UST2": (200000, 2), "UST5": (100000, 4.5), "UST10": (100000, 6.5),
                     "ULTRA10": (100000, 9.5), "BOND": (100000, 15), "ULTRA": (100000, 25)}
    for face, years in e.UST.values():
        expected = face * (1 - 1.03**(-2*years)) / .06 / 10000
        assert e.contract_dv01(face, years, .06) == pytest.approx(expected, rel=1e-6)
    assert e._yield({"5 Yr": 2, "7 Yr": 6}, 6.5) == pytest.approx(.05)


def test_dated_curve_never_carries_or_takes_future():
    rows = [{"Date": dt.date.fromisoformat(d).strftime("%m/%d/%Y"),
             **{f"{i} Yr": j for i in e.NODES}} for j, d in enumerate(DATES)]
    dates = OLD, TODAY
    assert e.treasury_factors(rows[1:], dates) == e.treasury_factors(rows + rows[:1], dates) == {}
    rows[0]["30 Yr"] = "NaN"
    ok = e.treasury_factors(rows, dates)
    assert set(ok) == e.UST.keys() - {"ULTRA"}
    assert ok["UST2"] == [e.contract_dv01(200000, 2, y) for y in (0, .02)]
    assert "total" not in e._risk(dict.fromkeys(e.UST, [10, 0]), ok)
    del ok["UST10"]
    assert not e._risk(dict.fromkeys(e.UST, [10, 0]), ok)


def setup_feeds(monkeypatch, tmp_path):
    primary = {r: [] for r in e.ALL}  # futures only
    both = {r: [] for r in e.ALL}     # futures and options combined, the main count
    extra = {r: [] for r in e.ALL}
    units = {}
    for key, _, code, _, _, report, _ in build.MARKETS:
        units[key] = code
        for kind in (report, "legacy"):
            for i, day in enumerate(DATES):
                # Wednesday's outsized leg must not enter a Monday calculation.
                amount = [1, 55, 3][i]
                r = {e.DATE: day, e.CODE: code, e.OI: 5000}
                for g, (rep, long, short, _) in build.GROUPS.items():
                    if rep == kind:
                        r[long], r[short] = (100, 100+amount) if g == "cm" else (100+amount, 100)
                        if g in build.SPREAD:
                            r[build.SPREAD[g]] = 3
                primary[kind].append(r)
                fut = {**r, e.KIND: "FutOnly", e.UNITS: e._units(key, {e.UNITS: "same"})}
                comb = {**fut, e.KIND: "Combined", e.OI: 5300}
                for g, (rep, long, short, _) in build.GROUPS.items():
                    if rep == kind and g != "am":
                        comb[short if g in ("lev", "mm", "nc") else long] += 3*amount
                both[kind].append({k: comb[k] for k in r})
                extra[kind].extend([fut, comb])

    def response(rows):
        stream = io.StringIO()
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        return SimpleNamespace(text=stream.getvalue())

    def get(url, params=None):
        if "treasury.gov" in url:
            return response([{"Date": dt.date.fromisoformat(d).strftime("%m/%d/%Y"),
                              **{f"{i} Yr": 6 for i in e.NODES}} for d in DATES])
        if "finance.yahoo" in url:
            return SimpleNamespace(json=lambda: fx_payload(url.split("/")[-1][:3], (OLD, TODAY)))
        kind, = [k for k in e.ALL if e.ALL[k] in url]
        return response(extra[kind])

    class Clock(dt.datetime):
        when = NOW

        @classmethod
        def now(cls, tz=None):
            return cls.when.astimezone(tz)

    monkeypatch.setattr(build.dt, "datetime", Clock)
    monkeypatch.setattr(build, "fetch", lambda r, codes, sets=None: pd.DataFrame((both if sets is None else primary)[r]))
    monkeypatch.setattr(e, "_get", get)

    def run():
        build.build(tmp_path)
        return json.loads((tmp_path/"cftc.json").read_text())

    return run, extra, units, Clock


def test_full_board_and_currency_weights(monkeypatch, tmp_path):
    run, _, _, _ = setup_feeds(monkeypatch, tmp_path)
    doc = run()
    x = doc["meta"]["exposures"]
    assert (x["d"], x["from"], x["leg"]) == (TODAY, OLD, "Mon vs Mon")
    assert set(x["wedge"]) == {r["key"] for r in doc["rows"]}
    assert all(len(w) == 5 for w in x["wedge"].values())
    assert x["wedge"]["JPY"]["lev"] == x["wedge"]["GOLD"]["mm"] == {"net": -9, "chg": -6}
    assert x["wedge"]["EUR"]["am"] == {"net": 0, "chg": 0}
    assert x["wedge"]["GOLD"]["pm"] == {"net": 9, "chg": 6}
    assert x["wedge"]["GOLD"]["nc"] == {"net": -9, "chg": -6}
    assert "mm" not in x["wedge"]["EUR"] and "lev" not in x["wedge"]["GOLD"]

    # Independent contract multipliers, inversion and signed valuation dates.
    def g10(rate):
        return (125000+62500+100000+100000)*rate + (12500000+125000+100000)/rate

    # size = contracts of net position per unit of the fixture's amount: futures only, then with options.
    for g, alone, full in (("lev", 1, -2), ("dealer", 1, 4), ("am", 1, 1), ("nc", 1, -2), ("cm", -1, 2)):
        for basis, size in (("_fut", alone), ("", full)):
            a, b = -size*g10(2), -size*3*g10(3)
            assert x["usd"+basis][g] == {
                "G10": {"usd": round(b), "chg": round(b-a)},
                "EM": {"usd": -size*1100000, "chg": -size*550000},
                "total": {"usd": round(b-size*1100000), "chg": round(b-a-size*550000)}, "missing": [],
            }
            risk = x["ust"+basis][g]
            assert risk["UST10"]["ty"] == size*3 and risk["UST10"]["ty_chg"] == size*2
            assert risk["total"]["dv01"] == pytest.approx(sum(risk[k]["dv01"] for k in e.UST), abs=.04)
            assert risk["total"]["ty"] == pytest.approx(sum(risk[k]["ty"] for k in e.UST), abs=.04)
            assert abs(risk["ULTRA10"]["ty"]) > abs(size)*3
    eur = next(r for r in doc["rows"] if r["key"] == "EUR")["g"]
    assert (eur["lev"]["net"], eur["lev"]["fut"]["net"], eur["lev"]["split"]) == (-6, 3, True)
    assert (eur["am"]["net"], eur["am"]["fut"]["net"], eur["am"]["split"]) == (3, 3, False)
    assert doc["meta"]["basis"] == "combined" and doc["meta"]["fut_missing"] == []
    assert not any(raw in json.dumps(x) for raw in ("=X", "timestamp", "contract_units", "regularMarketTime"))


def test_isolate_partial_conflicting_or_misdated_sources(monkeypatch, tmp_path):
    run, extra, codes, _ = setup_feeds(monkeypatch, tmp_path)

    def row(key, day=TODAY, side="Combined"):
        return next(r for r in extra["tff"] if r[e.CODE] == codes[key] and r[e.DATE] == day and r[e.KIND] == side)

    row("JPY", OLD)[e.DATE] = "2026-12-09"
    row("EUR")[build.GROUPS["lev"][1]] = None
    row("CAD")[build.SPREAD["am"]] = 9000
    row("CHF")[e.UNITS] = "other contract"
    row("AUD")[e.OI] = 4999
    row("GBP", side="FutOnly")[build.GROUPS["lev"][1]] += 1
    row("UST5", OLD, "FutOnly")[e.UNITS] = "(CONTRACTS OF $200,000 FACE VALUE)"
    extra["tff"].append(dict(row("BRL"), open_interest_all=6000))
    for r in extra["disagg"]:
        if r[e.CODE] == codes["GOLD"] and r[e.DATE] == OLD:
            r[e.UNITS] = "prior multiplier"
    x = run()["meta"]["exposures"]
    assert "lev" not in x["wedge"]["EUR"] and "am" in x["wedge"]["EUR"]
    assert "am" not in x["wedge"]["CAD"] and "lev" in x["wedge"]["CAD"]
    for key in ("JPY", "CHF", "AUD", "BRL", "UST5", "GOLD"):
        assert set(x["wedge"][key]) == {"nc", "cm"}
    assert x["usd_fut"]["lev"]["missing"] == ["GBP"]
    assert set(x["usd_fut"]["lev"]) == {"missing", "EM"}
    assert "total" in x["usd_fut"]["am"] and "total" in x["usd"]["nc"]
    # A currency without a verified options leg is missing from the main number, never counted as futures only.
    assert set(x["usd"]["lev"]["missing"]) == {"EUR", "JPY", "GBP", "CHF", "AUD", "BRL"} and set(x["usd"]["lev"]) == {"missing"}
    assert "total" not in x["ust"]["lev"] and "total" in x["ust"]["cm"]


def test_outages_and_release_boundaries_do_not_change_futures(monkeypatch, tmp_path):
    run, _, _, clock = setup_feeds(monkeypatch, tmp_path)
    doc = run()
    get = e._get

    def intermittent(url, *args, **kwargs):
        if "BRL=X" in url or "treasury.gov" in url or e.ALL["legacy"] in url:
            raise TimeoutError()
        return get(url, *args, **kwargs)

    monkeypatch.setattr(e, "_get", intermittent)
    partial = run()
    x = partial["meta"]["exposures"]
    assert set(x["usd"]["lev"]) == {"missing", "G10"} and x["usd"]["lev"]["missing"] == ["BRL"]
    assert x["ust"]["am"] == {} and set(x["wedge"]["JPY"]) == {"lev", "am", "dealer"}
    assert partial["rows"] == doc["rows"]

    fetch = build.fetch

    def main_only(r, codes, sets=None):
        if sets is not None:
            raise RuntimeError("futures-only feed down")
        return fetch(r, codes)

    monkeypatch.setattr(build, "fetch", main_only)
    alone = run()  # the comparison is missing, the main count and its ranks stand
    assert alone["meta"]["fut_missing"] == ["disagg", "legacy", "tff"]
    assert [{k: v for k, v in g.items() if k not in ("fut", "split")} for r in doc["rows"] for g in r["g"].values()] == \
        [g for r in alone["rows"] for g in r["g"].values()]
    monkeypatch.setattr(build, "fetch", fetch)
    calls = []

    def unavailable(*args):
        calls.append(1)
        raise OSError()

    monkeypatch.setattr(e, "exposures", unavailable)
    failed = run()
    assert "exposures" not in failed["meta"] and failed["rows"] == doc["rows"]
    for t in [NOW-dt.timedelta(seconds=1), dt.datetime.fromisoformat(doc["meta"]["next_release_utc"])]:
        clock.when = t
        assert "exposures" not in run()["meta"]
    assert len(calls) == 1


def test_cross_year_fetch_requests_both_report_years(monkeypatch):
    dates = ("2026-12-28", "2027-01-04")
    calls = []

    def get(url):
        year = url.split(".csv/")[1].split("/")[0]
        calls.append(year)
        d, = [dt.date.fromisoformat(s) for s in dates if s.startswith(year)]
        header = "Date," + ",".join(f"{n} Yr" for n in e.NODES)
        return SimpleNamespace(text=header+"\n"+d.strftime("%m/%d/%Y")+",6"*len(e.NODES))

    monkeypatch.setattr(e, "_get", get)
    assert set(e._treasury(dates)) == set(e.UST)
    assert calls == ["2026", "2027"]
