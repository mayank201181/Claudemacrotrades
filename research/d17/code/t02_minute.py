"""Use public OANDA archives on the same New York clock as the daily series."""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from urllib.request import Request, build_opener
from zipfile import ZipFile
import json

import numpy as np
import pandas as pd

from common import D, FXREF, Direct, NY

CACHE = D / ".cache/t02_minute"


def archive(pair):
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / (pair + ".zip")
    url = f"https://codeload.github.com/bunqii/OANDA_{pair}_{pair}/zip/{FXREF[pair]}"
    if not path.exists():
        req = Request(url, headers={"User-Agent": "D17-public-research/1.0"})
        with build_opener(Direct).open(req, timeout=150) as response:
            raw = response.read()
        receipt = dict(market=pair, url=url, sha256=sha256(raw).hexdigest(),
                       fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        path.with_suffix(".meta").write_text(json.dumps(receipt))
        path.write_bytes(raw)
    info = json.loads(path.with_suffix(".meta").read_text())
    assert info["sha256"] == sha256(path.read_bytes()).hexdigest() and info["url"] == url
    return path, info


def extend(pair):
    from common import daily
    path, meta = archive(pair)
    parts = []
    with ZipFile(path) as z:
        files = sorted(p for p in z.namelist() if "/1/" in p and p.endswith(".parquet")
                       and "2005-01" <= p.split("_1_")[-1][:7] <= "2026-11")
        for member in files:
            df = pd.read_parquet(BytesIO(z.read(member)), columns=["time", "open", "volume"])
            # Exact minute at the start of the last NY hour.
            cand = df[(df.time % 3600 == 0) & (df.volume > 0) & (df.open > 0)].copy()
            clock = pd.DatetimeIndex(pd.to_datetime(cand.time, unit="s", utc=True)).tz_convert(NY)
            cand.index = clock.tz_localize(None)
            parts.append(cand.open.loc[clock.hour == 16])
    start = pd.concat(parts).sort_index()
    start.index = start.index.normalize()
    assert start.index.is_unique
    x = daily(pair + "=X").loc["2005":"2026-11"]
    aligned = start.reindex(x.index)
    ok = aligned.between(x.low, x.high) & x.open.notna() & x.close.notna()
    ret = x.close - x.open
    last = x.close - aligned
    out = pd.DataFrame(index=x.index)
    out["market"] = pair
    out["zone"] = NY
    out["from_local"], out["to_local"] = "16:00", "17:00"
    out["day_bp"] = (1e4 * ret / x.open).where(ok)
    out["hour_bp"] = (1e4 * last / aligned).where(ok)
    out["hour_side"] = np.where(ok, np.where(ret * last > 0, np.sign(ret), 0), np.nan)
    meta.update(interval="1m", symbol=pair, first_vendor_bar=str(start.index[0]),
                first_usable=str(out.hour_side.first_valid_index().date()),
                last_usable=str(out.hour_side.last_valid_index().date()),
                complete_dates=int(ok.sum()), eligible_dates=len(out))
    return out.rename_axis("signal").reset_index(), meta


def save_fx():
    parts, receipts = [], []
    for pair in FXREF:
        out, meta = extend(pair)
        parts.append(out)
        receipts.append(meta)
        print(pair, meta["complete_dates"], "of", len(out), flush=True)
    pd.concat(parts).to_csv(D / "cases/t02_fx_hour.csv", index=False, float_format="%.6f")
    pd.DataFrame(receipts).to_csv(D / "cases/t02_fx_hour_sources.csv", index=False)


if __name__ == "__main__":
    save_fx()
