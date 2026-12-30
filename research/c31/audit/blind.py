"""Independent C31 replication from raw responses and the frozen definitions.

Run `python audit/blind.py RAW_ROOT > audit/blind.json` from research/c31.
Uses Python 3.12, holidays 0.111, numpy 2.3.5 and pyarrow 27.0.0.
All file names below are relative to the external snapshot directory.
"""

import argparse
import hashlib
import json
import math
import statistics
import xml.etree.ElementTree as ET
import zipfile
from bisect import bisect_left, bisect_right, insort
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import holidays
import numpy as np
import pyarrow.parquet as pq

RAW = {
    "state": "asiaflows_state.json",
    "exchange": "monthly/gh/stock-dashboard/a2c29e9d7eed957bf306522eb2fd70be3fe2a5ed/data/flows.parquet",
    "krw_daily": "conversion/20261226T162800Z/KRW_1d.json",
    "krw_hourly": "conversion/20261226T162800Z/KRW_60m.json",
    "kospi": "markets/cache/raw/other/query1.finance.yahoo.com/"
             "1af664e90d32b0ab6a248a683be3709fe433aadbc1de3cc7cf71312fa5a194b2",
    "fed": "markets/cache/raw/fx/www.federalreserve.gov/"
           "84f735e44e2a84071dbab45101e7fc3115b25da8da645dd35fd2cdc15333387b",
}
DAY = timedelta(days=1)
LAST = date(2026, 12, 25)
SPLIT = date(2019, 1, 1)


def yahoo(path, zone, field):
    result = json.loads(path.read_bytes())["chart"]["result"][0]
    values = result["indicators"]["quote"][0][field]
    for stamp, value in zip(result["timestamp"], values, strict=True):
        if value and value > 0:
            yield datetime.fromtimestamp(stamp, ZoneInfo(zone)), value


def marks(files):
    intraday = list(yahoo(files["krw_hourly"], "America/New_York", "close"))
    first = intraday[0][0].date()
    rates = {}
    for t, value in yahoo(files["krw_daily"], "Europe/London", "open"):
        previous_day = t.date() - DAY
        if previous_day < first:
            rates[previous_day] = value
    for t, value in intraday:
        end = t + timedelta(hours=1)
        if end.date() == t.date() and end <= t.replace(hour=17, minute=0, second=0):
            rates[t.date()] = value
    return {d: v for d, v in rates.items() if d.weekday() < 5
            and (d.month, d.day) not in {(1, 1), (12, 25)}}


def korean_sessions(files):
    raw = json.loads(files["state"].read_bytes())["raw"]["kospi"]
    won = {date.fromisoformat(k): v["foreign"] * 1e8 for k, v in raw.items()}
    boundary = min(won)
    old = pq.read_table(files["exchange"], columns=["date", "net_value"],
                        filters=[("market", "=", "KOSPI"), ("investor", "=", "외국인합계")])
    for r in old.to_pylist():
        d = r["date"].date()
        if d < boundary:
            assert d not in won
            won[d] = r["net_value"]
    closed = holidays.financial_holidays("XKRX", years=range(min(won).year, LAST.year + 1))
    rates = marks(files)
    # Integer hundredths of USD mn keep ties exact. Missing dates break rolling sums.
    flow = {}
    d, last = min(won), min(max(won), LAST)
    while d <= last:
        if d in won or (d.weekday() < 5 and d not in closed):
            fx = next((rates[d - k * DAY] for k in range(6) if d - k * DAY in rates), None)
            flow[d] = round(round(won[d] / fx / 1e6, 2) * 100) if d in won and fx else None
        d += DAY
    return flow


def won_strength(path):
    # H.10 daily won per USD. Keep the previous actual fixing, including US
    # fixing dates that did not have a Seoul equity session.
    observations = {}
    with zipfile.ZipFile(path) as archive, archive.open("H10_data.xml") as stream:
        selected = False
        for event, element in ET.iterparse(stream, events=("start", "end")):
            if event == "start":
                if element.get("SERIES_NAME") == "RXI_N.B.KO":
                    selected = True
                continue
            if selected and element.get("OBS_STATUS") == "A":
                d = date.fromisoformat(element.attrib["TIME_PERIOD"])
                observations[d] = float(element.attrib["OBS_VALUE"])
            if selected and element.tag.endswith("}Series"):
                break
            element.clear()
    dates = sorted(observations)
    return {b: 100 * math.log(observations[a] / observations[b])
            for a, b in zip(dates, dates[1:]) if b <= LAST and b - a <= 7 * DAY}


def ols(flow, changes, late):
    pairs = [(v / 100_000, changes[d]) for d, v in flow.items()
             if v is not None and d in changes and (d >= SPLIT) == late]
    x, y = zip(*pairs)
    return {"n": len(pairs), "pct_per_usd_bn": statistics.linear_regression(x, y).slope}


def percentiles(values):
    history = []
    for value in values:
        rank = None
        if value is not None:
            if len(history) >= 60:
                rank = 50 * (bisect_left(history, value) + bisect_right(history, value)) / len(history)
            insort(history, value)
        yield rank


class Index:
    def __init__(self, close):
        self.days = sorted(close)
        self.level = [close[d] for d in self.days]
        self.bad = {i for i in range(1, len(self.days)) if self.days[i] - self.days[i - 1] > 7 * DAY}

    def move(self, a, b):
        return 100 * math.log(self.level[b] / self.level[a])

    def score(self, prior, final):
        a = bisect_right(self.days, prior) - 1
        b = bisect_right(self.days, final) - 1
        if a < 21 or b <= a or self.days[b] != final or prior - self.days[a] > 3 * DAY:
            return None
        if any(a - 21 < i <= b for i in self.bad):
            return None
        typical = statistics.fmean(abs(self.move(i - 1, i)) for i in range(a - 20, a + 1))
        return self.move(a, b) / (max(0.05, 1.2533 * typical) * math.sqrt(b - a))

    def response(self, gate, actual=True):
        a = bisect_right(self.days, gate)
        b = a + 5
        if b >= len(self.days) or self.days[a] - gate > 7 * DAY:
            return None
        if self.days[b] - self.days[a] > 14 * DAY or any(a < i <= b for i in self.bad):
            return None
        if actual and gate < SPLIT <= self.days[b]:
            return None
        return self.move(a, b)


def bucket(z):
    if abs(z) <= 0.25:
        return 0
    return math.copysign(2 if abs(z) >= 2 else 1, z)


def match(flow, index):
    days = sorted(flow)
    values = [flow[d] for d in days]
    totals = [sum(values[i - 4:i + 1]) if i >= 4 and None not in values[i - 4:i + 1] else None
              for i in range(len(days))]
    controls = []
    pairs = {}
    for i, rank in enumerate(percentiles(totals)):
        if rank is None or not (rank <= 10 or 25 <= rank <= 75):
            continue
        event = days[i]
        before = days[i - 5]
        z = index.score(before, event)
        if z is None:
            continue
        if rank >= 25:
            controls.append((event, z))
            continue
        candidates = [(abs(z - score), control) for control, score in reversed(controls)
                      if 45 <= (event - control).days <= 1461 and control < before
                      and (event < SPLIT) == (control < SPLIT)
                      and bucket(z) == bucket(score) and abs(z - score) <= 0.5]
        if candidates:
            # First minimum is the most recent tie. Never replace an unusable path.
            _, control = min(candidates, key=lambda item: item[0])
            if index.response(event) is not None and index.response(control) is not None:
                pairs[event] = control
    return pairs


def summarize(pairs, index):
    x = [index.response(d) for d in pairs]
    y = [index.response(d) for d in pairs.values()]
    return {
        "n": len(x), "distinct_controls": len(set(pairs.values())),
        "event_pct": statistics.fmean(x), "control_pct": statistics.fmean(y),
        "gap_pct": statistics.fmean(a - b for a, b in zip(x, y)),
        "event_share_up": statistics.fmean(a > 0 for a in x),
        "control_share_up": statistics.fmean(b > 0 for b in y),
    }


def placebo(pairs, index, observed):
    rng = np.random.default_rng(20261227)
    sums = np.zeros(2000)
    counts = np.zeros(2000, dtype=int)
    shifted = {}
    gates = set(pairs) | set(pairs.values())
    for year in range(2000, 2027):
        start = date(year, 1, 1)
        length = (date(year + 1, 1, 1) - start).days
        shifts = rng.integers(1, length, size=2000)
        paths = np.array([index.response(start + i * DAY, actual=False) for i in range(length)],
                         dtype=float)
        for gate in gates:
            if gate.year == year:
                shifted[gate] = paths[((gate - start).days + shifts) % length]
    for d, c in pairs.items():
        diffs = shifted[d] - shifted[c]
        valid = np.isfinite(diffs)
        sums[valid] += diffs[valid]
        counts += valid
    ok = counts >= max(3, 0.8 * len(pairs))
    hits = np.sum(abs(sums[ok] / counts[ok]) >= abs(observed) - 1e-12)
    missing = int(np.sum(~ok))
    return {"invalid": missing, "exceedances": int(hits), "p": (1 + int(hits) + missing) / 2001}


def main(root):
    files = {label: root / name for label, name in RAW.items()}
    hashes = {label: hashlib.sha256(path.read_bytes()).hexdigest() for label, path in files.items()}
    flow = korean_sessions(files)
    index = Index({t.date(): x for t, x in yahoo(files["kospi"], "Asia/Seoul", "close")
                   if t.date() <= LAST})
    changes = won_strength(files["fed"])
    pairs = match(flow, index)
    pooled = summarize(pairs, index)
    kospi = {"all": pooled, "placebo": placebo(pairs, index, pooled["gap_pct"])}
    h10 = {}
    for name, late in [("through_2018", False), ("2019_to_2026", True)]:
        subset = {d: c for d, c in pairs.items() if (d >= SPLIT) == late}
        kospi[name] = summarize(subset, index)
        h10[name] = ols(flow, changes, late)
    result = {"sha256": hashes, "kospi_sell_decile_5d_then_5d": kospi, "h10_krw_on_kospi_foreign": h10}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
