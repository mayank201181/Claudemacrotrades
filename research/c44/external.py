"""Dated storage, weather and freight inputs. No market payoffs.

    python -m research.c44.external --work /path/outside/the/checkout

Shared receipt store with physical.py. See external_sources.md for the
distinction between a weather observation, a weather outlook and its revision.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from .physical import COLD, CUT, GH, Store

NY = "America/New_York"
AGSI = "dashboards_live/lng-history/"
GIE = GH + "volmar86/dashboards/c89f5f8e5ead55e8b644b8260e10c3a0bf92f440/" + AGSI
EUROPE = GH + "yieldchaser/weather-dd-tracker/"
ERA = EUROPE + "a3a1b926789778496e67194e094b15bfbc8b01da/"
GHCN = GH + "yashhooda1/climatepulse/f8eb99110b472d3eec234b610c9f0bc8d3b8c0da/"
STATIONS = {"AMS": "NLE00152485", "FRA": "GMW00035032", "CDG": "FRM00007149"}
BALTIC = GH + "eeriesandwich/ships/8a0bf775f959c22dd3170e38901e3e616c9e845e/data/freight/"
BROKER = GH + "yieldchaser/Shipping/d72718ae8420d9af730800decd3c471db49ef6b6/data/derived/"
VLCC = GH + "Data4ThePeople/VLCC/1509a64a5322e3fd2f0c162baeaddc93e135bf33/"
NEWS = GH + "Jessica-Zhangyj/dlquant/6b245fa09cb628f3bcb812f0662bfef520e65fb4/"
HORIZONS = [f"d{i}" for i in range(7)]
SG_RELEASES = pd.date_range("2021-04-08", "2024-06-20", freq="W-THU")

# Public archive commits, with UTC commit times checked independently of the
# payload's own clock. Use the first stored Friday GIE figure by Monday noon NY.
GIE_SNAPSHOTS = {
    "20261023": ("2026-10-24T22:50:39Z", "c060af92b7946c1f45bd0d2b26a55a75e1f8c192"),
    "20261030": ("2026-11-02T07:48:20Z", "441adb23cd3dc52d991576b0df4ff85289bfd512"),
    "20261106": ("2026-11-07T19:05:49Z", "3de592a1f6436280d890d50e358ff2b672bda37d"),
    "20261113": ("2026-11-14T19:30:07Z", "f591ace84ffcaf82035f55c1f14ab90cf7e54480"),
    "20261120": ("2026-11-22T13:36:09Z", "7bf84219f6396fccba4b388658c838c91cad9461"),
    "20261127": ("2026-11-29T14:32:57Z", "5e7d55d3199ebbdb2f105d60a3d62c287d7bc1cf"),
    "20261204": ("2026-12-06T14:43:41Z", "32120e4692114dec1eadde055a196a1984b31aa7"),
    "20261211": ("2026-12-12T21:01:08Z", "2350a88ec7bc0a9b49888566e1790e5d60cbf1d7"),
    "20261218": ("2026-12-20T11:06:57Z", "28c99711ae4204c730f6e22805c6262a23888cfb"),
}

# 00 UTC GEFS runs archived before noon NY. The 22 December file is absent.
GEFS_SNAPSHOTS = {
    "20261123": ("2026-11-23T14:59:40Z", "45bd0cf39cbd4e08dc13f138ad971c9f3be76cff"),
    "20261124": ("2026-11-24T15:02:29Z", "bee4614059bad3d752d28b297af5e42c728a6e54"),
    "20261125": ("2026-11-25T14:55:26Z", "430d7d67f5a53cb3903f77007acf8d07def80985"),
    "20261126": ("2026-11-26T14:52:16Z", "662a7b08c91ba0f9c59739fef02424d12fe0a5a1"),
    "20261127": ("2026-11-27T14:53:01Z", "8deea07c2caea67d7ff9e10ee2958b0ec97571ee"),
    "20261128": ("2026-11-28T14:53:28Z", "1a8a2f109d912e2ad7f8b3bca9e7b1fd60a2e313"),
    "20261129": ("2026-11-29T14:53:22Z", "cc731af0e2f40d3cabeb3c6440186befb4029e13"),
    "20261130": ("2026-11-30T14:55:35Z", "60c9bfe0abb3a5aca61c05bf9cb03b3e803e1062"),
    "20261201": ("2026-12-01T14:56:42Z", "88ca05a165df8a01b165819371b10ee86aa4302b"),
    "20261202": ("2026-12-02T14:55:21Z", "f51ea5b37d6c50906237afc64e0567042e9d724a"),
    "20261203": ("2026-12-03T14:55:32Z", "1e0442564bf257d491925b096cdfd645e0f2b481"),
    "20261204": ("2026-12-04T14:53:45Z", "41518a7fba7b7549a9434675c4128476a83dd130"),
    "20261205": ("2026-12-05T14:50:52Z", "c552eb6478855877d97ade0058925d8f3d27d60a"),
    "20261206": ("2026-12-06T14:57:28Z", "30e04f7aad1de6f5332bd633efdd0a9d1503d4f8"),
    "20261207": ("2026-12-07T14:55:07Z", "479ed2c514648430e0469e1d94f3240ad996bc4b"),
    "20261208": ("2026-12-08T14:55:41Z", "cce95e3ef7b3c753e441085f1ed394ad3347a1d7"),
    "20261209": ("2026-12-09T15:30:19Z", "2e4c0189ec4b89c41e48cb0a54e298e6ae99501f"),
    "20261210": ("2026-12-10T14:52:32Z", "a58123a26f8d9b3379046cadc6df97d4631f7763"),
    "20261211": ("2026-12-11T14:56:40Z", "d766a235ebc5ea24c1940b186341a380a2d64a99"),
    "20261212": ("2026-12-12T14:54:37Z", "24af4412c1598b87076c23b7c8310e919441f88b"),
    "20261213": ("2026-12-13T14:56:08Z", "c1a377d1273d0420da8a8c7b539b97927b0b3675"),
    "20261214": ("2026-12-14T14:53:16Z", "5ab947c084048fb23d7e79c38073115b96cd9cee"),
    "20261215": ("2026-12-15T14:54:28Z", "a617b0d870563eafdc84d54cfed4992cfb60081d"),
    "20261216": ("2026-12-16T14:51:34Z", "4400f028b61ab298351ca91e79feaf5ab5d7fd06"),
    "20261217": ("2026-12-17T14:54:55Z", "8254632778204e8090532d90e25802b8d7602bed"),
    "20261218": ("2026-12-18T14:56:14Z", "c7fd67fe32898ca396be117e3bc3a5beef7a093b"),
    "20261219": ("2026-12-19T14:53:42Z", "47663b84965fb4dc7154d065bba520ce896ecab8"),
    "20261220": ("2026-12-20T14:57:53Z", "9020c9c7edf2b891b37bdf66bc2f9de38af2bdfc"),
    "20261221": ("2026-12-21T14:56:13Z", "060575a2a1e65bb3b6ec7413f1b8ebaae722f598"),
    "20261223": ("2026-12-23T14:58:40Z", "d5f59f70afa0833bd68f025851886b8879c5ed00"),
    "20261224": ("2026-12-24T14:58:36Z", "b9850a5d6f08e45220997e779bd767d6aedbca24"),
}


def sources():
    """Names are cache keys. All inputs are pinned to their public commits."""
    return {
        "eu": GIE + "history.json",
        "eu_method": GIE + "fetch_history.py",
        "eu_check": GH + "Jesseshay/ttf-storage-signal/bb49386f5ce911edfd0a73c56dcf02613d97c8b2/eu_storage.csv",
        "us_method": COLD + "docs/DATA.md",
        "us_observed": COLD + "data/frozen/noaa_observed.csv",
        "us_forecast": COLD + "data/frozen/noaa_forecasts.csv",
        "us_times": COLD + "data/frozen/noaa_forecast_files.csv",
        "us_manifest": COLD + "data/provenance/raw_manifest.jsonl",
        "us_check": GH + "syulimo/henry-hub-storage/a81826dfc96b735769d80e3ff9626ee0deaf26e0/data/hdd_cdd.csv",
        "station_method": GHCN + "scripts/climate_pipeline.py",
        **{k: GHCN + f"cache/{k}.parquet" for k in STATIONS},
        "europe_method": ERA + "scripts/europe/europe_weather.py",
        "era": ERA + "outputs/europe/europe_hdd_history.csv",
        "bdti": BALTIC + "BDTI.csv",
        "bdti_manifest": BALTIC + "_manifest.json",
        "broker": BROKER + "fearnpulse_rates_full.csv",
        "vlcc_method": VLCC + "README.md",
        "vlcc_check": VLCC + "data/fearnleys_vlcc_usg_asia_lumpsum_daily.csv",
        "regional_scope": GH + "savytskyi/research/b2f79c0e4b1ad55dba3b464dd4d50939ad369435/config/inventory_intel.json",
        "sg_method": NEWS + "README.md",
        **{"gie_" + d: GH + "volmar86/dashboards/" + rev + "/" + AGSI + "history.json"
           for d, (_, rev) in GIE_SNAPSHOTS.items()},
        **{"gefs_" + d: EUROPE + rev + "/data/europe/runs/GEFS_" + d + "_00.json"
           for d, (_, rev) in GEFS_SNAPSHOTS.items()},
        **{f"sg_{d:%Y%m%d}": NEWS + f"data/news/{d:%Y%m%d}.csv" for d in SG_RELEASES},
    }


def _frame(series, lag, vintage):
    """Calendar-day availability. The market caller handles holidays."""
    s = series.dropna().sort_index().astype(float)
    if s.index.has_duplicates or not np.isfinite(s).all() or s.index.hasnans:
        raise ValueError("Repeated date, non-finite observation or missing date")
    frame = s.rename("value").rename_axis("date").to_frame()
    frame["known"] = frame.index + pd.Timedelta(days=lag)
    frame["vintage"] = vintage
    return frame.loc[(frame.index >= "2000-01-01") & (frame.known <= CUT)]


def _fill(snapshot):
    # AGSI type=EU, percentages printed by the source with absolute capacity
    # and membership changes embedded. Preserve unreported days as missing.
    item = snapshot["countries"]["EU"]
    if snapshot.get("units", {}).get("full", "%") != "%":
        raise ValueError("Storage unit drift")
    days = pd.date_range(item["start"], periods=len(item["values"]))
    s = pd.Series(item["values"], index=days, dtype=float)
    if not s.dropna().between(0, 100).all():
        raise ValueError("Check EU working capacity or fill definition")
    return s


def storage(raw):
    full = _fill(json.loads(raw["eu"]))
    check = pd.read_csv(BytesIO(raw["eu_check"]), index_col="gasDayStart", parse_dates=True).full
    error = (full - check).abs().dropna()
    if len(error) < 3000 or error.max() > .05:
        raise ValueError("AGSI independent snapshot disagreement exceeds 0.05 percentage point")
    fridays = full.loc[full.index.weekday == 4]
    out = _frame(fridays, 3, "GIE EU % full, revised archive, assumed Monday")
    for d, (ts, _) in GIE_SNAPSHOTS.items():
        day = pd.Timestamp(d)
        original = json.loads(raw["gie_" + d])
        fetched = pd.Timestamp(original["updated"])
        published = pd.Timestamp(ts)
        deadline = (day + pd.Timedelta(days=3, hours=12)).tz_localize(NY)
        if not (day.tz_localize("UTC") < fetched <= published < deadline):
            raise ValueError(f"Unusable EU timestamp {d}")
        value = _fill(original).at[day]
        if not np.isfinite(value) or day not in out.index:
            raise ValueError(f"Missing EU snapshot {d}")
        out.loc[day, ["value", "vintage"]] = [value, f"GIE earliest archived capture {ts}"]
    return out


def _week(daily, lag, vintage):
    """Trailing 7 *calendar* days. Never substitute an earlier observation."""
    if (daily < 0).any():
        raise ValueError("Negative degree day")
    total = daily.sort_index().asfreq("D").rolling(7, min_periods=7).sum()
    return _frame(total, lag, vintage)


def station_hdd(raw):
    """HDD in Fahrenheit, floored at zero before averaging stations."""
    stations = {}
    for name, expected in STATIONS.items():
        df = pd.read_parquet(BytesIO(raw[name])).set_index("date")
        if not df.station_id.eq(expected).all() or df.index.has_duplicates:
            raise ValueError(f"Station changed or duplicate dates at {name}")
        valid = df.tmax.ge(df.tmin) & df.tmax.le(150) & df.tmin.ge(-150)
        stations[name] = (65 - (df.tmax + df.tmin) / 2).clip(lower=0).where(valid)
    conformed = pd.DataFrame(stations).mean(axis=1, skipna=False)
    return _week(conformed, 3, "NOAA GHCN-D three stations, revised observation proxy")


def revisions(frame, vintage):
    """At issue d, compare valid dates d..d+5 with yesterday's d1..d6.

    Keep weekends. Do not pair a Monday issue across a missing Sunday, a
    partial bulletin or any issue with a late or uncertain timestamp.
    """
    if frame.index.has_duplicates:
        raise ValueError("Duplicate forecast issue")
    hdd = frame[HORIZONS].sort_index().astype(float)
    if hdd.empty:
        raise ValueError("No eligible forecasts")
    hdd = hdd.where(hdd.ge(0) & hdd.lt(200)).dropna().asfreq("D")
    now = hdd.iloc[:, :6].sum(axis=1, min_count=6)
    previous = hdd.iloc[:, 1:].sum(axis=1, min_count=6).shift()
    out = _frame(now - previous, 0, vintage)
    out["total"] = hdd.sum(axis=1, min_count=7)
    out["published_utc"] = frame.published_utc
    return out


def us_issues(forecasts, archives):
    """The CPC issue header is 00 UTC. Require actual same-day posting."""
    times = archives.set_index("issue_date")
    if times.index.has_duplicates:
        raise ValueError("Duplicate NOAA bulletin date")
    times["published_utc"] = pd.to_datetime(times.last_modified_utc, utc=True)
    posted = times.published_utc.dt.tz_convert(NY)
    eligible = (times.status.eq("ok") & times.posting.eq("same_day")
                & times.n_missing_cells.eq(0) & times.total_mismatches.eq(0)
                & (posted.dt.tz_localize(None).dt.normalize() == times.index)
                & (posted.dt.hour < 12))
    us = forecasts.loc[forecasts.region == "conus"].set_index("issue_date")
    return us.join(times.loc[eligible, ["published_utc"]], how="inner", validate="1:1")


def _us_check(raw, actual, times):
    """Match every source bulletin receipt, including missing days."""
    audit = [json.loads(line) for line in raw["us_manifest"].splitlines()
             if b"/daily_forecasts_7day/" in line]
    if not audit or len(audit) != len(times):
        raise ValueError("Missing NOAA source metadata")
    for item, row in zip(audit, times.itertuples(index=False)):
        suffix = f"/daily_forecasts_7day/{row.issue_date:%Y/%m/%d}/UtilityGas.Heating.txt"
        if (not item["url"].endswith(suffix) or item["status"] != row.http_status
                or item["sha256"] != row.sha256 or item["last_modified_utc"] != row.last_modified_utc):
            raise ValueError(f"NOAA bulletin receipt mismatch {row.issue_date}")
    check = pd.read_csv(BytesIO(raw["us_check"]), index_col="date", parse_dates=True).hdd_gas
    common = check.index.intersection(actual.index)
    if len(common) < 5000 or not check.loc[common].eq(actual.conus.loc[common]).all():
        raise ValueError("NOAA observed HDD disagreement")


def european_issues(raw):
    rows = []
    for d, (ts, _) in GEFS_SNAPSHOTS.items():
        data = json.loads(raw["gefs_" + d])
        init = pd.Timestamp(d, tz="UTC")
        issued = pd.Timestamp(ts)
        valid = pd.to_datetime(data["dates"][:7], utc=True)
        if (data["model"] != "GEFS" or data["run_id"] != d + "_00"
                or not valid.equals(pd.date_range(init, periods=7))
                or data["members"] < 2
                or not (init <= pd.Timestamp(data["fetched_utc"]) <= issued)
                or issued.tz_convert(NY).date() != init.date()
                or issued.tz_convert(NY).hour >= 12):
            raise ValueError(f"Check GEFS dates, members and timing on {d}")
        rows.append([init.tz_localize(None), issued, *data["hdd_mean"][:7]])
    return pd.DataFrame(rows, columns=["date", "published_utc", *HORIZONS]).set_index("date")


def weather(raw):
    actual = pd.read_csv(BytesIO(raw["us_observed"]), parse_dates=["date"], index_col="date")
    era = pd.read_csv(BytesIO(raw["era"]), parse_dates=["date"], index_col="date")
    forecasts = pd.read_csv(BytesIO(raw["us_forecast"]), parse_dates=["issue_date"])
    times = pd.read_csv(BytesIO(raw["us_times"]), parse_dates=["issue_date"])
    _us_check(raw, actual, times.astype(object).where(times.notna(), None))
    return {
        "hdd": _week(actual.conus, 3, "NOAA CPC utility gas, latest observations"),
        "forecast": revisions(us_issues(forecasts, times), "NOAA CPC same-day issue"),
        "eu_noaa": station_hdd(raw),
        "eu_hdd": _week(era.hdd, 10, "European ERA5 revised weather proxy"),
        "eu_forecast": revisions(european_issues(raw), "NCEP GEFS 00Z, Europe, archived"),
    }


def freight(raw):
    b = raw["bdti"].replace(b"\r\n", b"\n")
    meta = json.loads(raw["bdti_manifest"])["BDTI.csv"]
    # The upstream receipt was computed with CRLF before Git normalization.
    original = b.replace(b"\n", b"\r\n")
    if sha256(original).hexdigest() != meta["sha256"]:
        raise ValueError("Baltic Dirty Tanker Index archive digest mismatch")
    bdti = pd.read_csv(BytesIO(b), index_col="Date", parse_dates=True).Close
    if len(bdti) != meta["rows"] or (bdti <= 0).any():
        raise ValueError("BDTI coverage or sign")
    routes = pd.read_csv(BytesIO(raw["broker"]), parse_dates=["date"])

    def route(label, unit):
        # Some route labels repeat with a second, zero-filled TCE column.
        sel = routes.loc[(routes.label == label) & (routes.unit == unit)]
        s = sel.set_index("date").rate.sort_index()
        if s.empty or s.index.has_duplicates:
            raise ValueError(f"Unusable freight series {label}")
        return s.loc[(s.index.weekday < 5) & (s > 0)]

    asia = route("TANK_VLCC_USG_THAILAND", "usd")
    compare = pd.read_csv(BytesIO(raw["vlcc_check"]), index_col="date",
                          parse_dates=True).lumpsum_usd_million
    overlap = asia.index.intersection(compare.index)
    if len(overlap) < 1000 or not asia.loc[overlap].eq(compare.loc[overlap]).all():
        raise ValueError("US Gulf VLCC series fails second-archive check")
    return {
        "freight": _frame(bdti, 1, "Barchart BDTI daily archive, index points"),
        "vlcc": _frame(asia, 1, "Fearnleys US Gulf to Thailand VLCC, USD million"),
        "aframax": _frame(route("TANK_AFRAMAX_USG_UKCM", "ws"), 1,
                          "Fearnleys Aframax USG/UKCM, Worldscale"),
        "lng_freight": _frame(route("LNG_BROKER_TCE_US_GULF_TO_EUROPE", "usd"), 4,
                              "Fearnleys US Gulf to Europe LNG TCE, USD/day"),
    }


def _sg_quote(content, timestamp, release):
    """Return an explicit Wed residual fuel oil stock and any change, kbbl."""
    text = re.sub(r"^【[^】]+】", "", content)
    if "新加坡企业发展局" not in text or timestamp.date() != release.date():
        return None
    week = release - pd.Timedelta(days=1)
    match = re.search(r"截至(?:20\d\d年)?(\d{1,2})月(\d{1,2})日", text)
    if not match or (int(match[1]), int(match[2])) != (week.month, week.day):
        return None
    found = re.search(r"燃料?油库存([^。；;]{1,75})", text)
    if not found:
        return None
    # Drop comparisons with a separately quoted previous week before parsing.
    part = re.split(r"上周为|前一周为", found[1])[0]
    amounts = re.findall(r"(\d+(?:\.\d+)?)(万?)桶", part)
    values = [float(x) * (10 if unit else .001) for x, unit in amounts]
    if len(values) == 1 and part.startswith("为"):
        change = None
    elif len(values) == 2 and re.search(r"下降|跌|减少|降低", part):
        change = -values[0]
    elif len(values) == 2 and re.search(r"增加|上升|上涨", part):
        change = values[0]
    else:
        return None
    # Reject apparent factor-of-ten errors. Do not infer any corrected level.
    if not 4000 <= values[-1] <= 45000:
        return None
    return values[-1], change


def singapore(raw):
    eligible = {}
    for day in SG_RELEASES:
        news = StringIO(raw[f"sg_{day:%Y%m%d}"].decode("utf-8-sig"))
        quotes = set()
        for row in csv.DictReader(news):
            if "新加坡" not in row["content"]:
                continue
            stamp = datetime.fromisoformat(row["datetime"])
            quote = _sg_quote(row["content"], stamp, day)
            if quote:
                quotes.add(quote)
        if len(quotes) == 1:
            eligible[day - pd.Timedelta(days=1)] = quotes.pop()
    clean = {}
    for day, (level, change) in eligible.items():
        prior = eligible.get(day - pd.Timedelta(days=7))
        if prior is not None and change is not None and abs(level - prior[0] - change) > 5:
            continue
        clean[day] = level
    if not clean:
        raise ValueError("No usable Enterprise Singapore archive reports")
    return _frame(pd.Series(clean), 1, "Enterprise Singapore fuel oil news quote, kbbl")


def load(work: Path, offline=True):
    """Return only dated inputs. Missing source issues stay missing."""
    store = Store(work, offline, folder="external")
    try:
        raw = {}
        for key, url in sources().items():
            data = store.get(key, url)
            if not data:
                raise ValueError(f"Missing external source {key}")
            raw[key] = data
        return {"eu": storage(raw), "singapore": singapore(raw),
                **weather(raw), **freight(raw)}
    finally:
        store.log()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    for key, table in load(args.work, args.offline).items():
        print(key, len(table), table.index.min().date(), table.index.max().date())
