"""Cross-check vendor front strips against dated contracts when Yahoo supplies them.

Only relative gap diagnostics leave the cache. Never share an outright,
a raw candle or an interpolated roll assignment.
"""
import argparse
import gzip
import json
from pathlib import Path
from urllib.parse import quote, urlencode

import numpy as np
import pandas as pd

from hybrid.transport import get_bytes
from technicals.feeds import FUTURES
from hybrid.market_sources import YAHOO

CODES = "FGHJKMNQUVXZ"
VENUE = {"CL": "NYM", "BZ": "NYM", "NG": "NYM", "HG": "CMX", "GC": "CMX", "SI": "CMX"}


def load_or_pull(cache, ticker, day):
    path = cache / (ticker + ".json.gz")
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    params = {"period1": int((day - pd.Timedelta(days=120)).timestamp()),
              "period2": int((day + pd.Timedelta(days=1)).timestamp()), "interval": "1d"}
    url = YAHOO + quote(ticker, safe="") + "?" + urlencode(params)
    try:
        obj = json.loads(get_bytes(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"}))["chart"]["result"][0]
        assert obj["meta"]["symbol"] == ticker
        if not obj.get("timestamp"):
            raise ValueError("empty")
    except (OSError, ValueError, RuntimeError, KeyError, IndexError, TypeError) as exc:
        code = getattr(exc, "code", None)
        if code in (401, 403, 429):
            raise
        obj = {"error": str(code or type(exc).__name__)}
    path.write_bytes(gzip.compress(json.dumps(obj).encode(), mtime=0))
    return obj


def diagnostics(root, cache, day):
    import exchange_calendars as xc

    for asset, vendor in FUTURES.items():
        path = next((root/"raw"/"yahoo_day"/asset).glob("*.json.gz"))
        meta = json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]["meta"]
        front = pd.read_csv(root.parent/"tech"/(asset+".csv"), parse_dates=["date"], index_col="date")
        assert meta["symbol"] == vendor and front.index[-1] <= day.tz_localize(None)
        prefix = vendor.removesuffix("=F")
        contracts, matches, errors = {}, {}, []
        for offset in range(-1, 4):
            month = day - pd.offsets.MonthBegin() + pd.offsets.MonthBegin(offset)
            symbol = prefix+CODES[month.month-1]+month.strftime("%y")+"."+VENUE[prefix]
            record = load_or_pull(cache, symbol, day)
            if "error" in record:
                errors.append(symbol+" "+record["error"])
                continue
            zone = record["meta"]["exchangeTimezoneName"]
            index = pd.to_datetime(record["timestamp"], unit="s", utc=True).tz_convert(zone).tz_localize(None).normalize()
            quoted = pd.DataFrame(record["indicators"]["quote"][0], index=index)
            leg = quoted.reindex(columns=front.columns, index=front.index)
            contracts[symbol] = leg
            matches[symbol] = np.isclose(front, leg, rtol=1e-8, atol=1e-10).all(axis=1)
        # Require a unique trailing block of at least three complete matching
        # candles. The first matching session is an inferred vendor switch.
        lengths = {s: int(np.argmax(np.r_[~bits[::-1],True])) for s,bits in matches.items()}
        candidates = [s for s,n in lengths.items() if n >= 3]
        prior = front.close.shift()
        tr = np.maximum(prior, front.high) - np.minimum(prior, front.low)
        scale = tr.rolling(20).mean().shift()
        gaps = ((front.open-prior)/scale).tail(60)
        info = dict(asset=asset, vendor=vendor, exchange=meta.get("exchangeName"),
                    front_name=meta.get("shortName"), last=str(front.index[-1].date()),
                    checked=len(gaps), missing_legs=" | ".join(errors),
                    largest_abs_open_gap_atr20=gaps.abs().max(), n_over_one_atr=int((abs(gaps)>1).sum()))
        left, right = front.index[0], front.index[-1]
        sessions = xc.get_calendar("CMES", start=left, end=right).sessions
        if asset == "BRENT":
            alt = xc.get_calendar("ICE", start=left, end=right).sessions
            info["ice_vs_cmes_calendar_diffs"] = len(sessions.symmetric_difference(alt))
        if len(candidates) == 1:
            incoming, = candidates
            n = lengths[incoming]
            switch = front.index[-n]
            prev = front.index[-n-1]
            prev_leg = contracts[incoming].loc[prev, "close"]
            outgoing = [s for s,bits in matches.items() if bits[-n-3:-n].all()]
            if n < len(gaps) and np.isfinite(prev_leg):
                roll = (prev_leg - front.loc[prev,"close"]) / scale.loc[switch]
                same = (front.loc[switch,"close"] - prev_leg) / scale.loc[switch]
                total = (front.loc[switch,"close"] - prior.loc[switch]) / scale.loc[switch]
                assert np.isclose(roll+same, total)
                info.update(leg=incoming, matched_bars=n, inferred_switch=str(switch.date()),
                            outgoing=outgoing[0] if len(outgoing)==1 else "unverified",
                            prior_observation=str(prev.date()),
                            missing_scheduled=int(((sessions > prev) & (sessions < switch)).sum()),
                            strip_move_atr20=total, roll_component_atr20=roll,
                            same_contract_move_atr20=same, sign_changed=bool(np.sign(total)!=np.sign(same)))
        yield info


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("release", type=Path)
    p.add_argument("root", type=Path, help="Scratch native/ produced by the daily reacquisition")
    p.add_argument("output", type=Path)
    opt = p.parse_args()
    cache = opt.root/"raw"/"futures_check"
    if cache.resolve().is_relative_to(Path.cwd().resolve()):
        p.error("Keep sources outside the checkout")
    cache.mkdir(exist_ok=True, parents=True)
    cutoff = pd.Timestamp(json.loads((opt.release/"index.json").read_text())["as_of"], tz="UTC")
    frame = pd.DataFrame(diagnostics(opt.root, cache, cutoff))
    frame.to_csv(opt.output, index=False, float_format="%.6g")
    print(opt.output.read_text())
