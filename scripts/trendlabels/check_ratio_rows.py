"""Public-input spot check. Output dates, counts and test status only.

Run python -m scripts.trendlabels.check_ratio_rows CACHE PUBLIC_LABELS [--replay]
with private, daily OHLC CSVs (date index) in CACHE/tl1 and CACHE/tech. TL1
yields are in percent. --replay reads cached URL/response pairs in CACHE/ratios
(stem.json with url field and stem.bin body) instead of opening a connection.
"""
from __future__ import annotations

import argparse
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import percentileofscore

from . import ratio_rows as rr
from . import trendlabels as tl


def _reference(id_, legs, bodies):
    """Independent comparison using the source columns and a second ETF return convention."""
    if id_ == "VIX":
        return legs[id_]
    if id_ == "US_DE_10Y":
        raw = next(raw for url, raw in bodies.items() if "bundesbank.de/" in url)
        table = pd.read_csv(BytesIO(raw), sep=";", encoding="utf-8-sig", dtype=str)
        day = pd.to_datetime(table.iloc[:, 0], format="%Y-%m-%d", errors="coerce")
        values = pd.to_numeric(table.iloc[:, 1].str.replace(",", "."), errors="coerce")
        foreign = pd.Series(values.to_numpy(), index=day).dropna() * 100
        return legs["UST10Y"] - foreign
    if id_ == "US_JP_2Y":
        pieces = []
        for file in ("jgbcme_all.csv", "jgbcme.csv"):
            raw = next(raw for url, raw in bodies.items() if url.endswith(file))
            table = pd.read_csv(BytesIO(raw), encoding="cp932", skiprows=1, usecols=["Date", "2Y"])
            day = pd.to_datetime(table.Date, format="%Y/%m/%d", errors="coerce")
            v = pd.to_numeric(table["2Y"], errors="coerce")
            pieces.append(pd.Series(v.to_numpy(), index=day).dropna())
        foreign = pd.concat(pieces)
        return legs["UST2Y"] - foreign[~foreign.index.duplicated(keep="last")] * 100
    if id_ == "SPX_UTEN":
        def adjusted(symbol):
            raw = next(raw for url, raw in bodies.items() if symbol + "?" in url)
            j = json.loads(raw)["chart"]["result"][0]
            t = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(tl.NY)
            return pd.Series(j["indicators"]["adjclose"][0]["adjclose"], index=t.tz_localize(None).normalize())

        return adjusted("SP500TR") / adjusted("UTEN")
    pair = {"US2Y10Y": ("UST10Y", "UST2Y"), "US5Y30Y": ("UST30Y", "UST5Y"),
            "US_JP_10Y": ("UST10Y", "JGB10Y")}
    if id_ in pair:
        a, b = pair[id_]
        return legs[a] - legs[b]
    a, b = id_.split("_")
    return legs[a] / legs[b]


def check(cache, labels, replay):
    original = json.loads(labels.read_text())
    rows, frames, bodies = [], {}, {}
    for folder, keys in (("tl1", "UST2Y UST5Y UST10Y UST30Y JGB10Y NDX HSI KOSPI SPX COPPER GOLD SILVER"),
                         ("tech", "VIX US2Y10Y US5Y30Y")):
        for asset in keys.split():
            x = pd.read_csv(cache / folder / (asset + ".csv"), parse_dates=["date"], index_col="date")
            if folder == "tl1":
                row = next(r for r in original["rows"] if r["asset"] == asset)
                x = x.loc[:row["last_date"]]
                rows.append(dict(row, changes=[], level=float(x.close.iloc[-1])))
                if row["cls"] == "rates":
                    x = x * 100
            frames[asset] = x
    if replay:
        for path in (cache / "ratios").glob("*.bin"):
            bodies[json.loads(path.with_suffix(".json").read_text())["url"]] = path.read_bytes()

    def read(url):
        if not replay:
            bodies[url] = rr._download(url)
        if url not in bodies:
            raise FileNotFoundError("No cached observation")
        return bodies[url]

    doc = dict(rows=rows, errors={}, n_assets=len(rows))
    legs = {k: x.close.copy() for k, x in frames.items()}
    meta = rr.add_ratios(doc, frames, {}, original["generated_utc"], read=read)
    pub = {r["asset"]: r for r in tl.public_view(doc)["rows"] if r["cls"] == "ratio"}
    results = {}
    for asset, info in meta.items():
        if info["status"] == "source_blocked":
            results[asset] = dict(status="unverified", reason=info["reason"])
            continue
        assert asset in pub, f"{asset} unavailable"
        row = pub[asset]
        assert not set(row).intersection(tl.PRICE_FIELDS) and all("c" not in h for h in row["history"])
        s = frames[asset].close
        ref = _reference(asset, legs, bodies).dropna().reindex(s.index).dropna()
        assert ref.index[-1] == s.index[-1] and len(ref) >= 140
        if asset == "SPX_UTEN":
            assert (ref.pct_change() - s.loc[ref.index].pct_change()).abs().max() < 2e-4
        else:
            assert np.allclose(ref, s.loc[ref.index], atol=1e-6, rtol=0)
        if asset == "VIX":
            sample = ref.iloc[-1261:-1]
            assert info["close_pct_n"] == len(sample)
            # E1 carries four decimal places so display rounding cannot
            # change a tail-entry decision. Check the unrounded reference.
            expected = percentileofscore(sample, ref.iloc[-1], kind="mean")
            assert abs(info["close_pct_5y"] - expected) <= 5.0001e-5
        p = np.sign(ref.iloc[-20:].mean() - ref.iloc[-100:].mean())
        assert row["history"][-1]["p"] == p
        assert row["last_date"] == info["last_bar_date"] == ref.index[-1].date().isoformat()
        results[asset] = dict(status="checked", n=len(ref), as_of=info["as_of"],
                              last_bar_date=info["last_bar_date"], sessions_behind=info["sessions_behind"])
    assert any(r["status"] == "checked" for r in results.values())
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("labels", type=Path)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    print(json.dumps(check(args.cache, args.labels, args.replay), indent=2))
