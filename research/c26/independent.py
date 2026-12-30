"""Offline C26 equity audit. Uses only the public raw cache and frozen definitions.

Run with C26_WORK pointing to the directory containing raw/. Pass --logs DIR to
save one row per eligible event for reconciliation, without any underlying prices.
"""
import argparse
from collections import deque
from decimal import Decimal, ROUND_CEILING
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
from urllib.parse import unquote

import exchange_calendars as xc
import numpy as np
import pandas as pd


WORK = Path(os.environ.get("C26_WORK", "/workspace/scratch/c26"))
RAW = WORK / "raw"
REPORT = "robcarver17/reports/7ec0e3598dcb89d045ccdbcaad73734541370c95/Costs_report"
SPLIT = pd.Timestamp("2019-01-01")


def read_raw(host, route):
    url = "https://" + host + "/" + route
    for file in (RAW / host).glob("*.json"):
        meta = json.loads(file.read_bytes())
        if unquote(meta["url"]) == url:
            payload = file.with_suffix("").read_bytes()
            if sha256(payload).hexdigest() != meta["sha256"]:
                raise ValueError("Digest mismatch for " + url)
            return payload
    raise FileNotFoundError(url)


def cost_bp(contract, floor):
    text = read_raw("raw.githubusercontent.com", REPORT).decode()
    if "Costs report produced on 25/12/2026" not in text:
        raise ValueError("Wrong Carver report date")
    both = text.split("Costs *including* BOTH spreads and commissions", 1)[1]
    table = both.split("SR costs (using stored slippage)")[1]
    row = next(line.split() for line in table.splitlines() if line.startswith(contract + " "))
    cost = Decimal(row[1]) * Decimal("25000")
    return max(float(floor), float(cost.quantize(Decimal("0.1"), rounding=ROUND_CEILING)))


def valid_candle(q):
    return (q.high.gt(q.low) & q.low.gt(0) & q.open.between(q.low, q.high)
            & q.close.between(q.low, q.high))


def equity(symbol, venue):
    route = (f"v8/finance/chart/^{symbol}?interval=1d&period1=946684800"
             "&period2=1798243200&events=div,splits&includeAdjustedClose=true")
    data = json.loads(read_raw("query1.finance.yahoo.com", route))["chart"]["result"][0]
    if data["meta"]["symbol"] != "^" + symbol:
        raise ValueError(symbol)
    stamps = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    days = stamps.tz_convert(data["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
    quotes = pd.DataFrame(data["indicators"]["quote"][0], index=days).dropna(subset=["close"])
    quotes = quotes.loc[quotes.close > 0].sort_index()
    flat = quotes.low.eq(quotes.high) & quotes.volume.eq(0) & quotes.close.eq(quotes.close.shift())
    # Repeated OHLC on a holiday is not an extra trading session. Reindexing
    # below keeps a repeated scheduled session as a hole, with no valid quote.
    candles = quotes[["open", "high", "low", "close"]]
    repeat_bar = candles.eq(candles.shift()).all(axis=1)
    quotes = quotes.loc[~flat & ~repeat_bar]
    end = "2026-12-24" if venue == "XNYS" else "2026-12-25"
    sessions = xc.get_calendar(venue, start="2000-01-01", end=end).sessions
    dates = sessions.union(quotes.loc["2000-01-01":end].index)
    if venue == "XTKS":
        dates = dates.difference([pd.Timestamp("2020-10-01")])
    q = quotes.reindex(dates)

    # Leave holes on the session grid. A suspect open never erases a valid close.
    valid = valid_candle(q)
    jump = q.open.where(valid) / q.close.shift() - 1
    history = jump.shift().abs().rolling(63, min_periods=42)
    repeat = jump.eq(0).where(jump.notna()).shift().rolling(63, min_periods=42).mean()
    passes = valid & jump.notna() & jump.ne(0) & repeat.le(0.10) & history.median().gt(0.0003)
    return q.assign(open=q.open.where(passes))


def normal(move):
    return (1.2533 * move.abs().shift().rolling(21).mean()).clip(lower=5.0)


def receipts(us, local):
    move = 10000 * np.log(us.close / us.open)
    z = move / normal(move)
    # Map every scheduled NY session first. No skipping an unavailable source z.
    positions = local.index.searchsorted(z.index, side="right")
    for i, group in z.groupby(positions):
        if i == len(local) or group.isna().any():
            continue
        if (local.index[i] - group.index[0]).days > 14:
            continue
        yield i, group


def events(us, local, cost):
    days = local.index
    close = local.close.to_numpy()
    opening = local.open.to_numpy()
    move = 10000 * np.log(local.close / local.close.shift())
    unit = normal(move).to_numpy()
    response = move.to_numpy() / unit
    training = deque(maxlen=250)
    for i, group in receipts(us, local):
        if not np.isfinite(response[i]):
            continue
        x = float(group.sum())
        anchor = group.abs().idxmax()
        date = days[i]
        # The slope is needed only for shocks. Train on every complete x,y pair.
        if (abs(group[anchor]) >= 2 and np.isfinite(opening[i]) and len(training) == 250
                and (date - training[0][0]).days <= 550):
            X = np.array([[1, a] for _, a, _ in training])
            y = np.array([b for _, _, b in training])
            beta = np.linalg.lstsq(X, y, rcond=None)[0][1]
            sign = np.sign(x * beta)
            if sign:
                scale = sign * 10000 / unit[i]
                gap = scale * np.log(opening[i] / close[i-1])
                day = scale * np.log(close[i] / opening[i])
                row = dict(anchor=anchor, receipt=date, z=group[anchor], n_source=len(group),
                           x=x, beta=beta, gap=gap, day=day, cost=cost / unit[i],
                           net=day - cost / unit[i])
                for h in (4, 5):
                    j = i + h
                    if j < len(days) and (days[j] - date).days <= 14 + h and np.isfinite(close[j]):
                        row[f"end{h}"] = days[j]
                        row[f"total{h}"] = scale * np.log(close[j] / close[i-1])
                        row[f"post_open{h}"] = scale * np.log(close[j] / opening[i])
                yield row
        training.append((date, x, response[i]))


def delayed_entry(sample, local):
    path = WORK / "c13/yahoo/2026-12-25/%5EN225-1h.json.gz"
    raw = gzip.decompress(path.read_bytes())
    if sha256(raw).hexdigest() != "60ba5639b712f6d21f99c2b2f01d54538cfe981c0135bf911024836870f938f5":
        raise ValueError("Nikkei hourly digest mismatch")
    data = json.loads(raw)["chart"]["result"][0]
    if data["meta"]["symbol"] != "^N225" or data["meta"]["dataGranularity"] != "1h":
        raise ValueError("Wrong hourly input")
    stamps = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    tokyo = stamps.tz_convert("Asia/Tokyo").tz_localize(None)
    bars = pd.DataFrame(data["indicators"]["quote"][0], index=tokyo).at_time("09:00")
    ten = bars.loc[valid_candle(bars), "close"]
    ten.index = ten.index.normalize()
    ten = ten.reindex(local.index)
    valid = valid_candle(local) & ten.between(local.low * (1 - 1e-5), local.high * (1 + 1e-5))
    matched = sample.set_index("receipt").loc[lambda x: x.index.isin(local.index[valid])].copy()
    unit = normal(10000 * np.log(local.close / local.close.shift()))
    factor = np.sign(matched.x * matched.beta) * 10000 / unit.loc[matched.index]
    matched["first_hour"] = factor * np.log(ten / local.open)
    matched["delayed_gap"] = factor * np.log(ten / local.close.shift())
    matched["delayed_day"] = factor * np.log(local.close / ten)
    matched["delayed_net"] = matched.delayed_day - matched.cost
    np.testing.assert_allclose(matched.day, matched.first_hour + matched.delayed_day, rtol=0, atol=1e-12)
    np.testing.assert_allclose(matched.delayed_gap, matched.gap + matched.first_hour, rtol=0, atol=1e-12)
    return matched.reset_index()


def summarize(df, cost):
    paths = df.dropna(subset=["total4"])
    early = df[df.receipt < SPLIT]
    late = df[df.anchor >= SPLIT]
    return dict(n=len(df), gap=df.gap.mean(), day=df.day.mean(), net=df.net.mean(),
                opening_fraction=paths.gap.mean() / paths.total4.mean(),
                roundtrip_bp=cost, n_positive=int((df.net > 0).sum()),
                n_early=len(early), early_net=early.net.mean(), n_late=len(late),
                late_net=late.net.mean(), n4=len(paths), gap4=paths.gap.mean(),
                total4=paths.total4.mean(), post_open4=paths.post_open4.mean(),
                n5=int(df.total5.count()), post_open5=df.post_open5.mean(),
                post_open5_net=(df.post_open5 - df.cost).mean())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path)
    parser.add_argument("--daily-only", action="store_true", help="Skip the separate hourly audit")
    args = parser.parse_args()
    output = {}
    for src, dst, venue, contract, budget in [
        ("NDX", "N225", "XTKS", "NIKKEI", 5),
        ("GSPC", "KS11", "XKRX", "KOSPI", 12),
    ]:
        fee = cost_bp(contract, budget)
        local = equity(dst, venue)
        sample = pd.DataFrame(events(equity(src, "XNYS"), local, fee))
        pair = src + "_" + dst
        output[pair] = summarize(sample, fee)
        if args.logs:
            args.logs.mkdir(exist_ok=True, parents=True)
            sample.to_csv(args.logs / (pair + ".csv"), index=False)
        if contract == "NIKKEI" and not args.daily_only:
            check = delayed_entry(sample, local)
            columns = ["gap", "day", "net", "first_hour", "delayed_gap", "delayed_day", "delayed_net"]
            output[pair + "_10am"] = dict(
                n=len(check), **check[columns].mean().to_dict(),
                first_hour_net=(check.first_hour - check.cost).mean(),
                n_positive=int((check.net > 0).sum()),
                delayed_n_positive=int((check.delayed_net > 0).sum()),
            )
            if args.logs:
                check.to_csv(args.logs / (pair + "_10am.csv"), index=False)
    print(json.dumps(output, indent=2, allow_nan=False))
