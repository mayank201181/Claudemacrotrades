"""Public event adapters and non-forward-filled, as-of joins for C19."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
from io import BytesIO
import json
import subprocess
import urllib.request
import numpy as np
import pandas as pd

from engine import KEY, PARTS, REGIONS, normalisers, standardise, target_state

ROOT = Path(__file__).resolve().parents[1]
TABLES, CACHE = ROOT / "tables", ROOT / ".cache"
PIN = "7792980b2258142f7fba1bf44e82f86581b2423a"
MAIN = "a28803bcdddeea3c71127f76d978b07bfe0467f2"
TASK = "astra_tasks/C19_ism_surprise_lean_2026-12-26.md"
TASK_HASH = "285ea087a3d05f3d47994999a2e6a0d841d9175146fd8492f32f4bc6f2d27753"
TV = "us_surveys/us_calendar_tradingview_20261226.csv"
ASOF = pd.Timestamp("2026-12-26T03:45:00Z")
NOW = "2026-12"
NY = "America/New_York"
RAW = "https://raw.githubusercontent.com/"
Q = RAW + "QuarkFX/forex-economic-calendar/b465688a0e3763f8d195edf8a917c8875a2c4cc8/output/"
IND = (RAW + "LiveMacroEval/LiveMacroEval/ef52f2ce115ad3c8020ae591b04e60ec5a08ed2c/"
       "Results/benchmark_econ/external_data_2026_04_16/processed/ism_")
PUBLIC = {
    "ff.csv": (RAW + "amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/forex_factory_history.csv",
               "bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5"),
    "ff_16dec.json": (
        RAW + "QuarkFX/forex-economic-calendar/9c25ec4257f06e4faa527120ceba71f12b96be22/output/forexfactory_21days.json",
        "c15cf304e41884efc818daee7cfc81d7eaa8618b087c09763af34b49cbb0157b"),
    "ff_dec.json": (Q + "forexfactory_21days.json",
                    "5a71a252e91c174d3de359cc8853ba3f6703723aa0bf681ab854719bd3af2b58"),
    "mfb_dec.json": (Q + "myfxbook_21days.json",
                     "9c59180b21e27d853c2c5491ac2c69ff93d1cbe6f60690dafae295bd7073d9ad"),
    "ind_manufacturing.csv": (IND + "manufacturing_investing_calendar_history.csv",
                              "9ad864208e7142cbf8e1760876a8410c1fcb2f1fcc8c8ebd682dbb2a8c535777"),
    "ind_services.csv": (IND + "services_investing_calendar_history.csv",
                         "ce41656734f23855e0ac1910ef78279d7a946d5f1769a326f016dd447d04ce62")}
FF = {"M": "ISM Manufacturing PMI", "S": "ISM Services PMI", "prices": "ISM Manufacturing Prices",
      "NY": "Empire State Manufacturing Index", "PHL": "Philly Fed Manufacturing Index",
      "RIC": "Richmond Manufacturing Index", "chicago": "Chicago PMI",
      "Mflash": "Flash Manufacturing PMI", "Sflash": "Flash Services PMI",
      "confidence": "CB Consumer Confidence", "michigan": "Prelim UoM Consumer Sentiment",
      "nfib": "NFIB Small Business Index", "claims": "Unemployment Claims",
      "adp": "ADP Non-Farm Employment Change", "jolts": "JOLTS Job Openings",
      "retail": "Retail Sales m/m"}
TV_MAP = {**FF, "NY": "NY Empire State Manufacturing Index", "PHL": "Philadelphia Fed Manufacturing Index",
          "RIC": "Richmond Fed Composite Index", "DAL": "Dallas Fed Manufacturing Index",
          "KC": "Kansas Fed Composite Index", "SRIC": "Richmond Fed Services Revenues Index",
          "SDAL": "Dallas Fed Services Revenues Index", "Mflash": "S&P Global Manufacturing PMI Flash",
          "Sflash": "S&P Global Services PMI Flash", "michigan": "Michigan Consumer Sentiment Prel",
          "nfib": "NFIB Business Optimism Index", "claims": "Initial Jobless Claims",
          "adp": "ADP Employment Change", "jolts": "JOLTs Job Openings", "retail": "Retail Sales MoM"}
CONTEXT = ("confidence", "michigan", "nfib", "claims", "adp", "jolts", "retail", "prices")
MFB = {"KC": "mfb_318939", "SNY": "mfb_318756", "SRIC": "mfb_319183",
       "DAL": "mfb_319648", "SDAL": "mfb_319688", "RIC": "mfb_319182"}


def write(frame, name):
    TABLES.mkdir(exist_ok=True)
    frame.to_csv(TABLES / (name + ".csv"), index=False, float_format="%.12g")


def gitfile(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)


def public(name):
    CACHE.mkdir(exist_ok=True)
    path, (url, digest) = CACHE / name, PUBLIC[name]
    if not path.exists():
        with urllib.request.urlopen(url, timeout=90) as stream:
            data = stream.read()
        assert sha256(data).hexdigest() == digest, name
        path.write_bytes(data)
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Source digest changed for {name}")
    return data


def archives():
    assert sha256(gitfile(MAIN, TASK)).hexdigest() == TASK_HASH
    f = pd.read_csv(BytesIO(public("ff.csv")), header=None, dtype=str,
                    names=["utc", "fx", "impact", "title", "actual", "consensus", "prior"])
    f = f[(f.fx == "USD") & f.title.isin(FF.values())].copy()
    f["key"] = f.title.map({v:k for k,v in FF.items()})
    for k in ("actual", "consensus", "prior"):
        # Percent in points, ADP and claims in thousands, JOLTS in millions.
        x = f[k].str.replace(",", "", regex=False)
        num = pd.to_numeric(x.str.rstrip("KM%"), errors="coerce")
        num.loc[x.str.endswith("M", na=False) & f.key.isin(["adp", "claims"])] *= 1000
        num.loc[x.str.endswith("K", na=False) & (f.key == "jolts")] /= 1000
        f[k] = num
    f["utc"] = pd.to_datetime(f.utc, utc=True)
    f["month"] = f.utc.dt.strftime("%Y-%m")
    f["source"] = "FF"
    tv = pd.read_csv(BytesIO(gitfile(PIN, TV)), dtype={"id":str})
    tv = tv[tv.title.isin(TV_MAP.values())].rename(
        columns={"forecast":"consensus", "date":"utc", "previous":"prior"}).copy()
    tv["key"] = tv.title.map({v:k for k,v in TV_MAP.items()})
    tv["utc"] = pd.to_datetime(tv.utc, utc=True)
    tv["source"] = "TV"
    tv["month"] = tv.period.str.replace(".", "", regex=False).map(
        lambda s: pd.to_datetime(s, format="%b %Y", errors="coerce")).dt.strftime("%Y-%m")
    return f.sort_values("utc"), tv.sort_values("utc")


def audit(ff, tv):
    files = [dict(file=k, url=v[0], sha256=v[1]) for k, v in PUBLIC.items()]
    files.append(dict(file=TV, url="https://github.com/mayank201181/Claudemacrotrades/blob/"+PIN+"/"+TV,
                      sha256=sha256(gitfile(PIN, TV)).hexdigest()))
    write(pd.DataFrame(files), "calendar_sources")
    # Independent timestamp, actual, forecast columns. Preserve poll differences.
    ff2 = ff.copy()
    ff2["day"] = ff2.utc.dt.date
    fields = ["key", "utc", "actual", "consensus"]
    aux = [tv.loc[tv.actual.notna(), fields + ["source"]]]
    for name, t in [("manufacturing","M"), ("services","S")]:
        v = pd.read_csv(BytesIO(public("ind_"+name+".csv")))
        aux.append(pd.DataFrame(dict(key=t, source="Investing via LiveMacroEval",
                                     utc=pd.to_datetime(v.release_timestamp_utc, utc=True),
                                     actual=v.actual_raw, consensus=v.forecast)))
    a = pd.concat(aux)
    a["day"] = a.utc.dt.date
    check = ff2[fields + ["day"]].merge(a, on=["key", "day"], suffixes=("_ff","_other"))
    for k in ("actual", "consensus"):
        check[k+"_difference"] = (check[k+"_ff"] - check[k+"_other"]).round(6)
    check["clock_minutes"] = (check.utc_ff - check.utc_other).dt.total_seconds()/60
    write(check.sort_values(["day","key","source"]), "crosscheck")
    bad = []
    for r in ff.itertuples():
        msg = None
        if pd.isna(r.actual) or pd.isna(r.consensus):
            msg = "missing actual or poll, no news"
        if r.key in ("M","S","prices") and r.utc.tz_convert(NY).strftime("%H:%M") != "10:00":
            msg = "exceptional clock retained for predictor cut, exclude intraday"
        if r.key == "RIC" and r.month == "2022-06":
            msg = "FF -11 is later prior, use -19 and calendar 14:00 UTC, retain FF poll"
        if r.key == "NY" and r.month == "2019-10":
            msg = "Columbus Day placeholder, use 2019-10-15 12:30 UTC per vintage and supplementary calendar"
        if r.key == "chicago" and r.month == "2020-09":
            msg = "conflicting 08:20 vs 09:45 ET, bound at 09:45, no exact Chicago anchor"
        if r.key == "M" and r.month == "2015-08":
            msg = "use earlier calendar bound 09:25 ET for predictor cut, exclude intraday"
        if r.key == "M" and r.month == "2014-06":
            msg = "FF corrected, use first 53.2, exclude intraday"
        if r.key == "S" and r.month < "2008-02":
            msg = "old business activity series, exclude"
        if r.key == "S" and r.month == "2008-02":
            msg = "new composite released early, use 08:55 ET bound"
        if msg:
            bad.append(dict(key=r.key, utc=r.utc, issue=msg, source="FF"))
    for r in tv[(tv.month == NOW) & tv.key.isin(["M","S","Mflash","Sflash"])].itertuples():
        if pd.isna(r.consensus) or "flash" in r.key:
            bad.append(dict(key=r.key, utc=r.utc, issue="empty duplicate, ignore" if r.key in ("M","S")
                            else "missing flash actual, fill from dated FF", source="TV"))
    for r in check.itertuples():
        if abs(r.actual_difference) > 1.e-6 or r.clock_minutes != 0:
            bad.append(dict(key=r.key, utc=r.utc_ff, source=r.source,
                            issue="calendar disagreement, retain FF, see crosscheck"))
    write(pd.DataFrame(bad).sort_values("utc"), "exceptions")


def december(tv):
    """Primary TV snapshot, only fill its blanks. Single scheduled row per key."""
    qff = {x["title"]:x for x in json.loads(public("ff_dec.json"))["events"] if x["country"] == "USD"}
    mfb = {x["id"]:x for x in json.loads(public("mfb_dec.json"))["events"]}
    keys = ("M", "S", "NY", "PHL", "RIC", "DAL", "KC", "SNY", "SRIC", "SDAL",
            "chicago", "Mflash", "Sflash")
    rows = []
    for key in keys:
        r = tv[(tv.month == NOW) & (tv.key == key)]
        if key in ("M","S"):
            r = r[r.consensus.notna()]
        if len(r):
            assert len(r) == 1, key
            v = r.iloc[0][["utc", "actual", "consensus", "prior", "source"]].to_dict()
        else:
            assert key == "SNY"
            v = dict(actual=np.nan, consensus=np.nan, source="", prior=np.nan)
        extra = mfb[MFB[key]] if key in MFB else qff[FF[key]] if "flash" in key else None
        if key=="RIC":
            # FF posted a pre-release poll. A secondary vendor's "consensus"
            # field can silently pick up an automated forecast.
            extra = qff[FF["RIC"]]
        if extra:
            stamp = pd.Timestamp(extra["datetime"])
            assert v.get("utc", stamp) == stamp
            v["utc"] = stamp
            for k in ("actual", "consensus", "prior"):
                val = extra["previous" if k=="prior" else k]
                if k=="consensus" and extra["id"].startswith("mfb_"):
                    continue
                if pd.isna(v[k]) and val != "":
                    v[k] = float(val)
            v["source"] = (v["source"]+"+"+extra["id"]).strip("+")
        assert not (pd.notna(v["actual"]) and v["utc"] > ASOF)
        rows.append(dict(month=NOW, key=key, **v))
    return pd.DataFrame(rows).set_index("key")


def targets(ff, dec, original=False):
    series = []
    for t in ("M","S"):
        hist = ff[ff.key == t][["utc","actual","consensus","source"]].copy()
        hist["month"] = (hist.utc.dt.tz_localize(None).dt.to_period("M") - 1).astype(str)
        if t == "S":
            hist = hist[hist.month >= "2008-01"].copy()
            hist.loc[hist.month == "2008-01","utc"] = pd.Timestamp("2008-02-05T13:55:00Z")
        else:
            # 09:25 ET is the earlier of two archive clocks. The wire already
            # carries the number at 09:29. This is a cutoff, never a price mark.
            hist.loc[hist.month == "2015-07", "utc"] = pd.Timestamp("2015-08-03T13:25:00Z")
            if not original:
                hist.loc[hist.month == "2014-05", ["actual","source"]] = [53.2,"Reuters initial"]
        hist = pd.concat([hist, dec.loc[[t], hist.columns]], ignore_index=True)
        assert hist.month.tolist() == list(pd.period_range(hist.month.iat[0], NOW, freq="M").astype(str))
        assert hist.consensus.notna().all() and hist.actual.isna().sum() == 1
        series.append(target_state(hist.rename(columns={"utc":"release_utc"})).assign(target=t))
    return pd.concat(series).set_index(KEY).sort_index()


def regional_rows(ff, tv, dec, regional, restore_richmond=False):
    """Consensus surprises always use first prints. Revisions never become news."""
    cols = ["target","month","region","vintage","utc","actual","consensus","clock","source"]
    r = regional.rename(columns={"headline":"actual","release_utc":"utc"}).copy()
    r["utc"] = pd.to_datetime(r.utc, utc=True, format="mixed")
    r["clock"] = r.get("clock", "exact")
    r["source"] = r.get("source", "regional")
    r = r[r.month.between("2006-12", NOW)]
    first = r[r.vintage == "first"][cols+list(PARTS)].copy()
    rev = r[r.vintage == "revised"][cols+list(PARTS)].copy()
    ff3 = ff[ff.key.isin(["NY","PHL","RIC"])].copy()
    # The Columbus Day placeholder precedes the actual October 2019 release.
    october = (ff3.month == "2019-10") & (ff3.key == "NY")
    assert ff3.loc[october,"utc"].iat[0] == pd.Timestamp("2019-10-14 20:00Z")
    ff3.loc[october,"utc"] = pd.Timestamp("2019-10-15 12:30Z")
    ff3.loc[october,"source"] = "FF + dated Investing calendar"
    # Contemporaneous reporting and a second calendar both preserve -19.
    # The -11 in FF appears as the subsequent month's previous figure.
    if not restore_richmond:
        june = (ff3.month == "2022-06") & (ff3.key == "RIC")
        assert ff3.loc[june, "actual"].iat[0] == -11
        ff3.loc[june, ["utc","actual","source"]] = [
            pd.Timestamp("2022-06-28T14:00Z"), -19., "Investing + dated wire, FF poll"]
    tv3 = tv[tv.key.isin(["DAL","KC","SRIC","SDAL"]) & (tv.month >= "2026-07") & (tv.month < NOW) & tv.actual.notna()].copy()
    current = dec.reset_index()
    d = pd.concat([ff3, tv3, current[current.key.isin([*REGIONS,"SNY","SRIC","SDAL"])]])
    d["target"] = np.where(d.key.str.startswith("S"),"S","M")
    d["region"] = d.key.str.removeprefix("S")
    d["clock"], d["vintage"] = "exact", "first"
    idx = KEY + ["region"]
    assert not d.duplicated(idx).any()
    assert not first.duplicated(idx).any() and not rev.duplicated(idx).any()
    supplied = first.set_index(idx)
    first = d[cols].set_index(idx).combine_first(supplied)
    both = d.set_index(idx).index.intersection(supplied.index)
    first.loc[both,"source"] = first.loc[both,"source"] + " + " + supplied.loc[both,"source"].fillna("")
    # Richmond and Dallas service headlines are the district revenue measures.
    service_revenue = ((first.index.get_level_values("target")=="S") &
                       first.index.get_level_values("region").isin(["RIC","DAL"]))
    first.loc[service_revenue,"production"] = first.loc[service_revenue,"actual"]
    # Missing current polls can only be filled by the separate EST ledger.
    # Myfxbook fallback estimates remain confined to vendor_reference.
    rev = rev.set_index(idx)
    # Use a separately verified same-survey timestamp for a revised component.
    for col in ("utc", "clock"):
        rev[col] = first[col].reindex(rev.index).combine_first(rev[col])
    rev["consensus"] = first.consensus.reindex(rev.index)
    rev["source"] = (rev.source.str.split(" + ", regex=False).str[0] + " + " +
                     first.source.reindex(rev.index).fillna(rev.source.str.split(" + ",regex=False).str[-1]))
    both = pd.concat([first.reset_index(), rev.reset_index()], ignore_index=True)
    both["utc"] = pd.to_datetime(both.utc, utc=True)
    return both


def as_records(ff, base, dec, reg, vintage):
    idx = KEY + ["region"]
    first = reg[reg.vintage == "first"].set_index(idx)
    if vintage == "revised":
        revised = reg[reg.vintage == "revised"].set_index(idx)
        regions = revised.combine_first(first)
    else:
        regions = first.copy()
    # Even in revised runs, own-poll news uses original headlines only.
    regions["news_actual"] = first.actual.reindex(regions.index)
    rows = []
    for part in ("actual", *PARTS):
        col = regions.reset_index()
        col["key"] = col.region + ("" if part=="actual" else "."+part)
        if part != "actual":
            col["actual"] = col[part]
            col["news_actual"] = col["consensus"] = np.nan
            # The Richmond headline in FF frequently precedes the separate
            # 10:00 ET component calendar by one minute. Date components at
            # the later bound, without changing the headline or its drift.
            ric = (col.region=="RIC") & (col.target=="M")
            ten = col.utc.dt.tz_convert(NY).dt.normalize().add(pd.Timedelta(hours=10)).dt.tz_convert("UTC")
            adjust = ric & col.utc.lt(ten)
            col.loc[adjust,"utc"] = ten[adjust]
            col.loc[adjust,"clock"] = "bound"
        rows.append(col)
    for t in ("M","S"):
        for k, name in [(t+"flash","flash"),("chicago","chicago")]:
            a = pd.concat([ff[ff.key==k],dec.loc[[k]].reset_index()], ignore_index=True)
            rows.append(a.assign(target=t,key=name,clock="exact",news_actual=a.actual))
    m = base.loc["M"].reset_index().rename(columns={"release_utc":"utc"})
    rows.append(m.assign(target="S", key="mfg_now", clock="exact", news_actual=m.actual))
    fields = KEY + ["key","utc","actual","news_actual","consensus","source","clock"]
    x = pd.concat([x[fields] for x in rows], ignore_index=True)
    x = x.set_index(KEY+["key"]).sort_index()
    assert x.index.is_unique
    # Independent timestamps exist for particular series. A district may
    # release its headline a minute before the component calendar. Take the
    # later evidence without inferring this clock for unrelated components.
    extra = pd.read_csv(TABLES/"regional_components.csv")
    extra["key"] = extra.region+"."+extra.part
    extra = extra.set_index(KEY+["key"],verify_integrity=True)
    if vintage=="first":
        np.testing.assert_allclose(x.loc[extra.index,"actual"],extra.value)
    later = pd.to_datetime(extra.component_utc,utc=True).reindex(x.index)
    changed = later.gt(x.utc)
    x.loc[changed,"utc"] = later[changed]
    x.loc[changed,"clock"] = "bound"
    for t in ("M","S"):
        x.loc[(t,"2020-09","chicago"),["utc","clock"]] = [pd.Timestamp("2020-09-30T13:45Z"), "bound"]
    # For services, use the *later* bound on an uncertain manufacturing
    # release. The earlier bound above protects the manufacturing target.
    x.loc[("S","2015-07","mfg_now"),["utc","clock"]] = [pd.Timestamp("2015-08-03T14:00Z"), "bound"]
    return x


def prepare(base, raw):
    """One release-time check per candidate. Late values cannot enter z history."""
    keys = sorted(set(raw.index.get_level_values("key")))
    idx = pd.MultiIndex.from_tuples([(t,m,k) for t,m in base.index for k in keys],
                                    names=KEY+["key"])
    obs = raw.reindex(idx).join(base[["release_utc"]])
    obs["snapshot_utc"] = pd.to_datetime(obs.index.get_level_values("month")+"-26T03:45:00Z", utc=True)
    obs["eligible"] = obs.utc.notna() & obs.utc.lt(obs.release_utc) & obs.actual.notna()
    obs["early"] = (obs.eligible & obs.utc.le(obs.snapshot_utc) &
                    ~obs.index.get_level_values("key").str.split(".").str[0].isin(["DAL","chicago","mfg_now"]))
    obs["raw_actual"] = obs.actual
    obs.loc[~obs.eligible, ["actual","news_actual"]] = np.nan
    # Revised levels and first-print news need separate histories.
    def stats(g):
        original = normalisers(g.assign(actual=g.news_actual))
        z = normalisers(g)
        for col in ["news_mean","news_sd","news_n"]:
            z[col] = original[col]
        return z
    normal = pd.concat([stats(g) for _,g in obs.groupby(level=["target","key"])]).sort_index()
    return normal


def information(norm, stage):
    x = norm.copy()
    if stage == "snapshot":
        x.loc[~x.early, ["actual", "news_actual"]] = np.nan
    return standardise(x)


def assemble(original=False, region=None, audit_files=True, restore_richmond=False):
    ff, tv = archives()
    if audit_files:
        audit(ff, tv)
    dec = december(tv)
    base = targets(ff, dec, original)
    if region is None:
        import regional
        region = regional.load()
    reg = regional_rows(ff, tv, dec, region, restore_richmond)
    data = {v:prepare(base, as_records(ff, base, dec, reg, v)) for v in ("first","revised")}
    candidates = data["first"]
    mask = candidates.eligible & candidates.index.get_level_values("key").isin([*REGIONS,"chicago"])
    last = candidates[mask].reset_index().sort_values("utc").drop_duplicates(KEY,keep="last")
    # If the final event has only an upper bound, don't fall back to an older mark.
    anchor = last[last.clock=="exact"].set_index(KEY).utc
    base["anchor_utc"] = anchor.reindex(base.index)
    if audit_files:
        logs = []
        for v, frame in data.items():
            x = frame.reset_index()
            x = x[x.raw_actual.notna() | (x.month == NOW)].copy()
            x["reason"] = np.select([x.raw_actual.isna(),x.utc.isna(),~x.eligible,x.early],
                                    ["blank","unknown clock","late","early"],default="final only")
            logs.append(x[KEY+["key","utc","release_utc","clock","source","eligible","early","reason",
                              "raw_actual","actual","previous","consensus","news_actual","actual_n","news_n"]]
                        .assign(vintage=v))
        write(pd.concat(logs), "timing")
    return base, data, region
