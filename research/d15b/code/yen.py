"""Item 2, D15b. Run from any directory after fetching the two pinned Git commits.

python research/d15b/code/yen.py --fetch-only  # download raw data, no analysis
python research/d15b/code/yen.py              # build after the freeze
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import os
import re
from pathlib import Path
import subprocess
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache/yen"
OUT = ROOT / "yen"
D15 = "6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac:research/d15/"
CAL = "7347b50e9ea982b251341c058608c93cbc1b2d0a:us_surveys/us_calendar_tradingview_20261226.csv"
NY = "America/New_York"
CUTOFF = pd.Timestamp("2026-12-28")
USD = "USDJPY"
OTHERS = {
    "EURJPY": ("bb31d487bea0e0162c1670d54eca7daadbcd5085",
               "7b31886674b5244c25d1902aead1bfa7bbfa4d4cb01e0a1d75a38c700e775caa"),
    "AUDJPY": ("21d764082047294977e19e593826008698fe814e",
               "c2cfbb700ab4f0cce9bb86455e5a5e1030fc069aa949b54ea6e8a0bfac2df75b"),
    "CHFJPY": ("d32e6ef8185089250ca0b255dafc500193fbe7b8",
               "4fbe73d80c33f0d1c917f789c8a69c32d3528418e6065b6be3657f807916c455"),
}


def git_csv(ref, **kwargs):
    data = subprocess.check_output(["git", "show", ref], cwd=ROOT)
    return pd.read_csv(BytesIO(data), **kwargs)


def fetch():
    """Use the D15 source manifest for the US pair and surveys, pin each cross."""
    CACHE.mkdir(parents=True, exist_ok=True)
    sources = git_csv(D15 + "t01_sources.csv").set_index("file")
    jobs = {}
    for name in ["USDJPY.zip", "ff.csv", "USDJPY1h.json"]:
        jobs[name] = (sources.loc[name, "url"],
                      None if name.endswith(".json") else sources.loc[name, "sha256"])
    jobs["c21_payroll_vintages.csv"] = (sources.loc["jobs_vintage.csv", "url"],
                                       sources.loc["jobs_vintage.csv", "sha256"])
    jobs["survey.csv"] = ("https://raw.githubusercontent.com/raj-rao-rr/BBG-ECO-EXCEL/"
                          "e7da7237a2a5b96e46aa8d963883172a68f91d87/Output/bloomberg_economic_releases.csv",
                          "942264a071297c20224e659543198365f7b483196ef6b4fdf9ae835454bd3255")
    common = git_csv(D15 + "common_sources.csv").set_index("file")
    for name in [f"USDJPY_PS_M1_{year}.csv.gz" for year in range(1999, 2005)] + ["h10.zip"]:
        jobs[name] = (common.loc[name, "url"], None if name == "h10.zip" else common.loc[name, "sha256"])
    jobs["USDJPY_PS_M1_1998.csv.gz"] = (
        common.loc["USDJPY_PS_M1_1999.csv.gz", "url"].replace("1999.csv.gz", "1998.csv.gz"),
        "b0a648264af6df9120612c9c8c2ef0424e9d321f2771d8cb0375b8d266de6f8c")
    jobs["macro_surprises_final_fedincl.csv"] = (
        "https://raw.githubusercontent.com/vojtechbrezna/FML-project-repository_GROUP5_MacroeconomicSurprises/"
        "b4b83a1914d5aedfc53c1c71e4fe7f5c05794478/FINAL%20-%20Datasets%20used%20for%20final%20analysis/"
        "macro_surprises_final_fedincl.csv", "4c949088283590b1854f9247a5756835f4e548519a28292be396e24c0255e5f1")
    for pair, (revision, digest) in OTHERS.items():
        jobs[pair + ".zip"] = (f"https://codeload.github.com/bunqii/OANDA_{pair}_{pair}/zip/{revision}", digest)

    def get(name):
        url, pin = jobs[name]
        path = CACHE / name
        if not path.exists():
            response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=120)
            response.raise_for_status()
            payload = response.content
        else:
            payload = path.read_bytes()
        digest = sha256(payload).hexdigest()
        if pin and digest != pin:
            raise ValueError(f"Source has changed for {name}")
        if not path.exists():
            path.write_bytes(payload)
        return {"file": name, "url": url, "sha256": digest}

    with ThreadPoolExecutor(max_workers=3) as pool:
        return pd.DataFrame(pool.map(get, jobs))


def calendar():
    panel = git_csv(D15 + "t01_paths.csv", parse_dates=["date", "pre"])
    us = panel[panel.asset.eq(USD)].set_index("date").sort_index()
    assert len(us) == 239 and us.index.is_unique and us.pre.lt(us.index).all()
    assert us.clock.eq("17:00").all()
    # t01_calendar.py includes the first-vintage correction and the 2025 shutdown.
    nfp = us[["jobs_actual", "jobs_survey", "jobs", "jobless", "fed", "ma200", "h1", "to_c"]].copy()
    nfp.columns = ["actual", "forecast", "surprise", "jobless_pp", "fed", "pre_ma200_pct",
                   "scan_h1_bp", "scan_rest_bp"]
    nfp["start"] = pd.to_datetime(us.release_utc, utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    assert nfp.start.dt.strftime("%H:%M").eq("08:30").all()
    nfp["release"] = "Payrolls"
    nfp["unit"] = "k"
    ff = pd.read_csv(CACHE / "ff.csv", header=None, dtype=str,
                     names="time ccy impact title actual forecast previous".split())
    names = {"CPI m/m": "CPI", "ISM Manufacturing PMI": "ISM"}
    ff = ff[ff.ccy.eq("USD") & ff.title.isin(names)].copy()
    ff["start"] = pd.to_datetime(ff.time, utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    ff = ff[ff.start.between("2007-01-01", CUTOFF + pd.Timedelta(hours=17))]
    ff["release"] = ff.title.map(names)
    ff["unit"] = ff.release.map({"CPI": "pp", "ISM": "index pts"})
    for field in ("actual", "forecast"):
        ff[field] = pd.to_numeric(ff[field].str.rstrip("%"), errors="coerce")
    ff["surprise"] = (ff.actual - ff.forecast).round(5)
    assert not ff.duplicated(["start", "release"]).any()
    extra = ff[["release", "unit", "actual", "forecast", "surprise", "start"]].copy()
    extra.index = extra.start.dt.normalize()
    return nfp, extra


def earlier():
    """Use dated survey medians and independently reconstructed payroll first prints."""
    raw = pd.read_csv(CACHE / "survey.csv", low_memory=False)
    q = raw[raw.TICKER.eq("NFP TCH Index")].copy()
    q.index = pd.to_datetime(q.RELEASE_DATE).dt.normalize()
    q = q.loc[q.index.year < 2007].sort_index()
    assert q.index.is_unique and not q.index.to_period("M").has_duplicates
    q["survey_source"] = "BN median"
    alt = pd.read_csv(CACHE / "macro_surprises_final_fedincl.csv", usecols=[0, 1, 2])
    alt.index = pd.to_datetime(alt.releasedate_nfp, format="%d.%m.%Y", errors="coerce")
    alt = alt[alt.index.to_series().between("1998-01-01", "2000-01-31")].copy()
    alt["survey_source"] = "FML proxy"
    alt = alt.rename(columns={"forecast_nfp": "BN_SURVEY_MEDIAN", "actual_nfp": "ACTUAL_RELEASE"})
    q = pd.concat([alt, q]).sort_index()
    assert q.index.is_unique
    vintage = pd.read_csv(CACHE / "c21_payroll_vintages.csv", index_col="philly_month")
    philly = vintage.philly_first.dropna().reindex(q.index.strftime("%Y-%m"))
    out = pd.DataFrame(index=q.index)
    out["survey_source"] = q.survey_source
    out["release"] = "Payrolls"
    out["unit"] = "k"
    out["start"] = q.index + pd.Timedelta(hours=8, minutes=30)
    out["actual"] = philly.to_numpy()
    out["forecast"] = pd.to_numeric(q.BN_SURVEY_MEDIAN, errors="coerce")
    out["print_check"] = out.actual.eq(pd.to_numeric(q.ACTUAL_RELEASE, errors="coerce"))
    out["surprise"] = out.actual - out.forecast
    return out


def hourly():
    """D15 t01_marks.yahoo, restricted to the 16:00 New York H1 bar."""
    result = json.loads((CACHE / "USDJPY1h.json").read_text())["chart"]["result"][0]
    assert result["meta"]["symbol"] in ("USDJPY=X", "JPY=X")
    idx = pd.to_datetime(result["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    h = pd.Series(result["indicators"]["quote"][0]["close"], index=idx)
    h = h[h.index.strftime("%H:%M:%S") == "16:00:00"]
    h.index = h.index.normalize()
    assert h.index.is_unique
    return h.loc[:CUTOFF]


def pepperstone(event_dates):
    """D15 common.early_usdjpy including the original Fed noon clock check."""
    frames = [pd.read_csv(CACHE / f"USDJPY_PS_M1_{year}.csv.gz",
                          usecols=["ts", "open", "high", "low", "close", "tick_volume"])
              for year in range(1998, 2005)]
    m = pd.concat(frames, ignore_index=True)
    clock = pd.DatetimeIndex(pd.to_datetime(m.pop("ts"), unit="s")) - pd.Timedelta(hours=7)
    m.index = clock
    assert m.pop("tick_volume").gt(0).all() and m.close.between(m.low, m.high).all()
    assert m.open.between(m.low, m.high).all() and m.low.gt(0).all()
    assert clock.is_unique and clock.is_monotonic_increasing and (clock.second == 0).all()
    path = CACHE / "h10.zip"
    with ZipFile(path) as archive:
        xml = archive.read("H10_data.xml").decode()
    body = xml.split('SERIES_NAME="RXI_N.B.JA"')[1].split("SERIES_NAME=")[0]
    obs = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', body)
    h10 = pd.Series({pd.Timestamp(d): float(v) for v, d in obs if "1998" <= d[:4] <= "2004"})
    # Check dated noon H.10 against ending minutes at 11, 12 and 13 NY.
    errors = pd.DataFrame(index=h10.index)
    for hour in [11, 12, 13]:
        target = h10.index + pd.Timedelta(hours=hour)
        j = clock.searchsorted(target) - 1
        valid = (j >= 0) & (target - clock[j] <= pd.Timedelta(minutes=45))
        errors[hour] = (1e4 * (m.close.values[j] / h10 - 1)).abs().where(valid)
    errors = errors.dropna()
    seasons = [bool(t.dst()) for t in errors.index.tz_localize(NY)]
    checks = errors.groupby([errors.index.year, seasons])
    valid = checks.size().ge(40) & checks.median().idxmin(axis=1).eq(12)
    later = valid[valid.index.get_level_values(0) >= 1999]
    assert len(later) == 12 and later.all()
    if len(valid) != 14 or not valid.all():
        keep = clock.year >= 1999
        m, clock = m[keep], clock[keep]
    m.index = clock + pd.Timedelta(minutes=1)
    m = m[m.index.normalize().isin(event_dates)].between_time("08:00", "17:00")
    last = m.between_time("16:00", "17:00", inclusive="right").groupby(
        lambda t: t.normalize()).tail(1)
    close = pd.Series(last.close.to_numpy(), index=last.index.normalize())
    close_clock = pd.Series(last.index.strftime("%H:%M"), index=close.index)
    return m[["high", "low", "close"]], close, close_clock


def marks(pair, event_dates):
    """Adapted from D15 t01_marks.fx, retain event-day minute highs/lows past H1."""
    minute, daily = [], []
    with ZipFile(CACHE / (pair + ".zip")) as tape:
        for name in sorted(tape.namelist()):
            if not name.endswith(".parquet") or not ("/1/" in name or "/D/" in name):
                continue
            frame = pd.read_parquet(BytesIO(tape.read(name)))
            if "/1/" in name and len(frame) < 1000:
                continue
            frame = frame[frame.volume.gt(0) & frame.low.gt(0) & frame.close.between(frame.low, frame.high)]
            ts = pd.to_datetime(frame.time, unit="s", utc=True).dt.tz_convert(NY).dt.tz_localize(None)
            if "/1/" in name:
                frame.index = pd.DatetimeIndex(ts) + pd.Timedelta(minutes=1)
                frame = frame.between_time("08:00", "17:00")
                frame = frame[frame.index.normalize().isin(event_dates)]
                minute.append(frame[["high", "low", "close"]])
            else:
                ok = (ts.dt.hour == 17) & (ts.dt.minute == 0) & frame.high.gt(frame.low)
                daily.append(pd.Series(frame.close[ok].to_numpy(),
                                       index=pd.DatetimeIndex(ts[ok]).normalize() + pd.Timedelta(days=1)))
    quotes = pd.concat(minute).sort_index()
    days = pd.concat(daily).sort_index().loc["2000-01-01":CUTOFF]
    assert days.index.is_unique and quotes.index.is_unique
    providers = pd.Series("OANDA", index=days.index)
    if pair == USD:
        days = days.combine_first(hourly())
        providers = providers.reindex(days.index, fill_value="Yahoo H1")
        early, pre_close, clock = pepperstone(event_dates)
        quotes = pd.concat([early, quotes.loc["2005":]])
        days = pd.concat([pre_close, days.loc["2005":]])
        providers = pd.concat(["Pepperstone " + clock, providers.loc["2005":]])
        assert days.index.is_unique and quotes.index.is_unique
    grid = pd.bdate_range("1998-01-01", CUTOFF)
    grid = grid[~grid.strftime("%m%d").isin(["0101", "1225"])]
    return quotes, days.reindex(grid), providers


def excursions(q, boundary, end, close, sign, prefix):
    """Use only bars starting at or after the boundary, never the entry bar's range."""
    entry = q.close.get(boundary, np.nan)
    path = q.loc[(q.index > boundary) & (q.index <= end)]
    rec = {prefix + "entry": entry, prefix + "n_min": len(path),
           prefix + "missing_min": int((end - boundary).total_seconds() / 60) - len(path)}
    rec.update({prefix + k + "_pips": np.nan for k in ("net", "worst", "best")})
    if pd.notna(entry) and pd.notna(close):
        rec[prefix + "net_pips"] = round(sign * (close - entry) * 100 - 1, 5)
        if len(path):
            low = min(entry, close, path.low.min())
            high = max(entry, close, path.high.max())
            ends = [sign * (x - entry) * 100 - 1 for x in [low, high]]
            rec[prefix + "worst_pips"] = round(min(ends), 5)
            rec[prefix + "best_pips"] = round(max(ends), 5)
    return rec


def events(pair, schedule):
    q, daily, providers = marks(pair, schedule.index.unique())
    rows = []
    for day, row in schedule.sort_index().iterrows():
        start = row.start
        hour = start + pd.Timedelta(hours=1)
        end = day + pd.Timedelta(hours=17)
        assert start.normalize() == day and hour < end
        obs = q.loc[start:end]
        first = obs.close.get(start, np.nan)
        after = obs.close.get(hour, np.nan)
        close = daily.get(day, np.nan)
        minutes = len(obs.loc[(obs.index > start) & (obs.index <= hour)])
        if minutes < 45 or pd.isna(first) or pd.isna(after):
            first_bp = rem_bp = np.nan
        else:
            first_bp = 10000 * (after / first - 1)
            rem_bp = 10000 * (close / after - 1)
        mirror = row.release == "Payrolls" and row.surprise >= 50 and first_bp > 0
        sign = -1 if mirror else 1
        rec = {"pair": pair, "date": day, **row.to_dict(), "price_pre": first,
               "price_h1": after, "price_c0": close, "h1_min": minutes,
               "c0_source": providers.get(day, "missing"),
               "h1_bp": first_bp, "rest_bp": rem_bp, "path_side": "short" if mirror else "long"}
        rec.update(excursions(obs, hour, end, close, sign, "now_"))
        rec.update(excursions(obs, hour + pd.Timedelta(minutes=5), end, close, sign, "delay_"))
        rows.append(rec)
    df = pd.DataFrame(rows)
    df["case"] = df.h1_bp.lt(0) & df.rest_bp.notna() & np.where(
        df.release.eq("Payrolls"), df.surprise.le(-50), df.surprise.lt(0))
    df["mirror"] = df.path_side.eq("short") & df.rest_bp.notna()
    for prefix in ("now_", "delay_"):
        a, b, c = (df[prefix + k + "_pips"] for k in ("worst", "net", "best"))
        assert not (a.gt(b) | b.gt(c) | df[prefix + "missing_min"].lt(0)).any()
    return df, daily


def by_group(data, limit=50, mirror=False):
    """Comparable first hours only. Return cases, ordinary releases and full pool."""
    pool = data[data.rest_bp.notna() & data.surprise.notna() &
                (data.h1_bp.gt(0) if mirror else data.h1_bp.lt(0))]
    payrolls = pool.release.eq("Payrolls").all()
    condition = (pool.surprise.ge(limit) if mirror else pool.surprise.le(-limit)) if payrolls else pool.surprise.lt(0)
    ordinary = pool.surprise.abs().lt(limit) if payrolls else pool.surprise.eq(0)
    return pool[condition], pool[ordinary], pool


def summary(label, parts, direction=1):
    rec = {"sample": label}
    for key, part in zip(("rule", "ordinary", "all"), parts):
        returns = part.rest_bp * direction
        rec.update({key + "_n": len(returns), key + "_hits": int(returns.gt(0).sum()),
                    key + "_median_bp": returns.median(), key + "_mean_bp": returns.mean()})
    return rec


def matched(data):
    rule, _, pool = by_group(data)
    controls = pool[pool.surprise.gt(-50)].dropna(subset=["fed", "pre_ma200_pct"])
    rows = []
    for x in rule.itertuples():
        same = controls[controls.fed.eq(x.fed) & controls.pre_ma200_pct.gt(0).eq(x.pre_ma200_pct > 0)]
        gap = (same.h1_bp - x.h1_bp).abs()
        rec = dict(date=x.date, fed=x.fed, pre_ma200_pct=x.pre_ma200_pct, rule_h1_bp=x.h1_bp,
                   rule_rest_bp=x.rest_bp)
        if pd.notna(x.pre_ma200_pct) and len(gap) and gap.min() <= 25:
            ref = same.loc[gap.idxmin()]
            rec.update(control_date=ref.date, control_pre_ma200_pct=ref.pre_ma200_pct,
                       control_h1_bp=ref.h1_bp, distance_bp=gap.min(), control_rest_bp=ref.rest_bp)
        rows.append(rec)
    return pd.DataFrame(rows)


def sensitivity(data):
    y = data.date.dt.year
    hike = data.fed.eq("hike")
    rows = [summary(f"Miss ≥{cut}k", by_group(data, cut)) for cut in (50, 25, 75, 100)]
    cuts = [("Since 2015", y.ge(2015)), ("Since 2019", y.ge(2019)),
            ("Ex 2021–24", ~y.between(2021, 2024)),
            ("Unemployment below forecast", data.jobless_pp.lt(0)),
            ("Unemployment above forecast", data.jobless_pp.gt(0)),
            ("Prior FOMC hike", hike), ("Prior FOMC hold or cut", ~hike),
            ("2015–18 hikes", hike & y.lt(2020)), ("2022–23 hikes", hike & y.between(2020, 2024)),
            ("2026 hikes", hike & y.ge(2025))]
    # Distinguish latest vote from a tightening phase that contains pauses.
    moves = git_csv(D15 + "t04_pricing.csv", parse_dates=["meeting"])
    moves = moves[["meeting", "delivered"]].dropna().drop_duplicates().sort_values("meeting")
    assert moves.meeting.is_unique
    changes = moves[moves.delivered.ne(0)].set_index("meeting").delivered
    phase_starts = changes[(changes > 0) & (changes.shift() < 0)].index
    assert list(phase_starts.year) == [2015, 2022, 2026]
    for begin in phase_starts:
        next_cut = changes[(changes.index > begin) & changes.lt(0)].first_valid_index()
        in_phase = data.date.gt(begin)
        if next_cut is not None:
            in_phase &= data.date.le(next_cut)
        cuts.append((f"{begin.year} tightening including holds", in_phase))
    return pd.DataFrame(rows + [summary(label, by_group(data[mask])) for label, mask in cuts])


def fresh(primary, cross, others, history):
    records = [summary("Before 2007 BN median", by_group(history[history.survey_source.eq("BN median")])),
               summary("1998–Jan 2000 proxy", by_group(history[history.survey_source.eq("FML proxy")]))]
    for pair in [*OTHERS, "Pooled"]:
        q = cross[cross.pair.eq(pair)] if pair != "Pooled" else cross
        records.append(summary(pair + " own H1", by_group(q)))
        common = q[q.rest_bp.notna()].merge(primary[["date", "h1_bp"]], on="date",
                                            suffixes=("_cross", ""))
        records.append(summary(pair + " USDJPY H1", by_group(common)))
    records.append(summary("Mirror", by_group(primary, mirror=True), -1))
    for key in ("CPI", "ISM"):
        records.append(summary(key, by_group(others[others.release.eq(key)])))
    return pd.DataFrame(records)


def today(daily):
    cal = git_csv(CAL)
    next_event = cal[cal.title.eq("Non Farm Payrolls") & cal.date.str.startswith("2027-01-08")]
    assert len(next_event) == 1
    next_event = next_event.iloc[0]
    release = pd.Timestamp(next_event.date).tz_convert("Asia/Singapore")
    assert release.strftime("%a %H:%M") == "Fri 21:30" and next_event.scale == "K"
    target = git_csv(D15 + "t01_targets.csv").set_index("asset").loc[USD]
    assert target.as_of == str(CUTOFF.date()) and daily.index[-1] == CUTOFF
    last = daily.iloc[-1]
    result = {"as_of_ny": "2026-12-28 17:00", "close": last, "release_sgt": str(release),
              "forecast_k": next_event.forecast, "threshold_k": next_event.forecast - 50}
    for n in (50, 200):
        mean = daily.rolling(n).mean().iloc[-1]
        premium = (last / mean - 1) * 100
        assert abs(premium - target[f"ma{n}"]) < .001
        result[f"ma{n}"] = mean
        result[f"vs_ma{n}_pct"] = premium
    return pd.DataFrame([result])


def chart(signal):
    os.environ.setdefault("MPLCONFIGDIR", str(CACHE / "mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = signal.sort_values("date").reset_index(drop=True)
    with plt.rc_context({"font.size": 10, "svg.fonttype": "none", "svg.hashsalt": "D15b-yen"}):
        fig, ax = plt.subplots(figsize=(11.5, 4.8))
        fig.subplots_adjust(left=.08, right=.98, bottom=.23, top=.78)
        ax.axhline(0, color="#344756", lw=1)
        ax.vlines(d.index, d.delay_worst_pips, d.delay_best_pips, lw=3.3, color="#adc2d1")
        ax.scatter(d.index, d.delay_net_pips, s=30, c=np.where(d.delay_net_pips > 0,
                   "#007268", "#b33a24"), edgecolor="white", linewidth=.6, zorder=3)
        ax.set_xticks(d.index[::3], d.date.dt.strftime("%b %y").iloc[::3], rotation=30, ha="right")
        ax.set_ylabel("Pips after one pip round trip")
        ax.grid(axis="y", color="#e8edef", lw=.7)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left", "bottom"]].set_visible(False)
        ax.margins(x=.02)
        fig.text(.075, .92, "USDJPY after a weak payroll print and a first-hour fall",
                 fontsize=16, weight="bold", color="#182b38")
        fig.text(.075, .845, "09:35–17:00 New York  /  vertical bars show observed low to high"
                 "  /  dots show the close  /  one column per release", color="#385162")
        fig.text(.075, .035, "Miss ≥50k. The first-hour signal is fixed at 09:30. "
                 "Observed ranges can miss extrema where minute bars are absent. Source — OANDA via bunqii.",
                 fontsize=9, color="#385162")
        fig.savefig(OUT / "yen.svg", metadata={"Date": None})
        plt.close(fig)


def build(sources):
    nfp, extra = calendar()
    main, daily = events(USD, pd.concat([earlier(), nfp, extra]))
    history = main[main.date.dt.year.lt(2007)].drop(columns=["forecast", "actual"])
    main = main[main.date.dt.year.ge(2007)].drop(columns=["print_check", "survey_source"])
    history["band"] = np.select([history.surprise.le(-50), history.surprise.ge(50),
                                 history.surprise.abs().lt(50)], ["miss", "beat", "ordinary"], default="missing")
    primary = main[main.release.eq("Payrolls")].copy()
    for actual, reference in [("h1_bp", "scan_h1_bp"), ("rest_bp", "scan_rest_bp")]:
        np.testing.assert_allclose(primary[actual], primary[reference], atol=.00001, rtol=0, equal_nan=True)
        primary[actual] = primary[reference]
    signal, ordinary, all_down = by_group(primary)
    assert [(int(x.rest_bp.gt(0).sum()), len(x)) for x in (signal, ordinary, all_down)] == [
        (26, 43), (17, 48), (49, 107)]
    assert set(signal.date) == set(primary.loc[primary.case, "date"])
    cross = pd.concat([events(pair, nfp.drop(columns=["scan_h1_bp", "scan_rest_bp",
                                                       "pre_ma200_pct"]))[0] for pair in OTHERS])
    others = main[main.release.ne("Payrolls")]
    execution = []
    for key, sample in zip(("Rule", "Ordinary", "All H1 down"), (signal, ordinary, all_down)):
        for entry in ("now", "delay"):
            net = sample[entry + "_net_pips"].dropna()
            execution.append(dict(sample=key, entry_ny="09:30" if entry == "now" else "09:35",
                                  n=len(net), positive=int(net.gt(0).sum()), mean_pips=net.mean(),
                                  median_pips=net.median(), sum_pips=net.sum(), minimum=net.min(),
                                  maximum=net.max(), missing=len(sample)-len(net)))
    tables = {"sources": sources, "payrolls": primary, "crosses": cross,
              "historical": history.drop(columns=["surprise"]), "other_releases": others,
              "fresh": fresh(primary, cross, others, history),
              "matches": matched(primary), "fragility": sensitivity(primary),
              "execution": pd.DataFrame(execution), "today": today(daily)}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(OUT / f"{name}.csv", index=False, float_format="%.6f")
    chart(signal)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-only", action="store_true")
    args = parser.parse_args()
    receipts = fetch()
    if not args.fetch_only:
        build(receipts)
