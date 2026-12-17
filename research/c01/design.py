"""Pre-registration utilities, including the exhaustive grid and immutable signatures."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import io
import gzip
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from technicals import costs, feeds
from research.c01.cash import INDICES, COMMODITIES, NOW

SEED = 20261214
DRAWS = 1000
BLOCK = 63
HORIZONS = (5, 20, 60)
SPLITS = {"is": ("2000-01-01", "2014-12-31"),
          "validation": ("2015-01-01", "2021-12-31"),
          "holdout": ("2022-01-01", NOW.date().isoformat())}
RATES = "US2Y US10Y DE10Y JP10Y UK10Y AU10Y".split()
FX = sorted([k for k, v in feeds.assets().items()
             if v[0] == "FX G10" and k != "DXY"] + ["USDSGD", "USDCNH", "USDKRW"])
ASSETS = {"FX": FX, "Equities": INDICES, "Rates": RATES, "Commodities": COMMODITIES}
VARIANTS = {"TSMOM": ["ts21", "ts63", "ts252"], "Reversal": ["rev5"],
            "Trend": ["M0", "M1", "M2"], "Carry": ["carry"], "Positioning": ["follow", "fade"]}
FAMILY = {v: f for f, variants in VARIANTS.items() for v in variants}
UP = ("up", "down")
QUADS = tuple(g + "_" + i for g in UP for i in UP)
BUCKETS = {"all": ("all",), "growth_us": UP, "growth_oecd": UP, "inflation": UP,
           "quad_us": QUADS, "quad_oecd": QUADS, "fed": ("hiking", "hold", "cutting"),
           "dollar": UP, "vix": ("above", "below")}
KEY = ["cell", "asset", "asset_class", "family", "variant", "h", "regime", "bucket"]
MEASURES = ["n", "members"] + [a + "_" + b for a in ("atr", "unit")
                               for b in ("mean", "median", "hit", "p05", "p95")] + [
                                   "ev_gross", "ev_net", "delta_atr", "delta_unit", "delta_ev"]
INPUTS = ("cash", "fx", "yields", "macro", "policy", "cot")
BASE_COMMIT = "5e90e0ae6c53fa31e8996a4fe49f690c49046e97"


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def digest(p):
    with Path(p).open("rb") as f:
        return sha256(f.read()).hexdigest()


def tree(path):
    return {str(p.relative_to(path)): digest(p) for p in sorted(path.rglob("*")) if p.is_file()}


def save_json(path, data):
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temp.replace(path)


def load_json(path):
    return json.loads(path.read_text())


def csv(df, path):
    """Reproducible, round-trippable text with deterministic compressed header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".gz":
        with path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw,
                                                   mtime=0, compresslevel=5) as stream:
            with io.TextIOWrapper(stream, encoding="utf-8", newline="") as text:
                df.to_csv(text, index=False, lineterminator="\n")
    else:
        df.to_csv(path, index=False, lineterminator="\n")


def read(path, **kwargs):
    return pd.read_csv(path, float_precision="round_trip", **kwargs)


def rng(*fields):
    name = "|".join(map(str, (SEED, *fields)))
    return np.random.Generator(np.random.PCG64(int.from_bytes(sha256(name.encode()).digest()[:8], "little")))


def variants(asset_class, cot):
    return [v for v, f in FAMILY.items() if (f != "Carry" or asset_class == "FX")
            and (f != "Positioning" or cot)]


def inventory(contracts):
    assert len(FX) == 48 and len(set(FX)) == 48
    all_assets = {a for symbols in ASSETS.values() for a in symbols}
    assert set(contracts.asset) <= all_assets and contracts.asset.is_unique and len(all_assets) == 65
    rows = []
    for group, assets in ASSETS.items():
        for a in assets:
            proxy = costs.round_trip_atr(a, group, pd.DataFrame(index=[0]), {"atr20": pd.Series([1.0])}).iloc[0]
            mapped = a in costs.price_costs()
            rows.append(dict(asset=a, asset_class=group, has_cot=int(a in set(contracts.asset)),
                             cost_quote=proxy if mapped else np.nan,
                             fallback_atr=np.nan if mapped else proxy))
    return pd.DataFrame(rows).sort_values("asset", ignore_index=True)


def keys(inv):
    rows = []
    for group, members in inv.groupby("asset_class"):
        for a, cot in list(zip(members.asset, members.has_cot)) + [("@" + group, members.has_cot.any())]:
            for v in variants(group, cot):
                for h in HORIZONS:
                    for regime, buckets in BUCKETS.items():
                        for bucket in buckets:
                            cell = "|".join([a, v, str(h), regime, bucket])
                            rows.append((cell, a, group, FAMILY[v], v, h, regime, bucket))
    df = pd.DataFrame(rows, columns=KEY)
    assert df.cell.is_unique
    return df


def validate(lock, directory, require_candidates=False):
    for file, sha in lock["registration"].items():
        path = (HERE if file in ("definitions.md", "prior_research.csv") else directory) / file
        if digest(path) != sha:
            raise RuntimeError(f"Registration drift in {path}")
    if require_candidates:
        for file in ("candidates.csv", "directions.csv"):
            if digest(directory / file) != lock["candidate_lock"][file]:
                raise RuntimeError(f"Candidate lock mismatch for {file}")


def register(directory, contracts):
    directory.mkdir(parents=True, exist_ok=True)
    manifest = directory / "manifest.json"
    if manifest.exists() or any(directory.glob("cells*")) or (directory / "candidates.csv").exists():
        raise RuntimeError("A fresh registration directory is required")
    direct = read(contracts, dtype={"contract": str})
    inv = inventory(direct)
    grid = keys(inv)
    for df, name in [(direct, "contracts.csv"), (inv, "inventory.csv"), (grid, "grid.csv")]:
        csv(df, directory / name)
    receipt = {f: digest(HERE / f) for f in ("definitions.md", "prior_research.csv")}
    receipt.update({f: digest(directory / f) for f in ("grid.csv", "inventory.csv", "contracts.csv")})
    lock = dict(seed=SEED, draws=DRAWS, block_length=BLOCK, cutoff_utc=NOW.isoformat(),
                reference_main=BASE_COMMIT, total_cells=len(grid), split_measurements=len(grid)*len(SPLITS),
                by_class=grid.groupby("asset_class").size().to_dict(),
                by_family=grid.groupby("family").size().to_dict(),
                pooled_cells=int(grid.asset.str.startswith("@").sum()),
                unconditional_controls=int(grid.regime.eq("all").sum()),
                splits=SPLITS, registration=receipt, definitions_sha256=receipt["definitions.md"],
                definitions_recorded_utc=utc(), holdout_runs=[])
    save_json(manifest, lock)
    validate(load_json(manifest), directory)
    print(json.dumps(lock, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--contracts", type=Path, required=True)
    args = p.parse_args()
    register(**vars(args))
