"""Monthly state analogs for the public weekly atlas.

This refresh uses revised data and calendar lags, never a real-time backtest.
Missing observations stay missing. If a publisher fails, the reduced panel
names the omitted inputs and excludes them at every date. The current month
may use completed daily closes, never unfinished monthly observations.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import logging
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
import requests


FED = "https://www.federalreserve.gov/"
CLI = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/"
URLS = {
    "country": "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/countries-data/hist/united_states.json",
    "shiller": "https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv",
    "H15": FED+"datadownload/Output.aspx?rel=H15&filetype=zip",
    "z1": FED+"releases/z1/current/z1_csv_files.zip",
    "fed": FED+"monetarypolicy/openmarket.htm",
    "fed_archive": FED+"monetarypolicy/openmarket_archive.htm",
    "US_CLI": CLI+"USA+OECD.M.LI_AA...?format=csvfile&startPeriod=1998-01",
    "G7_CLI": CLI+"G7.M.LI_AA...?format=csvfile&startPeriod=1995-01",
}
BROAD = (("IP", "US CLI", "G7 CLI"), ("CPI", "ΔCPI"), ("Jobless",), ("Fed", "ΔFed"),
         ("TIPS", "2s10s"), ("CP",), ("Deficit",), ("CAPE", "EPS"), ("DXY", "Oil"))
LONG = (("CPI", "ΔCPI"), ("Real yield",), ("CAPE", "EPS"))
PRE, POST, SPACING, COUNT = 12, 6, 12, 5
MARKETS = ("SPX", "NDX", "US10Y", "US2Y", "US2Y10Y", "DXY", "WTI", "BRENT", "GOLD",
           "VIX", "NKY", "HSI", "SHCOMP", "XOP", "DJI", "SOX", "SX5E", "DAX", "KOSPI",
           "TAIEX", "ASX200", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCNH", "USDKRW",
           "USDCAD", "EURGBP", "AUDJPY", "JP10Y", "UK10Y", "COPPER")
UNITS = {"US10Y": "bp", "US2Y": "bp", "US2Y10Y": "bp", "JP10Y": "bp", "UK10Y": "bp", "VIX": "vol points",
         "CAPE": "turns", "Long yield": "bp"}
LOG = logging.getLogger(__name__)
FED_DAY = pd.offsets.CustomBusinessDay(calendar=USFederalHolidayCalendar())
DAILY_MARKETS = {"2s10s": "US2Y10Y", "DXY": "DXY", "Oil": "WTI"}


def _get(name, root, offline, blocked):
    url, file = URLS[name], root/name
    host = urlsplit(url).hostname
    meta = file.with_suffix(".json")
    if offline:
        body, rec = file.read_bytes(), json.loads(meta.read_bytes())
        if rec["url"] != url or rec["sha256"] != sha256(body).hexdigest():
            raise ValueError("Macro cache mismatch")
        return body
    if host in blocked:
        raise RuntimeError("Source unavailable")
    response = requests.get(url, timeout=40, allow_redirects=False)
    if response.status_code != 200:
        if response.status_code in (401, 403, 429, 451, 503):
            blocked.add(host)
        raise RuntimeError(f"HTTP {response.status_code}")
    body = response.content
    root.mkdir(parents=True, exist_ok=True)
    file.write_bytes(body)
    meta.write_text(json.dumps(dict(url=url, sha256=sha256(body).hexdigest())))
    return body


def _monthly(s):
    if s.index.has_duplicates or s.index.hasnans or s.empty:
        raise ValueError("Invalid monthly observations")
    return s.sort_index().reindex(pd.period_range(s.index.min(), s.index.max(), freq="M"))


def _country(blob):
    obj = json.loads(blob)
    fields = {"industrial_production": "IP", "cpi_yoy": "CPI", "unemployment": "Jobless",
              "monthly_fiscal": "Balance"}
    out = {}
    for key, label in fields.items():
        if key not in obj:
            continue
        row = obj[key]
        unit = "USD millions" if label == "Balance" else "%"
        if row["f"].lower() != "monthly" or not row["u"].startswith(unit):
            raise ValueError("Unexpected Countries units")
        dates, values = zip(*row["p"])
        out[label] = _monthly(pd.Series(values, index=pd.PeriodIndex(dates, freq="M"), dtype=float))
    return out


def _gdp(blob):
    # Z.1 total economy. These are flows in millions of USD, not annual rates.
    code = "FU086902005.Q"
    with ZipFile(BytesIO(blob)) as z:
        desc = next(x for x in z.read("data_dictionary/S1_1_i_q.txt").decode("latin1").splitlines()
                    if x.startswith(code+"\t"))
        if "Gross domestic product (GDP)" not in desc or "Millions of dollars; transactions, not seasonally adjusted" not in desc:
            raise ValueError("GDP definition changed")
        g = pd.read_csv(z.open("csv/S1_1_i_q.csv"), index_col="date", na_values=["ND"])[code]
    g.index = pd.PeriodIndex(g.index.str.replace(":", ""), freq="Q")
    # Three months after quarter-end. Each quarter applies to three successive
    # states. An absent quarter invalidates all four trailing sums it touches.
    total = g.reindex(pd.period_range(g.index.min(), g.index.max(), freq="Q")).rolling(4).sum()
    total.index = total.index.asfreq("M", "end")
    return pd.concat([total.shift(i, freq="M") for i in (3, 4, 5)]).sort_index()


def _cli(blob, area):
    t = pd.read_csv(BytesIO(blob), dtype={"EDITION": str})
    t = t[(t.REF_AREA == area) & (t.ACTIVITY == "_T")]
    if (t.empty or not (t.MEASURE.eq("LI_AA") & t.UNIT_MEASURE.eq("IX") & t.FREQ.eq("M")).all()
            or t.duplicated(["EDITION", "TIME_PERIOD"]).any()):
        raise ValueError("Unexpected OECD CLI")
    # Each edition supplies its own comparison base. Use its latest reported
    # month only, starting the next calendar month. No vintage carried.
    table = t.pivot(index="EDITION", columns="TIME_PERIOD", values="OBS_VALUE")
    table.index = pd.to_datetime(table.index, format="%Y%m").to_period("M")
    table.columns = pd.PeriodIndex(table.columns, freq="M")
    out = {}
    for issue, row in table.iterrows():
        month = row.last_valid_index()
        if month is None or not 1 <= issue.ordinal-month.ordinal <= 3:
            continue
        v = row.reindex(pd.period_range(end=month, periods=4, freq="M"))
        if v.notna().all():
            out[issue+1] = round(v.iloc[-1]-v.iloc[0], 10)
    return pd.Series(out, dtype=float)


def _fed(latest, archive):
    rows = []
    for html in (latest, archive):
        start = len(rows)
        text = html.decode("utf-8-sig")
        for year, block in re.findall(r"<h4>\s*(\d{4})\s*</h4>.*?<tbody>(.*?)</tbody>", text, re.S):
            for tr in re.findall(r"<tr.*?>(.*?)</tr>", block, re.S):
                day, up, down, band = (re.sub("<[^>]*>", "", c).strip()
                                      for c in re.findall(r"<td.*?>(.*?)</td>", tr, re.S))
                stamp = pd.to_datetime(year+" "+re.match(r"\w+ \d+", day)[0], format="%Y %B %d")
                rows.append((stamp, float(re.findall(r"\d+(?:\.\d+)?", band)[-1]), 1 if re.search(r"[1-9]", up) else -1))
        if len(rows) == start:
            raise ValueError("Fed changes missing")
    f = pd.DataFrame(rows, columns=["date", "rate", "sign"]).set_index("date").sort_index()
    if (len(f) < 2 or not f.index.is_unique
            or not np.array_equal(np.sign(f.rate.diff().iloc[1:]), f.sign.iloc[1:])):
        raise ValueError("Fed target changes inconsistent")
    return f.rate


def _h15(blob):
    codes = {"RIFLGFCY10_XII_N.B": "TIPS", "RIFSPPFAAD90_N.B": "Paper", "RIFSGFSM03_N.B": "Bill",
             "RIFLGFCY10_N.B": "DGS10", "RIFLGFCY20_N.B": "DGS20"}
    found = {}
    with ZipFile(BytesIO(blob)) as z, z.open("H15_data.xml") as stream:
        for _, node in ET.iterparse(stream):
            if not node.tag.endswith("}Series"):
                continue
            key = codes.get(node.get("SERIES_NAME"))
            if key:
                if (key in found or node.get("FREQ") != "9" or node.get("UNIT_MULT") != "1"
                        or node.get("UNIT") not in ("Percent", "Percent:_Per_Year")):
                    raise ValueError("Unexpected H.15 units")
                dates, values = zip(*[(v.get("TIME_PERIOD"), float(v.get("OBS_VALUE")))
                                      for v in node.findall("{*}Obs") if v.get("OBS_STATUS") == "A"])
                found[key] = pd.Series(values, index=pd.to_datetime(dates)).sort_index()
            node.clear()
    if any(not v.index.is_unique for v in found.values()):
        raise ValueError("Repeated H.15 dates")
    data = {k: (v*100).round(8) for k, v in found.items() if k.startswith("DGS")}
    if "TIPS" in found:
        data["TIPS"] = found["TIPS"]
    if {"Paper", "Bill"} <= found.keys():
        data["CP"] = ((found["Paper"]-found["Bill"])*100).dropna().round(8)
    return data


def _shiller(blob):
    data = pd.read_csv(BytesIO(blob), parse_dates=["Date"], index_col="Date")
    data.index = data.index.to_period("M")
    # Last priced row may be a provisional price even after a calendar rollover.
    edge = data.SP500.where(data.SP500 > 0).last_valid_index()
    if edge is None or not data.index.is_monotonic_increasing:
        raise ValueError("Shiller month order")
    return _monthly(data.loc[data.index < edge, ["SP500", "Long Interest Rate", "Consumer Price Index", "Earnings", "PE10"]])


@lru_cache(maxsize=2)
def _sources(cache, as_of, offline):
    """One capture per refresh, including failures and refusals."""
    root = Path(cache)/"macro"
    blocked, data = set(), {}
    for name, parser, keys in (
        ("country", _country, ("country",)), ("shiller", _shiller, ("shiller",)),
        ("H15", _h15, ("H15",)), ("GDP", _gdp, ("z1",)), ("Fed", _fed, ("fed", "fed_archive")),
        ("US CLI", lambda b: _cli(b, "USA"), ("US_CLI",)), ("G7 CLI", lambda b: _cli(b, "G7"), ("G7_CLI",)),
    ):
        try:
            data[name] = parser(*(_get(k, root, offline, blocked) for k in keys))
        except (OSError, RuntimeError, ValueError, KeyError, IndexError, TypeError, AttributeError, StopIteration, BadZipFile, ET.ParseError) as exc:
            LOG.warning("Macro input %s unavailable (%s)", name, type(exc).__name__)
    return data


def _day(now):
    return pd.to_datetime(now, utc=True).tz_localize(None).normalize()


def daily_limits(now):
    """Latest eligible daily state observations, even when replaying a newer cache."""
    from . import markets, rates
    at = pd.to_datetime(now, utc=True)
    # H.15 posts at 16:15 ET on Board business days. Allow observations
    # through the prior Treasury session only. A delayed print stays missing.
    local = at.tz_convert("America/New_York").tz_localize(None)
    release = FED_DAY.rollback((local-pd.Timedelta(hours=16, minutes=15)).normalize())
    last = pd.Timestamp(rates.expected("US", release.tz_localize("America/New_York")))
    return {"TIPS": last, "CP": last, "2s10s": pd.Timestamp(rates._published("US", at)),
            "DXY": pd.Timestamp(markets.expected("DXY", at)), "Oil": pd.Timestamp(markets.expected("WTI", at))}


def paper_bill(now, cache, *, offline=False):
    """H.15 CP less bill, in bp, matched observation dates. No publication lag or fill."""
    src = _sources(Path(cache), pd.Timestamp(now), offline)
    return src.get("H15", {}).get("CP", pd.Series(dtype=float, index=pd.DatetimeIndex([]))).loc[:_day(now)].copy()


def treasury(now, cache, *, offline=False):
    """H.15 DGS10 and DGS20 in bp on original observation dates only."""
    src = _sources(Path(cache), pd.Timestamp(now), offline)
    return {k: s.loc[:_day(now)].copy() for k, s in src.get("H15", {}).items() if k.startswith("DGS")}


def _market(series, day, minimum=10):
    daily = series.loc[series.index <= day].dropna().sort_index()
    if daily.empty or not daily.index.is_unique:
        return pd.DataFrame(columns=["v", "date"], index=pd.PeriodIndex([], freq="M"))
    group = daily.groupby(daily.index.to_period("M"))
    index = group.size().index
    dates = daily.index.to_series().groupby(daily.index.to_period("M")).last()
    final = index.to_timestamp("M")
    good = ((group.size() >= minimum) | (final >= day)) & ((final.where(final < day, day)-dates).dt.days <= 7)
    return pd.DataFrame({"v": group.last(), "date": dates})[good]


def _features(series, src, day):
    """Apply exact observation-month lags. Daily features alone use the live month."""
    today = day.to_period("M")
    prices = {k: _market(series[k], day) for k in MARKETS if k in series}
    # A state may be dated today while its market input ended yesterday.
    # Preserve the source dates for all three possible reference months.
    observed = {}
    def remember(field, tape):
        observed[field] = {str(m): stamp.date().isoformat()
                           for m, stamp in tape.loc[today-2:today, "date"].items()}

    country = src.get("country", {})
    x = {k: v.shift(2 if k == "IP" else 1, freq="M") for k, v in country.items() if k != "Balance"}
    if "Balance" in country and "GDP" in src:
        deficit = -100*country["Balance"].rolling(12).sum().shift(1, freq="M")
        x["Deficit"] = deficit/src["GDP"].where(src["GDP"] > 0)
    for key in ("US CLI", "G7 CLI"):
        if key in src:
            x[key] = src[key]
    if "Fed" in src:
        # Meeting events set a constant target until the next change.
        rate = src["Fed"]
        months = pd.period_range(rate.index.min(), day, freq="M")
        ends = months.to_timestamp("M")
        t = ends.where(ends <= day, day)
        def policy(dates):
            j = rate.index.searchsorted(dates, side="right")-1
            return pd.Series(np.where(j >= 0, rate.to_numpy()[j], np.nan), index=months)
        x["Fed"] = policy(t)
        x["ΔFed"] = x["Fed"].diff(6)
        x["ΔFed"].iat[-1] = x["Fed"].iat[-1]-policy(t-pd.DateOffset(months=6)).iat[-1]
    for key, tape in src.get("H15", {}).items():
        if key in ("CP", "TIPS"):
            monthly = _market(tape, day, 5 if key == "CP" else 10)
            remember(key, monthly)
            x[key] = monthly.v
    if "US2Y10Y" in prices:
        x["2s10s"] = prices["US2Y10Y"].v.round(9)
        remember("2s10s", prices["US2Y10Y"])
    for name, code in (("DXY", "DXY"), ("Oil", "WTI")):
        if code in prices:
            m = prices[code]
            remember(name, m)
            base = m.v.shift(6, freq="M")
            if today in m.index:
                anchor = m.at[today, "date"]-pd.DateOffset(months=6)
                old = series[code].sort_index().loc[anchor-pd.Timedelta(days=7):anchor].dropna()
                base.at[today] = old.iloc[-1] if len(old) else np.nan
            x[name] = 100*(m.v-base)/base.abs()
    if "shiller" in src:
        sh = src["shiller"].loc[:today-1]
        cpi = sh["Consumer Price Index"]
        old = (100*cpi.pct_change(12, fill_method=None)).shift(1, freq="M")
        if "CPI" in x:
            old = pd.concat([old[old.index < x["CPI"].index.min()], x["CPI"]])
        x["CPI"] = old
        x["CAPE"] = sh.PE10.shift(1, freq="M")
        x["EPS"] = (100*sh.Earnings.pct_change(12, fill_method=None)).shift(3, freq="M")
        x["Real yield"] = sh["Long Interest Rate"].shift(1, freq="M")-old
        for key, values in {"US equity average": sh.SP500, "Long yield": sh["Long Interest Rate"]*100,
                            "CAPE": sh.PE10}.items():
            prices[key] = pd.DataFrame({"v": values, "date": sh.index.to_timestamp("M")}).dropna()
    if "CPI" in x:
        x["ΔCPI"] = x["CPI"]-x["CPI"].shift(6, freq="M")
        if "CPI" in country:
            join = country["CPI"].index.min()+1
            x["ΔCPI"].loc[join:join+5] = np.nan  # no cross-source difference
    frame = pd.DataFrame(x).sort_index().loc[:today].replace([np.inf, -np.inf], np.nan)
    frame.attrs["only_shiller_cpi"] = "CPI" not in country
    frame.attrs["daily_observations"] = observed
    return frame, prices


def _squared(pool, query, rank):
    width = (pool.quantile(.75)-pool.quantile(.25))/1.349
    width = width.where(width > 1e-12, pool.std(ddof=0))
    if (width <= 0).any() or width.isna().any():
        return None
    z = (pool-query)/width
    if rank:
        for col in pool:
            values = np.sort(pool[col])
            def mid(a):
                return (values.searchsorted(a, "left")+values.searchsorted(a, "right"))/(2*len(values))
            z[col] = mid(pool[col])-mid(query[col])
    return z.pow(2)


def _distance(squared, blocks):
    w = pd.Series({c: 1/(len(blocks)*len(block)) for block in blocks for c in block})
    return np.sqrt((squared[w.index]*w).sum(axis=1, skipna=False))


def _select(distance):
    """No market follow-through enters ranking. Stable ties go to the earlier date."""
    chosen = []
    for month, d in distance.sort_values(kind="stable").items():
        if all(abs(month.ordinal-old.ordinal) >= SPACING for old, _ in chosen):
            chosen.append((month, float(d)))
            if len(chosen) == COUNT:
                break
    return chosen


def _nearest(pool, query, blocks, rank=False):
    squared = _squared(pool, query, rank)
    return _select(_distance(squared, blocks)) if squared is not None else []


def _diagnostics(pool, query, blocks, rank, picked):
    """Hold months, field scales, ties and spacing fixed across block omissions."""
    sq = _squared(pool, query, rank)
    dates = [m for m,_ in picked]
    order = _distance(sq, blocks).rank(method="first").astype(int)
    matches = []
    for m,d in picked:
        parts = [float(sq.loc[m,list(b)].mean())/len(blocks) for b in blocks]
        matches.append(dict(month=str(m), rank=int(order[m]), distance2=d*d, parts=parts))
    omissions = []
    for i in range(len(blocks)):
        dist = _distance(sq, blocks[:i]+blocks[i+1:])
        after = dist.rank(method="first").astype(int)
        revised = [m for m,d in _select(dist)]
        retained = [m for m in dates if m in revised]
        # An endpoint can fall out on spacing alone. Show the unconditional
        # pool-rank movement as well as any reorder within the retained list.
        def biggest(months, old, new):
            if not months:
                return None
            m = max(months, key=lambda t: abs(new(t)-old(t)))
            return dict(month=str(m), before=int(old(m)), after=int(new(m)))
        omissions.append(dict(months=list(map(str,revised)), retained=len(retained),
                              pool_shift=biggest(dates,order.get,after.get),
                              list_shift=biggest(retained,lambda m: dates.index(m)+1,lambda m: revised.index(m)+1)))
    return dict(anchor=str(query.name),pool=len(pool),first=str(pool.index[0]),last=str(pool.index[-1]),
                fields=blocks,matches=matches,omissions=omissions)


def _line(table, target, unit, label, note, historical=False, gaps=False):
    idx = pd.period_range(target-PRE, target+(POST if historical else 0), freq="M")
    span = table.reindex(idx)
    values = span.v.to_numpy(dtype=float)
    if not np.isfinite(values[[0, PRE, -1]]).all() or (not gaps and not np.isfinite(values).all()):
        return None
    moves = values-values[PRE]
    if unit == "%":
        if not values[PRE]:
            return None
        moves *= 100/abs(values[PRE])
    start, end, through = (span.date.iloc[i].date().isoformat() for i in (0, PRE, -1))
    return dict(label=label, start=start, end=end, through=through, zero=PRE, note=note,
                dates=[d.date().isoformat() if pd.notna(d) else None for d in span.date],
                x=list(range(-PRE, len(span)-PRE)),
                y=[round(float(a), 5) if np.isfinite(a) else None for a in moves])


def _panel(x, prices, day, design, rank=False, *, due=None):
    target = day.to_period("M")
    label = "Long" if design == LONG else ("Percentiles" if rank else "Broad")
    # Keep the same coordinates across the entire search. If the live row
    # is incomplete, prefer a dated, complete earlier state to dropping fields.
    available = x.loc[target-2:target].dropna(axis=1, how="all").columns
    blocks = [[f for f in g if f in available] for g in design]
    blocks = [b for b in blocks if b]
    if len(blocks) < (3 if design == LONG else 5):
        return []
    fields = [f for g in blocks for f in g]
    excluded = [f for g in design for f in g if f not in fields]
    complete = x.loc[:target,fields].dropna()
    if complete.empty or complete.index[-1] < target-2:
        return []
    anchor = complete.index[-1]
    pool = complete[complete.index < anchor-1-PRE-POST]
    if len(pool) < 60:
        return []
    picked = _nearest(pool, complete.iloc[-1], blocks, rank)
    if not picked:
        return []
    detail = _diagnostics(pool,complete.iloc[-1],blocks,rank,picked)
    detail.update(as_of=min(day,anchor.to_timestamp("M")).date().isoformat(),excluded=excluded,
                  absent=[list(g) for g in design if not set(g).intersection(fields)],
                  observed={f:x.attrs.get("daily_observations",{}).get(f,{}).get(str(anchor))
                            for f in fields if f in DAILY_MARKETS or f in ("TIPS","CP")})
    method = "midrank" if rank else "IQR/1.349"
    subtitle = (f"{anchor} · {len(fields)} fields · {len(pool)} complete months from {pool.index[0]}. "
                f"Equal-block RMS, {method}. Matches ≥12 months apart.")
    if excluded:
        subtitle += " Excludes "+", ".join(excluded)+"."
    if anchor != target:
        subtitle += f" State stale by {(day-anchor.to_timestamp('M')).days} days at build."
    else:
        subtitle += " Partial market month."
    source = ("Shiller and Countries. Earlier CPI from Shiller." if design == LONG else
              "Countries, Fed H.15, Z.1, FOMC, OECD, Shiller.")
    source += " Revised data with assumed lags."
    if x.attrs.get("only_shiller_cpi") and "CPI" in fields:
        source = source.replace("Shiller and Countries. Earlier CPI from Shiller.", "Shiller.")
        source += " Shiller CPI throughout."
    out = []

    def add(key, name, table, unit, current, note, gaps=False, observation=None):
        live = _line(table, current, unit, "Reference", note, gaps=gaps)
        if not live:
            return
        if observation:
            live["observation"] = observation
        lines = [live]
        for n, (m, d) in enumerate(picked, start=1):
            if m+POST >= current-PRE:
                continue
            earlier = _line(table, m, unit, f"#{n} · {m}", f"Distance {d:.3f}", True, gaps)
            if earlier:
                lines.append(earlier)
        if len(lines) > 1:
            out.append(dict(id=f"macro-{label.lower()}-{key}", title=f"{label} · {name}",
                            subtitle=subtitle, unit=unit, clock="Months from match", source=source,
                            lines=lines))

    for key, tape in prices.items():
        if tape.empty:
            continue
        current = min(anchor, tape.index[-1])
        if current < anchor-1 or current not in tape.index:
            continue
        monthly = key in ("US equity average", "Long yield", "CAPE")
        note = "Shiller reference month" if monthly else "Last traded close in each month"
        if due and key in due:
            age = (due[key]-tape.at[current, "date"]).days
            if age > 0:
                note += f" · stale by {age} days vs last completed close"
        add(key.replace(" ", "-"), key, tape, UNITS.get(key, "%"), current, note)

    if not rank:
        # Differences in each input show what actually matched, including
        # unchanged levels and missing readings. Dates refer to the state.
        names = {"US CLI": "US CLI change, 3m", "G7 CLI": "G7 CLI change, 3m",
                 "IP": "Output YoY", "CPI": "CPI YoY", "ΔCPI": "CPI YoY change, 6m",
                 "Fed": "Fed upper target", "ΔFed": "Fed change, 6m", "Deficit": "Deficit / GDP",
                 "TIPS": "US 10Y TIPS", "CP": "AA financial CP less bill", "Jobless": "Unemployment",
                 "Oil": "WTI, 6m", "DXY": "DXY, 6m", "EPS": "Earnings YoY", "Real yield": "Long yield less CPI"}
        units = {"2s10s": "bp", "CP": "bp", "CAPE": "turns", "G7 CLI": "points", "US CLI": "points"}
        dates = x.index.to_timestamp("M")
        for field in fields:
            tape = pd.DataFrame({"v": x[field], "date": dates.where(dates < day, day)})
            note = {"IP": "Two-month lag", "CPI": "One-month lag", "Jobless": "One-month lag",
                    "ΔCPI": "Six-month change in annual inflation, one-month lag",
                    "CAPE": "One-month lag", "EPS": "Three-month lag. Historical Shiller interpolations",
                    "G7 CLI": "Prior monthly edition", "US CLI": "Prior monthly edition"}.get(field, "Change from match")
            if field == "Deficit":
                note = "12-month Treasury deficit / four-quarter NSA nominal GDP, lagged one and three months"
            key = field.replace("Δ", "delta-").replace(" ", "-")
            name = "CAPE, lagged" if field == "CAPE" else names.get(field, field)
            observed = x.attrs.get("daily_observations", {}).get(field, {}).get(str(anchor))
            add("input-"+key, name, tape, units.get(field, "pp"), anchor, note, True, observation=observed)
    # The selector filters this file by panel before choosing a market.
    # One copy per design covers all its overlays, including incomplete ones.
    if out:
        out[0]["state_blocks"] = detail
    return out


def pages(series: dict[str, pd.Series], now: pd.Timestamp, cache: Path, *, offline=False) -> list[dict]:
    """Return dated market and input overlays. Cache is outside the checkout."""
    src = _sources(Path(cache), pd.Timestamp(now), offline)
    day = _day(now)
    limits = daily_limits(now)
    # Do not mutate the capture shared by other panels or advance the state
    # with same-day data that had yet to close or be released at the cutoff.
    src = {**src, "H15": {k: s[s.index <= limits[k]] for k, s in src.get("H15", {}).items() if k in limits}}
    series = dict(series)
    for field, symbol in DAILY_MARKETS.items():
        if symbol in series:
            tape = series[symbol]
            series[symbol] = tape[tape.index <= limits[field]]
    x, prices = _features(series, src, day)
    if x.empty:
        return []
    # Use the same previous-close clock as the daily panels, including DST.
    from . import fx, markets, rates
    at = pd.to_datetime(now, utc=True)
    due = {}
    for k in prices:
        if k in markets.MARKETS:
            due[k] = pd.Timestamp(markets.expected(k, at))
        elif k in fx.PAIRS:
            due[k] = pd.Timestamp(fx.expected_dates(at))
        elif UNITS.get(k) == "bp" and k != "Long yield":
            due[k] = pd.Timestamp(rates.expected(k, at))
    return (_panel(x, prices, day, BROAD, due=due) + _panel(x, prices, day, BROAD, True, due=due)
            + _panel(x, prices, day, LONG, due=due))
