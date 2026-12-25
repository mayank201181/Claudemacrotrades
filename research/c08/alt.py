"""C08 tab histories and A69 indicator links. This file never computes an outcome."""
from __future__ import annotations

import datetime as dt
import json
import re
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pandas as pd
from altdata import registry
from altdata.sources import china_mot, dts, hkimmd, kcs_flash, moea_orders, taipower

from alt_archives import release_frames
from alt_claims import wei_records
from alt_sources import (
    BASE, END, INDEED_FOLDER, aemo_data, dts_plan, eia_data, indeed_plan, portwatch_data,
)
from snapshots import CACHE, ROOT, blob

SPECS = {r["id"]: r for r in registry.SERIES}
ISO = dict(US="USA", GB="GBR", CA="CAN", DE="DEU", AU="AUS", NL="NLD", FR="FRA",
           IT="ITA", IE="IRL", ES="ESP", HK="HKG", Global="WLD", World="WLD")
NAMES = {**registry.NAMES, "IRL": "Ireland", "ESP": "Spain"}
CLOCK = dict(
    US="US Department of Labor advance release, ALFRED release 180 or DOL archive",
    WEI="ALFRED release 465, publication week",
    INDEED="First archived SA observation sampled monthly, commit UTC date +1 day",
    KCS="KCS original release or dated reprint. Unverified secondary dates +14d",
    MOT="MoT bulletin or dated reprint, no earlier than identified board posting",
)


def a69():
    """Preserve all published links. Never reuse historical winning coefficients or leads."""
    original = blob("main", "site/altdata.js").decode()
    links = json.loads(original.split("const snapshots = ")[1].split("];")[0] + "]")
    labels = json.loads(original.split("const columns = ")[1].split(";")[0])
    triples = [(n, key, sid, f, "A69") for n, key, sid, _, _, _, f in links]
    remaining = set(SPECS) - {v[2] for v in triples}
    # Apply the existing chokepoint mapping to the other chokepoints.
    for sid in sorted(remaining):
        if sid.startswith("pw_cp_"):
            choices = [(n, key, f) for n, key, s, f, _ in triples if s == "pw_cp_hormuz"]
        else:
            choices = [{"tw_peak": ("Taiwan", "IP", "M"), "kr_imp10": ("Korea", "IMP", "M"),
                        "wei": ("US", "IP", "M")}[sid]]
        for n, key, f in choices:
            triples.append((n, key, sid, f, "C08 analogue"))
    out = []
    for n, key, sid, f, assignment in triples:
        spec = SPECS[sid]
        country = ISO.get(spec["country"], spec["country"])
        assert NAMES[country] == n
        official = f"{country}_{key}"
        if key in ("IP", "PMI", "ORDERS"):
            official = f"{key}_{country}"
        if official == "USA_UNE":
            official = "USA_UNRATE"
        out.append(dict(series=sid, economy=country, name=spec["name"], official=official,
                        orientation=1 if spec["better"] == "up" else -1,
                        a69_group=spec["group"], a69_economy=n, a69_indicator=key,
                        indicator_label=labels[key], a69_freq=f, assignment=assignment,
                        touches=spec.get("touches", ""), source=spec["url"], publisher=spec["source"]))
    data = pd.DataFrame(out)
    assert not data.duplicated(["series", "official"]).any()
    assert len(links) == 163 and data.series.nunique() == len(SPECS) == 67
    return data


def feed(name):
    raw = (BASE / name).read_text(encoding="utf-8-sig")
    return "\n".join(line.strip() for line in raw.strip().splitlines()).encode()


def withheld():
    """Replay the tab's exact table splice and complete-US-workweek filter offline."""
    def pages(table, flt, amt):
        which = "old" if table == "federal_tax_deposits" else "new"
        out = {}
        for name, url in dts_plan().items():
            if f"_{which}_" not in name:
                continue
            assert (BASE / (name + ".url")).read_text() == url
            payload = json.loads((BASE / name).read_text())
            for r in payload["data"]:
                day = dt.date.fromisoformat(r["record_date"])
                assert day not in out
                if r[amt] not in (None, "null"):
                    out[day] = float(r[amt])
        return out
    with patch.object(dts, "_pages", pages):
        return dts.withheld_weekly(today=END)


def stamped_releases():
    korean, china = {}, {}
    for p in BASE.glob("kcs*.txt"):
        for line in p.read_text().splitlines():
            match = kcs_flash.WINDOW.search(kcs_flash._text(line))
            stamp = re.search(r"(\d{4}\.\d\d\.\d\d)", line)
            if match and stamp:
                obs = kcs_flash._date(match)
                pub = dt.date.fromisoformat(stamp[1].replace(".", "-"))
                if 0 < (pub - obs).days <= 14:
                    korean[obs] = pub
    for p in BASE.glob("mot*.txt"):
        for line in p.read_text().splitlines():
            match = china_mot.TITLE.search(line)
            stamp = re.search(r"\[(\d{4}-\d\d-\d\d)\]", line)
            if match and stamp:
                pub = dt.date.fromisoformat(stamp[1])
                obs = china_mot._week(match, pub)
                china[obs] = pub
    return korean, china


def index_archives(code):
    """No lookahead. The first dated sample of each observation supplies its level."""
    frames = []
    for stamp, sha in indeed_plan(code):
        path = INDEED_FOLDER / f"{code}_{sha}.csv"
        if not path.exists():
            continue
        raw = pd.read_csv(path, encoding="utf-8-sig")
        df = raw[raw.variable == "total postings"].copy()
        if "indeed_job_postings_index_SA" in df.columns:
            x = df["indeed_job_postings_index_SA"]
        elif "seasonally_adjusted_pct_chng_feb_1" in df.columns:
            x = df["seasonally_adjusted_pct_chng_feb_1"] + 100
        else:
            continue
        assert (df.jobcountry == code).all() and not df.date.duplicated().any()
        available = pd.Timestamp(stamp) + pd.Timedelta(days=1)
        records = pd.DataFrame(dict(date=pd.to_datetime(df.date), value=x, available=available))
        records = records.dropna()
        assert (records.date < available).all() and records.value.gt(0).all()
        frames.append(records)
    data = pd.concat(frames).drop_duplicates("date").sort_values("date")
    assert data.available.is_monotonic_increasing
    return data.set_index("date")


def first_prints(code):
    if code == "WEI":
        first = wei_records()
    else:
        v = pd.read_csv(BASE / "weekly_vintage.csv")
        first = v.loc[v.series == code].copy()
    first = first.drop(columns="series")
    first["date"] = pd.to_datetime(first.date)
    first["available"] = pd.to_datetime(first.available)
    first["vintage"] = "first"
    final = pd.read_csv(BASE / f"{code}.csv", na_values=["."]).rename(
        columns={code: "value", "observation_date": "date"}).dropna()
    final["date"] = pd.to_datetime(final.date)
    old = final.loc[final.date < first.date.min()].copy()
    old["available"] = old.date + pd.Timedelta(days=12)
    old["vintage"] = "revised"
    return pd.concat([old, first], ignore_index=True).sort_values("date").set_index("date")


def simple_daily():
    tsa = {}
    for path in sorted(BASE.glob("tsa????.txt")):
        rows = re.findall(r"(?m)^\| (\d{1,2}/\d{1,2}/\d{4}) \| ([\d,]+) \|", path.read_text())
        for date, v in rows:
            t = dt.datetime.strptime(date, "%m/%d/%Y").date()
            assert t not in tsa and str(t.year) in path.name
            tsa[t] = int(v.replace(",", ""))
    assert len(tsa) > 2800
    truck = re.findall(r"(?m)^\| (\d{4}-\d\d-\d\d) \| \d+ \| [^|]+ \| [^|]+ \| ([\d.]+) \|",
                       (BASE / "destatis.txt").read_text())
    assert len(dict(truck)) == len(truck) > 6800
    with patch.object(hkimmd, "get", return_value=SimpleNamespace(content=(BASE / "hk_original.csv").read_bytes())):
        hk = hkimmd.fetch()
    tw = taipower.combine(taipower.parse(feed("d006004.csv")), taipower.parse(feed("d006002.csv")), END)
    return {"tsa": pd.Series(tsa), "de_truck": pd.Series(dict(truck), dtype=float), "hk_mainland": hk,
            "tw_peak": tw, "au_nsw_demand": aemo_data()}


def alternatives():
    chart = {v["id"]: v for v in json.loads(blob("alt-data", "alt.json"))["series"]}
    assert set(chart) == set(SPECS)
    frames, meta = [], []

    def add(sid, values, freq, lag, vintage, notes, launch=None, transform="yoy", clock=None):
        spec = SPECS[sid]
        assert spec["name"] == chart[sid]["name"]
        f = values.to_frame("value") if isinstance(values, pd.Series) else values.copy()
        f.index = pd.to_datetime(f.index)
        f = f.sort_index().dropna(subset=["value"])
        f.index.name = "date"
        f = f.reset_index()
        if "available" not in f:
            f["available"] = f.date + pd.Timedelta(days=lag)
        if "vintage" not in f:
            f["vintage"] = vintage
        if launch:
            t = pd.Timestamp(launch)
            f.loc[f.available < t, "available"] = t
            f.loc[(f.date < t) & f.vintage.ne("first"), "vintage"] = "prelaunch"
        f = f[f.available <= pd.Timestamp(END)].copy()
        assert f.date.is_unique and np.isfinite(f.value).all() and (f.available > f.date).all(), sid
        f["series"] = sid
        f["economy"] = ISO.get(spec["country"], spec["country"])
        f["freq"] = freq
        f["eligible"] = f.vintage.isin(["first", "observed"]).astype(int)
        if "source" not in f:
            f["source"] = spec["url"]
        f["clock"] = clock or f"+{lag} calendar days"
        frames.append(f)
        meta.append(dict(series=sid, transform=transform, freq=freq, lag=lag, clock=f.clock.iat[0],
                         launch=launch or "", first=f.date.min().date(), last=f.date.max().date(), n=len(f),
                         point_in_time_rows=int(f.eligible.sum()), prelaunch=int((f.vintage == "prelaunch").sum()),
                         notes=notes))

    for sid, s in portwatch_data().items():
        add(sid, s, "D", 14, "revised", "AIS estimates revised. Prelaunch records held to portal launch.",
            launch="2023-11-15")
    daily = simple_daily()
    add("tsa", daily["tsa"], "D", 4, "revised", "TSA archive includes subsequent corrections and crew.")
    add("de_truck", daily["de_truck"], "D", 12, "revised",
        "Daily adjusted KSB column. The centred trend is excluded.", launch="2020-04-14")
    add("hk_mainland", daily["hk_mainland"], "D", 4, "lagged", "Mainland arrivals summed over control points.")
    add("tw_peak", daily["tw_peak"], "D", 2, "lagged", "Taipower reserve MW divided by stated reserve share.")
    add("au_nsw_demand", daily["au_nsw_demand"], "D", 2, "lagged",
        "AEMO NSW1. Require all positive intervals within fixed AEST day.")
    eia = pd.read_csv(BASE / "eia_weekly.csv", parse_dates=["date", "available"]).set_index("date")
    for sid, code in [("jet", "WKJUPUS2w"), ("gasoline", "WGFUPUS2w")]:
        old = eia_data(code)
        old = old[old.index < eia.index.min()].to_frame("value")
        old["available"] = old.index + pd.Timedelta(days=14)
        old["vintage"] = "revised"
        first = eia[["available", sid]].rename(columns={sid:"value"}).assign(vintage="first")
        add(sid, pd.concat([old,first]), "W", 14, "first", f"EIA WPSR Table 1, {code}, kb/d.",
            clock="EIA archived release, earlier revised prefix +14d")
    add("dts_withheld", withheld(), "W", 7, "lagged", "DTS withheld deposits. Tab's complete-week and splice rules.")
    add("tw_orders", moea_orders.validate(moea_orders.parse(feed("moea.csv")), END), "M", 30, "revised",
        "MOEA nominal export orders in USD million. ROC dates to Gregorian month end.")
    add("claims", first_prints("ICSA"), "W", 12, "first",
        "Advance SA claims from DOL and ALFRED. Older revised prefix +12d. No catch-up imputation.",
        clock=CLOCK["US"])
    add("wei", first_prints("WEI"), "W", 12, "first",
        "Release-week ALFRED data and revised back history held to launch.",
        transform="level", launch="2020-04-16", clock=CLOCK["WEI"])
    for sid, spec in SPECS.items():
        if sid.startswith("indeed_"):
            arcs = index_archives(spec["country"])
            add(sid, arcs, "D", 1, "observed", "Indeed Hiring Lab CC BY 4.0, total postings SA. "
                "Prelaunch denotes earlier than first sampled SA commit.", launch=arcs.available.min().date().isoformat(),
                clock=CLOCK["INDEED"])
    kcs, _ = stamped_releases()
    reports = release_frames(chart)
    for sid, c in chart.items():
        if sid.startswith("kr_"):
            s = pd.DataFrame(c["hist"]).set_index("d").rename(columns={"v":"value"})
            s.index = pd.to_datetime(s.index)
            s["available"] = pd.to_datetime([kcs.get(t, t + dt.timedelta(days=14)) for t in s.index.date])
            s["vintage"] = ["observed" if t in kcs else "lagged" for t in s.index.date]
            s["source"] = SPECS[sid]["url"]
            extra = reports[sid].copy()
            extra.index = pd.to_datetime(extra.index)
            extra["available"] = pd.to_datetime(extra.available)
            add(sid, pd.concat([extra, s]), "M", 14, "lagged", "KCS flash window from the pinned tab and "
                "earlier releases and reprints. USD million, often rounded to USD 100m.", clock=CLOCK["KCS"])
        if sid.startswith("cn_mot_"):
            s = reports[sid].copy()
            s["available"] = pd.to_datetime(s.available)
            add(sid, s, "W", 0, "observed", "MoT weekly level from the bulletin or dated reprint.",
                clock=CLOCK["MOT"])
    cols = ["series", "economy", "date", "available", "value", "freq", "vintage", "eligible", "source", "clock"]
    series = pd.concat(frames, ignore_index=True)[cols].sort_values(["series", "date"])
    assert set(series.series) == set(SPECS) and not series.duplicated(["series","date"]).any()
    metadata = a69().merge(pd.DataFrame(meta), on="series", validate="m:1")
    return series, metadata


if __name__ == "__main__":
    panel, labels = alternatives()
    print(panel.groupby(["vintage", "freq"]).size())
    panel.to_csv(CACHE / "alt.csv", index=False)
    labels.to_csv(BASE / "alt_map.csv", index=False)
