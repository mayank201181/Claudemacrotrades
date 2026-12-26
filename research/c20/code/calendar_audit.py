"""Current survey dispersion and first-vintage checks. No forecast fitting."""
from __future__ import annotations

from datetime import timedelta
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import asia

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "tables"
NEWS_PIN = "55db39372964ca02da1e4af91f8e8fb916b96576"
ADP_CHECKS = [
    ("08", "20261208211502532800", "872a3696836ef3ee8e839c7e79768b3737360252e3b4a318d3c62e87b905a4a8"),
    ("15", "20261215211502624800", "d7a8df89a5ee91a1242b454730dd1f7d8d8e0bd1836271b0a856be6176a9b717"),
    ("22", "20261222211502564800", "e67d9f12a0d002f04ef8a98ea60b9d50fcda625ae9ea0d871759a084942279ec"),
]
CLAIM_CHECKS = [
    ("10","20261210213002874800","371733f13e35e8f307ee3265cfdc5726aba8708efc3c661a0896f552dcb05aca"),
    ("17","20261217213006180800","566f0699a9a56b6e058abe0da449836037a9697dd26d0c073be043151d132f8c"),
    ("23","20261223215237070800","9333779497a833146a27c8bf7dfd46b83366450d168ffe5f845c79011b7c64d5"),
]
FIRM = {
    "MFB": ("QuarkFX/forex-economic-calendar", "b465688a0e3763f8d195edf8a917c8875a2c4cc8",
            "output/myfxbook_21days.json", "2026-12-26T02:01:26Z",
            "9c59180b21e27d853c2c5491ac2c69ff93d1cbe6f60690dafae295bd7073d9ad"),
    "FXS": ("catchymangos/-trmnl-fxstreet-calendar", "5237c4af318320c5e09c36b146b7481c7e001de9",
            "docs/calendar.json", "2026-12-26T02:01:52Z",
            "e8d7159a2a89849d2c96475af08b530c54b1ff93ae41a9afbb08bd528d926578"),
}
NAMES = {
    "jp_ip": ("Industrial Production MoM (Nov)", "Industrial Production (MoM)"),
    "jp_retail": ("Retail Sales YoY (Nov)", "Retail Trade (YoY)"),
    "cn_mfg": ("NBS Manufacturing PMI (Dec)", "NBS Manufacturing PMI"),
    "cn_nonmfg": ("NBS Non Manufacturing PMI (Dec)", "NBS Non-Manufacturing PMI"),
    "us_chicago": ("Chicago PMI (Dec)", "Chicago PMI"),
    "us_claims": ("Initial Jobless Claims (Dec/26)", "Initial Jobless Claims"),
    "us_goods": ("Goods Trade Balance (Nov)", "Goods Trade Balance"),
    "us_dallas": ("Dallas Fed Manufacturing Index (Dec)", "Dallas Fed Manufacturing Business Index"),
    "kr_cpi": (None, "Consumer Price Index Growth (YoY)"),
    "kr_exports": (None, None),
    "in_iip": (None, "Industrial Output"),
}


def snapshot(name):
    repo, pin, file, stamp, digest = FIRM[name]
    target = ROOT / ".cache" / "qa" / (repo.split("/")[0] + "_" + file.split("/")[-1])
    target.parent.mkdir(exist_ok=True,parents=True)
    if not target.exists():
        url = f"https://api.github.com/repos/{repo}/contents/{file}?ref={pin}"
        client = requests.Session()
        retry = Retry(total=4, backoff_factor=.5, status_forcelist=[429,500,502,503,504])
        client.mount("https://", HTTPAdapter(max_retries=retry))
        r = client.get(url, headers={"Accept":"application/vnd.github.raw+json"}, timeout=50)
        r.raise_for_status()
        target.write_bytes(r.content)
    raw = target.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{repo} calendar changed")
    content = json.loads(raw)
    if name == "MFB":
        assert content["updated_at"] == stamp
        content = content["events"]
    return content


def numeral(value):
    if value in ("", None):
        return np.nan
    return float(re.sub(r"[%$KB,]", "", str(value)))


def check_week(live, t, asof):
    """Staged forecasts have priority. Preserve source of every replacement."""
    checks = []
    for num, provider in enumerate(("MFB", "FXS")):
        records = snapshot(provider)
        repo, pin, file, stamp, _ = FIRM[provider]
        assert pd.Timestamp(stamp) < asof
        for item in live.itertuples():
            name = NAMES[item.release][num]
            for event in records:
                if not name or event.get("title",event.get("name")) != name:
                    continue
                if event["country"][:2].lower() != item.release[:2]:
                    continue
                when = pd.Timestamp(event.get("datetime",event.get("date_utc")))
                if abs(when - item.time_utc) > timedelta(days=1):
                    continue
                assert not event["actual"]
                checks.append(dict(release=item.release, source=provider, snapshot_utc=stamp,
                                   time_utc=when, staged_time_utc=item.time_utc, same_time=when==item.time_utc,
                                   value=numeral(event["consensus"]), staged=item.consensus,
                                   previous=numeral(event["previous"]), event_id=event["id"],
                                   url=f"https://github.com/{repo}/blob/{pin}/{file}"))
    df = pd.DataFrame(checks).sort_values(["release","source"])
    assert not df.duplicated(["release","source"]).any()
    df.to_csv(TABLES/"calendar_checks.csv",index=False)
    live["staged_consensus"] = live.consensus
    live["source"] = "TradingView"
    for i, event in live.loc[live.consensus.isna()].iterrows():
        can = df[(df.release == event.release) & df.same_time & df.value.notna()]
        live.loc[i,"source"] = "none"
        if not len(can):
            continue
        row = can.iloc[0]
        live.loc[i, ["consensus","source","snapshot_utc"]] = [row.value,row.source,row.snapshot_utc]
        ix = (t.release == event.release) & t.time_utc.eq(event.time_utc)
        assert ix.sum() == 1 and t.loc[ix, "actual"].isna().all()
        t.loc[ix, "consensus"] = row.value
        t.loc[ix, "source"] = row.source + " • " + row.event_id
    return live


def early_us(t, adp, issues):
    """Audit the three available December ADP and UI headlines against the tape."""
    audit = []
    for group, checks in [("adp_week", ADP_CHECKS), ("us_claims", CLAIM_CHECKS)]:
        for day, code, digest in checks:
            dt = f"2026-12-{day}"
            url = f"https://raw.githubusercontent.com/448776129/news-aggregator/{NEWS_PIN}/data/{dt}/finance.json"
            raw = asia._pinned(dt+"_finance.json",url,digest)
            item = next(j for j in json.loads(raw)["items"] if j["id"] == "jin10:"+code)
            stamp = pd.Timestamp(item["published_at"]).tz_convert("UTC")
            new = round(10 * float(re.search(r"(\d+(?:\.\d+)?)万人",item["title"])[1]), 6)
            if group == "us_claims":
                frame = t
                ix = t.release.eq(group) & t.time_utc.dt.strftime("%Y-%m-%d").eq(dt)
            else:
                frame = adp
                ix = adp.time_utc.dt.strftime("%Y-%m-%d").eq(dt)
                if ix.sum() > 1:
                    off = ix & adp.time_utc.dt.hour.ne(13)
                    for row in adp[off].itertuples():
                        issues.append([group,row.time_utc,"TV","orphan time, earlier reference week","omit"])
                    adp = frame = adp.loc[~off].copy()
                    ix = adp.time_utc.dt.strftime("%Y-%m-%d").eq(dt)
            assert ix.sum()==1
            old = frame.loc[ix, "actual"].item()
            event = frame.loc[ix, "time_utc"].item()
            assert event <= stamp < event + timedelta(minutes=30)
            frame.loc[ix, "actual"] = new
            if group == "adp_week":
                frame.loc[ix, "time_utc"] = stamp
            frame.loc[ix, "source"] = "Jin10 " + code + " • TV clock"
            audit.append([group, event, stamp, old, new, code, url])
            if new != old:
                issues.append([group,event,"Jin10","staged actual revised",f"replace {old} with first {new}"])
    pd.DataFrame(audit,columns=["series","release_utc","report_utc","staged_k","first_k","id","url"]).to_csv(
        TABLES/"us_first_prints.csv", index=False)
    return adp


def japan(t, issues):
    for row in asia.first_print_overrides().itertuples():
        ix = (t.release == row.series) & t.period.eq(row.period) & t.time_utc.eq(row.time_utc)
        if not ix.any():
            assert row.period in ("2026-02", "2026-03")
            t.loc[len(t), ["release", "time_utc", "period", "actual", "consensus", "source"]] = [
                row.series, row.time_utc, row.period, row.actual, row.consensus, row.source]
            issues.append([row.series, row.time_utc, row.source, "gap in main archives",
                           "restore first print and forecast"])
            continue
        assert ix.sum()==1 and t.loc[ix,"source"].item().startswith("TV")
        old = t.loc[ix,"actual"].item()
        if old != row.actual:
            issues.append([row.series,row.time_utc,row.source,"staged actual revised",
                           f"replace {old} with first {row.actual}"])
        t.loc[ix, "actual"] = row.actual
        t.loc[ix, "source"] = row.source + " • TV survey"
