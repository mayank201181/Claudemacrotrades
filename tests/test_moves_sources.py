"""Joining a Movers row to its older private history and public daily supplements."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from io import BytesIO
import json
from urllib.parse import quote, unquote
from xml.etree.ElementTree import iterparse
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from scripts.freshness import VENUE
from seasonality import build, core, moves, moves_feeds, moves_history, moves_sources as sources


def weekdays(n=500):
    days = np.arange("2024-01-01", "2026-12-01", dtype="datetime64[D]")
    return days[np.is_busday(days)][:n]


def archive(sid, days, values, **meta):
    m = dict(id=sid, asset_class="FX", unit="price", calendar="") | meta
    return m, days.astype(str).tolist(), list(values)


def finding(day):
    return dict(verdicts=dict(groups=[dict(check="secondary", verdict="UNRESOLVED", reason="close_mismatch",
                                          dates=[str(day)])]))


def example(sid, name, days, values, *, group="FX", contract="", loose=False, **meta):
    s = core.Series(*archive(sid, days, values, **meta))
    d = date.fromisoformat(str(s.d[-1]))
    cal = s.meta["calendar"]
    row = moves.row(sid, group, name, s, cal, d, contract=contract, loose=loose, doubt=moves.doubts(s.meta))
    return row, {id(row): (s, cal, loose, moves.doubts(s.meta))}


def prepare(history, *examples, **kwargs):
    return sources.prepare([r for r, _ in examples], {id(r): c[id(r)] for r, c in examples}, history,
                           moves.long_histories(history), **kwargs)


def test_cnh_keeps_the_winning_tape_and_only_fixed_source_labels():
    days = weekdays()
    row, captured = example("USDCNH", "USD/CNH", days, 7.0 + np.sin(np.arange(500)) / 50, calendar="FX",
                            source="Dukascopy bid, NY 17:00", source_note="private note",
                            quarantine=[dict(date=str(days[20]), action="quarantine"),
                                        dict(date=str(days[33]), action="verified_chart")])
    s = captured[id(row)][0]
    history = {row["id"]: (s.meta, s.d, s.c)}
    line = prepare(history, (row, captured))["USDCNH"]
    assert line.series is s and line.calendar == "FX" and not line.loose
    assert line.chart == "USDCNH" and line.quarantine == {str(days[20])}
    assert line.source == ["Dukascopy, 17:00 New York."]


@pytest.mark.parametrize("sid", ["EURJPY", "DXY"])
def test_baskets_keep_the_dollar_legs_even_with_a_longer_independent_series(sid):
    days = weekdays()
    p = 10 + np.sin(np.arange(500))
    powers = moves.DXY if sid == "DXY" else moves.dollar_legs(sid)
    h = {k: archive(k, days[100:], p[100:]) for k in powers}
    h["EURUSD"][0].update(prefix="Fed H.10 · noon NY", prefix_last=str(days[240]), primary_first=str(days[241]),
                         source="Dukascopy bid, NY 17:00", quarantine=[dict(date=str(days[130]), action="quarantine")])
    h["USDJPY"][0]["accuracy"] = finding(days[155])
    h[sid] = archive(sid, days, p * 3)
    group, name = moves.universe()[sid]
    m, d, c, _ = moves.basket(h, powers)
    line = prepare(h, example(sid, name, np.array(d), c, group=group, **m))[sid]
    assert line.series.n == 400 and line.series.c == pytest.approx(c)
    assert line.doubt == {str(days[155])} and line.quarantine == {str(days[130])}
    assert "Fed H.10" in " ".join(line.source) and line.chart == sid


def test_an_fx_leg_quarantined_before_loading_still_counts_in_the_derived_sheet():
    d = weekdays()
    price = 10 + np.sin(np.arange(500)) / 10
    meta, days, closes = archive("USDCNH", d, price, quarantine=[dict(date=str(d[25]), action="quarantine")])
    h = {"USDCNH": (meta, *build.visible(dict(d=days, c=closes), meta)),
         "USDJPY": archive("USDJPY", d, price + 2, accuracy=finding(d[40]))}
    m, dates, values, _ = moves.basket(h, moves.dollar_legs("CNHJPY"))
    row, cap = example("CNHJPY", "CNH/JPY", np.array(dates), values, group="FX crosses", **m)
    line = prepare(h, (row, cap))["CNHJPY"]
    doc, _ = moves_history.detail(row, line, cap[id(row)])
    assert doc["left"]["quarantine"] == doc["left"]["doubt"] == 1
    # First close and today are not past ends. Both days either side of each rejected close are lost.
    assert doc["h"][0]["tables"][-1]["a"][0] == 500 - 2 - 4


def test_direct_chart_starts_later_and_stops_earlier_than_the_basket():
    d = weekdays()
    p = 10 + np.sin(np.arange(500))
    h = {"USDCNH": archive("USDCNH", d, p), "USDJPY": archive("USDJPY", d, p * 3),
         "CNHJPY": archive("CNHJPY", d[250:-17], np.r_[np.nan, p[251:-18], np.nan])}
    m, days, closes, _ = moves.basket(h, moves.dollar_legs("CNHJPY"))
    row, cap = example("CNHJPY", "CNH/JPY", np.array(days), closes, group="FX crosses", **m)
    line = prepare(h, (row, cap))["CNHJPY"]
    assert line.series.n == 500 and line.chart == "CNHJPY"
    assert line.chart_first == str(d[251]) and line.chart_last == str(d[-19])
    doc, _ = moves_history.detail(row, line, cap[id(row)])
    assert doc["chartFirst"] == line.chart_first and doc["chartLast"] == line.chart_last
    h.pop("CNHJPY")
    line = prepare(h, (row, cap))["CNHJPY"]
    assert line.series.n == 500 and line.chart is None and line.chart_first is None and line.chart_last is None


def test_early_swaps_in_percent_join_the_later_bp_tape_once():
    sid, d = "CRV_US_SWAP_2Y", weekdays()
    p = 400 + np.sin(np.arange(len(d)))
    h = {sid: archive(sid, d[:-1], p[:-1] / 100, unit="%", asset_class="Rates",
                      source="DTCC public CFTC Part 43", accuracy=finding(d[12]))}
    def swap(k):
        return example(k, moves.universe()[k][1], d[-90:], p[-90:] + 4, group="Rates", contract="late trades",
                       asset_class="Rates", unit="bp", loose=True)
    lines = prepare(h, swap(sid), swap("CRV_US_SWAP_30Y"))
    old, recent = lines[sid], lines["CRV_US_SWAP_30Y"]
    assert old.loose and old.series.c == pytest.approx(p + 4)
    assert old.series.label == "bp" and old.doubt == {str(d[12])} and old.chart == sid
    assert "Before" in old.source[0] and "DTCC" in old.source[0]
    assert recent.chart is None and recent.series.n == 90 and "recent reports" in recent.source[-1]


def test_yield_and_spread_take_the_longest_approved_source_and_its_disputes():
    d = weekdays()
    bund, oat = 250 + np.sin(np.arange(500)), 300 + np.cos(np.arange(500))
    h = {"DE10Y": archive("DE10Y", d, bund, asset_class="Rates", unit="bp", accuracy=finding(d[11])),
         "CRV_DE_GOV_10Y": archive("CRV_DE_GOV_10Y", d[100:], bund[100:], asset_class="Rates", unit="bp",
                                    accuracy=finding(d[155])),
         "FR10Y": archive("FR10Y", d, oat / 100, asset_class="Rates", unit="%", accuracy=finding(d[33]))}
    bond = example("FGBL", "Germany 10Y yield", d[-130:], bund[-130:] - 232, group="Bonds", asset_class="Rates", unit="bp")
    spread = example("FOAT-FGBL", "France-Germany 10Y spread", d[-130:], (oat - bund)[-130:] - 50,
                     group="Rates", asset_class="Rates", unit="bp")
    lines = prepare(h, bond, spread)
    assert lines["FGBL"].series.c == pytest.approx(bund - 232) and lines["FGBL"].chart == "DE10Y"
    assert lines["FGBL"].doubt == {str(d[11])}
    line = lines["FOAT-FGBL"]
    assert line.chart is None and line.series.c == pytest.approx(oat - bund - 50)
    assert line.doubt == {str(d[11]), str(d[33])}


def test_slopes_use_both_yields_even_when_there_is_no_curve_row_in_history():
    d = weekdays()
    x, y = 250 + np.sin(np.arange(500)), 300 + np.cos(np.arange(500))
    h = {f"CRV_{cc}_GOV_{t}Y": archive(f"CRV_{cc}_GOV_{t}Y", d, p, asset_class="Rates", unit="bp",
                                       quarantine=[dict(date=str(d[t]), action="quarantine")])
         for cc in ("US", "AU") for t, p in ((2, x), (3, x), (10, y))}
    h["US2Y10Y"] = archive("US2Y10Y", d, y - x, asset_class="Rates", unit="bp")
    for t in (2, 10):
        h[f"CRV_US_GOV_{t}Y"][0].update(prefix="Fed H.15 via FRED", prefix_last=str(d[249]),
                                        primary_first=str(d[250]), source="US Treasury")
    aust = example("XT-YT", "Australia 3s10s curve", d[-120:], (y - x)[-120:], group="Rates", asset_class="Rates", unit="bp")
    us = example("US2s10s", "US 2s10s curve", d, y - x, group="Rates", asset_class="Rates", unit="bp")
    lines = prepare(h, aust, us)
    assert lines["XT-YT"].series.c == pytest.approx(y - x)
    assert lines["XT-YT"].quarantine == {str(d[3]), str(d[10])}
    assert lines["US2s10s"].quarantine == {str(d[2]), str(d[10])} and lines["US2s10s"].chart == "US2Y10Y"
    assert "Fed H.15" in lines["US2s10s"].source[1] and "US Treasury" in lines["US2s10s"].source[1]


def test_a_front_roll_is_a_jump_end_and_the_join_does_not_add_a_second_jump():
    d = weekdays()
    p = 70 + np.sin(np.arange(500))
    p[200:] *= 1.10
    p[100] = -5
    h = {"WTI": archive("WTI", d, p, asset_class="Commodities", _rolls=[str(d[200])])}
    # A different delivery from the front, even in the overlap.
    own = example("CL", "WTI crude", d[-120:], p[-120:] * .95, group="Commodities", asset_class="Commodities")
    line = prepare(h, own)["CL"]
    assert line.series.c == pytest.approx(p * .95) and line.chart == "WTI"
    assert str(d[200]) in line.rolls and "changed contract is left out" in line.source[-1]
    assert own[0]["unit"] == "%" and line.series.c[100] < 0
    h["WTI"][0].pop("_rolls")
    line = prepare(h, own)["CL"]
    assert line.rolls and str(d[200]) not in line.rolls
    # Cocoa has no checked expiry rule: only what History confirmed, and the sheet says so.
    h["COCOA"] = archive("COCOA", d, p, asset_class="Commodities", _rolls=[str(d[200])])
    cocoa = example("CC", "Cocoa", d[-120:], p[-120:] * .95, group="Commodities", asset_class="Commodities")
    line = prepare(h, cocoa)["CC"]
    assert line.rolls == {str(d[200])} and "Unverified rolls" in line.source[-1]
    h["COCOA"][0].pop("_rolls")
    line = prepare(h, cocoa)["CC"]
    assert not line.rolls and "Rolls are not removed" in line.source[-1]
    far = example("CLZ", "WTI crude, December 2027", d[-120:], p[-120:], group="Commodities", asset_class="Commodities",
                  contract="CLZ27")
    dated = prepare(h, far, seconds=0)["CLZ"]
    assert dated.series.n == 120 and dated.chart is None and not dated.rolls


def test_a_switch_on_the_first_matching_close_is_removed_exactly_once():
    d = weekdays()
    contract = 110 + np.arange(len(d)) % 2 * .01
    jump = 478
    front = contract.copy()
    front[:jump] /= 1.1
    h = {"WTI": archive("WTI", d, front, asset_class="Commodities", _rolls=[str(d[jump])])}
    row, cap = example("CL", "WTI crude", d[-120:], contract[-120:], group="Commodities", asset_class="Commodities")
    line = prepare(h, (row, cap))["CL"]
    line.rolls &= {str(d[jump])}
    assert line.rolls
    doc, _ = moves_history.detail(row, line, cap[id(row)])
    assert doc["left"]["roll"] == 1 and not doc["h"][0]["events"]
    assert doc["h"][0]["tables"][-1]["a"][0] == len(d) - 3


def yahoo(symbol, d, values, interval="1d", plain=None):
    meta = dict(symbol=symbol, dataGranularity=interval, exchangeTimezoneName="America/New_York")
    fields = dict(adjclose=[dict(adjclose=list(values))], quote=[dict(close=list(plain if plain is not None else values))])
    stamps = (d.astype(int) * 86400 + 16 * 3600).tolist()
    return json.dumps(dict(chart=dict(result=[dict(meta=meta, timestamp=stamps, indicators=fields)]))).encode()


def test_yahoo_daily_adjusted_closes_older_cboe_and_independent_failures():
    d = weekdays()
    p = 100 + np.sin(np.arange(500))
    h = {"VXTLT": archive("VXTLT", d, p, asset_class="Vol", unit="vol_pt", source="Cboe")}
    def row(sid, group):
        return example(sid, sid, d[-120:], p[-120:], group=group, asset_class=group, unit="vol_pt" if group == "Vol" else "price")
    def fetch(url, timeout, waits):
        assert 0 < timeout <= 8 and waits == (0,)
        assert "period1=0" in url and "interval=1d" in url and "range=" not in url
        symbol = unquote(url.split("chart/")[1].split("?")[0])
        if symbol == "HYG":
            raise OSError("This message must never appear in published notes")
        if symbol == "^VXTLT":
            return yahoo(symbol, d[150:], p[150:])
        raw = np.where(np.arange(500) < 225, p * 2, p)
        return yahoo(symbol, d, p, interval="1mo" if symbol == "^VVIX" else "1d", plain=raw)
    lines = prepare(h, row("XLK", "Equities"), row("HYG", "Credit"), row("VVIX", "Vol"), row("VXTLT", "Vol"), fetch=fetch)
    assert lines["XLK"].series.c == pytest.approx(p)
    assert lines["VXTLT"].series.c == pytest.approx(p) and "Cboe" in lines["VXTLT"].source[0]
    assert lines["VXTLT"].chart == "VXTLT"
    h["VXTLT"][0]["symbol"] = "TLT"
    vol = prepare(h, row("VXTLT", "Vol"), fetch=fetch)["VXTLT"]
    assert vol.chart is None and vol.series.n == 350
    for sid in ("HYG", "VVIX"):
        assert lines[sid].series.n == 120 and "did not load" in lines[sid].source[-1]
        assert "must never" not in " ".join(lines[sid].source)


def test_yahoo_december_rate_is_the_same_contract_in_bp():
    d = weekdays()
    px = 95 + np.sin(np.arange(500)) / 20
    row = example("ZQZ", "US fed funds, December 2027", d[-120:], -100 * px[-120:], group="Rates", asset_class="Rates",
                  unit="bp", contract="ZQZ27, settlement window")
    def fetch(url, **kwargs):
        assert "ZQZ27.CBT?" in url
        return yahoo("ZQZ27.CBT", d, np.zeros(500), plain=px)
    line = prepare({}, row, fetch=fetch)["ZQZ"]
    assert line.series.c == pytest.approx(-100 * px) and line.chart is None


@pytest.mark.parametrize("ticker", ["KEH27.CBT", "LEG27.CME", "GFH27.CME", "HEG27.CME"])
def test_a_listed_future_without_a_front_archive_only_receives_the_same_delivery(ticker):
    d = weekdays()
    p = 100 + np.sin(np.arange(500))
    sid = ticker[:2]
    row = example(sid, moves.FUTURES[sid][2], d[-120:], p[-120:], group="Commodities",
                  asset_class="Commodities", contract=ticker.split(".")[0] + ", last trade")
    def fetch(url, **kwargs):
        assert ticker + "?" in url
        return yahoo(ticker, d, np.zeros(500), plain=p)
    line = prepare({}, row, fetch=fetch)[sid]
    assert line.series.c == pytest.approx(p) and line.chart is None and not line.rolls
    wrong = yahoo(ticker.replace("27", "26"), d, p)
    line = prepare({}, row, fetch=lambda *a, **kw: wrong)[sid]
    assert line.series.n == 120 and "did not load" in line.source[-1]


def test_westmetall_earlier_years_take_three_month_prices_and_stop_at_a_missing_year():
    d = weekdays()
    p = 1510 + np.sin(np.arange(500))
    row = example("LMEAL", "Aluminium, LME 3-month", d, p, group="Commodities", asset_class="Commodities")
    called = []
    def fetch(url, **kwargs):
        assert "field=LME_Al_cash" in url
        year = int(url.rsplit("=", 1)[1])
        called.append(year)
        if year == 2021:
            raise OSError
        return (f"<td>29. December {year}</td><td>1,250.00</td><td>1,508.50</td>"
                f"<td>03. January {year + 1}</td><td>1,250.00</td><td>19,542.50</td>").encode()
    line = prepare({}, row, fetch=fetch)["LMEAL"]
    assert called == [2023, 2022, 2021]
    assert line.series.n == 502 and line.series.c[:2].tolist() == [1508.5, 1508.5]
    assert line.series.c[2:] == pytest.approx(p) and "did not load" in line.source[-1]


# C52 public replay only. No network calls at import or under pytest, no downloaded files in the checkout.
# Use the original Fed releases for both the H.10 noon fix and H.15 Treasury constant maturities.
_USD = dict(EURUSD="EU", GBPUSD="UK", AUDUSD="AL", NZDUSD="NZ", USDJPY="JA", USDCAD="CA", USDCHF="SZ",
            USDSEK="SD", USDNOK="NO", USDCNY="CH", USDHKD="HK", USDKRW="KO", USDTWD="TA", USDSGD="SI",
            USDINR="IN", USDMYR="MA", USDTHB="TH", USDMXN="MX", USDBRL="BZ", USDZAR="SF")
_CROSSES = {k: moves.dollar_legs(k) for k in "EURJPY EURGBP AUDJPY AUDNZD GBPJPY SGDJPY".split()}
_INDICES = dict(SPX="GSPC", NDX="NDX", DJI="DJI", RTY="RUT", SOX="SOX", DAX="GDAXI", SX5E="STOXX50E",
                FTSE="FTSE", N225="N225", KOSPI="KS11", TAIEX="TWII", HSI="HSI", NIFTY="NSEI", STI="STI",
                ASX200="AXJO")
PUBLIC_MARKETS = {
    **{k: ("FX", "XFED", ("RXI$US" if k.endswith("USD") else "RXI") + "_N.B." + v) for k, v in _USD.items()},
    **{k: ("FX", "XFED", " ".join(f"{leg}^{power}" for leg, power in legs.items())) for k, legs in _CROSSES.items()},
    **{k: ("Equities", VENUE[k], "^" + v) for k, v in _INDICES.items()},
    **{k: ("Equities", "XNYS", k) for k in ("EEM", "XLK", "XLF", "XLE")},
    **{f"US{n}{unit}": ("Rates", "XSIF", f"RIFLGFC{unit}{n:02d}_N.B")
       for unit, terms in (("M", (1, 3, 6)), ("Y", (1, 2, 3, 5, 7, 10, 20, 30))) for n in terms},
    **{k: ("Commodities", "XCME", k + "=F") for k in "CL BZ NG RB HO GC SI HG PL ZW ZC ZS".split()},
    **{k: ("Vol", "XNYS", "^" + k) for k in ("VIX", "VXN", "OVX", "VVIX")},
}


def _observations(rows):
    dates, values = zip(*rows)
    d, c = np.asarray(dates, dtype="datetime64[D]"), np.asarray(values, dtype=float)
    if np.any(np.isnat(d)) or np.any(d[1:] <= d[:-1]) or not np.all(np.isfinite(c)):
        raise ValueError("Invalid or duplicate public observations")
    return d, c


def _fed_release(release, wanted, through, fetch):
    raw = fetch(f"https://www.federalreserve.gov/datadownload/Output.aspx?rel={release}&filetype=zip")
    out = {}
    with ZipFile(BytesIO(raw)) as archive, archive.open(release + "_data.xml") as xml:
        for _, node in iterparse(xml):
            if not node.tag.endswith("}Series"):
                continue
            sid = wanted.get(node.get("SERIES_NAME"))
            if sid:
                if sid in out:
                    raise ValueError("Duplicate Fed series")
                out[sid] = _observations((o.attrib["TIME_PERIOD"], o.attrib["OBS_VALUE"]) for o in node
                                         if o.get("OBS_STATUS") == "A" and o.attrib["TIME_PERIOD"] <= through)
            node.clear()
    if set(out) != set(wanted.values()):
        raise ValueError("Missing Fed series")
    return out


def _daily_yahoo(sid, fetch):
    # Explicit 1900..26 Dec UTC bounds retain daily pre-1970 data. Cut on the local exchange date.
    group, _, symbol = PUBLIC_MARKETS[sid]
    raw = fetch(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}"
                "?period1=-2208988800&period2=1798243200&interval=1d&includeAdjustedClose=true")
    result, = json.loads(raw)["chart"]["result"]
    meta, fields = result["meta"], result["indicators"]
    if meta["symbol"] != symbol or meta["dataGranularity"] != "1d":
        raise ValueError("Wrong Yahoo symbol or frequency")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    values = fields["adjclose"][0]["adjclose"] if sid in moves.FUNDS else fields["quote"][0]["close"]
    dates = (datetime.fromtimestamp(stamp, zone) for stamp in result["timestamp"])
    # Yahoo can append the latest close twice with different timestamps. A conflicting value still fails.
    return _observations(dict.fromkeys((d.date(), v) for d, v in zip(dates, values, strict=True)
                                      if v is not None and d.date() <= date(2026, 12, 24) and d.weekday() < 5
                                      and not (group == "Commodities" and d.hour >= 18)))


def public_closes(sids=None, fetch=moves_feeds.fetch):
    """Opt-in replay inputs, in memory. Numbers are native units, before any futures roll adjustment."""
    ids = list(PUBLIC_MARKETS if sids is None else sids)
    crosses = {sid: _CROSSES[sid] for sid in ids if sid in _CROSSES}
    needed = set(ids).difference(crosses).union(*crosses.values())
    data = {}
    for group, release, through in (("FX", "H10", "2026-12-18"), ("Rates", "H15", "2026-12-22")):
        wanted = {PUBLIC_MARKETS[k][2]: k for k in needed if PUBLIC_MARKETS[k][0] == group}
        if wanted:
            data.update(_fed_release(release, wanted, through, fetch))
    for sid, legs in crosses.items():
        history = {k: (dict(calendar="XFED"), *data[k]) for k in legs}
        _, days, prices, _ = moves.basket(history, legs)
        data[sid] = _observations(zip(days, prices, strict=True))
    symbols = sorted(needed - data.keys())
    with ThreadPoolExecutor(4) as pool:
        data.update(zip(symbols, pool.map(lambda sid: _daily_yahoo(sid, fetch), symbols), strict=True))
    return {sid + "_" + key: a for sid in ids for key, a in zip("dc", data[sid])}


def test_public_replay_has_the_fixed_universe_and_checked_front_rules():
    from collections import Counter
    from seasonality import moves_rolls

    assert Counter(group for group, _, _ in PUBLIC_MARKETS.values()) == dict(
        FX=26, Equities=19, Rates=11, Commodities=12, Vol=4)
    for sid, (group, calendar, symbol) in PUBLIC_MARKETS.items():
        if group == "Commodities":
            assert sid in moves_rolls.RULES and symbol == sid + "=F"
        if group == "FX":
            assert calendar == "XFED" and (symbol.startswith("RXI") or sid in _CROSSES)
            assert set(_CROSSES.get(sid, {})) <= _USD.keys()
    assert "USDCNY" in PUBLIC_MARKETS and "USDCNH" not in PUBLIC_MARKETS


def test_public_replay_shared_noon_dates_and_fed_publication_cutoffs():
    def fetch(url):
        release = "H10" if "rel=H10" in url else "H15"
        series = {"RXI$US_N.B.EU": (2, 1), "RXI_N.B.JA": (10, None)} if release == "H10" else {"RIFLGFCY10_N.B": (1, 0)}
        rows = []
        for name, values in series.items():
            rows.append(f'<Series SERIES_NAME="{name}">')
            for day, value in zip((17, 18, 21, 23), (*values, 30, 50)):
                status = "A" if value is not None else "ND"
                rows.append(f'<Obs TIME_PERIOD="2026-12-{day}" OBS_VALUE="{value}" OBS_STATUS="{status}"/>')
            rows.append('</Series>')
        raw = BytesIO()
        with ZipFile(raw, "w") as archive:
            archive.writestr(release + "_data.xml", '<Data xmlns="urn:fed">' + "".join(rows) + '</Data>')
        return raw.getvalue()

    data = public_closes(["EURJPY", "US10Y"], fetch)
    assert set(data) == {"EURJPY_d", "EURJPY_c", "US10Y_d", "US10Y_c"}
    assert data["EURJPY_d"].astype(str).tolist() == ["2026-12-17"] and data["EURJPY_c"].tolist() == [20.]
    assert data["US10Y_c"].tolist() == [1., 0., 30.]


def test_public_replay_adjusts_only_funds_and_rejects_monthly_or_conflicting_rows():
    days = np.array(["2026-12-23", "2026-12-24", "2026-12-25"], dtype="datetime64[D]")

    def fetch(url):
        assert "period1=-" in url and "interval=1d" in url
        symbol = unquote(url.split("chart/")[1].split("?")[0])
        return yahoo(symbol, days, [3, 4, 5], plain=[-1, 2, 3])
    data = public_closes(["EEM", "CL"], fetch)
    assert data["EEM_c"].tolist() == [3., 4.] and data["CL_c"].tolist() == [-1., 2.]
    repeated = public_closes(["EEM"], lambda url: yahoo("EEM", days[[0, 0]], [1, 1]))
    assert repeated["EEM_c"].tolist() == [1.]
    for bad in (yahoo("EEM", days, [1, 2, 3], "1mo"), yahoo("EEM", days[[0, 0]], [1, 2]), yahoo("X", days, [1, 2, 3])):
        with pytest.raises(ValueError):
            public_closes(["EEM"], lambda url: bad)


# Reproducible public experiment. Only called explicitly, outside the daily publishing job.
def public_tapes(data):
    from seasonality.moves_rolls import switches

    for sid, (group, calendar, _) in PUBLIC_MARKETS.items():
        if sid + "_d" not in data:
            continue
        unit = {"Rates": "%", "Vol": "vol_pt"}.get(group, "price")
        series = core.Series(dict(id=sid, asset_class=group, unit=unit), data[sid + "_d"], data[sid + "_c"])
        # A nonpositive historical oil print cannot turn the whole series into point differences.
        rolls = switches(sid, series.d) if group == "Commodities" else set()
        yield sid, moves_history.measurements(series, calendar, unit="%" if unit == "price" else series.label,
                                              rolls=rolls)


def shifted_dates(days, trial):
    """Common rotations of four 13-week blocks per 52 weeks. All venues and both k use one calendar."""
    offset = (days - np.datetime64("1900-01-01")).astype(int)
    year, within = divmod(offset, 364)
    rotations = np.random.default_rng(20261227 + trial).integers(1, 4, size=int(year.max()) + 1)
    donor = year * 364 + (within + 91 * rotations[year]) % 364
    i = np.minimum(offset.searchsorted(donor), len(days) - 1)
    return np.where(offset[i] == donor, i, -1)  # No forward fill over a holiday or a missing close.


def test_shift_keeps_common_dates_weekdays_and_missing_donors():
    days = np.arange("1998-01-01", "2026-01-01", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    for trial in range(5):
        i = shifted_dates(days, trial)
        ok = i >= 0
        assert np.all(np.isin(abs(days[i[ok]] - days[ok]).astype(int), [91, 182, 273]))
        assert len(set(i[ok])) == ok.sum()
        struck = np.delete(days, np.arange(0, len(days), 17))
        j = shifted_dates(struck, trial)
        expected = days[i[days.searchsorted(struck)]]
        assert np.all(struck[j[j >= 0]] == expected[j >= 0])
        assert np.any((j < 0) & (i[days.searchsorted(struck)] >= 0))


def replay(tapes, *, rule=moves_history.Rule(), lengths=(2, 5), shift=None, favorite=False):
    """Every issued card, withheld scores counted separately, and when each list could first exist."""
    from collections import Counter

    rows, starts, missed = [], {}, Counter()
    for sid, tape in tapes.items():
        donor = None if shift is None else shifted_dates(tape.days, shift)
        for k in lengths:
            outcomes = moves_history.Outcomes.at_close(tape, k, shifted=donor)
            for card in moves_history.scan(tape, k, rule=rule, outcomes=outcomes, starts=starts):
                scored = moves_history.score(sid, PUBLIC_MARKETS[sid][0], tape, card, outcomes, favorite=favorite)
                if scored:
                    rows.append(scored)
                else:
                    missed[card.tier, card.age == 1] += 1
    return rows, starts, missed


def shift_control(tapes, trials=200):
    """Refit and reissue on each shifted panel. Include both lists, full history and modern tradables."""
    results = {}
    for trial in range(trials):
        rows, _, _ = replay(tapes, shift=trial)
        for tier in ("main", "thin"):
            for modern in (False, True):
                sample = [r for r in rows if r.first and r.tier == tier
                          and (not modern or (r.group != "Vol" and r.date >= "2010-01-01"))]
                n = len(sample)
                hits = sum(r.hit for r in sample)
                normal = sum(r.normal for r in sample)
                results.setdefault((tier, modern), []).append([n, hits / n, (hits - normal) / n])
    return results


def fixed_grid(tapes):
    """All 81 cells, no choice based on performance. The same replay supplies the 2016 split."""
    from itertools import product

    end = max(str(t.days[-1]) for t in tapes.values())
    for floor, minimum, share, k in product((2, 2.5, 3), (20, 30, 50), (65, 70, 75), (1, 2, 5)):
        rule = moves_history.Rule(floor, minimum, share)
        scored, starts, _ = replay(tapes, rule=rule, lengths=(k,))
        main = [r for r in scored if r.tier == "main" and r.first]
        modern = [r for r in main if r.date >= "2010-01-01" and r.group != "Vol"]
        start = starts.get("main", end)
        yield (floor, minimum, share, k), {
            "all": moves_history.summary(main, start, end),
            "before": moves_history.summary([r for r in main if r.date < "2016"], start, "2015-12-31", draws=0),
            "after": moves_history.summary([r for r in main if r.date >= "2016"], "2016-01-01", end, draws=0),
            "modern": moves_history.summary(modern, "2010-01-01", end),
            "early": moves_history.summary([r for r in modern if r.date < "2016"], "2010-01-01", "2015-12-31", draws=0),
            "later": moves_history.summary([r for r in modern if r.date >= "2016"], "2016-01-01", end, draws=0),
        }


def omit_past_givebacks(tapes):
    """Sensitivity only. Remove completed suspect comparisons, leaving today's eligibility and normal intact."""
    from dataclasses import replace

    for sid, tape in tapes.items():
        for k in (2, 5):
            actual = moves_history.Outcomes.at_close(tape, k)
            for h, window in tape.windows.items():
                bad = moves_history.giveback(window.move, tape.forward[1], tape.unit)
                # Past k is complete, so even the next-day check on a comparison is observable.
                past = replace(actual, move=np.where(bad, np.nan, actual.move))
                for card in moves_history.scan(replace(tape, windows={h: window}), k, outcomes=past):
                    scored = moves_history.score(sid, PUBLIC_MARKETS[sid][0], tape, card, actual)
                    if scored:
                        yield scored
