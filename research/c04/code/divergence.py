"""Historical episodes of US equity weakness with resilient sterling and euro.

The overnight sample uses real intraday futures and spot hours, independently
of the close-to-close comparison. No daily vendor FX candles are accepted.

Clocks require 15 consecutive hourly candles from 18:00 through 08:00 NY
or seven from 09:00 through 15:00. The closing mark is one hour later.
At quarterly rolls (10th-26th inclusive), a window-level discrepancy of
more than 0.45 percentage point versus the synchronized USA500 CFD prompts
replacement of *all* ES hours by one direct delivery contract if available.
The CFD never substitutes for ES. Missing comparisons also trigger review.
Remove a subsequent ES return if it spans an unverified roll window or a
change of more than 0.45% in the ratio ES / CFD at matched end times in that
date range. These are diagnostic guards, not exchange roll calendars.
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlencode, quote
from hashlib import sha256
import gzip
import json

import numpy as np
import pandas as pd

from hybrid import market_sources, transport, duka_guard
from technicals import feeds

NY = "America/New_York"
FX = ("GBPUSD", "EURUSD")
HORIZONS = (1, 5, 10, 20, 60)
TICKER = "ES=F"
CFD = "USA500.IDX/USD"


def _request(folder, name, url, fetch, headers=None):
    folder.mkdir(parents=True, exist_ok=True)
    body = folder / (name + ".gz")
    receipt = folder / (name + ".json")
    if fetch and not receipt.exists():
        data = transport.get_bytes(url, headers=headers, timeout=45)
        body.write_bytes(gzip.compress(data, mtime=0))
        receipt.write_text(json.dumps(dict(url=url, sha256=sha256(data).hexdigest(),
                                      retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat()),
                                      indent=2, sort_keys=True) + "\n")
    data = gzip.decompress(body.read_bytes())
    rec = json.loads(receipt.read_text())
    if rec["url"] != url or sha256(data).hexdigest() != rec["sha256"]:
        raise ValueError("Divergence receipt mismatch for " + name)
    return data


def _cfd(raw, cutoff, fetch):
    cut = int(cutoff.floor("h").timestamp()) - 3600
    rows = []
    for _ in range(40):
        q = dict(path="chart/json3", instrument=CFD, offer_side="BID", interval="1HOUR",
                 time_direction="P", last_update=cut * 1000, limit=30000,
                 splits="true", stocks="true", jsonp="a45")
        url = feeds.source_bars.DUKA + urlencode(q)
        body = _request(raw, f"usa500_{cut}", url, fetch,
                        {"Referer": "https://freeserv.dukascopy.com/"}).strip()
        if not (body.startswith(b"a45(") and body.endswith(b");")):
            raise ValueError("Unverified USA500 CFD source")
        batch = json.loads(body[4:-2]) or []
        if not batch:
            break
        rows.extend(batch)
        earliest = min(int(r[0]) for r in batch)//1000
        if earliest > cut:
            raise ValueError("Non-advancing USA500 CFD cursor")
        cut = earliest - 1
    with duka_guard.capture():
        df = pd.DataFrame(duka_guard.chart(CFD, rows, placeholders=True),
                          columns=["stamp", *feeds.OHLC, "volume"])
    df.index = pd.to_datetime(df.pop("stamp"), unit="ms", utc=True)
    return df.loc[df.index + pd.Timedelta(hours=1) <= cutoff]


def _valid(df, yahoo_es=False):
    df = df[~df.index.duplicated(keep="last")].sort_index()
    use = ((df.index.minute == 0) & (df.index.second == 0) &
           np.isfinite(df[feeds.OHLC]).all(axis=1) & df[feeds.OHLC].gt(0).all(axis=1) &
           (df.high >= df[["open", "close"]].max(axis=1)) &
           (df.low <= df[["open", "close"]].min(axis=1)))
    # Yahoo reports zero ES volume on most 18:00 candles despite valid
    # open, range and close. Retain a real range there, never a flat placeholder.
    if yahoo_es:
        use &= np.isfinite(df.volume) & (df.volume.gt(0) | (df.volume.eq(0) & df.high.gt(df.low)))
    elif "volume" in df:
        use &= np.isfinite(df.volume) & df.volume.gt(0)
    return df.loc[use, ["open", "close"]]


def _fx_hours(raw, target, cutoff):
    from research.c01 import fx
    import fx_source
    archive = fx_source._snapshot(raw.parent / "fx", cutoff)
    fx_source._validate_receipts(archive)
    ledger = pd.read_csv(target / "coverage_fx.csv").set_index("asset")
    frames = {}
    for pair in FX:
        source = ledger.at[pair, "source"]
        if str(source).startswith("Dukascopy"):
            hourly = fx.hourly_duka(archive, pair, [])
        elif str(source).startswith("Yahoo"):
            hourly = fx.hourly_yahoo(archive, pair)
        else:
            raise ValueError("No verified hourly source for " + pair)
        frames[pair] = _valid(hourly.loc[hourly.index + pd.Timedelta(hours=1) <= cutoff])
    return frames


def _window(frames, daytime=False):
    hourly = pd.concat(frames, axis=1, join="inner").dropna().sort_index()
    times = hourly.index.tz_convert(NY)
    if not times.is_unique:
        raise ValueError("Duplicate overnight hour")
    # DST jumps occur outside Sunday 18:00 to Friday 09:00.
    first, last, span = (9, 15, 6) if daytime else (18, 8, 14)
    ii = np.flatnonzero((times.hour == last) & (times.weekday < 5))
    ii = ii[ii >= span]
    ii = ii[((times[ii] - times[ii - span]) == pd.Timedelta(hours=span))
            & (times[ii - span].hour == first)]
    idx = times[ii].tz_localize(None).normalize()
    out = pd.DataFrame(index=idx)
    for name in frames:
        ends = hourly[(name, "close")].to_numpy()[ii]
        starts = hourly[(name, "open")].to_numpy()[ii-span]
        out[name] = ends
        out[name + "_pct"] = (ends / starts - 1.) * 100
    return out


def _daily(target):
    closes = {name: pd.read_csv(target / "bars" / (name + ".csv"), parse_dates=["date"],
                                float_precision="round_trip").set_index("date").close
              for name in ("SPX", *FX)}
    out = pd.concat(closes, axis=1, join="inner").dropna().sort_index()
    for name in closes:
        out[name + "_pct"] = out[name].pct_change(fill_method=None) * 100
    out.loc[out.index.to_series().diff().dt.days.gt(7), [k + "_pct" for k in closes]] = np.nan
    return out


def _state(sample):
    x = sample.copy()
    equity = x.columns[0]
    segments = x.index.to_series().diff().dt.days.gt(7).cumsum()
    complete = x[[n + "_pct" for n in (equity,*FX)]].notna().all(axis=1)
    for name in (equity, *FX):
        m = x[name + "_pct"].where(complete)
        sigma = m.groupby(segments).transform(lambda q: q.dropna().shift().rolling(63).std(ddof=1).reindex(q.index))
        x[name + "_sd"] = m / sigma.where(sigma.gt(0))
    columns = [v + "_sd" for v in (equity, *FX)]
    valid = x[columns].notna().all(axis=1)
    x["complete"] = valid
    x["trigger"] = (valid & x[columns[0]].le(-1.5) & x[columns[1]].ge(-.25)
                    & x[columns[2]].ge(-.25))
    # Distance to the inequality set, not to an arbitrarily chosen day.
    x["shortfall"] = np.sqrt(
        (x[columns[0]] + 1.5).clip(lower=0)**2
        + (x[columns[1]] + .25).clip(upper=0)**2
        + (x[columns[2]] + .25).clip(upper=0)**2)
    return x


def _quarter(day):
    """Calendar quarter and start date without hand-entered expiry dates."""
    period = day.to_period("Q")
    return "ES" + "HMUZ"[period.quarter - 1] + str(period.year)[-2:] + ".CME"


def _contract(raw, cutoff, symbol, fetch):
    url = market_sources.YAHOO + quote(symbol, safe="") + "?interval=60m&range=730d"
    response = _request(raw, "es" if symbol==TICKER else symbol, url, fetch, {"User-Agent": "Mozilla/5.0"})
    chart = json.loads(response)["chart"]["result"][0]
    meta = chart["meta"]
    if (meta["symbol"] != symbol or meta["instrumentType"] != "FUTURE" or
            meta["dataGranularity"] not in ("60m", "1h")):
        raise ValueError("Unverified ES contract data")
    idx = pd.to_datetime(chart["timestamp"], unit="s", utc=True)
    df = pd.DataFrame(chart["indicators"]["quote"][0], index=idx)
    return df.loc[df.index + pd.Timedelta(hours=1) <= cutoff]


def _repair(y, reference, fx, specific, daytime):
    """Screen discontinuities at quarterly rolls. Do not copy CFD into ES."""
    q = y.copy()
    idx = q.index
    q["ES_raw_pct"] = q["ES_pct"]
    q["ES_raw_close"] = q["ES"]
    q["source"] = TICKER
    q["CFD"] = reference["USA500"]
    q["CFD_pct"] = reference["USA500_pct"]
    q["residual"] = q.ES_raw_pct - q.CFD_pct
    expiry = (idx.month % 3 == 0) & (idx.day >= 10) & (idx.day <= 26)
    # Weekly refresh can usually recover the live delivery contract but
    # expired tickers are not consistently available on the public endpoint.
    for day in idx[expiry & (q.residual.abs().gt(.45) | q.residual.isna())]:
        q.loc[day, ["ES_pct","ES"]] = np.nan
        q.loc[day, "source"] = "possible roll excluded"
        name = _quarter(day)
        if name not in specific:
            continue
        w = _window({"ES":specific[name],**fx}, daytime)
        if day in w.index and (pd.isna(q.at[day,"CFD_pct"]) or
                               abs(q.at[day, "CFD_pct"] - w.at[day, "ES_pct"]) <= .45):
            q.loc[day, ["ES_pct","ES"]] = w.loc[day, ["ES_pct","ES"]]
            q.loc[day, "source"] = name
    # When the control is missing on the roll date neither edge is
    # comparable. A repaired observation might be followed by another
    # delivery, even on the first day after the quarterly screen ends.
    missing=q.CFD.isna() | q.ES.isna()
    q["roll_seen"] = (expiry & ((q.ES/q.CFD).pct_change(fill_method=None).abs().gt(.0045)
                              | missing | q.CFD.shift().isna() | q.ES.shift().isna())
                      | (expiry & missing).shift(fill_value=False))
    return q


def _source(folder, receipts, key, fetch, get):
    sidecar = folder / (key + ".status")
    if not fetch or sidecar.exists():
        status = sidecar.read_text().strip()
        receipts[key] = status
        return get(False) if status == "ok" else None
    try:
        sample = get(True)
        status = "ok" if len(sample) else "empty"
    except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError) as error:
        status = type(error).__name__ + " " + str(getattr(error, "code", ""))
        sample = None
    receipts[key] = status
    sidecar.write_text(status + "\n")
    return sample if status=="ok" else None


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Use after the A49 FX and exchange source builders have completed."""
    raw, target = Path(raw), Path(target)
    folder = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True, exist_ok=True)
    dest = target / "divergence"
    dest.mkdir(parents=True, exist_ok=True)
    fx = _fx_hours(raw, target, cutoff)
    panels = {"daily": _daily(target)}
    receipts, specific = {}, {}
    es = _source(folder, receipts, "es", fetch,
                 lambda allow: _contract(folder, cutoff, TICKER, allow))
    cf = _source(folder, receipts, "usa500", fetch,
                 lambda allow: _cfd(folder, cutoff, allow))
    if cf is not None:
        cf = _valid(cf)
        panels["cfd"] = _window({"USA500":cf, **fx})
    if es is not None:
        es = _valid(es, yahoo_es=True)
        now = cutoff.tz_convert(NY).tz_localize(None)
        # Request only unexpired current-quarter contract during a roll month.
        if now.month % 3 == 0 and now.day >= 10:
            symbol = _quarter(now)
            obj = _source(folder,receipts,symbol,fetch,
                          lambda allow: _contract(folder,cutoff,symbol,allow))
            if obj is not None:
                specific[symbol] = _valid(obj, yahoo_es=True)
        for daytime in [False,True]:
            k = "us_hours" if daytime else "futures"
            inp = _window({"ES":es,**fx},daytime)
            if cf is not None:
                ref = _window({"USA500":cf, **fx},daytime)
            else:
                ref = pd.DataFrame(index=inp.index, columns=["USA500","USA500_pct"], dtype=float)
            panels[k] = _repair(inp,ref,fx,specific,daytime)
    manifest = {}
    for clock, q in panels.items():
        if not q.index.is_unique or not q.index.is_monotonic_increasing:
            raise ValueError("Bad clock " + clock)
        table = _state(q)
        table.to_csv(dest / (clock + ".csv"), index_label="date")
        manifest[clock] = {"first":str(q.index.min().date()),"last":str(q.index.max().date()),
                           "rows":len(q),"eligible":int(table.complete.sum())}
    (dest / "receipt.json").write_text(json.dumps(dict(clocks=manifest,sources=receipts),
                                                    sort_keys=True,indent=2)+"\n")
    _coverage(raw,folder,target,manifest,cutoff,receipts)
    return panels


def _coverage(raw,folder,target,manifest,cutoff,receipts):
    rows = []
    for k in LABELS:
        data = manifest.get(k)
        n = data["rows"] if data else 0
        last = data["last"] if n else ""
        first = data["first"] if n else ""
        n_valid = data["eligible"] if data else 0
        stale = (_expiry_date(cutoff,k) - pd.Timestamp(last)).days if last else None
        state = "unavailable" if stale is None else ("stale" if stale > 0 else "fresh")
        source = {"daily":"SPX and A49 17:00 NY FX",
                  "cfd": "Dukascopy USA500.IDX/USD and hourly spot FX",
                  "futures": "Yahoo ES=F and hourly spot FX",
                  "us_hours": "Yahoo ES=F and hourly spot FX"}[k]
        detail = f"{CLOCKS[k]} New York. {n_valid} aligned windows with 63 earlier observations."
        if state=="stale":
            detail += f" Stale by {stale} calendar days vs expected weekday."
        rows.append(dict(asset="DIVERGENCE_"+k.upper(), source=source, status=state,
                         detail=detail, first=first, last=last, n=n))
    pd.DataFrame(rows).to_csv(target/"coverage_divergence.csv",index=False)
    records = []
    for p in sorted(folder.glob("*.json")):
        name = "usa500" if p.stem.startswith("usa500_") else p.stem
        if receipts.get(name)!="ok":
            continue
        obj = json.loads(p.read_text())
        f = p.with_suffix(".gz")
        records.append(dict(path=str(f.relative_to(raw)), url=obj["url"], status="ok",
                            sha256=obj["sha256"], fetched_utc=obj["retrieved_utc"],
                            archive_sha256=sha256(f.read_bytes()).hexdigest()))
    pd.DataFrame(records,columns=["path","url","status","sha256","fetched_utc","archive_sha256"]).to_csv(
        target/"sources_divergence.csv",index=False)


LABELS = {"futures":"ES overnight", "us_hours":"ES US hours",
          "daily":"SPX daily", "cfd":"CFD overnight"}
CLOCKS = {"futures":"18:00–09:00", "us_hours":"09:00–16:00",
          "daily":"cash close and 17:00 FX", "cfd":"18:00–09:00"}


def _select(x):
    """Preserve every trigger and freeze near-misses before reading later moves."""
    eq = x.columns[0]
    chosen = pd.Series("", index=x.index, dtype=object)
    chosen[x.trigger] = "trigger"
    # Separate misses with both FX legs resilient. Never put them in the counts.
    ok = x.complete & ~x.trigger & (x[eq+"_sd"] < 0)
    ok &= x.GBPUSD_sd.ge(-.25) & x.EURUSD_sd.ge(-.25)
    if ok.any():
        chosen.loc[x.loc[ok, "shortfall"].nsmallest(3).index] = "near_miss"
        recent = x.loc[ok & x.index.to_series().ge(x.index[-1] - pd.Timedelta(days=14))]
        if not recent.empty:
            chosen.loc[recent.shortfall.idxmin()] = "recent_near_miss"
    if not chosen.iloc[-1]:
        chosen.iloc[-1] = "latest"
    return chosen


def _episodes(clock, x, cutoff):
    category = _select(x)
    eq = x.columns[0]
    fields = pd.DataFrame(index=x.index)
    fields["as_of_utc"] = cutoff.isoformat()
    fields["clock"] = clock
    fields["new_york_hours"] = CLOCKS[clock]
    fields["equity"] = eq
    fields["equity_source"] = x.source if "source" in x else eq
    fields["kind"] = category
    fields["latest"] = x.index == x.index.max()
    fields["eligible"] = x.complete
    fields["shortfall_sd"] = x.shortfall
    fields["equity_pct"] = x[eq+"_pct"]
    fields["equity_sd"] = x[eq+"_sd"]
    for a in FX:
        for unit in ["pct", "sd"]:
            fields[a.lower()+"_"+unit] = x[a+"_"+unit]
    es = eq=="ES"
    if es:
        fields["vendor_front_pct"] = x.ES_raw_pct
        fields["same_clock_cfd_pct"] = x.CFD_pct
    dates = x.index.to_series()
    group = dates.diff().dt.days.gt(7).cumsum()
    for h in HORIZONS:
        same = group.shift(-h).eq(group)
        after = lambda s: (s.shift(-h)/s-1).mul(100).where(same)
        fields[f"date_{h}"] = dates.shift(-h).where(same)
        eligible = same
        if es:
            # Expose raw changes but do not treat crossed rolls as a move
            # in the same contract. Never put proxy returns in ES columns.
            discontinuities = x.roll_seen.cumsum()
            crossed = discontinuities.shift(-h).gt(discontinuities)
            fields[f"roll_{h}"] = crossed.where(same)
            fields[f"vendor_front_{h}_pct"] = after(x.ES_raw_close)
            fields[f"same_clock_cfd_{h}_pct"] = after(x.CFD)
            eligible = same & ~crossed
        fields[f"equity_{h}_pct"] = after(x[eq]).where(eligible)
        for a in FX:
            fields[f"{a.lower()}_{h}_pct"] = after(x[a])
    return fields.loc[category.ne("")].rename_axis("date").reset_index()


def _fmt(v):
    return "—" if pd.isna(v) else f"{v:+.2f}".replace("-", "−")


def _pair(v,z):
    return f"{_fmt(v)} ({_fmt(z)})"


def _triple(row,horizon=None):
    tail = "_pct" if horizon is None else f"_{horizon}_pct"
    return " / ".join(_fmt(row[k+tail]) for k in ("equity","gbpusd","eurusd"))


def _summary(sample,h):
    cols = [f"{k}_{h}_pct" for k in ("equity","gbpusd","eurusd")]
    matched = sample.dropna(subset=cols)
    if matched.empty:
        return "—"
    return _triple(matched[cols].median(),h) + " · " + str(len(matched))


def _date(d):
    return d.strftime("%d %b %Y").lstrip("0")


def _expiry_date(cutoff,clock):
    local = cutoff.tz_convert(NY).tz_localize(None)
    end_hour = 9 if clock in ("futures","cfd") else (16 if clock=="us_hours" else 17)
    d = local.normalize() - pd.Timedelta(days=int(local.hour < end_hour))
    return pd.offsets.BDay().rollback(d)


def render(target: Path, output: Path, cutoff: pd.Timestamp):
    """Write the one-page note and the complete public episode return ledger."""
    import divergence_charts

    dest = Path(target)/"divergence"
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((dest/"receipt.json").read_text())
    sources = manifest["clocks"]
    clocks, episodes = {}, {}
    for k in LABELS:
        if k in sources:
            source = pd.read_csv(dest/(k+".csv"),parse_dates=["date"],index_col="date",
                                 float_precision="round_trip")
            if source.empty:
                continue
            clocks[k] = source
            episodes[k] = _episodes(k,source,cutoff)
    ledger = pd.concat(episodes.values(), ignore_index=True)
    ledger.to_csv(output/"divergence_episodes.csv",index=False,float_format="%.9g")
    chosen = {k:t[t.kind.eq("trigger")] for k,t in episodes.items()}
    dates = {k:t.index[-1] for k,t in clocks.items()}
    current = {k:t.iloc[-1] for k,t in episodes.items()}
    primary = "futures" if "futures" in clocks else "daily"
    today = current[primary]
    recent = chosen[primary].tail(5).iloc[::-1]
    def dated(k, d, iso=False):
        label = d.strftime("%Y-%m-%d") if iso else _date(d)
        if d == dates[k]:
            return label
        return f"[{label}](divergence_paths.html#{k}-{d:%Y-%m-%d})"

    if not today.eligible:
        headline = "The latest window could not be classified."
    elif today.kind == "trigger":
        headline = "The latest " + LABELS[primary] + " window qualifies."
    else:
        headline = "The latest " + LABELS[primary] + " window did not qualify."
    lines = ["# US equities, sterling and the euro", "",
             f"**{headline}**" + (f" The last qualifying window ended on {dated(primary,recent.date.iloc[0])}." if len(recent) and today.kind!="trigger" else ""),
             "", "[All dated overlays](divergence_paths.html) · [Phone preview](divergence_paths.png) · [Chart index](divergence_chart_map.csv)",
             "", f"Through {cutoff:%d %b %Y, %H:%M} UTC. The screen requires equities at or below −1.50σ and both currencies at or above −0.25σ against USD. Each move uses the sample SD of the preceding 63 complete windows on its own clock. The numbers below are % (σ).",
             "", "| Latest New York window | Equities | GBPUSD | EURUSD |",
             "|---|---:|---:|---:|"]
    for k in clocks:
        z=current[k]
        days = max(0, (_expiry_date(cutoff,k)-dates[k]).days)
        stale = f", stale by {days}d vs weekday" if days else ""
        lines.append(f"| {LABELS[k]} · {dates[k]:%d %b}{stale} | "
                     + " | ".join(_pair(z[v+"_pct"],z[v+"_sd"]) for v in ("equity","gbpusd","eurusd")) + " |")
    lines += [""]
    if "futures" not in clocks:
        lines += ["Synchronized ES hours are unavailable. Only the individually identified comparisons below are available.", ""]
    elif today.equity_source != TICKER:
        if pd.notna(today.equity_pct) and pd.isna(today.same_clock_cfd_pct):
            lines += [f"The CFD comparison was unavailable, so the table uses {today.equity_source} for the entire night.", ""]
        elif pd.notna(today.equity_pct):
            lines += [f"Yahoo’s ES front series moved {_fmt(today.vendor_front_pct)}% across a likely contract switch. The table uses {today.equity_source} for the entire night. The same-clock CFD moved {_fmt(today.same_clock_cfd_pct)}%.", ""]
        else:
            lines += ["A suspected contract change made the latest ES move unusable. No CFD return replaces it.", ""]
    near = episodes[primary].query("kind == 'recent_near_miss'")
    if len(near):
        r=near.iloc[-1]
        lines += [f"The closest miss with both currencies resilient in the past fortnight was {dated(primary,r.date)}. Equities moved {_fmt(r.equity_pct)}% ({_fmt(r.equity_sd)}σ), GBPUSD {_fmt(r.gbpusd_pct)}% and EURUSD {_fmt(r.eurusd_pct)}%. It is excluded from the episode counts.", ""]
    if "daily" in clocks:
        cash=clocks["daily"]
        recent_cash=divergence_charts.quoted_cash(cash)
        if recent_cash:
            worst=cash.loc[recent_cash[0]]
            text=f'On the worst cash session of the past fortnight, {dated("daily",worst.name)}, SPX moved {_fmt(worst.SPX_pct)}%, GBPUSD {_fmt(worst.GBPUSD_pct)}% and EURUSD {_fmt(worst.EURUSD_pct)}%.'
            if len(recent_cash)>1:
                smallest=cash.loc[recent_cash[1]]
                text+=f' The largest SPX fall with both currencies flat or stronger came on {dated("daily",smallest.name)} ({_fmt(smallest.SPX_pct)}%, {_fmt(smallest.GBPUSD_pct)}%, {_fmt(smallest.EURUSD_pct)}% respectively).'
            lines.extend([text,''])
    lines += ["## What followed", "", "**Equities / GBPUSD / EURUSD** in %, measured from the end of each window. The latest qualifying "+LABELS[primary]+" dates are shown first.",
              "", "| End date | Window | Next session | Next 5 |", "|---|---|---|---|"]
    for _, row in recent.iterrows():
        lines.append(f"| {dated(primary,row.date,iso=True)} | {_triple(row)} | {_triple(row,1)} | {_triple(row,5)} |")
    lines += ["", "Medians cover complete triples. The last number in each group gives the count. Windows overlap.",
              "", "| Sample · first complete window | Episodes | Next 5 · n | Next 20 · n |", "|---|---:|---|---|"]
    for k in clocks:
        f=clocks[k]
        sample=chosen[k]
        start = f.index[f.complete].min()
        first = start.strftime("%Y-%m-%d") if pd.notna(start) else "none"
        lines.append(f"| {LABELS[k]} · {first} | {len(sample)} | {_summary(sample,5)} | {_summary(sample,20)} |")
    lines += ["",
              "All times New York. Overnight uses 18:00 to 09:00. US hours cover 09:00 to 16:00. Both require every aligned hour on all three legs. Daily uses SPX cash close and 17:00 spot FX on common dates. Yahoo supplies ES. Dukascopy’s USA500 CFD is separate. No samples are pooled.",
              "",
              "[Full episodes and near misses](divergence_episodes.csv) include the next 1, 5, 10, 20 and 60 common observations. A dash indicates incomplete history, a gap over seven days or a suspected ES roll. The quarterly roll check flags discrepancies above 0.45 percentage point against the CFD. Unadjusted vendor fronts and same-clock CFD comparisons are separate columns. [Source and roll checks](code/divergence.py)."]
    es=ledger[ledger.equity.eq('ES') & ledger.kind.eq('trigger') & ledger.eligible]
    if len(es):
        valid=int(es.equity_60_pct.notna().sum())
        lines+=["", f"**Longer ES comparisons.** {valid} of {len(es)} qualifying overnight or US-hours windows have a "
                "usable 60-observation futures move. The chart stops at the last verifiable observation. "
                "The cash index and CFD have different trading clocks and do not fill a missing ES continuation."]
    source_link = "../code/divergence.py" if output.name.startswith("phase") else "code/divergence.py"
    note = "\n".join(lines).replace("](code/divergence.py)", f"]({source_link})") + "\n"
    (output/"divergence_now.md").write_text(note)
    audit(ledger, clocks, cutoff)
    divergence_charts.render(target, output, cutoff)
    return ledger


def audit(ledger, clocks, cutoff):
    """Validate published classifications, prior-only scaling and matched endpoints."""
    for key, df in clocks.items():
        sample = ledger[ledger.clock.eq(key)]
        assert sample.latest.sum() == 1 and sample.date.is_unique
        equity = df.columns[0]
        orig = df[[a+"_pct" for a in (equity,*FX)]]
        paths = df.index.to_series().diff().dt.days.gt(7).cumsum()
        for row in sample.itertuples():
            i = df.index.get_loc(row.date)
            assert row.date <= _expiry_date(cutoff,key)
            if row.eligible:
                prev = orig.loc[(df.index<row.date) & paths.eq(paths.iloc[i])].dropna().tail(63)
                assert len(prev)==63
                direct = orig.iloc[i].to_numpy()/prev.to_numpy().std(axis=0,ddof=1)
                assert np.allclose(direct,[row.equity_sd,row.gbpusd_sd,row.eurusd_sd],atol=1e-10,rtol=0)
                assert (row.kind=="trigger") == (direct[0]<=-1.5 and min(direct[1:])>=-.25)
            for h in HORIZONS:
                end = getattr(row,f"date_{h}")
                if pd.isna(end):
                    assert i+h>=len(df) or paths.iloc[i+h]!=paths.iloc[i]
                    continue
                assert end==df.index[i+h] and end>row.date
                for field,src in (("equity",equity),("gbpusd","GBPUSD"),("eurusd","EURUSD")):
                    move = getattr(row,f"{field}_{h}_pct")
                    if field=="equity" and equity=="ES" and df.roll_seen.iloc[i+1:i+h+1].any():
                        assert pd.isna(move)
                        continue
                    expected = 100*(df[src].iloc[i+h]/df[src].iloc[i]-1)
                    assert np.isclose(expected,move,atol=1e-10,rtol=0,equal_nan=True)
    return True


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("cutoff",type=pd.Timestamp)
    parser.add_argument("--fetch",action="store_true")
    args=parser.parse_args()
    build(args.raw,args.target,args.cutoff,args.fetch)
    table=render(args.target,args.output,args.cutoff)
    print(table.groupby(["clock","kind"]).size())
