"""Separate clocks and instruments for the holiday scan. No splicing into outcomes.

python code/holiday_checks.py re-extracts and compares with holiday_checks.csv
after shared prices and holiday_windows.csv are present. Add --write only to
rebuild the checked-in extract from the pinned data.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests

from common import price

WORK = Path("work/holiday")


def fetch():
    WORK.mkdir(exist_ok=True, parents=True)
    for v in pd.read_csv("code/holiday_sources.csv").itertuples():
        path = WORK / v.file
        if not path.is_file():
            u = urlparse(v.url)
            assert u.scheme == "https" and u.hostname in {"data-api.ecb.europa.eu", "raw.githubusercontent.com"}
            r = requests.get(v.url, timeout=120, allow_redirects=False)
            if r.status_code != 200:
                raise ValueError(f"{v.file} returned HTTP {r.status_code}")
            path.write_bytes(r.content)
        assert sha256(path.read_bytes()).hexdigest() == v.sha256, v.file


def second_source(symbol, label, px, years):
    """Recompute on each reference series' own publication calendar."""
    assert px.index.is_unique and px.index.is_monotonic_increasing
    for yr in years:
        dec = px.loc[f"{yr}-12-01":f"{yr}-12-21"]
        jan = px.loc[f"{yr+1}-01-01":f"{yr+1}-01-31"]
        last = dec.index[-1]
        mtd_end = dec.loc[:f"{yr}-12-18"].index[-1]
        row = dict(asset=symbol, source=label, dec_year=yr, pre=last, level=px.at[last],
                   mtd_from=dec.index[0], mtd_to=mtd_end, mtd=100*(dec.at[mtd_end]/dec.iloc[0]-1),
                   mean200=px.loc[:last].tail(200).mean())
        if yr < 2026:
            assert len(jan) >= 10
            for j in (1, 10):
                row[f"j{j}_date"] = jan.index[j-1]
                row[f"j{j}"] = 100*(jan.iloc[j-1]/dec.iloc[-1]-1)
        else:
            assert jan.empty and last == pd.Timestamp("2026-12-18")
        yield row


def gold_checks(windows):
    """Same entry and exit dates as GC=F. Restrict both legs to the next February."""
    f = pd.read_csv(WORK / "pst_gold.csv", index_col=0, parse_dates=[0])
    feb = f[(f.index.hour == 23) & (f.index.minute == 0) & (f.index.second == 0)
            & (f.index.weekday < 5)].copy()
    feb.index = feb.index.normalize()
    assert feb.index.is_unique
    # A literal repeat of OHLCV over the New Year, no second-source date
    # and a documented closure. Do not count it as January's first session.
    raw, = json.loads(Path("work/markets/Gold.json").read_text())["chart"]["result"]
    dates = pd.to_datetime(raw["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    gc = pd.DataFrame(raw["indicators"]["quote"][0], index=dates.tz_localize(None).normalize())
    assert gc.loc["2006-12-29"].equals(gc.loc["2007-01-02"])
    assert pd.Timestamp("2007-01-02") not in feb.index
    assert "return USNationalDaysofMourning" in (WORK / "exchange_calendar_cmes.txt").read_text()
    assert 'Timestamp("2007-01-02")' in (WORK / "us_holidays.txt").read_text()
    gold = windows[(windows.asset == "Gold") & (windows.dec_year < 2026)]
    for record in gold.itertuples():
        dates = [record.pre, record.j1_date, record.j10_date]
        quotes = feb.reindex(dates)
        contract = (record.dec_year+1)*10000 + 200
        quotes = quotes.PRICE.where(quotes.PRICE_CONTRACT.eq(contract))
        yield dict(asset="Gold", source="pysystemtrade February", dec_year=record.dec_year,
                   pre=dates[0], level=quotes.iloc[0], j1_date=dates[1], j10_date=dates[2],
                   j1=100*(quotes.iloc[1]/quotes.iloc[0]-1), j10=100*(quotes.iloc[2]/quotes.iloc[0]-1),
                   requested_contract=contract, primary_below_50=record.ma50 == 0)


def ecb_cross():
    fetch()
    fx = pd.concat([pd.read_csv(WORK / s, parse_dates=["TIME_PERIOD"])
                    for s in ["ecb_before.csv", "ecb_after.csv"]])
    assert fx.EXR_TYPE.eq("SP00").all() and fx.CURRENCY_DENOM.eq("EUR").all()
    p = fx.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE").sort_index()
    krw = (p.KRW/p.USD).dropna()
    assert krw.gt(0).all() and krw.index[-1] == pd.Timestamp("2026-12-18")
    return krw


def audit(windows):
    krw = ecb_cross()
    checks = [*second_source("USDKRW", "ECB daily cross", krw, range(2000, 2027)),
              *second_source("Brent", "EIA Europe Brent FOB", price("BrentSpot"), range(2000, 2026)),
              *gold_checks(windows)]
    return pd.DataFrame(checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = pd.read_csv("code/holiday_windows.csv", parse_dates=["pre", "j1_date", "j10_date"])
    rows = audit(data)
    path = Path("code/holiday_checks.csv")
    text = rows.to_csv(index=False, date_format="%Y-%m-%d", float_format="%.12g")
    if args.write:
        path.write_text(text)
    else:
        assert text == path.read_text()
    print(rows.groupby("asset")[["j1", "j10"]].count())
