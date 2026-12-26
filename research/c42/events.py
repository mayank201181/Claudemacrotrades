"""Independent dates. No event flag is available to the classifier."""
from hashlib import sha256
import json
import re
import unicodedata
from urllib.parse import urlsplit

import pandas as pd

from capture import CACHE, C24, C33, LINKS, NY, OUT, prior
from name_day import NAMES

# Dates as printed in the daily newspaper timeline, IFDP 1222, p.39, from 2000.
GPR = """2001-09-12 2001-10-08 2002-09-25 2003-03-19 2004-03-23 2004-08-03
2005-07-08 2006-08-11 2007-05-01 2008-08-12 2009-12-29 2011-05-03 2013-08-28
2014-03-04 2014-09-02 2015-11-17 2016-07-16 2016-07-07 2017-08-10""".split()
# Fed archived announcements about provision of dollar liquidity, including extensions.
SWAPS = """2007-12-12 2008-09-18 2008-09-24 2008-10-29 2009-02-03 2009-06-25
2010-05-09 2010-12-21 2011-06-29 2011-11-30 2012-12-13 2013-10-31""".split()
BANKS = ("fed", "ecb", "boe", "boj", "rba")
CALENDAR = {**dict.fromkeys(BANKS, "central_bank"), "us_cpi": "inflation",
            "payrolls": "growth", "opec": "energy_supply"}
CROSSWALK = {1: "energy_supply", 2: "energy_supply", 3: "inflation", 4: "growth",
             5: "central_bank", 6: "central_bank", 7: "term_premium", 8: "ai_chips",
             9: "china", 10: "china", 11: "china"}
EXTRA = ("french_budget", "chip_limits", "fed_swaps", "geopolitics")
REPO = "https://github.com/mayank201181/Claudemacrotrades/blob/"


def body(key):
    url = LINKS[key]
    path = CACHE/"md/source/raw"/urlsplit(url).hostname/sha256(url.encode()).hexdigest()
    data = path.read_bytes()
    if sha256(data).hexdigest() != json.loads(path.with_suffix(".json").read_text())["sha256"]:
        raise ValueError(key)
    return data


def convert(day, hhmm, zone):
    return pd.Timestamp(f"{day} {hhmm}", tz=zone).tz_convert("UTC")


def news_kind(kind, headline):
    if kind in (9, 10) and re.search(r"\b(chip\w*|semiconductor\w*|nvidia|huawei|zte)\b", headline, re.I):
        return "ai_chips", "chip_limits"
    if kind == 12:
        # Generic FX intervention does not identify a dollar funding shock.
        if re.search(r"swap|foreign currency (loans?|supply|debt)|dollar (funding|loans?|liquidity)", headline, re.I):
            return "dollar_funding", "asia_liquidity"
        return "", "other_fx"
    return CROSSWALK[kind], "c33_" + str(kind)


def french_budget(row):
    title = unicodedata.normalize("NFKD", row["t"].lower()).encode("ascii", "ignore").decode()
    return row["uid"] == "VTANR5L17V519" or (
        row["k"] in {"partie", "ensemble"} and "projet de loi de finances" in title)


def build(spx_closes, days):
    """Align to the first eligible US cash close, with documented upper bounds."""
    rows = []

    def add(stamp, label, subtype, source, key, url, precision, status="eligible"):
        j = spx_closes.searchsorted(stamp, side="right")
        if not label:
            status = "no corresponding name"
        if j >= len(days):
            status = "after cutoff"
        rows.append(dict(public_bound_utc=stamp.isoformat(), session=days[j].strftime("%Y-%m-%d")
                         if j < len(days) else "", name=label, subset=subtype, source=source,
                         key=key, link=url, clock=precision, status=status))

    for x in prior(C33, "research/c33/events.csv").itertuples():
        name, sub = news_kind(x.kind, x.description)
        add(convert(x.date, x.time_utc, "UTC"), name, sub, "C33", f"{x.kind:02d}-{x.date}",
            x.source, x.precision, "retrospective" if x.precision == "retrospective" else "eligible")
    schedule = "research/c24/schedule_archive.csv"
    for i, x in prior(C24, schedule).iterrows():
        if x.event in CALENDAR:
            add(convert(x.date, x.time, x.zone), CALENDAR[x.event], x.event, "C24",
                x.source, REPO+C24+"/"+schedule+f"#L{i+2}", "archived calendar")
    for term in ("XIV", "XV", "XVI", "XVII"):
        for row in json.loads(body(term)):
            if french_budget(row):
                add(convert(row["d"], "23:59", "Europe/Paris"), "term_premium", "french_budget",
                    "Assembly", row["uid"], LINKS[term], "Paris end of day")
    for d in SWAPS:
        add(convert(d, "23:59", NY), "dollar_funding", "fed_swaps", "Fed",
            d, LINKS["swap history"], "NY end of day")
    for k, t in zip(("20200315c", "20200319b", "20200320a", "20230319a"),
                    ("17:00", "09:00", "10:00", "17:00")):
        add(convert(k[:8], t, NY), "dollar_funding", "fed_swaps", "Fed", k, LINKS[k], "release")
    for d in GPR:
        add(convert(d, "09:30", NY), "risk_aversion", "geopolitics", "IFDP",
            d, LINKS["GPR"], "newspaper date")
    # The later three dates from FEDS Notes 2 June 2026, Figure 1.
    for d in ("2020-01-07", "2022-02-24", "2025-04-02"):
        add(convert(d, "23:59", NY), "risk_aversion", "geopolitics", "FEDS",
            d, LINKS["Fed events"], "NY end of day")
    frame = pd.DataFrame(rows).sort_values(["public_bound_utc", "source", "key"])
    frame.to_csv(OUT/"events.csv", index=False)
    return frame


def targets(frame, days):
    """Collapse to sets. A date with two matching stories never counts twice."""
    good = frame[frame.status.eq("eligible")].copy()
    good["session"] = pd.to_datetime(good.session)
    groups = {"calendar": good}
    for name in NAMES:
        groups[name] = good[good.name.eq(name)]
        groups["C33_"+name] = good[good.name.eq(name) & good.source.eq("C33")]
    for sub in (*CALENDAR, *EXTRA):
        groups[sub] = good[good.subset.eq(sub)]
    grouped = {k: g.groupby("session").name.agg(frozenset).to_dict() for k, g in groups.items()}
    return {k: [v.get(d, frozenset()) for d in days] for k, v in grouped.items()}
