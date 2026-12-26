"""C28 public inputs. Calendar dates in the outputs already include release buffers.

Usage (from checkout root): python research/c28/code/factor_data.py
Set C28_WORK to scratch OUTSIDE the checkout. No outcomes or price panels used.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import sys
from time import sleep
from urllib.parse import urlparse

import numpy as np
import pandas as pd
import requests

from figures import FX

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
sys.path[:0] = [str(REPO), str(REPO / "research/c05/reconciliation")]
from collect_policy import AREAS as C05_AREAS
from countries import bis_bulk

START = pd.Timestamp("2000-01-01")
END = pd.Timestamp("2026-12-24")
AREA = {k: v for k, v in C05_AREAS.items() if k not in ("TWD", "SGD", "CNH")}
AREA.update(SEK="SE", NOK="NO", CNY="CN", THB="TH", MYR="MY", PHP="PH",
            BRL="BR", MXN="MX", ZAR="ZA", HKD="HK")
HOSTS = {"data.bis.org", "www.bis.org", "www.bankofengland.co.uk",
         "cdn.cboe.com", "indexes.nikkei.co.jp", "query1.finance.yahoo.com",
         "raw.githubusercontent.com"}


def sources(work, offline=False):
    """Fetch exactly the dated source list. Record rolling-file drift explicitly."""
    root = work / "raw/factors"
    source = {}
    with (OUT / "factor_sources.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            key, url = row["file"], row["url"]
            parsed = urlparse(url)
            fn = (root / key).resolve()
            if (not fn.is_relative_to(root) or key in source or parsed.hostname not in HOSTS
                    or parsed.scheme != "https"):
                raise ValueError(f"Invalid public source {key}")
            if not fn.exists():
                if offline:
                    raise FileNotFoundError(fn)
                fn.parent.mkdir(parents=True, exist_ok=True)
                for pause in (0, 3, 9):
                    sleep(pause)
                    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"},
                                        allow_redirects=False, timeout=75)
                    if resp.status_code == 200:
                        break
                    if resp.status_code == 429:
                        sleep(int(resp.headers.get("Retry-After", "60")))
                    elif resp.status_code < 500:
                        break
                if resp.status_code != 200:
                    raise ValueError(f"HTTP {resp.status_code} for {key}")
                fn.write_bytes(resp.content)
                sleep(1)
            body = fn.read_bytes()
            digest = sha256(body).hexdigest()
            if digest != row["sha256"]:
                if parsed.hostname == "raw.githubusercontent.com":
                    raise ValueError(f"Pinned raw source changed for {key}")
                print(f"Source bytes changed: {key}, new SHA-256 {digest}. "
                      "Compare dated output hashes before relying on a fresh replay.", file=sys.stderr)
            source[key] = body
    return source


def clean(s, label):
    """Finite, single date, no silent coercion of duplicate, bad or reversed records."""
    x = s.copy()
    x.index = pd.DatetimeIndex(pd.to_datetime(x.index), name="date")
    if (x.empty or x.index.hasnans or x.index.has_duplicates or x.index.tz is not None
            or not x.index.equals(x.index.normalize()) or not x.index.is_monotonic_increasing):
        raise ValueError(f"{label}: ambiguous observation dates")
    x = x.astype(float)
    if not np.isfinite(x).all():
        raise ValueError(f"{label}: non-finite")
    return x


def bis_policy(blob):
    """Use the same BIS bulk extractor as the country source checks on main."""
    key = ("D." + "+".join(AREA.values()), "1999")
    groups = bis_bulk.extract(blob, [key])
    x = pd.read_csv(io.BytesIO(groups[key]), parse_dates=["TIME_PERIOD"])
    if (set(x.REF_AREA) != set(AREA.values()) or not x.UNIT_MULT.eq(0).all()
            or not x.FREQ.eq("D").all() or not x.OBS_STATUS.isin(["A", "M"]).all()
            or not x.OBS_VALUE.isna().equals(x.OBS_STATUS.eq("M"))):
        raise ValueError("BIS units, keys or observation status changed")
    p = x.pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE").sort_index()
    return {ccy: clean(p[area].dropna().loc[:END], ccy) for ccy, area in AREA.items()}


def taiwan(raw):
    """CBC change-date history. Cross-check 2015 onward without executing source code."""
    obj = json.loads(raw["tw_cbc.json"])
    if obj["metric"]["id"] != "tw_cbc_rate" or obj["metric"]["units"] != "percent":
        raise ValueError("Unexpected Taiwan series")
    z = pd.DataFrame(obj["observations"])
    if not z.status.eq("observed").all():
        raise ValueError("Unobserved Taiwan record")
    tw = clean(z.set_index("date").value, "Taiwan CBC")
    check = re.findall(r'RateChangeEvent\("(\d{4}-\d\d-\d\d)", [^,]+, (?:False|True), ([\d.]+),',
                       raw["tw_check.txt"].decode())
    if (not check or {d: float(x) for d, x in check}
            != {d.date().isoformat(): x for d, x in tw.loc["2015":].items()}):
        raise ValueError("Taiwan historical change-date discrepancy")
    update, = [r for r in json.loads(raw["sg_tw.json"])["rates"] if r["currency"] == "TWD"]
    if update["rate_name"] != "Discount rate" or not update["history"]:
        raise ValueError("Unverified Taiwan extension")
    for event in update["history"]:
        at = pd.Timestamp(event["effective"])
        if (at < pd.Timestamp(event["decision_date"]) or at <= tw.index[-1]
                or event["previous"] != tw.iloc[-1] or not event["source_url"]):
            raise ValueError("Incompatible Taiwan decision or effective date")
        tw.loc[at] = float(event["value"])
    final = raw["tw_2026.txt"].decode()
    if (f"effective {tw.index[-1].day} {tw.index[-1]:%B}" not in final
            or f"{tw.iloc[-1]}%" not in final):
        raise ValueError("Taiwan final decision failed the second-source check")
    # Effective policy remains in force until a new decision, unlike a missing daily rate.
    dates = pd.date_range(tw.index[0], min(pd.Timestamp(update["checked"]), END))
    return tw.reindex(dates, method="ffill")


def india(raw, bis):
    """Continue the last RBI observation with a verified effective-rate change log."""
    repo = pd.read_csv(io.BytesIO(raw["india.csv"]), parse_dates=["period"])
    repo = repo[repo.status.eq("published") & repo.regime.eq("fixed") & repo.unit.eq("percent")]
    r = clean(repo.set_index("period").value, "RBI")
    check = pd.read_csv(io.BytesIO(raw["india3.csv"]), usecols=["Date", "Repo_Rate"],
                        parse_dates=["Date"]).set_index("Date").Repo_Rate
    # Two dated decisions on opposite sides of BIS's last Indian observation.
    if not r.iloc[-2:].equals(check.reindex(r.index[-2:]).rename(r.name)):
        raise ValueError("RBI decision-date disagreement")
    last = min(bis.index[-1], pd.Timestamp("2026-10-19"))
    if r.asof(last) != bis.loc[last]:
        raise ValueError("RBI vs BIS discontinuity")
    index = pd.date_range(last + pd.Timedelta(days=1), END)
    return pd.concat([bis.loc[:last], r.reindex(index, method="ffill")])


def policy(raw):
    rates = bis_policy(raw["WS_CBPOL.zip"])
    rates["INR"] = india(raw, rates["INR"])
    rates["TWD"] = taiwan(raw)
    sg = pd.read_csv(io.BytesIO(raw["sg_sora.csv"]), parse_dates=["value_date", "publication_date"])
    if (sg.publication_date.isna().any() or not sg.publication_date.gt(sg.value_date).all()
            or not sg.publication_date.le(sg.value_date + pd.offsets.BDay(5)).all()):
        raise ValueError("SORA release not covered by five-weekday buffer")
    rates["SGD"] = clean(sg.set_index("value_date").sora_pct, "SORA")
    rates["CNH"] = rates["CNY"]  # Disclosed onshore policy proxy only.
    return rates


def lagged(s, n):
    """Monday–Friday quotes, n weekdays forward. No bfill, no weekend collisions."""
    x = clean(s, "source")
    x = x.loc[(x.index.weekday < 5) & (x.index <= END)].copy()
    x.index += pd.offsets.BDay(n)
    return x.loc[START:END]


def pair_carry(rates, pair):
    # Both inputs must be observed/in force on the same day.
    a, b = rates[pair[:3]], rates[pair[3:]]
    return lagged((a - b).dropna() / 100, 5)


def build(work, offline=False):
    from factor_iv import implied

    if work.is_relative_to(REPO):
        raise ValueError("Use C28_WORK outside the checkout")
    raw = sources(work, offline)
    rates = policy(raw)
    pairs = {pair: pair_carry(rates, pair) for pair in FX}
    for ccy in ("USD", "EUR", "JPY", "KRW", "TWD", "CNY", "HKD"):
        pairs[ccy] = lagged(rates[ccy] / 100, 5)
    iv, audit = implied(raw)
    rows = []
    for name, group in [("carry", pairs), ("iv", iv)]:
        root = work / "extra" / name
        root.mkdir(parents=True, exist_ok=True)
        for symbol, values in sorted(group.items()):
            x = clean(values, symbol)
            if name == "iv" and (x <= 0).any():
                raise ValueError(f"Nonpositive vol input {symbol}")
            path = root / (symbol + ".csv")
            x.to_csv(path, header=[name], index_label="date", date_format="%Y-%m-%d",
                     float_format="%.12g", lineterminator="\n")
            rows.append(dict(symbol=symbol, factor=name, unit="index points" if symbol == "MOVE"
                             else "annual fraction", buffer_weekdays=5 if name == "carry" else 1,
                             first_usable=x.index.min().date(), last_usable=x.index.max().date(),
                             observations=len(x), sha256=sha256(path.read_bytes()).hexdigest()))
    return pd.DataFrame(rows), pd.DataFrame(audit)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true", help="Use only the external source cache.")
    p.add_argument("--record", action="store_true", help="Write source coverage/checks to research/c28.")
    args = p.parse_args()
    work = Path(os.environ.get("C28_WORK", "/workspace/scratch/c28")).resolve()
    coverage, audit = build(work, args.offline)
    for name, table in (("factor_coverage.csv", coverage), ("factor_checks.csv", audit)):
        out = OUT / name
        data = table.to_csv(index=False, float_format="%.9g", lineterminator="\n")
        if args.record:
            out.write_text(data, encoding="utf-8")
        elif not out.exists() or out.read_text(encoding="utf-8") != data:
            (work / name).write_text(data, encoding="utf-8")
            raise ValueError(f"Compare changed {name} in scratch with the published edition")
    print(coverage.drop(columns="sha256").to_string(index=False))


if __name__ == "__main__":
    main()
