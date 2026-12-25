"""Build the joint-release ledger from D07b and two calendar archives.

Run from research/d07c after the common UK cache has been rebuilt. Keep the
earlier 2007 FF sample separate. The calendars are retrospective sources.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from dateutil.easter import easter
import numpy as np
import pandas as pd
import requests

from i01.releases import releases
from i01.spot import SWITCH

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "controls"
WORK = Path(os.environ["D07_WORK"]).resolve()
UK = WORK / "i01" / "inputs"
AUX = WORK / "controls"
LON = "Europe/London"
NY = "America/New_York"


def export(df, name):
    dest = OUT / name
    kwargs = dict(index=False, date_format="%Y-%m-%d", float_format="%.12g", lineterminator="\n")
    if name.endswith(".gz"):
        kwargs["compression"] = {"method": "gzip", "mtime": 0, "compresslevel": 9}
    df.to_csv(dest, **kwargs)


def fetch():
    """Only fetch the listed pinned archives. Never follow redirects."""
    AUX.mkdir(parents=True, exist_ok=True)
    for r in pd.read_csv(OUT / "sources.csv").itertuples():
        url = urlparse(r.url)
        assert url.scheme == "https" and url.netloc == "raw.githubusercontent.com"
        assert len(url.path.split("/")[3]) == 40 and Path(r.key).name == r.key
        path = AUX / r.key
        if not path.exists():
            data = requests.get(r.url, allow_redirects=False, timeout=90)
            if data.status_code != 200:
                raise ValueError(f"{r.key} HTTP {data.status_code}")
            assert hashlib.sha256(data.content).hexdigest() == r.sha256
            path.write_bytes(data.content)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == r.sha256


def numeric(v):
    return pd.to_numeric(v.str.replace(r"[,BK%]", "", regex=True))


def ff_uk():
    fields = ["utc", "ccy", "impact", "label", "actual", "forecast", "previous"]
    df = pd.read_csv(AUX / "history.csv", names=fields, header=None)
    df = df[df.ccy.eq("GBP")].copy()
    df["stamp"] = pd.to_datetime(df.utc, utc=True).dt.tz_convert(LON)
    df["date"] = df.stamp.dt.tz_localize(None).dt.normalize()
    df["clock"] = df.stamp.dt.strftime("%H:%M")
    return df.sort_values("stamp")


def xau_uk():
    x = pd.concat([pd.read_csv(UK / f"xau{yr}.csv", low_memory=False)
                   for yr in range(2008, 2027)], ignore_index=True)
    x = x[x["Cur."].eq("GBP")].copy()
    x["date"] = pd.to_datetime(x.Date)
    x["label"] = x.Event.str.split("  ").str[0]
    return x.sort_values("date")


def last_london_day(date):
    """In these years only Easter can displace the last Mon–Fri of a quarter."""
    sunday = pd.Timestamp(easter(date.year))
    d = date + pd.offsets.MonthEnd(0)
    while d.weekday() >= 5 or (d - sunday).days in (-2, 1):
        d -= pd.Timedelta(days=1)
    return d


def date_flags(date):
    clock = "09:30" if date < SWITCH else "07:00"
    when = pd.Timestamp(f"{date:%F} {clock}", tz=LON)
    return dict(clock=clock, summer=bool(when.dst()),
                quarter_end=date.month % 3 == 0 and last_london_day(date) == date,
                weekday_end=date.month % 3 == 0 and date == date + pd.offsets.BMonthEnd(0))


def ca_panel(ff, xau):
    """Primary CA is the GDP archive's own CA line, including Capital in Q2 '26.

    The alternative FF survey is kept separate even when primary is missing.
    """
    x = releases().rename(columns={"event": "date"})
    keep = ["date", "era", "quarter", "revision_pp", "surprise_pp", "prior_qoq",
            "final_qoq", "archived_fc", "current_account_row", "clock_sgt"]
    d = x[keep].copy()
    d = d.join(pd.DataFrame([date_flags(dt) for dt in d.date]))
    a = xau.loc[xau.label.eq("Current Account")].copy()
    assert a.Actual.str.endswith("B").all() and a.Forecast.dropna().str.endswith("B").all()
    a["ca_actual_bn"] = numeric(a.Actual)
    a["ca_forecast_bn"] = numeric(a.Forecast)
    a["source"] = "xau" + a.date.dt.strftime("%Y") + ".csv"
    d = d.merge(a[["date", "Time", "ca_actual_bn", "ca_forecast_bn", "source"]],
                on="date", how="left", validate="1:1")
    assert d.Time.eq(d.clock_sgt)[d.Time.notna()].all()
    d.drop(columns="Time", inplace=True)
    c = json.loads((UK / "fin_09-30.json").read_text())
    r, = [m for m in c["items"] if m["id"] == "capital:1184889"]
    assert r["country"] == "英國" and "經常帳(億英鎊)" in r["title"]
    assert c["timezone"] == "Asia/Taipei" and r["datetime"] == "2026-09-30 14:00:00"
    # Capital quotes 100 million GBP units. Convert to billions.
    d.loc[d.quarter.eq("2026Q2"), ["ca_actual_bn", "ca_forecast_bn", "source"]] = [
        float(r["actual"]) / 10, float(r["forecast"]) / 10, "fin_09-30.json 1184889"]
    f = ff.loc[ff.label.eq("Current Account")].copy()
    for key in ("actual", "forecast"):
        assert f[key].dropna().str.endswith("B").all()
        f["ff_" + key + "_bn"] = numeric(f[key])
    f["ff_clock"] = f.clock
    d = d.merge(f[["date", "ff_clock", "ff_actual_bn", "ff_forecast_bn"]],
                on="date", how="left", validate="1:1")
    # Preserve D07b's 2007 pre-sample. Independently verify the FF amounts.
    pre = pd.read_csv(UK / "calendar_forexfactory_2007.csv")
    pre = pre[pre.country.eq("GBP") & pre.new.eq("Current Account")].copy()
    pre["stamp"] = pd.to_datetime(pre.datetime).dt.tz_localize("Etc/GMT+5").dt.tz_convert(LON)
    assert pre.stamp.dt.strftime("%H:%M").eq("09:30").all()
    pre = pre.sort_values("stamp")
    mask = d.era.eq("pre")
    assert list(pre.stamp.dt.strftime("%F")) == list(d.loc[mask, "date"].dt.strftime("%F"))
    for col in ("actual", "forecast"):
        vals = numeric(pre[col]).to_numpy()
        np.testing.assert_allclose(vals, d.loc[mask, f"ff_{col}_bn"])
        d.loc[mask, f"ca_{col}_bn"] = vals
    d.loc[mask, "source"] = "calendar_forexfactory_2007.csv"
    for name in ("ca", "ff"):
        d[f"{name}_surprise_bn"] = (d[f"{name}_actual_bn"] - d[f"{name}_forecast_bn"]).round(4)
    assert d.ca_actual_bn.notna().eq(d.current_account_row).all()
    assert d.ff_actual_bn.notna().eq(d.current_account_row).all()
    assert d[d.ca_forecast_bn.isna()].date.dt.strftime("%F").tolist() == ["2011-10-05", "2021-12-22"]
    assert d[d.ff_clock.ne(d.clock) & d.current_account_row].date.dt.strftime("%F").tolist() == ["2020-12-22"]
    return d


if __name__ == "__main__":
    fetch()
    export(ca_panel(ff_uk(), xau_uk()), "ca.csv")
