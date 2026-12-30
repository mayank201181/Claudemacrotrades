"""D08 observed market series. Normalized panels stay in the external cache.

Adapted from D07 f580dbf and D06 c1de7ecf. Its D05 dependency for CMT, validation and the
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
             "USDCHF": "092741", "NZDUSD": "112741", "EURJPY": "399741",
             "ZQ": "045601", "US2Y": "042601", "US10Y": "043602", "SPX": "13874A",
             "VIX": "1170E1", "Nikkei": "240743", "USDCNH": "082744"}
MANAGED = {"WTI": "067651", "Brent": "06765T", "Gold": "088691"}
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


def early_gold(panel):
    """Dated COMEX gold managed-money reports precede the C12 financial archive.

    The first available year-end in this series is 2009. The archive contains
    four unusable publication footers. Do not infer their release dates.
    """
    valid, missing = {}, []
    for path in sorted(CACHE.glob("other_lf*.htm")):
        d = datetime.strptime(path.name[-10:-4], "%m%d%y").date()
        text = path.read_text(encoding="latin1").split("088691", 1)[1]
        assert f"Disaggregated Commitments of Traders - Futures Only, {d:%B %-d, %Y}" in text[:120]
        assert "Managed Money" in text[:1000]
        row = re.search(r"All +: *([0-9,]+):(.*)", text)
        values = row[2].replace(",", "").split()
        assert (int(values[5]), int(values[6]), int(row[1].replace(",", ""))) == panel[d, "088691"]
        stamps = re.findall(r"Updated ([A-Za-z]+ [0-9]{1,2}, [0-9]{4})", text)
        release = datetime.strptime(stamps[0], "%B %d, %Y").date() if len(stamps) == 1 else None
        if release and 0 < (release - d).days <= 10:
            valid[d] = release
        else:
            missing.append(d.isoformat())
    assert sorted(missing) == ["2009-10-06", "2009-10-13", "2010-02-09", "2010-03-02"]
    assert len(valid) == 42 and valid[date(2009, 12, 15)] == date(2009, 12, 18)
    return valid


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
    # The offshore RMB series appears only intermittently, including no December 2026 row.
    tff.MARKETS.pop("USDCNH")
    tff.MARKETS.pop("EURJPY")
    assert tff.weekly(CACHE / "financial_lf121626.htm", LAST, panel) == PUBLISHED
    backfill = disaggregated(CACHE / "mmback.zip")
    panel.update({k: v for k, v in backfill.items() if k[0] < tff.FIRST})
    for f in sorted(CACHE.glob("mm20*.zip")):
        mm = disaggregated(f)
        assert all(d.year == int(f.stem[-4:]) for d, _ in mm)
        panel.update({k: v for k, v in mm.items() if k[0] >= tff.FIRST})
    gold_clock = early_gold(panel)
    # C12's weekly calendar is the release proxy for other CFTC reports.
    clock = pd.read_csv(C12 / "tff_calendar.csv", index_col=0)
    out = []
    for asset, code in (CONTRACTS | MANAGED).items():
        tape = []
        for (d, contract), (long, short, oi) in sorted(panel.items()):
            if contract != code:
                continue
            if d < tff.FIRST:
                released = gold_clock.get(d, tff.BACKFILL) if asset == "Gold" else tff.BACKFILL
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
            if d.date() < tff.FIRST and (asset != "Gold" or d.date() not in gold_clock):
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
    p = pd.concat([p, p.loc[p.asset.eq("SPX")].assign(asset="ES")], ignore_index=True)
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


def final_minute(name):
    # Do not use the untimed/rolling "regularMarketPrice" as the NY closing print.
    j = quote(name, "_early" if name in {"USDINR", "USDIDR"} else "_last")
    t = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    x = pd.Series(j["indicators"]["quote"][0]["close"], index=t).dropna()
    x = x[(x.index.normalize() == END) & (x.index.hour < 17)]
    assert len(x) and x.index[-1].hour >= (14 if name in {"USDINR", "USDIDR"} else 16)
    return x.iloc[-1], x.index[-1].strftime("%H:%M")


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
    elif name in {"Brent", "Gold", "ES", "DXY", "WTI"}:
        # A daily tail can contain an overnight tick under the previous NY date.
        # The new session's previous close is distinct from its current price.
        x = x.loc[x.index < END]
        x.at[END] = float(quote(name, "_cut_1d")["meta"]["chartPreviousClose"])
    elif name in {"Nifty", "Nikkei", "HSI", "STI", "JCI", "KOSPI", "TAIEX"}:
        m = quote(name, "_last")["meta"]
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
    x = pd.Series({pd.Timestamp(d): float(v) for v, d in raw}).sort_index().loc["1998":END]
    assert x.min() > 0 and x.index[-1] <= END
    return x


def idr():
    """Same ECB reference fixing for both legs of USDIDR."""
    def eur(file):
        d = pd.read_csv(CACHE / file, parse_dates=["TIME_PERIOD"])
        return d.set_index("TIME_PERIOD").OBS_VALUE.dropna().sort_index().loc[:END]
    a = eur("USDIDR")
    b = eur("ECB_USD.csv")
    x = (a / b).dropna()
    assert x.index[-1] == END
    return x


def h10_tail(asset, cc):
    base = h10(cc).loc[:"2026-12-18"]
    assert base.index[-1] == pd.Timestamp("2026-12-18")
    base.at[END], stamp = final_minute(asset)
    return base, f"H.10 noon NY through 18 Dec, then Yahoo {SPOT[asset]} {stamp} NY minute, 21 Dec"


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
    return x, note + "OANDA NY 17, Yahoo " + SPOT[name] + " 16–17 NY from 2 Dec 2026, " + final_minute(name)[1] + " minute on 21 Dec", len(overlap), overlap.max()


def cmt():
    body = ZipFile(CACHE / 'h15.zip').read('H15_data.xml')
    tsy = pd.read_csv(CACHE / 'tsy2026.csv', index_col='Date', parse_dates=['Date'],
                      date_format='%m/%d/%Y').sort_index().loc[:END]
    for n in [2, 10]:
        key = f'SERIES_NAME="RIFLGFCY{n:02d}_N.B"'.encode()
        raw = body.split(key, 1)[1].split(b'</kf:Series>', 1)[0]
        pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',
                           raw.decode())
        h15 = pd.Series({pd.Timestamp(d): float(v) for v, d in pairs}).sort_index().loc['1988':END]
        recent = tsy[f'{n} Yr'].dropna()
        cross = recent.index.intersection(h15.index)
        assert len(cross) >= 200 and np.allclose(recent[cross], h15[cross], atol=.01)
        yield f'US{n}Y', recent.combine_first(h15)


def validate_c12(bank, x):
    pin = pd.read_csv(C12 / 'fx_series.csv').set_index('series').loc[bank]
    digest = sha256(x.to_csv(header=False, date_format='%Y-%m-%d',
                              float_format='%.12g', lineterminator='\n').encode()).hexdigest()
    assert len(x) == pin.n
    assert digest == pin.sha256, (bank, digest, pin.sha256)


def brent(x):
    """Earlier, nearby Brent futures. Use the actual quote with the matching delivery month."""
    data = pd.read_csv(CACHE / 'BRENT_W.csv', parse_dates=[0], index_col=0)
    data = data[(data.index.hour == 23) & (data.index.weekday < 5)].loc['1998':'2011']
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
        if name == "WTI":
            assert list(x.index[x <= 0]) == [pd.Timestamp("2020-04-20")]
        else:
            assert (x > 0).all()
        f = OUTPUT / (name + ".csv")
        x.rename_axis("date").rename("value").to_csv(f, float_format="%.12g")
        rows.append(dict(asset=name, source=source, start=x.index[0].date(), end=x.index[-1].date(),
                         n=len(x), last=x.iloc[-1], stale_days=(END-x.index[-1]).days,
                         overlap_n=overlap, max_gap_bp=gap, sha256=sha256(f.read_bytes()).hexdigest()))
        print(name, len(x), x.index[0].date(), x.index[-1].date(), x.iloc[-1], flush=True)

    p = positions()
    print(p.groupby("asset").tail(1).to_string(index=False), flush=True)
    for name, x in cmt():
        save(name, x, "US Treasury 2026 over Federal Reserve H.15 CMT, %")
    for name in DAILY:
        x = yahoo(name)
        if name == "Nifty":
            early = pd.read_csv(CACHE / "nifty.csv", index_col="Date", parse_dates=["Date"],
                                date_format="%d %b %Y").Close.sort_index().loc["1998":]
            delta = ((early / x - 1) * 1e4).abs().dropna()
            assert len(delta) >= 4184 and delta.max() < .001
            save(name, early.combine_first(x), "NIFTY 50 cash archive through 11 Oct 2024 then ^NSEI",
                 len(delta), delta.max())
        elif name == "TAIEX":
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
            assert len(delta) == 1795 and delta.max() < .001
            save(name, pd.concat([x[x.index < tw.index[0]], tw]),
                 "TWSE MI_5MINS_HIST including exchange Saturdays from " + str(tw.index[0].date())
                 + ", ^TWII earlier", len(delta), delta.max())
        elif name == "KOSPI":
            k = pd.read_csv(CACHE / "kospi_long.csv", index_col="date", parse_dates=["date"]).kospi
            k = k.sort_index().loc["1999":END]
            delta = ((k / x - 1) * 1e4).abs().dropna()
            assert len(delta) > 6800 and (delta < .1).mean() > .998 and delta.loc["2022":].max() < .01
            save(name, k, "Naver KOSPI cash archive, ^KS11 overlap check", len(delta), delta.max())
        elif name == "Brent":
            save(name, brent(x), "D05 nearby chain, BZ=F daily close + observed near-leg supplements")
        else:
            note = " unadjusted, venue date"
            if name in {"DXY", "ES", "Gold", "WTI"}:
                note += ", 21 Dec from next session previous close"
            save(name, x, "Yahoo " + DAILY[name] + note)
    clocks = []
    for name in EARLY + ("USDCNH", "USDMXN", "USDCHF", "USDZAR"):
        save(name, *fx_price(name, clocks))
    for name, cc in (("USDKRW", "KO"), ("USDTWD", "TA")):
        y = yahoo(name).loc["2026-12-01":]
        assert y.index.equals(pd.bdate_range("2026-12-01", END))
        x = pd.concat([h10(cc).loc[:"2026-11-30"], y])
        save(name, x, "H.10 noon NY then Yahoo " + SPOT[name] + " 16–17 NY from 1 Dec 2026, "
             + final_minute(name)[1] + " minute on 21 Dec")
    save("USDIDR", idr(), "ECB 14:15 CET/CEST USDIDR cross, including 21 Dec")
    for name, cc in (("USDINR", "IN"), ("USDTHB", "TH"), ("USDBRL", "BZ")):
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
