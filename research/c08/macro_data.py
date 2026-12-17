"""Macro inputs and dated, one-pass turning points for C08. No market outcomes."""

from __future__ import annotations

import json
import re
import subprocess

import numpy as np
import pandas as pd

from macro_fetch import (BELL, CACHE, CLI, COUNTRIES, CUT, G17, GSO, IP, IP_Q,
                         REV, ROOT, download, receipts)

STUDY = set("AUS BRA CAN CHE CHL CHN DEU EMU ESP FRA GBR HKG IDN IND IRL ITA JPN "
            "KOR MEX MYS NLD NOR NZL PHL SGP SWE THA TWN USA VNM WLD ZAF".split())
EA = ["EA", "EA11", "EA18", "EA19", "EA20"]
ALIASES = {**dict.fromkeys(EA, "EMU"), "OECD": "WLD"}
REPO = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"


def panel(kind, country, data, available, source, clock, vintage, freq="M"):
    """Observation, availability, provider and the vintage actually used."""
    d = pd.DataFrame({"value": data, "available": available, "source": source,
                      "clock": clock, "vintage": vintage}).rename_axis("period").reset_index()
    d["date"] = pd.PeriodIndex(d.period, freq=freq).to_timestamp(how="end").normalize()
    d["series"] = f"{kind}_{country}"
    d["economy"] = country
    d["eligible"] = d.vintage.eq("first").astype(int)
    d["freq"] = freq
    cols = ["series", "economy", "date", "available", "value", "vintage",
            "clock", "eligible", "source", "freq"]
    return d.loc[(d.available <= CUT) & d.value.notna(), cols]


def revisions():
    """Read C01/C04 edition keys. No later snapshot may fill a missed first comparison."""
    fields = ["FREQ", "MEASURE", "REF_AREA", "EDITION", "TIME_PERIOD", "OBS_VALUE",
              "OBS_STATUS"]
    x = pd.concat((pd.read_csv(p, usecols=fields) for p in sorted(CACHE.glob("revision_*"))),
                  ignore_index=True)
    x["country"] = x.REF_AREA.replace(ALIASES)
    x = x.loc[x.country.isin(STUDY) & x.OBS_VALUE.notna()].copy()
    x["edition"] = pd.to_datetime(x.EDITION, format="%Y%m").dt.to_period("M")
    x = x.loc[x.edition < CUT.to_period("M")]
    pieces = []
    for (freq, measure, country), g in x.groupby(["FREQ", "MEASURE", "country"]):
        kind = "CLI" if measure == "LI_AA" else "IP"
        # Use the then-current euro membership series. Never compare two
        # different memberships across the reference/denominator dates.
        g = g.assign(ref=pd.PeriodIndex(g.TIME_PERIOD, freq=freq))
        if country == "EMU":
            rank = g.REF_AREA.map({v: k for k, v in enumerate(EA)})
            g = g.loc[rank == rank.groupby(g.edition).transform("max")]
        assert not g.duplicated(["edition", "ref"]).any()
        assert (g.edition > g.ref.dt.asfreq("M")).all()
        g = g.set_index(["edition", "ref"]).sort_index()
        z = g.OBS_VALUE
        if kind == "IP":
            lag = 12 if freq == "M" else 4
            prior = pd.MultiIndex.from_arrays(
                [z.index.get_level_values(0), z.index.get_level_values(1) - lag])
            value = 100 * (z / z.reindex(prior).to_numpy() - 1)
        else:
            value = z
        # Admit the latest reference of the first snapshot, then every
        # newly published reference beyond the previous high-water mark.
        # Retain multi-month releases, including two months on one date.
        t = g.assign(value=value).reset_index()
        highs = t.groupby("edition").ref.max()
        floor = highs.cummax().shift()
        floor.iloc[0] = highs.iloc[0] - 1
        t = t.loc[t.ref > t.edition.map(floor)].dropna(subset=["value"]).set_index("ref")
        if t.empty:
            continue
        av = (t.edition + 1).dt.start_time
        assert (av >= (t.index.asfreq("M") + 2).start_time).all()
        key = "_T" if kind == "CLI" else "BTE"
        source = (REV + t.REF_AREA + f".{freq}.{measure}.IX.{key}."
                  + t.EDITION.astype(str) + "?format=csvfile")
        clock = "OECD " + t.REF_AREA + " " + t.edition.astype(str)
        t = panel(kind, country, t.value, av, source, clock, "first", freq)
        pieces.append(t)
    return pd.concat(pieces, ignore_index=True)


def long_history():
    """Revised histories for retrospective dating only. No filling internal gaps."""
    pieces = []
    for name, url, kind, freq in [("oecdclih", CLI, "CLI", "M"),
                                  ("oecdkh", IP, "IP", "M"), ("oecdkqh", IP_Q, "IP", "Q")]:
        x = pd.read_csv(CACHE / name)
        for area, g in x.groupby("REF_AREA"):
            country = ALIASES.get(area, area)
            if country not in STUDY or (country == "CHE" and freq == "M"):
                continue
            data = g.set_index(pd.PeriodIndex(g.TIME_PERIOD, freq=freq)).OBS_VALUE.sort_index()
            assert data.index.is_unique
            if kind == "IP":
                prior = data.reindex(data.index - (12 if freq == "M" else 4))
                data = 100 * (data / prior.to_numpy() - 1)
            # Retrospective-only lag assumption, never marked eligible.
            months = 3 if kind == "CLI" else (6 if freq == "Q" else 4)
            av = (data.index.asfreq("M") + months + 1).start_time
            pieces.append(panel(kind, country, data, av, url,
                                f"OECD revised +{months}m", "revised", freq))
    return pd.concat(pieces, ignore_index=True)


def fed_ip():
    """Compound twelve initial MoM prints, using the G.17 same-release denominators."""
    table = {}
    for line in (CACHE / "govrevdata").read_text().splitlines():
        item = line[:25].strip().strip('"').lower()
        if item in ("init.b50001.s", "rev1.b50001.s"):
            year = int(line[25:29])
            for m in range(12):
                val = line[29 + 10*m:39 + 10*m].strip().lower()
                if val not in ("na", ""):
                    table.setdefault(item.split(".")[0], {})[
                        pd.Period(year=year, month=m+1, freq="M")] = float(val)
    z = pd.DataFrame(table).sort_index()
    z = z.reindex(pd.period_range(z.index.min(), z.index.max(), freq="M"))
    growth = z.init / z.rev1.shift()
    data = (100 * (growth.rolling(12).apply(np.prod, raw=True) - 1)).dropna()
    days = re.findall(r"\d{1,2}-[A-Za-z]+-\d{4}", (CACHE / "g17dates").read_text())
    days = pd.to_datetime(days, format="%d-%B-%Y", errors="coerce").dropna().unique()
    days = days[(days <= CUT) & (days >= data.index.min().start_time)]
    by_date = pd.Series(days, index=days.to_period("M") - 1)
    # The two delayed releases after the shutdown are explicitly labelled.
    assert "in September after" in (CACHE / "g20251203").read_text()
    assert "both October and November" in (CACHE / "g20251223").read_text()
    extra = by_date[by_date.index.duplicated(keep=False)].sort_values()
    assert len(extra) == 2 and extra.iloc[0] == pd.Timestamp("2025-12-03")
    by_date = by_date.loc[~by_date.index.isin(extra.index)].copy()
    by_date[extra.index[0]-2] = extra.iloc[0]
    by_date[extra.index[0]-1] = extra.iloc[1]
    by_date[extra.index[0]] = extra.iloc[1]
    av = by_date.reindex(data.index)
    assert av.notna().all() and av.is_monotonic_increasing
    return panel("IP", "USA", data, av, G17 + "ipdisk/revh_sa.txt", "G17", "first")


def national():
    pieces = []
    for country, name in {"TWN": "taiwan", "SGP": "singapore",
                          "PHL": "philippines", "MEX": "mexico"}.items():
        target = "hist/" + name + ".json"
        obj = json.loads(subprocess.check_output(["git", "show", COUNTRIES + ":" + target],
                                                  cwd=ROOT))
        kind = "PMI" if country == "MEX" else "IP"
        obs = obj["pmi" if kind == "PMI" else "industrial_production"]
        assert obs["f"] == "monthly"
        assert kind == "PMI" or "% y/y" in obs["u"]
        data = pd.Series(dict(obs["p"])).sort_index()
        data.index = pd.PeriodIndex(data.index, freq="M")
        months = 1 if kind == "PMI" else 2
        pieces.append(panel(kind, country, data, (data.index + months + 1).start_time,
                            REPO + COUNTRIES + "/" + target,
                            f"Countries revised +{months}m", "revised"))

    vnm = json.loads((CACHE / "extracted_database.json").read_text())
    [v] = [item for group in vnm for item in group if isinstance(item, dict)
           and item["@INDICATOR"] == "AIP_ISIC4_IX" and item["@FREQ"] == "M"
           and item["@REF_AREA"] == "VN"]
    ix = pd.Series({pd.Period(obs["@TIME_PERIOD"], freq="M"): float(obs["@OBS_VALUE"])
                    for obs in v["Obs"]}).sort_index()
    growth = 100 * (ix / ix.reindex(ix.index - 12).to_numpy() - 1)
    pieces.append(panel("IP", "VNM", growth, (ix.index + 3).start_time,
                        GSO, "GSO revised +2m", "revised"))
    return pd.concat(pieces, ignore_index=True)


def merge_frames():
    from macro_surveys import surveys
    z = revisions()
    z = z.loc[z.series.ne("IP_USA")]
    first = pd.concat([z, fed_ip()], ignore_index=True)
    pieces = [first, national(), surveys(panel)]
    for symbol, g in long_history().groupby("series"):
        obs = first[first.series == symbol]
        if not obs.empty:
            # Latest-vintage prefixes and, for a discontinued vintage series,
            # tails are separate samples. Never patch holes between editions.
            mask = (g.date < obs.date.min()) & (g.available < obs.available.min())
            if symbol == "IP_IND":
                mask |= (g.date > obs.date.max()) & (g.available > obs.available.max())
            g = g.loc[mask]
        pieces.append(g)
    x = pd.concat(pieces, ignore_index=True).sort_values(["series", "date"])
    assert not x.duplicated(["series", "date"]).any()
    assert x.economy.isin(STUDY).all()
    assert x.notna().all().all()
    assert np.isfinite(x.value).all()
    assert (x.date <= x.available).all() and (x.available <= CUT).all()
    assert x.source.str.startswith("https://").all()
    for name, g in x.groupby("series"):
        if not g.available.is_monotonic_increasing:
            raise ValueError(f"Non-monotone availability {name}")
    return x


def segments(g):
    """Never smooth across a missing print or a revised-to-vintage boundary."""
    freq = g.freq.iloc[0]
    if g.series.iloc[0] == "IP_CHN":
        # Consistent release season through the sample. January or
        # February (often both) are absent in the Chinese archive.
        period = g.date.dt.year * 10 + g.date.dt.month
    else:
        period = g.date.dt.to_period(freq).astype("int64")
    return (g.vintage.ne(g.vintage.shift()) | period.diff().ne(1)).cumsum()


def turns(x):
    """Sequential Bry–Boschan variant. The next candidate cannot erase an earlier call."""
    rows, support = [], []
    for name, g in x.groupby("series"):
        if name == "IP_CHN":
            g = g.loc[g.date.dt.month >= 3]
        freq = g.freq.iloc[0]
        smooth, side, cycle = (3, 5, 15) if freq == "M" else (1, 2, 5)
        for segment, data in g.groupby(segments(g)):
            values = data.value.rolling(smooth).mean().round(10).to_numpy()
            period = data.date.dt.to_period(freq).astype("int64").to_numpy()
            first = smooth - 1 + side
            if len(data) >= first + side + 1:
                centers = data[["series", "date"]].iloc[first:-side].copy()
                leg = data.iloc[first+side:]
                centers["known"] = leg.available.to_numpy()
                centers["eligible"] = leg.eligible.to_numpy()
                support.append(centers)
            last_side, last_at, last_kind = None, None, {}
            for i in range(smooth - 1 + side, len(data) - side):
                v = values[i - side:i + side + 1]
                if v.argmax() == side and np.any(v[side+1:] < v[side]):
                    event = "peak"
                elif v.argmin() == side and np.any(v[side+1:] > v[side]):
                    event = "trough"
                else:
                    continue
                if (last_side == event or
                        (last_at is not None and i - last_at < side) or
                        (event in last_kind and period[i] - last_kind[event] < cycle)):
                    continue
                item = data.iloc[i]
                final = data.iloc[i + side]
                rows.append({
                    "economy": item.economy, "family": "macro", "instrument": name,
                    "event": event, "date": item.date, "known": final.available,
                    "source": item.source, "clock": final.clock, "eligible": final.eligible,
                    "freq": freq, "segment": int(segment),
                })
                last_side, last_at, last_kind[event] = event, i, period[i]
    return pd.DataFrame(rows), pd.concat(support, ignore_index=True)


def metadata(x, events):
    notes = {
        "IP_USA": "OECD revised prefix, then 12 compounded first-release G.17 monthly rates",
        "IP_CHN": "OECD volume. March to December only for cyclical dating",
        "IP_WLD": "OECD aggregate as published. Not world production",
        "CLI_WLD": "OECD total, discontinued. Not a G7 splice",
        "IP_HKG": "Hong Kong C&SD manufacturing, quarterly provisional issues or dated recaps",
        "IP_THA": "OIE manufacturing MPI, YoY table by monthly report. No dated first vintage",
        "IP_PHL": "PSA volume of production index, manufacturing only",
        "IP_SGP": "SingStat industrial production, manufacturing",
        "IP_TWN": "Taiwan official production index via Countries",
        "IP_MYS": "DOSM original issues, newspaper reports and dated recaps",
        "IP_VNM": "GSO industry, archived national SDMX via gso-macro-monitor",
        "PMI_CHN": "NBS manufacturing. Recaps available only on the later issue date",
        "PMI_USA": "ISM manufacturing. Historical mirror then archived release texts",
        "PMI_MEX": "INEGI and Banco de México IPM via Countries, short history",
        "PMI_TWN": "CIER releases and NDC calendars, open data 6100 revised prefix",
        "IP_IND": "OECD revised segments before and after the first-edition interval",
        "IP_EMU": "Membership varies. Both YoY legs have the same composition",
        "CLI_EMU": "Contemporaneous euro area membership. Discontinued",
    }
    meta = []
    for name, g in x.groupby("series"):
        symbol, country = name.split("_")
        n = g[g.eligible == 1]
        series_events = events[events.instrument.eq(name)]
        fmt = lambda d: "" if pd.isna(d) else d.date().isoformat()
        if name == "PMI_USA":
            source = BELL + "pmi-wayback.json"
        elif name == "PMI_CHN":
            source = "https://www.stats.gov.cn/english/PressRelease/"
        else:
            source = g.source.iloc[-1]
        clock = g.clock.str.replace(r"OECD [A-Z0-9]+ \d{4}-\d\d", "OECD edition end +1d",
                                    regex=True).drop_duplicates()
        meta.append(dict(
            series=name, economy=country, kind=symbol, transform="level", orientation=1,
            lag=" / ".join(clock), source=source,
            notes=notes.get(name, "OECD amplitude-adjusted CLI" if symbol == "CLI"
                            else "S&P Global final manufacturing, including dated recaps" if symbol == "PMI"
                            else "OECD industrial production, total excluding construction"),
            unit={"IP": "YoY %", "CLI": "index", "PMI": "diffusion index"}[symbol],
            freq=g.freq.iloc[0], n=len(g), first=fmt(g.date.min()), last=fmt(g.date.max()),
            last_available=fmt(g.available.max()), dated_n=len(n),
            dated_from=fmt(n.date.min()), dated_to=fmt(n.date.max()),
            segments=int(segments(g[g.date.dt.month >= 3] if name == "IP_CHN" else g).max()), n_turns=len(series_events),
            dated_turns=int(series_events.eligible.sum())))
    return pd.DataFrame(meta)


def build():
    from macro_surveys import committees
    download()
    x = merge_frames()
    x.to_csv(CACHE.parent / "macro.csv", index=False, float_format="%.12g")
    # Re-read the shared precision. Avoid hidden precision in candidate ties.
    x = pd.read_csv(CACHE.parent / "macro.csv", parse_dates=["date", "available"])
    extremes, support = turns(x)
    support.to_csv(CACHE.parent / "macro_support.csv", index=False)
    e = pd.concat([extremes, committees()], ignore_index=True)
    e = e.sort_values(["economy", "instrument", "date"]).reset_index(drop=True)
    assert e.notna().all().all() and e.source.str.startswith("https://").all()
    assert (e.known >= e.date).all() and (e.known <= CUT).all()
    assert not e.duplicated(["instrument", "date"]).any()
    m = metadata(x, e)
    m.to_csv(ROOT / "macro_map.csv", index=False)
    pd.DataFrame(receipts()).to_csv(ROOT / "macro_sources.csv", index=False)
    e.to_csv(ROOT / "events" / "macro.csv", index=False)
    return x, m, e


if __name__ == "__main__":
    obs, meta, event = build()
    print(meta.groupby("kind").agg({"series": "size", "n": "sum", "n_turns": "sum",
                                    "dated_turns": "sum"}))
    print(event.groupby(["economy", "eligible"]).size().unstack(fill_value=0))
