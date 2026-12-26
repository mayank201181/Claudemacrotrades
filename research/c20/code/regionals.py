"""Restore missing Dallas and KC reports using contemporaneous public calendar captures."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from asia import _pinned

ROOT = Path(__file__).resolve().parents[1]


def _obeya(raw, series, event):
    title = "达拉斯联储商业活动指数" if series == "dallas" else "堪萨斯联储制造业综合指数"
    text = raw.decode().replace("\r\n ", "").replace("\n ", "")
    dt = event.tz_convert("Asia/Shanghai").strftime("%Y%m%dT%H%M%S")
    block, = [v for v in text.split("BEGIN:VEVENT") if title in v and "DTSTART:"+dt in v]
    uid = re.search(r"UID:(\d+)", block)[1]
    a, c = [re.search(k + r":\s*([.\d-]+)", block)[1] for k in ("今值", "预期")]
    return uid, a, c


def _parse(row):
    stamp, event = pd.Timestamp(row.archive_utc), pd.Timestamp(row.event_utc)
    mfb = row.provider == "MFB"
    suffix = ".json" if mfb else ".ics"
    raw = _pinned("us_" + row.sha256[:16] + suffix, row.url, row.sha256)
    local = event.tz_convert("America/New_York")
    assert local.strftime("%H:%M") == ("11:00" if row.series == "kc" else "10:30")
    if mfb:
        obj = json.loads(raw)
        assert 0 <= (stamp-pd.Timestamp(obj["updated_at"])).total_seconds() < 60
        block, = [x for x in obj["events"] if x["title"].startswith("Dallas Fed Manufacturing Index")
                  and pd.Timestamp(x["datetime"]) == event]
        uid, a, c = block["id"], block["actual"], block["consensus"]
    else:
        uid, a, c = _obeya(raw, row.series, event)
    assert abs(stamp - event) < pd.Timedelta(days=1)
    assert (a in ("--", "")) == (stamp < event)
    return dict(series=row.series, time_utc=event, period=local.strftime("%Y-%m"),
                provider=row.provider, uid=uid, observed=stamp, pre=stamp<event,
                actual=float(a) if stamp>event else np.nan,
                consensus=float(c) if c not in ("--", "") else np.nan, url=row.url)


def load():
    manifest = pd.read_csv(ROOT / "code/regional_sources.csv")
    with ThreadPoolExecutor(max_workers=4) as pool:
        data = pd.DataFrame(pool.map(_parse, manifest.itertuples()))
    series = []
    audit = []
    for (key, dt), group in data.groupby(["series", "time_utc"]):
        after, = group.loc[~group.pre].itertuples()
        stamp = link = None
        survey = np.nan
        if key == "dallas":
            before, = group.loc[group.pre].itertuples()
            assert before.uid == after.uid and np.isclose(before.consensus, after.consensus, equal_nan=True)
            survey, stamp, link = before.consensus, before.observed, before.url
        # KC enters only the levels and changes, so no survey is needed or read back.
        series.append([key,dt,after.period,after.actual,survey,f"{after.provider} • {after.uid}"])
        audit.append([key,dt,after.uid,after.provider,stamp,after.observed,
                      pd.notna(survey),link,after.url])
    pd.DataFrame(audit, columns=["series","release_utc","event_id","provider","forecast_asof_utc",
        "print_asof_utc","survey_available","pre_url","post_url"]).to_csv(
            ROOT / "tables/regional_clocks.csv", index=False)
    result = pd.DataFrame(series, columns=["series","time_utc","period","actual","consensus","source"])
    assert len(result) == 24 and result.consensus.count() == 12
    return result


def fill(data, supplementary, key, issues):
    """Never overwrite a first print. Fill only missing release or survey cells."""
    source = "dallas" if key == "us_dallas" else key
    aux = supplementary[supplementary.series.eq(source)].assign(series=key)
    for row in aux.itertuples():
        match = data.period.eq(row.period)
        if match.any():
            old = data.loc[match].iloc[0]
            assert old.time_utc == row.time_utc and old.actual == row.actual
            if pd.isna(row.consensus):
                continue
            assert pd.isna(old.consensus)
            data.loc[match, "consensus"] = row.consensus
            data.loc[match, "source"] = old.source + " • survey " + row.source
        else:
            data = pd.concat([data, aux.loc[[row.Index]]], ignore_index=True)
        issue = [source,row.time_utc,row.source,"calendar gap",
                 "supply earlier forecast" if match.any() else "add first release"]
        if issue not in issues:
            issues.append(issue)
    return data.sort_values("time_utc").reset_index(drop=True)


if __name__ == "__main__":
    print(load().groupby("series").count())
