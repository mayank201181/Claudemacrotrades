"""D09 observed market series. Normalized panels stay in the external cache.

Adapted from D08 590753c. Its D05 dependency for CMT, validation and the
Brent splice is included below from 5c360926, research/d05/code/prices.py.
"""
from datetime import date, datetime
import csv
from io import TextIOWrapper
from hashlib import sha256
import json
import re
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sources import CACHE, CODE, OUTPUT, WORK, C12, END, NY, DAILY, SPOT, EARLY, verify

# Git-pinned public parsers, never a checkout of a data branch.
sys.path.insert(0, str(C12))
import early_fx
import fx
import tff
early_fx.CACHE = tff.CACHE = CACHE
CONTRACTS = {"USDJPY": "097741", "EURUSD": "099741", "AUDUSD": "232741",
             "GBPUSD": "096742", "USDMXN": "095741", "DXY": "098662",
             "USDBRL": "102741", "USDZAR": "122741", "USDCAD": "090741",
             "USDCHF": "092741", "NZDUSD": "112741",
             "US5Y": "044601", "NDX": "209742", "US2Y": "042601", "US10Y": "043602", "SPX": "13874A",
             "Nikkei": "240743"}
MANAGED = {"Brent": "06765T"}
LAST = date(2026, 12, 16)
PUBLISHED = date(2026, 12, 18)


def disaggregated(path):
    """Outright managed-money futures, by report date (including historical backfill)."""
    out = {}
    with ZipFile(path) as z:
        name, = z.namelist()
        with TextIOWrapper(z.open(name), encoding="latin-1") as stream:
            for r in csv.DictReader(stream):
                code = r["CFTC_Contract_Market_Code"].strip()
                if code not in MANAGED.values():
                    continue
                d = datetime.strptime(r["As_of_Date_In_Form_YYMMDD"].strip(), "%y%m%d").date()
                if d > LAST:
                    continue
                a, b, oi = (tff.integer(r[col]) for col in ("M_Money_Positions_Long_All",
                              "M_Money_Positions_Short_All", "Open_Interest_All"))
                assert r["FutOnly_or_Combined"].strip() == "FutOnly"
                assert oi > 0 and max(a, b) <= oi and (d, code) not in out
                out[d, code] = a, b, oi
    return out


def positions():
    """C12 publication clock. A report not listing a market does not extend a stale quote."""
    # Rebuild C12's panel before extending its date and market universe.
    tff.LAST = date(2026, 12, 14)
    # Restore the original seven-market set before verifying the C12 pins.
    tff.MARKETS = {k: v for k, v in tff.MARKETS.items() if k in fx.BANKS}
    c12 = tff.archives(True)
    tff.publication_dates(c12, True, False)
    tff.MARKETS.update(CONTRACTS)
    tff.LAST = LAST
    panel = {}
    for f in sorted(CACHE.glob("tff*.zip")):
        panel.update(tff.annual(f))
    panel.update({k: v for k, v in tff.annual(CACHE / "back.zip").items() if k[0] < tff.FIRST})
    assert all(panel[k] == v for k, v in c12.items())
    assert tff.weekly(CACHE / "financial_lf121626.htm", LAST, panel) == PUBLISHED
    backfill = disaggregated(CACHE / "mmback.zip")
    panel.update({k: v for k, v in backfill.items() if k[0] < tff.FIRST})
    for f in sorted(CACHE.glob("mm20*.zip")):
        mm = disaggregated(f)
        assert all(d.year == int(f.stem[-4:]) for d, _ in mm)
        panel.update({k: v for k, v in mm.items() if k[0] >= tff.FIRST})
    # C12's weekly calendar is the release proxy for other CFTC reports.
    clock = pd.read_csv(C12 / "tff_calendar.csv", index_col=0)
    out = []
    for asset, code in (CONTRACTS | MANAGED).items():
        tape = []
        for (d, contract), (long, short, oi) in sorted(panel.items()):
            if contract != code:
                continue
            if d < tff.FIRST:
                released = tff.BACKFILL
            elif d == LAST:
                released = PUBLISHED
            else:
                field = "usable_dxy_ny" if asset == "DXY" else "usable_ny"
                released = date.fromisoformat(clock.at[d.isoformat(), field])
                # The 3 Apr 2019 CFTC correction affected these added contracts,
                # per special.htm in market_sources.csv.
                if d == date(2019, 3, 26) and code in {"095741", "043602", "13874A", "1170E1", "088691"}:
                    released = date.fromisoformat(clock.at[d.isoformat(), "updated"])
                    assert released == date(2019, 4, 3)
            tape.append((pd.Timestamp(d), pd.Timestamp(released), long - short, long, short, oi))
        # Use only previously released history for the rank and preceding weekly comparison.
        s = pd.DataFrame(tape, columns=["report", "released", "net", "long", "short", "oi"]).set_index("report")
        assert s.index.is_unique
        for release in sorted(s.released.unique()):
            public = s[s.released <= release]
            d = public.index[-1]
            if public.released.iloc[-1] != release:
                continue
            if d.date() < tff.FIRST:
                continue
            pool = public[public.index > d - pd.DateOffset(years=3)]
            if d.date() == LAST:  # Wednesday replaces Monday within the same week for the rank.
                pool = pool[pool.index != pd.Timestamp("2026-12-14")]
            values = pool.net.tolist()
            prev = len(values) > 1 and 4 <= (d - pool.index[-2]).days <= 10
            out.append(dict(asset=asset, contract=code, report=d, released=release,
                            long=pool.long.iat[-1], short=pool.short.iat[-1], oi=pool.oi.iat[-1],
                            z3=(values[-1]-np.mean(values))/np.std(values, ddof=1)
                            if len(values) >= 52 and max(values) > min(values) else None,
                            net=values[-1], pctile=tff.percentile(values), rank_n=len(values),
                            change=values[-1] - values[-2] if prev else None))
    p = pd.DataFrame(out)
    assert (p.report < p.released).all() and p.released.max().date() == PUBLISHED
    assert not p.duplicated(["asset", "released"]).any()
    assert not p.report.eq(pd.Timestamp("2026-12-15")).any()
    p.to_csv(OUTPUT / "positions.csv.tmp", index=False)
    (OUTPUT / "positions.csv.tmp").replace(OUTPUT / "positions.csv")
    return p


def quote(name, suffix=""):
    obj, = json.loads((CACHE / (name + suffix + ".json")).read_text())["chart"]["result"]
    meta = obj["meta"]
    assert meta["symbol"] == (DAILY | SPOT)[name] or (
        name.startswith("USD") and name in SPOT and meta["symbol"] == name + "=X"
        and meta["currency"] == name[3:])
    return obj


def final_minute(name, day=END):
    # Do not use the untimed/rolling "regularMarketPrice" as the NY closing print.
    j = quote(name, "_prev" if day < END else "_early" if name == "USDINR" else "_last")
    t = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    x = pd.Series(j["indicators"]["quote"][0]["close"], index=t).dropna()
    x = x[(x.index.normalize() == day) & (x.index.hour < 17)]
    assert len(x) and x.index[-1].hour >= (14 if name in {"USDINR", "USDIDR"} else 16)
    return x.iloc[-1], x.index[-1].strftime("%H:%M")


def dated_brent(symbol):
    def series(suffix):
        obj, = json.loads((CACHE / f"{symbol}_{suffix}.json").read_text())["chart"]["result"]
        assert obj["meta"]["symbol"] == symbol
        return obj
    bars, nxt = series("daily"), series("prev")["meta"]
    dates = pd.to_datetime(bars["timestamp"], unit="s", utc=True).tz_convert(NY)
    px = pd.Series(bars["indicators"]["quote"][0]["close"],
                   index=dates.tz_localize(None).normalize()).dropna()
    px = px.loc[px.index < END]
    assert px.index[-1] == END - pd.Timedelta(days=1)
    assert pd.Timestamp(nxt["regularMarketTime"], unit="s", tz="UTC").date() > END.date()
    px.at[END] = float(nxt["chartPreviousClose"])
    return px.round(2)


def dxy_close(frequency):
    """The DX-Y daily quote can keep changing after 17:00 NY. Freeze the last six closes."""
    record = quote("DXY", "_tail_" + frequency)
    times = pd.to_datetime(record["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    prices = pd.Series(record["indicators"]["quote"][0]["close"], index=times).dropna()
    # Yahoo stamps the beginning of a bar. Both observations end at 17:00 New York.
    minute = {"1m": 59, "1h": 0}[frequency]
    result = prices[(prices.index.hour == 16) & (prices.index.minute == minute)]
    result.index = result.index.normalize()
    segment = result.loc["2026-12-15":END]
    assert segment.index.equals(pd.bdate_range("2026-12-15", END))
    return segment.round(3)


def yahoo(name):
    obj = quote(name)
    meta = obj["meta"]
    tz = NY if name in SPOT else meta["exchangeTimezoneName"]
    t = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert(tz)
    x = pd.Series(obj["indicators"]["quote"][0]["close"], index=t).dropna()
    if name in SPOT:
        x = x[(x.index.hour == 16) & (x.index.minute == 0) & (x.index.weekday < 5)]
    x.index = x.index.tz_localize(None).normalize()
    if name in SPOT:
        x = x.loc[x.index < END]
        x.at[END] = final_minute(name)[0]
    elif name == "DXY":
        tail = dxy_close("1m")
        assert tail.equals(dxy_close("1h"))
        x = pd.concat([x.loc[x.index < tail.index[0]], tail])
    elif name == "Brent":
        # The historical bar remains February on the 21st but the active quote
        # has rolled to March. Compare the same listed delivery on both dates.
        x = x.loc[x.index < END]
        feb, mar = dated_brent("BZG27.NYM"), dated_brent("BZH27.NYM")
        assert np.allclose(x.tail(5), feb.reindex(x.tail(5).index), rtol=0, atol=.005)
        assert np.isclose(mar.loc[END], quote(name, "_cut_1d")["meta"]["chartPreviousClose"])
        x.at[END] = feb.loc[END]
    elif name in {"SPX", "DAX"}:
        # Confirm the gap between the last intraday mark and the final index update.
        hourly = quote(name, "_check")
        hours = pd.to_datetime(hourly["timestamp"], unit="s", utc=True).tz_convert(tz)
        closes = pd.Series(hourly["indicators"]["quote"][0]["close"], index=hours).dropna()
        close = closes[closes.index.date == END.date()]
        assert close.index[-1].strftime("%H:%M") == ("15:30" if name == "SPX" else "17:00")
        minute = quote(name, "_time")
        times = pd.to_datetime(minute["timestamp"], unit="s", utc=True).tz_convert(tz)
        marks = pd.Series(minute["indicators"]["quote"][0]["close"], index=times).dropna()
        marks = marks[marks.index.date == END.date()]
        if name == "DAX":
            # Select the 17:30 auction update over the 17:29 continuous mark.
            assert marks.index[-1].strftime("%H:%M") == "17:30"
            assert np.isclose(marks.iloc[-2], close.iloc[-1], atol=.005)
        else:
            assert marks.index[-1].strftime("%H:%M") == "15:59"
            assert np.isclose(marks.iloc[-1], close.iloc[-1], atol=.005)
        published = quote(name, "_confirmed")
        meta = published["meta"]
        stamp = pd.Timestamp(meta["regularMarketTime"], unit="s", tz="UTC").tz_convert(tz)
        assert stamp.date() == END.date()
        final = float(meta["regularMarketPrice"])
        if name == "SPX":
            days = pd.to_datetime(published["timestamp"], unit="s", utc=True).tz_convert(tz)
            daily = pd.Series(published["indicators"]["quote"][0]["close"],
                              index=days.tz_localize(None).normalize()).dropna()
            assert stamp.hour >= 16 and abs(daily.at[END] - final) < .005
            assert abs(daily.iat[-2] - x.loc[x.index < END].iat[-1]) < .005
            x.at[END] = daily.at[END]
        else:
            assert abs(final - marks.iloc[-1]) < .005
            x.at[END] = marks.iloc[-1]
    elif name in {"KLCI", "Nikkei", "HSCEI", "STI", "JCI", "KOSPI", "TAIEX", "CAC"}:
        m = quote(name, "_check" if name in {"KLCI", "HSCEI", "CAC"} else "_last")["meta"]
        x = x.loc[x.index < END]
        stamp = pd.Timestamp(m["regularMarketTime"], unit="s", tz="UTC").tz_convert(tz)
        assert stamp.date() in (END.date(), (END + pd.Timedelta(days=1)).date())
        x.at[END] = m["regularMarketPrice"] if stamp.date() == END.date() else m["previousClose"]
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x.loc[:END]


def h10(cc):
    xml = ZipFile(CACHE / "h10.zip").read("H10_data.xml").decode()
    tag = "RXI_N.B." + cc
    segment = xml.split(f'SERIES_NAME="{tag}"', 1)[1].split("</kf:Series>", 1)[0]
    raw = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', segment)
    x = pd.Series({pd.Timestamp(d): float(v) for v, d in raw}).sort_index().loc["1989":END]
    assert x.min() > 0 and x.index[-1] <= END
    return x


def ecb(name):
    """Same ECB reference fixing for both legs."""
    def eur(file):
        d = pd.read_csv(CACHE / file, parse_dates=["TIME_PERIOD"])
        return d.set_index("TIME_PERIOD").OBS_VALUE.dropna().sort_index().loc[:END]
    a = eur(name)
    b = eur("ECB_USD.csv")
    x = (a / b).dropna()
    assert x.index[-1] == END
    return x


def h10_tail(asset, cc):
    base = h10(cc).loc[:"2026-12-18"]
    assert base.index[-1] == pd.Timestamp("2026-12-18")
    prev = END - pd.Timedelta(days=1)
    base.at[prev], first = final_minute(asset, prev)
    base.at[END], stamp = final_minute(asset)
    return base, f"H.10 noon NY through 18 Dec, then Yahoo {SPOT[asset]} NY minute {first} on 21 and {stamp} on 22 Dec"


def ohlc(name):
    """OANDA bar stamped at 17:00 NY OPEN, mapped to next civil day in NY."""
    files = sorted(CACHE.glob(f"OANDA_{name}_*.parquet"))
    assert len(files) == (2 if name == "USDCNH" else 3)
    bars = pd.concat([pd.read_parquet(f) for f in files]).sort_values("time")
    t = pd.to_datetime(bars.time, unit="s", utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    bars.index = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    bars = bars[bars.index.weekday < 5].loc[:END]
    assert bars.index.is_unique
    return bars


def early_prices(bank, clocks):
    # C12's daily overlap shows the pre-2005 winter snapshot is often closer
    # to 16:00 than 17:00 NY. Use the original, timed bars throughout those years.
    early_fx.TEST_YEARS = (2003, 2004)
    x = early_fx.minute_prices(bank, True)
    with ZipFile(CACHE / "h10.zip") as handle:
        xml = handle.read("H10_data.xml").decode()
    h = early_fx.noon(bank, xml, set(range(1999, 2005)))
    tests = early_fx.summary(bank, early_fx.FEEDS[bank], x, h, (11, 12, 13), 45)
    assert len(tests) >= 10 and all(t["common_n"] >= 40 for t in tests), bank
    assert all(t["closest_hour"] == "12" for t in tests), bank
    hour = x[x.index.hour == 16]
    last = hour.groupby(hour.index.normalize()).tail(1)
    for test in tests:
        sample = last[last.index.year == test["year"]]
        is_dst = np.array([bool(t.dst()) for t in sample.index.tz_localize(NY)])
        sample = sample[is_dst == (test["ny"] == "EDT")]
        test.update(pair=fx.BANKS[bank], marks=len(sample),
                    max_minutes_before_17=60 - sample.index.minute.min(),
                    ticks_in_final_minute=int((sample.index.minute == 59).sum()))
    clocks.extend(tests)
    last.index = last.index.normalize()
    return last


def fx_price(name, clocks):
    bank = {v: k for k, v in fx.BANKS.items()}.get(name)
    broker = ohlc(name).close.dropna()
    y = yahoo(name).loc["2026-12-02":]
    assert y.index.equals(pd.bdate_range("2026-12-02", END)), name
    overlap = (broker / y - 1).abs().dropna() * 10000
    assert len(overlap) >= 7 and overlap.max() < 50, name
    x = pd.concat([broker[broker.index < y.index[0]], y])
    note = ""
    if name in EARLY:
        ref = x.loc[:fx.END]
        validate_c12(bank, 1 / ref if name.startswith("USD") else ref)
        prefix = early_prices(bank, clocks)
        x = pd.concat([prefix, x.loc["2005":]])
        note = "C12 minute archive through 2004 (last 16:xx NY bar), "
    if name in {"USDMXN", "USDCHF", "USDZAR"}:
        note = "OANDA zero-range daily snapshots through 2004 (time uncertain), then "
    x = x[~x.index.strftime("%m-%d").isin(["12-25", "01-01"])]
    return x, note + "OANDA NY 17, Yahoo " + SPOT[name] + " 16–17 NY from 2 Dec 2026, " + final_minute(name)[1] + " minute on 22 Dec", len(overlap), overlap.max()


def cmt():
    body = ZipFile(CACHE / 'h15.zip').read('H15_data.xml')
    tsy = pd.read_csv(CACHE / 'tsy2026.csv', index_col='Date', parse_dates=['Date'],
                      date_format='%m/%d/%Y').sort_index().loc[:END]
    for n in [2, 5, 10]:
        key = f'SERIES_NAME="RIFLGFCY{n:02d}_N.B"'.encode()
        raw = body.split(key, 1)[1].split(b'</kf:Series>', 1)[0]
        pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',
                           raw.decode())
        h15 = pd.Series({pd.Timestamp(d): float(v) for v, d in pairs}).sort_index().loc['1984':END]
        recent = tsy[f'{n} Yr'].dropna()
        cross = recent.index.intersection(h15.index)
        assert len(cross) >= 200 and np.allclose(recent[cross], h15[cross], atol=.01)
        nominal = recent.combine_first(h15)
        yield f'US{n}Y', nominal
    tips = pd.read_csv(CACHE / 'tips2026.csv', index_col='Date', parse_dates=['Date'],
                       date_format='%m/%d/%Y').sort_index().loc[:END, '10 YR'].dropna()
    raw = body.split(b'SERIES_NAME="RIFLGFCY10_XII_N.B"', 1)[1].split(b'</kf:Series>', 1)[0]
    pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',
                       raw.decode())
    real = pd.Series({pd.Timestamp(d): float(v) for v, d in pairs}).sort_index().loc[:END]
    cross = tips.index.intersection(real.index)
    assert len(cross) >= 200 and np.allclose(tips[cross], real[cross], atol=.01)
    yield 'USBE10', (nominal - tips.combine_first(real)).dropna().round(6)


def validate_c12(bank, x):
    pin = pd.read_csv(C12 / 'fx_series.csv').set_index('series').loc[bank]
    digest = sha256(x.to_csv(header=False, date_format='%Y-%m-%d',
                              float_format='%.12g', lineterminator='\n').encode()).hexdigest()
    assert len(x) == pin.n
    assert digest == pin.sha256, (bank, digest, pin.sha256)


def brent(x):
    """Earlier, nearby Brent futures. Use the actual quote with the matching delivery month."""
    data = pd.read_csv(CACHE / 'BRENT_W.csv', parse_dates=[0], index_col=0)
    data = data[(data.index.hour == 23) & (data.index.weekday < 5)].loc['1989':'2011']
    data.index = data.index.normalize()
    y = data.CARRY.copy()
    # Near-leg archive retained an expired month in these two runs. Use the
    # following observed contract through the roll, not that leg's stale last print.
    for start, end, month in [('2002-12-17', '2002-12-27', 20030200),
                              ('2003-08-15', '2003-08-18', 20031000)]:
        assert data.loc[start:end, 'PRICE_CONTRACT'].eq(month).all()
        y.loc[start:end] = data.loc[start:end, 'PRICE']
    assert y.loc[:x.index.min()].notna().all()
    delta = (x - y).dropna().abs()
    window = delta[((delta.index.month == 12) & (delta.index.day >= 21)) |
                   ((delta.index.month == 1) & (delta.index.day <= 10))]
    assert len(window) == 60 and window.max() < .011
    assert len(delta) == 1082 and (delta < .011).sum() == 1042
    # These are observed ICE near-leg quotes on dates absent from the US series.
    # Keep BZ=F where available. Stop the cross-fill at the 2011 boundary,
    # before the two sources diverge. No last-sale carry-forward.
    extra = y[y.index >= x.index[0]].loc[lambda s: ~s.index.isin(x.index)]
    assert len(extra) == 62
    for day in ('2009-01-15', '2011-01-14'):
        neighbors = pd.concat([delta.loc[:day].tail(5), delta.loc[day:].head(5)])
        assert len(neighbors) == 10 and neighbors.max() < .011
        assert data.at[pd.Timestamp(day), 'CARRY_CONTRACT'] == int(day[:4] + '0200')
    supplement = data.loc[extra.index, ['CARRY', 'CARRY_CONTRACT']]
    supplement.to_csv(OUTPUT / 'brent_supplement.csv')
    # Two overlapping archived exports of the same nearby future. Restrict
    # the supplement to actual sessions. No-range, no-volume 1 Jan 2014 and
    # 2 Jan 2017 placeholders fail both checks.
    bars = []
    for file, fmt in [('Brent05.csv', '%m/%d/%Y'), ('Brent16.csv', '%d/%m/%Y')]:
        panel = pd.read_csv(CACHE / file, index_col=0, parse_dates=[0], date_format=fmt).sort_index()
        assert panel.index.is_unique and (panel.index.weekday < 5).all()
        bars.append(panel)
    shared = (bars[0].Price - bars[1].Price).dropna()
    assert len(shared) == 2166 and shared.eq(0).all()
    alt = bars[0].combine_first(bars[1])
    active = alt['Vol.'].notna() & alt.High.gt(alt.Low)
    assert list(alt.loc['2012':].index[~active.loc['2012':]]) == list(
        pd.to_datetime(['2014-01-01', '2017-01-02']))
    tradable = alt.Price[active]
    tradable.rename_axis('date').rename('value').to_csv(OUTPUT / 'BrentAlt.csv')
    extra = tradable[(tradable.index.year >= 2012) & (~tradable.index.isin(x.index))]
    assert len(extra) == 115
    assert np.allclose(extra.loc[['2012-12-17', '2012-12-18', '2013-12-18', '2021-12-24']],
                       [107.64, 108.84, 109.63, 76.14])
    extra.to_csv(OUTPUT / 'brent_supplement_2012.csv')
    return x.combine_first(y).combine_first(extra)


def build():
    verify()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rows = []

    def save(name, x, source, overlap=None, gap=None):
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.max() <= END
        assert x.index.equals(x.index.normalize()) and np.isfinite(x).all()
        if name != "USBE10":
            assert (x > 0).all()
        f = OUTPUT / (name + ".csv")
        x.rename_axis("date").rename("value").to_csv(f, float_format="%.12g")
        rows.append(dict(asset=name, source=source, start=x.index[0].date(), end=x.index[-1].date(),
                         n=len(x), last=x.iloc[-1], stale_days=(END-x.index[-1]).days,
                         overlap_n=overlap, max_gap_bp=gap, sha256=sha256(f.read_bytes()).hexdigest()))
        print(name, len(x), x.index[0].date(), x.index[-1].date(), x.iloc[-1], flush=True)

    positions()
    for name, x in cmt():
        save(name, x, "US Treasury 2026 over Federal Reserve H.15 CMT, %" +
             (" nominal minus real" if name == "USBE10" else ""))
    for name in DAILY:
        x = yahoo(name)
        if name == "TAIEX":
            tw = []
            monthly = sorted(CACHE.glob("tw??????.json"))
            assert [f.stem for f in monthly] == list(pd.date_range("2019-08", END, freq="MS").strftime("tw%Y%m"))
            for f in monthly:
                r = json.loads(f.read_text())
                assert r["stat"] == "OK" and r["fields"][-1] == "Closing Index"
                assert r["date"] == f.stem[2:] + "01" and "TAIEX" in r["title"]
                tw += [(pd.Timestamp(v[0]), float(v[-1].replace(",", ""))) for v in r["data"]]
            tw = pd.Series([v for d, v in tw], index=[d for d, v in tw]).loc[:END]
            assert tw.index.is_unique and tw.index[-1] == END
            delta = ((tw / x - 1) * 1e4).abs().dropna()
            assert len(delta) >= 1795 and delta.max() < .001
            # Two public archives of FMTQIK agree on every dated close including
            # Saturdays. Also require an exact match to the direct TWSE segment.
            history = pd.read_csv(CACHE / "taiex_long.csv", parse_dates=["date"], index_col="date")
            check = pd.read_csv(CACHE / "taiex_audit.csv", parse_dates=["date"], index_col="date")
            assert history.source.eq("TWSE").all()
            long = history.close.loc[:END]
            second = check[check.index_code.eq("TAIEX")].close.loc[:END]
            assert long.equals(second) and len(long) == 9487
            assert long.loc[tw.index[0]:].equals(tw)
            gap = ((long / x - 1) * 1e4).abs().dropna()
            assert len(gap) == 7220 and (gap < .1).mean() > .999
            save(name, long, "TWSE FMTQIK archives including Saturdays, direct TWSE check since Aug 2019, ^TWII overlap",
                 len(gap), gap.max())
        elif name == "KOSPI":
            k = pd.read_csv(CACHE / "kospi_long.csv", index_col="date", parse_dates=["date"]).kospi
            k = k.sort_index().loc[:END]
            delta = ((k / x - 1) * 1e4).abs().dropna()
            assert len(delta) == 7391 and (delta < .1).mean() > .998 and delta.loc["2022":].max() < .01
            assert (k.index.weekday == 5).sum() == 438
            save(name, k.combine_first(x.loc[k.index[-1]:]),
                 "Naver KOSPI cash including Saturdays through 1998, ^KS11 overlap and final close", len(delta), delta.max())
        elif name == "Brent":
            save(name, brent(x), "D05 nearby chain and BZ=F daily, 22 Dec from listed February BZG27.NYM")
        else:
            note = " unadjusted, venue date"
            if name == "SPX":
                note += ", 22 Dec daily close verified against 16:36 NY update"
            if name == "DAX":
                note += ", 22 Dec 17:30 Frankfurt minute"
            if name == "DXY":
                note += ", 16:59 NY minute agrees with hourly for 15–22 Dec"
            save(name, x, "Yahoo " + DAILY[name] + note)
    clocks = []
    for name in EARLY + ("USDMXN", "USDCHF", "USDZAR"):
        save(name, *fx_price(name, clocks))
    for name, cc in (("USDKRW", "KO"), ("USDTWD", "TA")):
        y = yahoo(name).loc["2026-12-01":]
        assert y.index.equals(pd.bdate_range("2026-12-01", END))
        x = pd.concat([h10(cc).loc[:"2026-11-30"], y])
        save(name, x, "H.10 noon NY then Yahoo " + SPOT[name] + " 16–17 NY from 1 Dec 2026, "
             + final_minute(name)[1] + " minute on 22 Dec")
    for cc in ("IDR", "MYR", "TRY", "HUF", "PHP", "SGD", "PLN", "CZK"):
        name = "USD" + cc
        save(name, ecb(name), "ECB 14:15 CET/CEST common EUR fixing, cross to USD")
    for name, cc in (("USDINR", "IN"), ("USDTHB", "TH"), ("USDBRL", "BZ"),
                     ("USDNOK", "NO"), ("USDSEK", "SD")):
        save(name, *h10_tail(name, cc))
    coverage = pd.DataFrame(rows)
    coverage.to_csv(WORK / "market_coverage.csv", index=False, float_format="%.12g")
    # Hash the time-gated positions separately. Avoid committing full vendor panels.
    digest = sha256((OUTPUT / "positions.csv").read_bytes()).hexdigest()
    (WORK / "positions.sha256").write_text(digest + "  positions.csv\n")
    pd.DataFrame(clocks).to_csv(WORK / "market_clocks.csv", index=False, float_format="%.8g")
    for name in ("market_coverage.csv", "positions.sha256", "market_clocks.csv"):
        pin = CODE / name
        if pin.exists():
            assert pin.read_bytes() == (WORK / name).read_bytes(), f"Frozen market panel changed: {name}"


if __name__ == "__main__":
    build()
