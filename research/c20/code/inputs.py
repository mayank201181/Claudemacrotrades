"""Pinned calendars, publication timing and source consistency checks for C20."""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import asia
import krin
import calendar_audit
import regionals

ROOT = Path(__file__).resolve().parents[1]
CACHE, TABLES = ROOT / ".cache", ROOT / "tables"
ASOF = pd.Timestamp("2026-12-26T04:55:00Z")
STAGE = "456d79b3b3db3a20efa6e7a19076093e4014301d"
RAW = "https://raw.githubusercontent.com/"
ARCHIVE = ("amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/"
           "forex_factory_history.csv")
STATES = ("omoissy/claims-radar/4e27b1f8a422b367c67d28ae90b8c36179b595a6/"
          "data/sample/release_vintages.parquet")
FIELDS = ["series", "time_utc", "period", "actual", "consensus", "source"]
ZONES = {"JP": "Asia/Tokyo", "CN": "Asia/Shanghai", "US": "America/New_York",
         "KR": "Asia/Seoul", "IN": "Asia/Kolkata"}
# Currency, ForexFactory event, staged calendar title, Investing event for QA.
EVENTS = {
    "jp_ip": ("JPY","Prelim Industrial Production m/m","Industrial Production MoM Prel","Industrial Production (MoM)"),
    "jp_retail": ("JPY","Retail Sales y/y","Retail Sales YoY","Retail Sales (YoY)"),
    "cn_mfg": ("CNY","Manufacturing PMI","NBS Manufacturing PMI","Manufacturing PMI"),
    "cn_nonmfg": ("CNY","Non-Manufacturing PMI","NBS Non Manufacturing PMI","Non-Manufacturing PMI"),
    "us_chicago": ("USD","Chicago PMI","Chicago PMI","Chicago PMI"),
    "us_claims": ("USD","Unemployment Claims","Initial Jobless Claims","Initial Jobless Claims"),
    "us_goods": ("USD","Goods Trade Balance","Goods Trade Balance Adv","Goods Trade Balance"),
    "us_dallas": ("USD",None,"Dallas Fed Manufacturing Index","Dallas Fed Mfg Business Index"),
    "kr_exports": ("KRW",None,"Exports YoY","Exports (YoY)"),
    "kr_cpi": ("KRW",None,"Inflation Rate YoY","CPI (YoY)"),
    "in_iip": ("INR",None,"Industrial Production YoY","Industrial Production (YoY)"),
}
INPUTS = {
    "jp_watch": ("JPY","Economy Watchers Sentiment","Eco Watchers Survey Current"),
    "jp_conf": ("JPY","Consumer Confidence","Consumer Confidence"),
    "jp_flash": ("JPY","Flash Manufacturing PMI","S&P Global Manufacturing PMI Flash"),
    "cn_ip": ("CNY","Industrial Production y/y","Industrial Production YoY"),
    "cn_fai": ("CNY","Fixed Asset Investment ytd/y","Fixed Asset Investment (YTD) YoY"),
    "cn_retail": ("CNY","Retail Sales y/y","Retail Sales YoY"),
    "cn_trade": ("CNY","USD-Denominated Trade Balance","Balance of Trade"),
    "cn_private": ("CNY","RatingDog Manufacturing PMI","RatingDog Manufacturing PMI"),
    "cn_services": ("CNY","RatingDog Services PMI","RatingDog Services PMI"),
    "cn_flash": ("CNY","Caixin Flash Manufacturing PMI",None),
    "ny": ("USD","Empire State Manufacturing Index","NY Empire State Manufacturing Index"),
    "philly": ("USD","Philly Fed Manufacturing Index","Philadelphia Fed Manufacturing Index"),
    "richmond": ("USD","Richmond Manufacturing Index","Richmond Fed Composite Index"),
    "kc": ("USD",None,"Kansas Fed Composite Index"),
    "flash": ("USD","Flash Manufacturing PMI","S&P Global Manufacturing PMI Flash"),
    "dallas": ("USD",None,"Dallas Fed Manufacturing Index"),
    "adp_week": ("USD","ADP Weekly Employment Change","ADP Employment Change Weekly"),
    "us_import": ("USD","Import Prices m/m","Import Prices MoM"),
    "us_retail": ("USD","Retail Sales m/m","Retail Sales MoM"),
    "us_trade": ("USD","Trade Balance","Balance of Trade"),
}


def fetch():
    CACHE.mkdir(exist_ok=True)
    TABLES.mkdir(exist_ok=True)
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=.5, status_forcelist=[429,500,502,503,504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    for key, location, sha in [
        ("ff.csv", ARCHIVE, "bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5"),
        ("us.csv", "us", "249c1efb56c8977facff466f8400d220a6915cca166df4f42aa0b90d3104d6a8"),
        ("nonus.csv", "nonus", "dfaea09cc501479a96d4c908cb94781d0a1bf954e4d426eff971d3de22437831"),
        ("vintages.parquet", STATES, "6637afb05c2a537f0789fca2cafc5b2b939a034f21f47a10da017b5e5e209524"),
    ]:
        path = CACHE / key
        if path.exists():
            data = path.read_bytes()
        elif location in ("us","nonus"):
            filename = f"us_surveys/{location}_calendar_tradingview_20261226.csv"
            data = subprocess.check_output(["git","show",f"{STAGE}:{filename}"], cwd=ROOT)
        else:
            try:
                res = session.get(RAW + location, timeout=90)
                res.raise_for_status()
            except requests.RequestException:
                # Both public endpoints identify the same pinned blob. Keep
                # verifying the byte digest, regardless of transport.
                owner, repo, commit, file = location.split("/", 3)
                res = session.get(f"https://api.github.com/repos/{owner}/{repo}/contents/{file}",
                                  params={"ref":commit},
                                  headers={"Accept":"application/vnd.github.raw+json"},timeout=90)
                res.raise_for_status()
            data = res.content
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"Source changed for {key}")
        if not path.exists():
            path.write_bytes(data)


def _numeric(s):
    return pd.to_numeric(s.astype("string").str.replace(",", "", regex=False)
                         .str.replace(r"[%KBT]$", "", regex=True), errors="raise").astype(float)


def _date(stamp, country):
    return stamp.dt.tz_convert(ZONES[country]).dt.tz_localize(None)


def _ref(series, local):
    m = local.dt.to_period("M")
    if series == "us_claims":
        offset = (local.dt.weekday - 5) % 7
        return (local - pd.to_timedelta(offset, unit="D")).dt.strftime("%Y-%m-%d")
    if series in ("us_dallas","dallas"):
        # The May 2021 survey followed Memorial Day on June 1.
        return (m - (local.dt.day < 10).astype(int)).astype(str)
    if series == "jp_retail":
        return (m - 1 - (local.dt.day < 10).astype(int)).astype(str)
    if series == "jp_conf":
        return (m - (local.dt.day <= 22).astype(int)).astype(str)
    if series in ("jp_ip","jp_watch","us_goods","us_import","us_retail","us_trade"):
        periods = (m-1).astype(str)
        if series == "us_goods":
            # Investing embeds the actual reference month for these delayed prints.
            for d, p in [("2019-02-27","2018-12"),("2019-05-03","2019-03")]:
                periods.loc[local.dt.strftime("%Y-%m-%d").eq(d)] = p
        return periods
    if series in ("cn_mfg","cn_nonmfg"):
        return (m - (local.dt.day < 15).astype(int)).astype(str)
    # China hard data and earlier private PMIs map to NBS publication reference
    # month, never to a release whose UTC timestamp they follow.
    return m.astype(str)


def _crosscheck(series, ff, alt, name, issues, checks):
    if ff.empty or alt.empty:
        return
    j = pd.merge_asof(ff.sort_values("time_utc"), alt.sort_values("time_utc")
                      .rename(columns={"time_utc":"alt_time"}), left_on="time_utc",
                      right_on="alt_time", tolerance=pd.Timedelta(hours=2),
                      direction="nearest", suffixes=("","_alt")).dropna(subset=["alt_time"])
    a = (j.actual - j.actual_alt).abs()
    b = (j.consensus - j.consensus_alt).abs()
    dt = (j.time_utc - j.alt_time).dt.total_seconds().abs()/60
    # Trade in USD bn differs by precision. Other target units are identical.
    tol = .051 if series == "us_goods" else 1e-6
    checks.append([series,name,len(j),int((dt==0).sum()),int((dt<=15).sum()),int(a.count()),
                   int((a<=tol).sum()),int(b.count()),int((b<=tol).sum())])
    for r in j.loc[(a>tol) | (dt>15)].itertuples():
        issues.append([series,r.time_utc,name,"print difference or >15m clock difference",
                       f"keep FF, alt minus FF {r.actual_alt-r.actual:+.4g}, alt {r.alt_time.isoformat()}"])


def _state_breadth(claims):
    d = pd.read_parquet(CACHE / "vintages.parquet")
    d = d.loc[d.metric.eq("initial_claims") & d.status.eq("advance") & d.value.notna()]
    d = d.copy()
    d["period"] = d.week_ending.dt.strftime("%Y-%m-%d")
    d["released"] = d.release_date.dt.strftime("%Y-%m-%d")
    known = claims[["period","time_utc"]].copy()
    known["released"] = _date(known.time_utc,"US").dt.strftime("%Y-%m-%d")
    d = d.merge(known, on=["period","released"], how="inner", validate="many_to_one")
    past = d[["state","week_ending","value","time_utc"]].copy()
    past.week_ending += pd.Timedelta(weeks=52)
    pairs = d.merge(past, on=["state","week_ending"], validate="one_to_one", suffixes=("","_old"))
    if not (pairs.time_utc_old < pairs.time_utc).all():
        raise ValueError("state vintage inversion")
    pairs["higher"] = (pairs.value > pairs.value_old).astype(float)
    v = pairs.groupby(["week_ending","time_utc"], as_index=False).agg(
        actual=("higher","mean"), states=("state","size"), url=("source_url","first"))
    v["period"] = (v.week_ending + pd.Timedelta(days=7)).dt.strftime("%Y-%m-%d")
    v = v.loc[v.states >= 40].copy()
    v["series"] = "state_breadth"
    v["source"] = "DOL advance • " + v.states.astype(str) + " pairs • " + v.url
    v["consensus"] = np.nan
    v[["period","time_utc","states","url"]].to_csv(TABLES / "state_clocks.csv",index=False)
    return v[FIELDS]


def _adp(adp, claims):
    rows = []
    for event in claims.itertuples():
        days = (event.time_utc - adp.time_utc).dt.total_seconds()/86400
        known = adp.loc[(days > 5) & (days <= 14)].sort_values("time_utc")
        if len(known):
            rows.append(known.tail(1).assign(period=event.period))
    return pd.concat(rows, ignore_index=True)[FIELDS]


def build():
    fetch()
    issues, checks, current, targets, inputs = [], [], [], [], []
    f = pd.read_csv(CACHE/"ff.csv", names="time_utc currency impact event actual consensus last".split())
    f["time_utc"] = pd.to_datetime(f.time_utc, utc=True)
    v = pd.concat([pd.read_csv(CACHE/"us.csv").assign(country="US"),
                   pd.read_csv(CACHE/"nonus.csv")], ignore_index=True)
    v["time_utc"] = pd.to_datetime(v.date, utc=True)
    v["consensus"] = v.forecast
    inv = krin.get_investing()
    inv["time_utc"] = pd.to_datetime(inv.DateTime,utc=True) + pd.Timedelta(hours=4)
    inv = inv.rename(columns={"Actual":"actual","Forecast":"consensus"})
    added = regionals.load()
    for name, spec in (EVENTS | INPUTS).items():
        ccy, ff_name, tv_name = spec[:3]
        country = ccy[:2]
        tv = v.loc[(v.country == country) & v.title.eq(tv_name)].sort_values("time_utc").copy()
        if name in EVENTS:
            nxt = tv.loc[(tv.time_utc > ASOF) & (tv.time_utc <= pd.Timestamp("2027-01-01T00:00:00Z"))]
            assert len(nxt)==1 and nxt.actual.isna().all(), (name, nxt)
            nxt = nxt.iloc[0]
            stamp = "2026-12-26T03:42:04Z" if country=="US" else "2026-12-26T04:38:40Z"
            current.append([name,nxt.time_utc,nxt.time_utc.tz_convert("Asia/Singapore"),
                            nxt.period,nxt.consensus,nxt.previous,nxt.source,nxt.id,stamp])
        if name in krin.TARGETS:
            continue
        ff = f.loc[(f.currency==ccy) & f.event.eq(ff_name)].copy()
        ff["source"] = "FF 708acbc • " + str(ff_name)
        ff["actual"], ff["consensus"] = _numeric(ff.actual), _numeric(ff.consensus)
        ff["series"] = name
        ff["period"] = _ref(name,_date(ff.time_utc,country))
        tv["series"] = name
        tv["source"] = "TV 456d79b • " + tv.source.fillna("") + " • " + tv.id.astype(str)
        tv["period"] = _ref(name,_date(tv.time_utc,country))
        if name == "adp_week":
            tv["actual"] = tv.actual/1000  # staged in persons, FF in thousands
        if name == "us_claims":
            assert (tv.loc[tv.actual.notna(), "actual"] > 100).all()
        future = (tv.time_utc > ASOF) & (tv.time_utc <= pd.Timestamp("2027-01-01T00:00Z"))
        for row in tv.loc[(tv.time_utc <= ASOF) & tv.actual.isna()].itertuples():
            issues.append([name,row.time_utc,"TV","blank actual","discard"])
        tv = tv.loc[((tv.time_utc <= ASOF) & tv.actual.notna()) | (future & (name in EVENTS))].copy()
        if name in EVENTS or name in ("dallas","kc"):
            title = (EVENTS[name][3] if name in EVENTS else
                     ("KC Fed Composite Index" if name == "kc" else "Dallas Fed Mfg Business Index"))
            alt = inv.loc[inv.Currency.eq(ccy) & inv.Event.str.startswith(title, na=False)].copy()
            if name == "jp_ip":
                alt = alt.loc[alt.Time.eq("19:50")].copy()
            alt["series"] = name
            alt["period"] = _ref(name, _date(alt.time_utc,country))
            alt["source"] = "Investing 6e6b463 • " + title
            alt["actual"], alt["consensus"] = _numeric(alt.actual), _numeric(alt.consensus)
            if name in ("us_dallas","dallas","kc"):
                ff = alt.loc[alt.actual.notna()].copy()
            else:
                _crosscheck(name,ff[FIELDS],alt[FIELDS],"Investing",issues,checks)
                _crosscheck(name,ff[FIELDS],tv[FIELDS],"TradingView",issues,checks)
        if name == "us_goods":
            # A shutdown can replace the advance read with the full trade report.
            simultaneous = ff.time_utc.isin(f.loc[(f.currency=="USD") & f.event.eq("Trade Balance"),"time_utc"])
            for row in ff.loc[simultaneous].itertuples():
                issues.append([name,row.time_utc,"FF","coincides with full trade report","omit as advance"])
            ff = ff.loc[~simultaneous].copy()
        if name == "us_claims":
            bad = ff.consensus.isna()
            for row in ff.loc[bad].itertuples():
                issues.append([name,row.time_utc,"FF","shutdown backlog, missing survey","omit"])
            ff = ff.loc[~bad].copy()
        if name == "adp_week":
            tv = tv.loc[tv.time_utc > ff.time_utc.max()]
        else:
            tv = tv.loc[~tv.period.isin(ff.period)]
        data = pd.concat([ff[FIELDS], tv[FIELDS]],ignore_index=True).sort_values("time_utc")
        if name in ("us_dallas", "dallas", "kc"):
            data = regionals.fill(data, added, name, issues)
        if name in EVENTS:
            targets.append(data.rename(columns={"series":"release"}))
        elif name == "adp_week":
            adp = data
        else:
            inputs.append(data)
    kt, kx = krin.build()
    targets.append(kt)
    t = pd.concat(targets, ignore_index=True).sort_values(["release","time_utc"]).reset_index(drop=True)
    adp = calendar_audit.early_us(t, adp, issues)
    calendar_audit.japan(t, issues)
    t = t.sort_values(["release","time_utc"]).reset_index(drop=True)
    claims = t.loc[t.release.eq("us_claims")].copy()
    inputs.extend([_adp(adp,claims),_state_breadth(claims),asia.build(),kx])
    x = pd.concat(inputs, ignore_index=True).sort_values(["series","time_utc"]).reset_index(drop=True)
    if t.duplicated(["release","period"]).any():
        raise ValueError(t[t.duplicated(["release","period"],keep=False)])
    assert set(t.release.unique()) == set(EVENTS)
    d = x[x.series.eq("dallas")].set_index("period")
    dd = t[t.release.eq("us_dallas") & t.actual.notna()].set_index("period")
    assert len(dd) == len(d) == 143
    for col in ("time_utc","actual","consensus"):
        pd.testing.assert_series_equal(dd[col],d[col])
    assert not x.duplicated(["series","period","time_utc"]).any()
    assert x.time_utc.max() <= ASOF
    assert t.loc[t.actual.isna()].shape[0]==len(EVENTS)
    assert t.loc[t.time_utc>ASOF,"actual"].isna().all()
    live = pd.DataFrame(current,columns=["release","time_utc","singapore","reference","consensus",
                                        "last","agency","calendar_id","snapshot_utc"])
    assert set(t.loc[t.actual.isna(),"time_utc"]) == set(live.time_utc)
    live = calendar_audit.check_week(live, t, ASOF)
    live.sort_values("time_utc").to_csv(TABLES/"calendar.csv",index=False)
    pd.DataFrame(checks,columns=["release","second_source","paired","same_minute","within_15m",
        "print_pairs","prints_agree","forecast_pairs","forecasts_agree"]).to_csv(TABLES/"crosscheck.csv",index=False)
    pd.DataFrame(issues,columns=["series","time_utc","source","issue","decision"]).to_csv(
        TABLES/"exceptions.csv",index=False)
    for frame, name, col in [(t,"events","release"),(x,"features","series")]:
        frame.to_csv(CACHE / f"{name}.csv", index=False)
        summary = frame.groupby([col]).agg(n=("actual","count"), forecasts=("consensus","count"),
                                           first=("time_utc","min"), last=("time_utc","max"))
        summary.to_csv(TABLES/f"{name}_coverage.csv")
    return t,x


if __name__ == "__main__":
    targets, earlier = build()
    print(targets.groupby("release").agg({"actual":"count","consensus":"count"}))
    print(earlier.groupby("series").agg({"actual":"count","consensus":"count"}))
