"""Effective policy-rate observations for four additional central banks.

The Fed and ECB are supplied by backdrop.py. Capture public BIS and RBA files once
per cutoff, then build from the checked private files without HTTP.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from html import unescape
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

URLS = {
    "rba": "https://www.rba.gov.au/statistics/cash-rate/",
    "bis_bulk": "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip",
    "bis_date": "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.?lastNObservations=1&format=csv",
}
BANKS = {"AU":"RBA", "CA":"BoC", "GB":"BoE", "JP":"BoJ"}
NOTES = {
    "AU":"Cash target, initially midpoint of target range.",
    "CA":"First full month after adoption of the overnight band midpoint.",
    "GB":"Repo rate then official Bank Rate.",
    "JP":"Short rate or target midpoint from earliest linked BoJ statement. Missing-target periods reset the clock.",
}


def archive(raw, cutoff, fetch):
    root = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    ledger = root/"sources.csv"
    if fetch and not ledger.exists():
        root.mkdir(parents=True,exist_ok=True)
        rows = []
        for name,url in URLS.items():
            response = requests.get(url, timeout=90)
            response.raise_for_status()
            data = response.content
            (root/name).write_bytes(data)
            rows.append(dict(path=name,url=url,sha256=sha256(data).hexdigest(),
                             retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat()))
        pd.DataFrame(rows).to_csv(ledger,index=False)
    rows = pd.read_csv(ledger)
    if set(rows.path) != set(URLS) or rows.path.duplicated().any():
        raise ValueError("Missing BIS input")
    for row in rows.itertuples():
        if URLS[row.path] != row.url or sha256((root/row.path).read_bytes()).hexdigest()!=row.sha256:
            raise ValueError("BIS receipt mismatch")
    return root, rows


def _starts(meta):
    # Apply the instrument definitions rather than backdating modern
    # overnight targets to proxy money-market rates earlier in the file.
    rules = meta.COMPILATION
    extra = meta.SUPP_INFO_BREAKS
    band = re.search(r"In (\w+ \d+) the target for the overnight rate was defined as the midpoint",
                     extra.CA, re.I)[1]
    links = re.findall(r"/mpr_(\d{4})/(?:k|mpr)\d\d(\d{4})", extra.JP)
    return {
        "GB":pd.Timestamp(re.search(r"from (\d+ \w+ \d+) to \d+ \w+ \d+: repo rate", rules.GB, re.I)[1]),
        "CA":pd.to_datetime(band,format="%b %Y") + pd.offsets.MonthBegin(1),
        "AU":pd.Timestamp(re.search(r"official policy rate as from (\d+ \w+ \d+)", extra.AU, re.I)[1]),
        "JP":min(pd.to_datetime(y+md,format="%Y%m%d") for y,md in links),
    }


def _australia(root):
    # The BIS daily series has transitory observations outside the official
    # RBA implementation calendar. Use the RBA table for the entire history.
    text = (root/"rba").read_text().split('id="datatable"',1)[1].split('</table>')[0]
    observations = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>",text,re.S|re.I):
        cells = [unescape(re.sub("<[^>]*>","",c)).strip()
                 for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>",row,re.S|re.I)]
        if len(cells)<3 or not re.fullmatch(r"\d{1,2} [A-Za-z]+ \d{4}",cells[0]):
            continue
        day = pd.Timestamp(cells[0])
        if day in observations:
            raise ValueError("Duplicate RBA date")
        observations[day] = np.mean([float(x) for x in cells[2].replace("−","-").split(" to ")])
    return pd.Series(observations,name="rate").sort_index().rename_axis("date")


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    target = Path(target)
    target.mkdir(parents=True,exist_ok=True)
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    root, ledger = archive(Path(raw),cutoff,fetch)
    meta = pd.read_csv(root/"bis_date",dtype=str).set_index("REF_AREA")
    starts = _starts(meta)
    cols = {"FREQ","REF_AREA","TIME_PERIOD","OBS_VALUE"}
    daily = pd.read_csv(root/"bis_bulk",compression="zip",dtype=str,
                        usecols=lambda c:c.partition(":")[0] in cols)
    daily.columns = [c.partition(":")[0] for c in daily]
    daily = daily[daily.FREQ.str.startswith("D:")].copy()
    daily["country"] = daily.REF_AREA.str.partition(":")[0]
    daily = daily[daily.country.isin(BANKS)].copy()
    daily["date"] = pd.to_datetime(daily.TIME_PERIOD)
    daily["rate"] = pd.to_numeric(daily.OBS_VALUE, errors="raise")
    end = cutoff.tz_convert("America/New_York").tz_localize(None).normalize()
    tables, coverage = [], []
    for code, bank in BANKS.items():
        rates = daily.loc[daily.country==code].set_index("date").rate.dropna().sort_index().loc[starts[code]:end]
        if code=="AU":
            rates = _australia(root).loc[starts[code]:end]
        if not rates.index.is_unique or rates.empty or not np.isfinite(rates).all():
            raise ValueError("Invalid effective-date series "+code)
        # Some vintages omit weekends and holidays. After a gap over two
        # weeks the first observation is only a seed. It cannot signal a move.
        reset = rates.index.to_series().diff().dt.days.gt(14)
        if code=="AU":  # Complete policy decision table, not a daily time series.
            reset[:] = False
        moves = rates.loc[rates.diff().ne(0) | reset].to_frame()
        moves["bank"] = bank
        moves["segment"] = reset.cumsum().reindex(moves.index)
        tables.append(moves.reset_index())
        coverage.append(dict(asset=bank+" policy",source=URLS["rba" if code=="AU" else "bis_bulk"],status="effective",detail=NOTES[code],
                             first=rates.index[0].date(),last=rates.index[-1].date(),n=len(moves),
                             resets=int(reset.sum()),code="RBA" if code=="AU" else "D."+code))
    out = pd.concat(tables,ignore_index=True)[["date","bank","rate","segment"]]
    out.to_csv(target/"policy_extra.csv",index=False,float_format="%.12g")
    ledger.path = ledger.path.map(lambda p:(root/str(p)).relative_to(raw).as_posix())
    ledger.to_csv(target/"sources_event_policy.csv",index=False)
    pd.DataFrame(coverage).to_csv(target/"coverage_event_policy.csv",index=False)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw",type=Path)
    p.add_argument("target",type=Path)
    p.add_argument("cutoff",type=pd.Timestamp)
    p.add_argument("--fetch",action="store_true")
    result=build(**vars(p.parse_args()))
    print(result.groupby("bank").date.agg(["min","max","size"]))
