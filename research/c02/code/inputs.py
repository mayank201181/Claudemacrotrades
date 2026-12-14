"""Read a fixed information set. All raw files stay in an external cache."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from calendar_gb import read_calendar

ROOT = Path(__file__).resolve().parents[1]
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
PERIOD = re.compile(r"(\d{4}) ([A-Z]{3})")
STAGED = ("README.md", "lms.csv.gz", "mm23.csv.gz", "ppi.csv.gz",
          "fuel_2003_2017.csv", "fuel_2018on.csv")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_registry() -> dict:
    manifest = json.loads((ROOT / "manifest.json").read_text())
    for file, expected in manifest["frozen_sha256"].items():
        if digest(ROOT / file) != expected:
            raise ValueError(f"Changed frozen file {file}")
    return manifest


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirect on a pinned URL")


def obtain(cache: Path, offline=False) -> dict[str, Path]:
    """Fail closed if the pin or data change. Do not auto-replace an altered cache."""
    manifest = verify_registry()
    cache = cache.resolve()
    if cache == ROOT or ROOT in cache.parents:
        raise ValueError("Choose a cache outside research/c02")
    cache.mkdir(exist_ok=True, parents=True)
    sources = manifest["inputs"]

    def get(name):
        rec = sources[name]
        if Path(name).name != name:
            raise ValueError(f"Nonlocal name {name}")
        path = cache / name
        if not path.exists():
            if offline:
                raise FileNotFoundError(path)
            url = urllib.parse.urlparse(rec["url"])
            if url.scheme != "https" or url.netloc != "raw.githubusercontent.com":
                raise ValueError(f"Unexpected source for {name}")
            request = urllib.request.Request(rec["url"], headers={"User-Agent": "C02-research/1.0"})
            with urllib.request.build_opener(NoRedirect).open(request, timeout=90) as f:
                data = f.read()
            if hashlib.sha256(data).hexdigest() != rec["sha256"]:
                raise ValueError(f"Unexpected download hash for {name}")
            path.write_bytes(data)
        if digest(path) != rec["sha256"]:
            raise ValueError(f"Bad input SHA-256 for {name}")
        return path

    if "Open Government Licence" not in get("README.md").read_text(encoding="utf-8"):
        raise ValueError("Unexpected codex-inputs README")
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(zip(sources, pool.map(get, sources)))


def ons(path: Path, publication: str, last: str, keep=None):
    """Parse quoted multiline notes and CDIDs, never physical line numbers."""
    monthly, annual, periods, years = [], [], [], []
    with gzip.open(path, mode="rt", newline="", encoding="utf-8-sig") as f:
        rows = csv.reader(f)
        meta = [next(rows) for _ in range(7)]
        if [r[0] for r in meta] != [
            "Title", "CDID", "PreUnit", "Unit", "Release Date", "Next release", "Important Notes"
        ]:
            raise ValueError(f"Unexpected layout in {path.name}")
        names = meta[1][1:]
        if len(set(names)) != len(names) or set(meta[4][1:]) != {publication}:
            raise ValueError(f"CDIDs or vintage changed in {path.name}")
        if keep is not None and set(keep) - set(names):
            raise ValueError(f"{path.name} missing requested series")
        indices = [i for i, name in enumerate(names, 1) if keep is None or name in keep]
        for row in rows:
            if len(row) != len(names) + 1:
                raise ValueError(f"Ragged {path.name} row {row[0]}")
            m = PERIOD.fullmatch(row[0])
            if m:
                periods.append(pd.Period(year=int(m[1]), month=MONTHS.index(m[2]) + 1, freq="M"))
                monthly.append([row[i] or np.nan for i in indices])
            elif re.fullmatch(r"\d{4}", row[0]):
                years.append(int(row[0]))
                annual.append([row[i] or np.nan for i in indices])
    cols = [names[i - 1] for i in indices]
    mm = pd.DataFrame(monthly, index=pd.PeriodIndex(periods), columns=cols, dtype=float)
    aa = pd.DataFrame(annual, index=years, columns=cols, dtype=float)
    if str(mm.index[-1]) != last or not all(
        frame.index.is_unique and frame.index.is_monotonic_increasing for frame in (mm, aa)
    ):
        raise ValueError(f"Unexpected dates in {path.name}")
    return mm, aa


def pump(paths):
    parts = []
    for path in paths:
        df = pd.read_csv(path, encoding="utf-8-sig", usecols=[0, 1, 2])
        if [str(c).split()[0] for c in df] != ["Date", "ULSP", "ULSD"]:
            raise ValueError("Unexpected DESNZ columns")
        df.columns = ["date", "petrol", "diesel"]
        df.index = pd.to_datetime(df.pop("date"), format="%d/%m/%Y")
        parts.append(df)
    fuel = pd.concat(parts)
    if (not fuel.index.is_unique or not fuel.index.is_monotonic_increasing
            or not np.isfinite(fuel).all().all() or not (fuel > 0).all().all()
            or fuel.index.max() != pd.Timestamp("2026-12-07")):
        raise ValueError("Check staged weekly prices")
    return fuel


def base_data(paths):
    lms, _ = ons(paths["lms.csv.gz"], "17-11-2026", "2026-09")
    mm, w = ons(paths["mm23.csv.gz"], "18-11-2026", "2026-10")
    # Keep the stale PPI file in the audit trail and out of every regression.
    ons(paths["ppi.csv.gz"], "19-02-2025", "2025-01", keep=[])
    fuel = pump([paths[x] for x in STAGED[-2:]])
    dates = read_calendar(paths["gb_events.csv"])
    return lms, mm, w, fuel, dates
