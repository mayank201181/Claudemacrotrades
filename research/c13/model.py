"""A streaming boundary between the historical scorers and return measurement.

No scorer gets a path of forward returns. Each emits only the winner at that
instant, its first possible entry session, and the pre-specified outcome map.
Scratch files include prices. They must remain outside the repository.
"""
from __future__ import annotations

from datetime import date
import gzip
import json
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import pandas as pd

KEYS = ("instrument", "frame", "study", "metric", "group", "indicator", "country", "block",
        "direction", "flip", "lead_pctl", "event", "atr_units", "bar_end_utc", "original_signal",
        "pctl_metric", "a", "b", "adir", "bdir", "tenor", "drho", "public_day")


def _native(v):
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, date):
        return v.isoformat()
    raise TypeError(type(v))


def external(path):
    path = Path(path).resolve()
    if path.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Keep C13 input and scratch data outside this checkout")
    return path


class Replay:
    def __init__(self, inputs, cache, as_of):
        self.inputs, self.cache = external(inputs), external(cache)
        self.cache.mkdir(exist_ok=True, parents=True)
        self.as_of = date.fromisoformat(str(as_of)).isoformat()
        self.prices, self.units, self.sources = {}, {}, {}
        self.bars, self.hourly = {}, {}
        self.missing, self.mapping = set(), set()
        self.count = 0
        self._tmp = None

    def add_price(self, symbol, series, unit, source):
        if unit not in ("%", "bp") or not isinstance(series, pd.Series):
            raise ValueError(f"Invalid tape {symbol}")
        values = series.astype(float).dropna()
        idx = pd.DatetimeIndex(values.index).as_unit("ns")
        if (idx.tz is not None or not idx.is_monotonic_increasing or not idx.is_unique
                or not idx.equals(idx.normalize()) or not np.isfinite(values).all()):
            raise ValueError(f"Bad sessions for {symbol}")
        values.index = idx
        values = values.loc[:self.as_of].rename(symbol)
        if values.empty:
            self.missing.add(f"{symbol} no completed daily closes")
            return
        if symbol in self.prices and (not values.equals(self.prices[symbol]) or self.units[symbol] != unit):
            raise ValueError(f"Conflicting tape {symbol}")
        self.prices[symbol], self.units[symbol], self.sources[symbol] = values, unit, str(source)

    def map(self, row, target, *, note="", role="own"):
        x = row["x"]
        self.mapping.add((row["tab"], row["id"], x["instrument"], role, target, note))

    def emit(self, row, target, *, available=None, entry=None, direction=None, note="", role="own", legs=None):
        self.map(row, target, role=role, note=note)
        obs = str(row["obs_date"])
        available = str(available or obs)
        if available > self.as_of or obs > self.as_of:
            return
        if entry is None and available < obs:
            raise ValueError("Entry precedes the observed signal")
        if (not row["signal"] or not 0 <= row["score"] <= 100 or direction not in (-1, 0, 1, None)
                or (entry is not None and not math.isfinite(entry))):
            raise ValueError("Invalid historical candidate")
        if self._tmp is None:
            self._tmp = NamedTemporaryFile(dir=self.cache, delete=False)
            self._stream = gzip.GzipFile(filename="", fileobj=self._tmp, mode="wb", compresslevel=1, mtime=0)
        x = row["x"]
        data = [row["tab"], row["id"], row["signal"], row["score"], obs, {k: x[k] for k in KEYS if k in x},
                target, available, entry, direction, role, legs]
        self._stream.write((json.dumps(data, default=_native, separators=(",", ":"), allow_nan=False)+"\n").encode())
        self.count += 1

    def save(self, name):
        """Write only to per-run scratch. Keep no external executable serialization."""
        path = self.cache / (name + ".jsonl.gz")
        if self._tmp is not None:
            self._stream.close()
            self._tmp.close()
            Path(self._tmp.name).replace(path)
            self._tmp = None
        else:
            path.write_bytes(gzip.compress(b"", mtime=0))
        symbols = sorted(set(m[4] for m in self.mapping) & self.prices.keys())
        meta = dict(as_of=self.as_of, mapping=sorted(self.mapping), missing=sorted(self.missing),
                    tapes=[[s, self.units[s], self.sources[s]] for s in symbols], count=self.count)
        (self.cache / (name + ".json")).write_text(json.dumps(meta, default=_native, sort_keys=True))
        np.savez(self.cache / (name + ".npz"),
                 **{str(i): np.array([self.prices[s].index.to_numpy(dtype="datetime64[D]").astype(int),
                                      self.prices[s].to_numpy()]) for i, s in enumerate(symbols)})

    def load(self, name):
        meta = json.loads((self.cache / (name + ".json")).read_bytes())
        if meta["as_of"] != self.as_of:
            raise ValueError("Cannot combine replays with different cutoffs")
        self.mapping.update(map(tuple, meta["mapping"]))
        self.missing.update(meta["missing"])
        with np.load(self.cache / (name + ".npz"), allow_pickle=False) as tapes:
            for i, (symbol, unit, source) in enumerate(meta["tapes"]):
                dates, levels = tapes[str(i)]
                self.add_price(symbol, pd.Series(levels, index=pd.to_datetime(dates, unit="D")), unit, source)
        with gzip.open(self.cache / (name + ".jsonl.gz")) as rows:
            count = 0
            for line in rows:
                yield json.loads(line)
                count += 1
            if count != meta["count"]:
                raise ValueError("Incomplete candidate stream")
