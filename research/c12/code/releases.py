"""Recover C03's domestic release windows, preserving survey timing and source clocks."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from datetime import UTC, datetime, time, timedelta
from hashlib import file_digest, sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

C03 = "9d8052a742960f610468e3fbab950ae261984177"
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "releases"
RAW = WORK / "raw"
BANK = {"AU": "RBA", "CA": "BoC", "EA": "ECB", "GB": "BoE", "JP": "BoJ",
        "NZ": "RBNZ", "US": "Fed", **{c: c for c in ("CN", "ID", "IN", "KR", "PH", "TH")}}
TARGETS = set("""AU_CPI_M AU_CPI_Q AU_EMP AU_UNEMP CA_CPI CA_EMP CN_CPI EA_HICP
    GB_CPI GB_PAY GB_SERVICES GB_UNEMP ID_CPI IN_CPI JP_CPI JP_TOKYO_CPI KR_CPI
    NZ_CPI NZ_UNEMP PH_CPI TH_CPI US_CORE_CPI US_CPI US_NFP""".split())
HORIZONS = (0, 1, 5)
NATIVE_SHA = "e76344a431745e1410ffa745a7b098749ff2bd3ac7e5edc9aa247274fba2d212"


def c03(name):
    return subprocess.check_output(["git", "show", f"{C03}:research/c03/{name}"], cwd=ROOT)


def table(name, **kwargs):
    return pd.read_csv(BytesIO(c03(name)), **kwargs)


def parsers(directory):
    """Reuse only C03's pinned public market parsers and metadata. No model runs."""
    for name in ("c03io.py", "design.py", "markets.py", "rates.py", "rates_pins.csv"):
        (directory / name).write_bytes(c03("code/" + name))
    sys.path.insert(0, str(directory))
    try:
        import markets
        import rates
        if any(Path(m.__file__).parent != directory for m in (markets, rates)):
            raise RuntimeError("Run releases.py standalone to isolate C03 imports")
        return markets, rates
    finally:
        sys.path.pop(0)


def acquire(pin, offline):
    name, url = pin["file"], pin["url"]
    target, meta = RAW / name, RAW / (name + ".meta")
    if not (target.is_file() and meta.is_file()):
        if offline:
            raise FileNotFoundError(target)
        headers = {"User-Agent": "Mozilla/5.0"} if name == "DXY.json" else {}
        with requests.get(url, headers=headers, timeout=240, allow_redirects=False, stream=True) as r:
            if r.status_code != 200:
                raise OSError(f"HTTP {r.status_code} for {url}")
            hasher = sha256()
            with target.open("wb") as dst:
                for block in r.iter_content(1024 * 1024):
                    dst.write(block)
                    hasher.update(block)
        receipt = dict(file=name, url=url, sha256=hasher.hexdigest(),
                       retrieved_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
        meta.write_text(json.dumps(receipt) + "\n")
    receipt = json.loads(meta.read_text())
    with target.open("rb") as f:
        digest = file_digest(f, "sha256").hexdigest()
    if (name, url, digest) != (receipt["file"], receipt["url"], receipt["sha256"]):
        raise ValueError(f"Corrupt or different input for {name}")
    if name in {"cn", "in", "in2tail", "ph", "id.tgz", "kr2", "in2extra"} and digest != pin["sha256"]:
        raise ValueError(f"Changed pinned rate history for {name}")
    return receipt


def indicators():
    cols = ["event", "country", "release_utc", "release_local_date", "actual", "consensus",
            "surprise", "surprise_unit", "timing", "clock_basis", "actual_basis"]
    e = table("events.csv", usecols=cols)
    # Preserve exact line numbers in the C03 ledger and simultaneous targets.
    e["source"] = "C03@" + C03[:7] + "/events.csv#L" + (e.index + 2).astype(str)
    out = e.loc[e.event.isin(TARGETS) & e.release_utc.between(
        "2012-01-01T00:00:00Z", "2026-12-14T23:51:24Z")].copy()
    out = out.rename(columns={"release_local_date": "date", "surprise": "release_surprise",
                              "surprise_unit": "release_unit", "timing": "quote_timing",
                              "clock_basis": "clock_note", "actual_basis": "release_actual_basis"})
    out["bank"] = out.country.map(BANK)
    out["id"] = "rel_" + out.event + "_" + out.date
    out["kind"] = "release"
    if (set(out.event) != TARGETS or len(out) != 3813 or not out.id.is_unique
            or out.bank.isna().any() or out.duplicated(["event", "release_utc"]).any()
            or not np.allclose(out.actual - out.consensus, out.release_surprise, equal_nan=True)
            or not out.consensus.isna().equals(out.quote_timing.eq("missing"))):
        raise ValueError("C03 release universe, survey timing or surprise mismatch")
    return out.sort_values(["release_utc", "event"]).reset_index(drop=True)


def fx_marks(m, sources):
    """Use the observation clocks and terminal dates in C03, never refreshed tails."""
    meta = table("series.csv").set_index("asset")
    cross = m.ecb((RAW / "ecb.csv").read_bytes())
    marks = {}
    for cc, bank in BANK.items():
        md = meta.loc["DXY" if cc == "US" else cc + "_FX"]
        name = sources[md.source]["file"]
        if cc == "US":
            raw = m.chart((RAW / name).read_bytes(), "DX-Y.NYB")
        elif cc in ("ID", "PH"):
            raw = cross["IDR" if cc == "ID" else "PHP"]
        else:
            raw = m.fed((RAW / name).read_bytes(), m.H10[cc][3])
        stamps = [(m.iso(m.stamp(d, md.timezone, md.clock)), float(format(v, ".12g")))
                  for d, v in sorted(raw.items()) if md.first_utc[:10] <= str(d) <= md.last_utc[:10]]
        t, values = zip(*stamps)
        if (len(t), t[0], t[-1]) != (md.n, md.first_utc, md.last_utc):
            raise ValueError(f"Calendar changes to {cc} against C03")
        marks[cc] = pd.DataFrame({"bank": bank, "obs_utc": t, "value": values})
    pd.concat(marks.values()).to_csv(WORK / "native.csv", index=False, float_format="%.12g")
    if sha256((WORK / "native.csv").read_bytes()).hexdigest() != NATIVE_SHA:
        raise ValueError("The normalized FX panel differs from the 17 Dec retrieval")
    return marks


def reaction(clock, levels, t):
    """Native C03 clocks. The mark exactly at a release belongs to neither side."""
    i, j = bisect_left(clock, t) - 1, bisect_right(clock, t)
    result = {}
    if i < 0 or t - clock[i] > 7 * 86400:
        return {"c03_status": "missing_pre"}
    result["c03_pre_utc"] = iso(clock[i])
    if j == len(clock) or clock[j] - t > 7 * 86400:
        return result | {"c03_status": "missing_D0"}
    for h in HORIZONS:
        k = j + h
        if k >= len(clock) or any(clock[b] - clock[b-1] > 7 * 86400 for b in range(i+1, k+1)):
            return result | {"c03_status": f"missing_D{h}"}
        result[f"c03_fx_{h}_utc"] = iso(clock[k])
        result[f"c03_fx_{h}_log_pct"] = 100 * math.log(levels[k] / levels[i])
    return result | {"c03_status": "complete"}


def iso(seconds):
    return datetime.fromtimestamp(int(seconds), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def yields(r):
    """Exact two-year series only. C03's Korean three-year slot is deliberately unused."""
    def get(name):
        return (RAW / name).read_bytes()
    rate = {
        "CN": r.china(get, 2),
        "IN": {d: pair[0] for d, pair in r.extend(r.india_updates(get, r.india(get("in"))[2], 2)).items()},
        "PH": r.csv_series(get("ph"), "Date", "2Y"),
        "ID": r.indonesia(RAW / "id.tgz"),
        "KR": r.csv_series(get("kr2"), "TIME", "DATA_VALUE"),
    }
    pins = table("code/rates_series.csv").set_index("asset")
    for cc, x in rate.items():
        if cc == "KR":
            if len(x) != 1415 or min(x).isoformat() != "2021-03-10":
                raise ValueError("Korean 2y archive changed")
            continue
        md = pins.loc[cc + "_2Y"]
        _, zone, clock, *_ = r.YIELDS[cc]
        digest = sha256()
        for d, value in sorted(x.items()):
            stamp = datetime.combine(d, time.fromisoformat(clock), ZoneInfo(zone))
            digest.update(f"{r.iso(stamp)},{value:.12g},,\n".encode())
        if len(x) != md.n or digest.hexdigest() != md.sha256:
            raise ValueError(f"Normalization changed for {cc} 2y")
    # Append only after the end of the C03 Indian history. The archive has
    # dates in US order, unlike the C03 extension's day-month-year convention.
    old = r.csv_series(get("in2tail"), "Date", "Price", fmt="%d-%m-%Y")
    new = r.csv_series(get("in2extra"), "Date", "Price", fmt="%m/%d/%Y")
    r.compare(old, new, 1963, 0, "India 2y extension")
    last = max(rate["IN"])
    rate["IN"].update({d: v for d, v in new.items() if d > last and d.weekday() < 5})
    return {cc: (sorted(x), x) for cc, x in rate.items()}


def changes(curves, cc, release):
    if cc not in curves:
        return {}
    days, x = curves[cc]
    local = release.astimezone(ZoneInfo("America/New_York"))
    cut = local.date() - timedelta(days=int(local.time() <= time(17)))
    while cut.weekday() >= 5:
        cut -= timedelta(days=1)
    end = bisect_right(days, cut) - 1
    if end < 0 or (cut - days[end]).days > 5:
        return {}
    name = {"KR": "ECOS", "CN": "ChinaBond", "PH": "PDEx BVAL", "ID": "PHEI",
            "IN": "India archive" if days[end].isoformat() <= "2026-01-30" else "India extension"}
    out = {"external_y2_date": days[end].isoformat(), "external_y2_source": name[cc] + " 2y"}
    for n, max_days in ((5, 12), (21, 40)):
        if end >= n and (days[end] - days[end-n]).days <= max_days:
            out[f"external_y2_{n}_bp"] = round(100 * (x[days[end]] - x[days[end-n]]), 8)
            out[f"external_y2_{n}_date"] = days[end-n].isoformat()
    return out


def check_aggregates(out):
    """Verify counts and move magnitudes against all 72 pinned domestic cells."""
    ref = table("reaction_table.csv", usecols=["event", "asset", "window", "regime", "panel",
                                              "event_n", "mean_abs_event", "median_abs_event",
                                              "n_raw_pos", "n_raw_neg", "mean_raw_pos", "mean_raw_neg"])
    ref = ref.loc[(ref.panel == "primary") & (ref.regime == "all")].set_index(["event", "asset", "window"])
    audit = []
    for event, g in out.groupby("event"):
        asset = "DXY" if event[:2] == "US" else event[:2] + "_FX"
        for h in HORIZONS:
            key = event, asset, f"D{h}"
            moves = g[f"c03_fx_{h}_log_pct"]
            a = moves.dropna().abs()
            positive = moves[g.release_surprise > 0].dropna()
            negative = moves[g.release_surprise < 0].dropna()
            expected = ref.loc[key]
            counts = (len(a), len(positive), len(negative))
            reference = (expected.event_n, expected.n_raw_pos, expected.n_raw_neg)
            if counts != reference or not np.allclose(
                    [a.mean(), a.median(), positive.mean(), negative.mean()],
                    [expected.mean_abs_event, expected.median_abs_event,
                     expected.mean_raw_pos, expected.mean_raw_neg],
                    rtol=0, atol=1e-9, equal_nan=True):
                raise ValueError(f"Failed to reproduce C03 for {key}")
            audit.append((*key, len(a), a.mean(), a.median()))
    pd.DataFrame(audit, columns=["event", "asset", "window", "n", "mean_abs", "median_abs"]).to_csv(
        WORK / "replication.csv", index=False)


def build(offline):
    if not (ROOT / "definitions.md").exists():
        raise FileNotFoundError("Definitions must precede any joins")
    RAW.mkdir(exist_ok=True, parents=True)
    events = indicators()
    with TemporaryDirectory(dir=WORK) as temp:
        m, r = parsers(Path(temp))
        sources = {x["url"]: x for x in table("code/markets_sources.csv").to_dict("records")}
        urls = {x.source for x in table("series.csv").itertuples()
                if x.asset in {("DXY" if cc == "US" else cc + "_FX") for cc in BANK}}
        inputs = [sources[url] for url in sorted(urls)]
        inputs += [r.PINS[k] for k in ("cn", "in", "in2tail", "ph", "id.tgz")]
        saved = pd.read_csv(ROOT / "code" / "releases_inputs.csv")
        inputs += saved[saved.file.isin(["kr2", "in2extra"])].to_dict("records")
        if len(inputs) != 19 or set(saved.url) != {p["url"] for p in inputs}:
            raise ValueError("Unexpected release input inventory")
        receipts = [acquire(p, offline) for p in inputs]
        pd.DataFrame(receipts).to_csv(WORK / "sources.csv", index=False)
        native = fx_marks(m, sources)
        curves = yields(r)
    fields = {}
    for cc, series in native.items():
        t = pd.to_datetime(series.obs_utc, utc=True).to_numpy(dtype="datetime64[s]").astype("int64")
        for row in events[events.country == cc].itertuples():
            release = datetime.fromisoformat(row.release_utc)
            outcome = reaction(t, series.value.values, int(release.timestamp()))
            fields[row.Index] = outcome | changes(curves, cc, release)
    out = events.join(pd.DataFrame.from_dict(fields, orient="index"))
    check_aggregates(out)
    out.to_csv(WORK.parent / "releases.csv", index=False, float_format="%.12g")
    print(f"Matched C03 at all {len(TARGETS) * len(HORIZONS)} domestic windows.")
    print(out.groupby(["country", "c03_status"]).size().unstack(fill_value=0))
    print(out.groupby("country")[["external_y2_5_bp", "external_y2_21_bp"]].count())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    build(parser.parse_args().offline)
