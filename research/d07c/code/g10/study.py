"""Frozen direct transfers and explicitly separate proxies. Run from research/d07c."""
from __future__ import annotations

import numpy as np
import pandas as pd

from i01 import spot
from inference import split, stats
from peer_dates import LOCAL, OUT, PAIRS, SHARED, ledger

NY = "America/New_York"


def save(df, name):
    df.to_csv(OUT / name, index=False, compression=dict(method="gzip", mtime=0),
              float_format="%.13g", lineterminator="\n")


def marks(row):
    d, pair, release = row.date, row.pair, row.release_utc
    # 08:50 Tokyo commonly falls on the prior UTC date. Use the first NY close
    # after entry, never 17:00 NY on the UTC release date by default.
    start = release + pd.Timedelta(minutes=30)
    cut = pd.Timestamp(f"{d:%F} 17:00", tz=NY).tz_convert("UTC")
    assert release < start < cut < start + pd.Timedelta(days=1)
    assert start.date() == cut.date() == d.date()
    if row.skip:
        return dict(entry_utc=start, exit_utc=cut, status=row.skip)
    # D07b's published mark function and cutoff. Only the cache location changes.
    spot.FOLDER = (SHARED if pair == "EURUSD" else LOCAL).parent
    first, last, lag = spot.marks(d, pair, start, cut)
    obs = dict(entry_utc=start, exit_utc=cut, exit_bar_age=lag,
               minute_source=f"{pair}-{d:%Y-%m}.parquet")
    if not np.isfinite(first) or first <= 0:
        return obs | dict(status="no exact +30 minute")
    if not np.isfinite(last) or last <= 0 or not 1 <= lag <= 5:
        return obs | dict(status="absent or stale NY close")
    pip = .01 if pair == "USDJPY" else .0001
    cost = 100 * spot.SPREAD * 1e4 * pip / first
    gross = 100 * (last / first - 1)
    net = row.direction * gross - cost
    return obs | dict(status="used", gross=gross, gross_pips=(last - first) / pip,
                      cost=cost, net=0. if abs(net) < 1e-10 else net)


def panels(z):
    q = pd.DataFrame([marks(r) for r in z.itertuples()])
    full = pd.concat([z, q], axis=1).drop(columns="skip")
    v = full[full.status.eq("used")].copy()
    v["entry"] = v["exit"] = v.date
    v["bucket"] = np.where(v.revision_pp.gt(0), "up", "nonup")
    variants = []
    for (market, bucket), group in v.groupby(["market", "bucket"], sort=True):
        sample, _ = split(group)
        name = f"g10_{market.lower()}_{bucket}"
        full.loc[sample.index, "sample"] = sample["sample"]
        full.loc[sample.index, "variant"] = name
        main = sample[sample.era.eq("main")]
        held = sample[sample["sample"].eq("holdout")]
        a = stats(held, 7)
        p = a["p"] if a["n"] >= 3 and np.isfinite(a["p"]) else 1.
        s = dict(variant=name, primary=False, neighbor=False, family="transfer",
                 instrument=PAIRS[market][0], direction=PAIRS[market][1], unit="%",
                 market=market, bucket=bucket, delay=30, cut="ny1700", p_for_bh=p,
                 first=a["first"], last=a["last"], **{k: a[k] for k in
                 ("n", "hits", "mean", "median", "se", "t", "p", "worst", "best", "disjoint")})
        for suffix, panel in [("all", main), ("train", sample[sample["sample"].eq("is")]),
                              ("pre", sample[sample.era.eq("pre")])]:
            b = stats(panel, 7)
            s.update({f"{k}_{suffix}": b[k] for k in ("n", "hits", "mean", "median")})
        s["drop_best"] = held.net.drop(held.net.idxmax()).mean()
        variants.append(s)
    return full, pd.DataFrame(variants)


if __name__ == "__main__":
    from peer_sources import ensure
    ensure()
    events, rows = panels(ledger())
    save(events, "events.csv.gz")
    save(rows, "variants.csv.gz")
    print(rows[["market", "bucket", "n_all", "mean_all", "n", "hits", "mean", "median", "p_for_bh"]]
          .to_string(index=False))
