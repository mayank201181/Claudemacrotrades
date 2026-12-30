"""Audit raw response identities and expose the native clock ledger, with no levels."""
from hashlib import sha256
import json
from urllib.parse import urlsplit

import pandas as pd

from capture import OUT, CACHE
from name_day import CLASS
from panel import FINAL, read_asset
from score import save


def check_receipts():
    manifest = pd.read_csv(OUT / "receipts.csv")
    roots = (CACHE / "md/source/raw", CACHE / "auxiliary/raw/other")
    for row in manifest.itertuples():
        parsed = urlsplit(row.url)
        assert parsed.scheme == "https" and not parsed.username and not parsed.password
        key = sha256(row.url.encode()).hexdigest()
        found = [p for root in roots if (p := root / parsed.hostname / key).is_file()]
        if not found:
            raise FileNotFoundError("Missing public input for " + row.url)
        for path in found:
            meta = json.loads(path.with_suffix(".json").read_text())
            assert meta["url"] == row.url
            assert sha256(path.read_bytes()).hexdigest() == meta["sha256"] == row.sha256
    print("Verified", len(manifest), "response digests.")


def ledger():
    """Each accepted close is dated locally. Later publications never fill earlier evenings."""
    ref = pd.read_csv(OUT / "markets.csv", index_col="market")
    blocks = []
    for market, record in ref.iterrows():
        t = read_asset(market, record)
        eligible = t.pub.le(FINAL)
        if CLASS.get(market) == "FX":
            eligible &= t.fx_ny.eq(1) & t.age_hours.eq(0) & t.cut.eq("17:00")
        selected = t.loc[eligible]
        ohlc = (selected[["open","high","low","close"]].notna().all(axis=1)
                if "high" in selected else pd.Series(False,index=selected.index))
        if ohlc.any():
            q = selected.loc[ohlc]
            assert q.open.between(q.low,q.high).all() and q.close.between(q.low,q.high).all()
        assert len(selected) == record.n_strict and ohlc.sum() == record.n_ohlc
        assert selected.z.notna().sum() == record.n_z
        frame = pd.DataFrame({
            "date":selected.index, "market":market,
            "measured_utc":selected.bell.dt.strftime("%Y-%m-%dT%H:%MZ"),
            "public_bound_utc":selected.pub.dt.strftime("%Y-%m-%dT%H:%MZ"),
            "z":selected.z, "ohlc":ohlc.astype(int),
            "floor_used":(selected.z.notna() & selected.floored).astype(int),
            "segment":selected.segment, "role":record.role,
        })
        blocks.append(frame)
    rows = pd.concat(blocks, ignore_index=True).sort_values(["date","measured_utc","market"])
    save(rows,"native_clocks.csv.gz")
    print("Wrote", len(rows), "native observations including the split-only real yield.")


if __name__ == "__main__":
    check_receipts()
    ledger()
