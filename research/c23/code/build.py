"""Run after the protocol commit. Local cache contains only derived arrays and indices."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import time
import numpy as np
import pandas as pd

from panel import MARGIN, ASOF, WORK, ROOT, SIDES, H, YEARS, FUTURES, primary, load, add_peers, write
from cases import market_cases
from durations import duration_tables
from regime import build_regimes
from atr import calibrate

CACHE = WORK / ("study" if MARGIN == .5 else "study_one")


def save_registry(mapping, filename):
    # Integer indices and JSON keys avoid a pickle input.
    entries = []
    all_indices = []
    cursor = 0
    for key, pieces in mapping.items():
        data = np.concatenate(pieces)
        entries.append([key, cursor, cursor+len(data)])
        all_indices.append(data)
        cursor += len(data)
    np.save(CACHE / (filename+".npy"), np.concatenate(all_indices), allow_pickle=False)
    (CACHE / (filename+".json")).write_text(json.dumps(entries))


def read_registry(filename):
    x = np.load(CACHE / (filename+".npy"), mmap_mode="r")
    return {tuple(k): x[a:b] for k, a, b in json.loads((CACHE / (filename+".json")).read_text())}


class Study:
    def __init__(self):
        self.meta = pd.read_csv(CACHE / "included.csv").set_index("market")
        self.arrays = {}
        self.cases = read_registry("cases")
        self.grid = read_registry("sensitivity")
        self.current = json.loads((WORK / "regimes" / "current.json").read_text())
        self.labels = np.asarray(self.meta.index, str)
        self.classes = self.meta.asset_class.to_numpy(dtype=str)
        self.units = np.where(self.meta.unit == "bp", "bp", "pct")
        self.population = {
            "All": np.ones(len(self.meta), bool),
            **{k: self.classes == k for k in sorted(set(self.classes))},
            "FX_pairs": (self.classes == "FX") & (self.labels != "DXY"),
            "USD_pairs": (self.classes == "FX") & (self.labels != "DXY") & (self.meta.cross.to_numpy() == 0),
            "FX_crosses": self.meta.cross.to_numpy() == 1,
        }

    def __getitem__(self, key):
        if key not in self.arrays:
            self.arrays[key] = np.load(CACHE / ("daily_"+key+".npy"), mmap_mode="r")
        return self.arrays[key]

    def in_scope(self, idx, group):
        return self.population[group][self["market"][idx]]

    def period(self, idx, era):
        if era == "all":
            return np.ones(len(idx), bool)
        if era == "since_2000":
            return self["year"][idx] >= 2000
        return (self["year"][idx] <= 2015) == (era == "through_2015")

    def valid(self, idx, h, era="all"):
        if era in ("all", "since_2000"):
            return np.isfinite(self["r"+str(h)][idx]) & self.period(idx, era)
        return self.period(idx, era) & self["same"+str(h)][idx]

    def control(self, idx, h, era, kind, side, measure="share"):
        suffix = ("up" if side == 1 else "down") if measure == "share" else measure
        return self[({"all": "", "since_2000": "recent_"}.get(era, "era_"))+kind+"_"+suffix+str(h)][idx]

    def date(self, idx):
        return self["day"][idx].astype("datetime64[D]").astype(str)


def build():
    started = time.monotonic()
    CACHE.mkdir(exist_ok=True, parents=True)
    master = pd.read_csv(ROOT / "data_sources.csv").set_index("market")
    meta = master[master.status.isin(["use", "range_only"])].sort_index().copy()
    assert meta.index.is_unique
    frames = {}
    for market, row in meta.iterrows():
        path = WORK / "bars" / (market+".csv")
        if sha256(path.read_bytes()).hexdigest() != row.tape_sha256:
            raise ValueError(f"Manifest and tape disagree for {market}")
        frames[market] = frame = load(market, row)
        assert len(frame) == row.n and row.start == str(frame.date.iat[0].date())
        assert row.end == str(frame.date.iat[-1].date())
    calibrate(frames, meta, save=MARGIN == .5)
    for frame in frames.values():
        primary(frame)
    peer = add_peers(frames, meta)
    regimes, current = build_regimes(frames, meta)
    np.seterr(divide="ignore", invalid="ignore")
    registry, sensitivity = defaultdict(list), defaultdict(list)
    lengths, spells, risk, overlaps, last = [], [], [], [], {}
    total = sum(map(len, frames.values()))
    print(f"{len(frames)} markets, {total} dated sessions", flush=True)
    mm, offset = {}, 0
    for i, (m, frame) in enumerate(frames.items()):
        package = market_cases(m, frame, meta.loc[m], regimes[m], peer[m], offset)
        daily, registry1, grid1, rarity1, spells1, risk1, overlaps1, latest = package
        daily["market"] = np.full(len(frame), i, dtype=np.int16)
        daily["ny17"] = (frame.clock == "FX").to_numpy()
        if i == 0:
            for key, val in daily.items():
                mm[key] = np.lib.format.open_memmap(CACHE / ("daily_"+key+".npy"),
                                                    mode="w+", shape=(total,), dtype=val.dtype)
        assert daily.keys() == mm.keys()
        for k, val in daily.items():
            mm[k][offset:offset+len(frame)] = val
        for k, val in registry1.items():
            registry[k].append(val)
        for k, val in grid1.items():
            sensitivity[k].append(val)
        lengths.extend(rarity1)
        spells.extend(spells1)
        risk.extend(risk1)
        overlaps.extend(dict(market=m, asset_class=meta.loc[m, "asset_class"], **r) for r in overlaps1)
        if meta.loc[m, "end"] == ASOF:
            last[m] = latest
        meta.loc[m, "offset"] = offset
        offset += len(frame)
        if (i+1) % 10 == 0 or i == 0 or i+1 == len(frames):
            print(f"{i+1} / {len(frames)} through {m}, {time.monotonic()-started:.1f}s", flush=True)
    for file in mm.values():
        file.flush()
    meta.to_csv(CACHE / "included.csv")
    save_registry(registry, "cases")
    save_registry(sensitivity, "sensitivity")
    raw = json.loads(json.dumps(last, default=lambda x: x.item()), parse_constant=lambda _: None)
    (WORK / ("latest.json" if MARGIN == .5 else "latest_one.json")).write_text(json.dumps(raw, allow_nan=False))
    duration_tables(spells, risk, lengths)
    ol = pd.DataFrame(overlaps)
    totals = ol.assign(market="All", asset_class="All").groupby(
        ["market", "asset_class", "period", "side", "indicator"], as_index=False).sum()
    ol = pd.concat([totals, ol], ignore_index=True)
    ol["indicator_given_zone"] = ol.shared / ol.price_days
    ol["zone_given_indicator"] = ol.shared / ol.indicator_days
    ol["jaccard"] = ol.shared / (ol.price_days + ol.indicator_days - ol.shared)
    write(ol, "overlap.csv")
    print(f"Market tables complete in {time.monotonic()-started:.1f}s", flush=True)


if __name__ == "__main__":
    build()
