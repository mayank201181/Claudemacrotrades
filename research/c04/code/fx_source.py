"""C04 spot FX. Use the pinned C01 checkout and repository root on PYTHONPATH.

Never stores public-source payloads or normalized OHLC inside this project.
Use --fetch once for a new as-of. Subsequent builds can run offline. The
optional --audit checks completed sessions against original hourly records.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import gzip
import json
from pathlib import Path

import pandas as pd

from research.c01 import fx, fx_fetch, fx_check
from technicals import data, feeds

PAIRS = sorted("EURUSD GBPUSD USDJPY AUDUSD USDCAD USDCNH USDKRW EURGBP AUDJPY".split())
assert len(PAIRS) == 9 and set(PAIRS).issubset(fx_fetch.PAIRS)
SEED = 20261215
NY = "America/New_York"
LEDGER = Path(feeds.__file__).parent / "coverage.csv"


def _snapshot(raw: Path, cutoff: pd.Timestamp) -> Path:
    """Bind both C01 modules to an identical cutoff and private snapshot."""
    cutoff = pd.Timestamp(cutoff).tz_convert("UTC")
    fx.NOW = fx_fetch.NOW = cutoff
    return Path(raw) / cutoff.strftime("%Y%m%dT%H%M%SZ")


def collect(raw: Path, cutoff: pd.Timestamp):
    """Archive each native chart page and same-pair hourly comparison."""
    root = _snapshot(raw, cutoff)
    if (root / "complete.json").exists():
        _validate_receipts(root)
        return
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(fx_fetch.backfill, root, provider, PAIRS)
                for provider in ("chart", "yahoo")]
        for job in jobs:
            job.result()
    _validate_receipts(root, seal=True)


def _validate_receipts(root: Path, seal: bool = False):
    """Bind provider status, URLs and timestamps as well as the archived bytes."""
    receipts = {}
    for asset in PAIRS:
        files = []
        for provider in ("duka", "yahoo_hour"):
            files.extend(sorted((root / "raw" / provider / asset).glob("*.meta")))
        for provider in ("chart", "yahoo"):
            path = root / "raw/status" / provider / (asset + ".json")
            status = json.loads(path.read_text())
            if status["asset"] != asset or status["provider"] != provider:
                raise ValueError(f"Incorrect status record for {asset}")
            files.append(path)
        digest = hashlib.sha256()
        for path in files:
            digest.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
        receipts[asset] = digest.hexdigest()
    marker = root / "complete.json"
    if marker.exists():
        archived = json.loads(marker.read_text())
        if receipts != {asset: archived.get(asset) for asset in PAIRS}:
            raise ValueError("FX snapshot receipts differ from the archived set")
    elif seal:
        tmp = marker.with_suffix(".tmp")
        tmp.write_text(json.dumps(receipts, sort_keys=True, indent=2) + "\n")
        tmp.replace(marker)
    return receipts


def _sources(root: Path, out: Path):
    """Verify compressed and provider hashes for the selected pairs only."""
    records, actual = [], set()
    for provider in ("duka", "yahoo_hour"):
        for asset in PAIRS:
            folder = root / "raw" / provider / asset
            actual.update(p.relative_to(root).as_posix() for p in folder.glob("*.gz"))
            for meta in sorted(folder.glob("*.meta")):
                row = json.loads(meta.read_text())
                path = meta.with_suffix(".gz")
                assert row["path"] == path.relative_to(root).as_posix()
                raw = path.read_bytes()
                assert hashlib.sha256(raw).hexdigest() == row["sha256"]
                assert hashlib.sha256(gzip.decompress(raw)).hexdigest() == row["body_sha256"]
                records.append(row)
    if not records or actual != {r["path"] for r in records}:
        raise ValueError("Missing FX source receipts or empty archive")
    data.atomic_csv(pd.DataFrame(records), out / "sources.csv")


def _construct(root: Path, target: Path, pairs):
    """Read only cached hourly data. Keep the C01 diagnostic tables private."""
    prior = pd.read_csv(LEDGER).set_index("asset")
    out = target / "fx"
    out.mkdir(exist_ok=True, parents=True)
    records, events = [], []
    for asset in pairs:
        row, log = fx.construct(root, out, asset, prior)
        events.extend(log)
        bars = pd.read_csv(out / "bars" / (asset + ".csv"), float_precision="round_trip")
        dates = pd.DatetimeIndex(bars.date)
        cut = (dates + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")
        assert len(cut) == row["rows"] and cut.is_unique and cut.is_monotonic_increasing
        assert (cut <= fx.NOW).all()
        bars["cut_utc"] = cut.strftime("%Y-%m-%dT%H:%M:%SZ")
        name = target / "bars" / (asset + ".csv")
        data.atomic_csv(bars, name)
        row["bars_sha256"] = hashlib.sha256(name.read_bytes()).hexdigest()
        records.append(row)
        print(asset, row["rows"], row["first"], row["last"], row["status"], flush=True)
    details = pd.DataFrame(records)
    data.atomic_csv(details, out / "coverage.csv")
    data.atomic_csv(pd.DataFrame(events, columns=["asset", "date", "action", "reason"]),
                    out / "cleaning_log.csv")
    ledger = details.rename(columns={"rows": "n", "reason": "detail"})
    ledger["asset_class"] = "FX"
    return ledger[["asset", "source", "status", "detail", "first", "last", "n", "asset_class",
                   "expected", "stale_days", "gaps_gt_7d", "max_gap_days", "longest_segment",
                   "duka_yahoo_overlap_hours", "quarantine", "incomplete_rolls", "large_move_flags",
                   "delta_to_a49_at_a49_end", "bars_sha256"]]


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Collect if requested, validate both SHA-256s, then build all direct pairs."""
    root = _snapshot(raw, cutoff)
    target = Path(target)
    if fetch:
        collect(raw, cutoff)
    receipts = _validate_receipts(root)
    _sources(root, target / "fx")
    ledger = _construct(root, target, PAIRS)
    ledger["fx_receipts_sha256"] = ledger.asset.map(receipts)
    data.atomic_csv(ledger, target / "coverage_fx.csv")
    return ledger


def _prefix_audit(root: Path, target: Path, table: pd.DataFrame):
    """Test rolling session boundaries and cleaning on truncated source histories."""
    import random
    rng = random.Random(SEED)
    picks = []
    for row in table.itertuples():
        bars = pd.read_csv(target / "bars" / (row.asset + ".csv"), float_precision="round_trip")
        dates = pd.DatetimeIndex(bars.date)
        picks.extend((row.asset, row.source, day) for day in dates[dates.weekday == 4])
    chosen = rng.sample(picks, min(25, len(picks)))
    results = []
    for asset in sorted({p[0] for p in chosen}):
        subset = [p for p in chosen if p[0] == asset]
        hourly = (fx.hourly_duka(root, asset, []) if subset[0][1].startswith("Dukascopy")
                  else fx.hourly_yahoo(root, asset))
        bars = pd.read_csv(target / "bars" / (asset + ".csv"), float_precision="round_trip",
                           index_col="date", parse_dates=["date"])
        for _, _, day in subset:
            cut = (day + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")
            before = hourly.loc[hourly.index + pd.Timedelta(hours=1) <= cut]
            prefix = data.ny_daily(before, asset, cut, [])
            prefix = data.clean(prefix.loc[fx.START.tz_localize(None):day], asset, [], fx=True)
            expected = bars.loc[:day, feeds.OHLC]
            pd.testing.assert_frame_equal(prefix, expected, check_exact=True, check_freq=False)
            prior = data.ny_daily(before, asset, cut - pd.Timedelta(seconds=1), [])
            assert day not in prior.index
            results.append(dict(asset=asset, date=day.date().isoformat(),
                                cut_utc=cut.isoformat(), n=len(prefix), exact=True))
    data.atomic_csv(pd.DataFrame(results), target / "fx/fx_prefix.csv")
    return results


def audit(raw: Path, target: Path, cutoff: pd.Timestamp, compare: Path | None = None):
    """Independently reconstruct up to 25 sessions per pair from provider bytes."""
    root = _snapshot(raw, cutoff)
    fx_check.SEED = SEED
    fx_check.audit(root, target / "fx", compare / "fx" if compare else None, selected=PAIRS)
    table = pd.read_csv(target / "coverage_fx.csv")
    _prefix_audit(root, target, table)
    alternatives = []
    for row in table.itertuples():
        if not str(row.source).startswith("Yahoo"):
            continue
        bars = fx.daily(row.asset, fx.hourly_duka(root, row.asset, []),
                        pd.Timestamp(row.expected), [])
        alternatives.append(dict(asset=row.asset, native_n=len(bars),
                                 native_last=str(bars.index.max().date()) if len(bars) else "",
                                 yahoo_n=row.n, yahoo_last=row.last))
    data.atomic_csv(pd.DataFrame(alternatives,
                                 columns=["asset", "native_n", "native_last", "yahoo_n", "yahoo_last"]),
                    target / "fx/fx_fallback.csv")
    for row in table.itertuples():
        file = target / "bars" / (row.asset + ".csv")
        assert hashlib.sha256(file.read_bytes()).hexdigest() == row.bars_sha256
        bars = pd.read_csv(file, float_precision="round_trip")
        orig = pd.read_csv(target / "fx/bars" / file.name, float_precision="round_trip")
        assert bars[orig.columns].equals(orig)
        local = pd.to_datetime(bars.cut_utc, utc=True).dt.tz_convert(NY)
        assert local.dt.strftime("%Y-%m-%d").tolist() == bars.date.tolist()
        assert local.dt.strftime("%H:%M:%S").eq("17:00:00").all()
        if compare:
            assert file.read_bytes() == (compare / "bars" / file.name).read_bytes()
    if compare:
        assert (target / "coverage_fx.csv").read_bytes() == (compare / "coverage_fx.csv").read_bytes()


def krw_probe(raw: Path, target: Path, cutoff: pd.Timestamp):
    """Optional coverage check only. Never substitutes an alternative history."""
    import lzma
    import requests
    from hybrid import cnh

    root = _snapshot(raw, cutoff)
    datafile = target / "fx/krw_probe.csv"
    if datafile.exists():
        return
    symbol = "USDKRW"
    chart = fx.hourly_duka(root, symbol, [])
    bars = pd.read_csv(target / "bars/USDKRW.csv", parse_dates=["date"])
    dates = [cutoff - pd.DateOffset(months=1), bars.date.min() - pd.DateOffset(months=1),
             bars.date.min() - pd.DateOffset(years=5)]
    rows = []
    for month in dates:
        url = cnh.URL.replace("USDCNH", symbol).format(year=month.year, month=month.month - 1)
        day = month.strftime("%Y-%m")
        path = target / "fx" / ("krw_" + day + ".bi5")
        try:
            r = requests.get(url, timeout=25)
            status = r.status_code
            row = dict(month=day, url=url, status=status, volume_hours=None,
                       chart_hours=len(chart.dropna()), yahoo_bars=len(bars),
                       retrieved_utc=pd.Timestamp.now(tz="UTC").isoformat(),
                       body_sha256=hashlib.sha256(r.content).hexdigest())
            if status == 200 and r.content:
                path.write_bytes(r.content)
                data = lzma.decompress(r.content)
                if len(data) != month.days_in_month * 24 * cnh.RECORD.size:
                    raise ValueError("Unexpected monthly archive size")
                row["volume_hours"] = sum(rec[-1] > 0 for rec in cnh.RECORD.iter_unpack(data))
            rows.append(row)
            if status in (401, 403, 429, 451):
                break
        except (requests.RequestException, lzma.LZMAError, ValueError) as exc:
            rows.append(dict(month=day, url=url, status=type(exc).__name__, volume_hours=None,
                             chart_hours=len(chart.dropna()), yahoo_bars=len(bars)))
            break
    probe = pd.DataFrame(rows)
    probe.to_csv(datafile, index=False)
    print(probe[["month", "status", "volume_hours", "chart_hours", "yahoo_bars"]].to_string(index=False))


def notes(target: Path, dest: Path):
    """Render source and audit metadata only. The archive and bars stay private."""
    ledger = pd.read_csv(target / "coverage_fx.csv", keep_default_na=False)
    audit_df = pd.read_csv(target / "fx/fx_audit.csv")
    sources = pd.read_csv(target / "fx/sources.csv")
    prefix = pd.read_csv(target / "fx/fx_prefix.csv")
    substitutes = pd.read_csv(target / "fx/fx_fallback.csv", keep_default_na=False)
    c01 = pd.read_csv(Path(fx.__file__).with_name("coverage.csv"), keep_default_na=False)
    c01 = c01[c01.asset.isin(PAIRS)].set_index("asset")
    assert ledger.asset.tolist() == audit_df.asset.tolist() == PAIRS
    assert ledger.n.tolist() == audit_df.rows.tolist()
    assert ledger.expected.nunique() == 1
    counts = {}
    for asset, row in c01.iterrows():
        dates = pd.read_csv(target / "bars" / (asset + ".csv"), usecols=["date"]).date
        counts[asset] = int((dates <= row["last"]).sum()) - int(row["rows"])
    native = ledger.source.str.startswith("Dukascopy")
    fallback = ledger.source.str.startswith("Yahoo")
    gaps = ledger.gaps_gt_7d.gt(0)
    quarantines = ledger.quarantine.gt(0)
    short = ledger.longest_segment.lt(252)
    no_overlap = native & ledger.duka_yahoo_overlap_hours.lt(20)
    stale = ledger.status.ne("fresh")
    cuts = ledger.expected.iloc[0]
    ny = pd.Timestamp(cuts, tz=NY) + pd.Timedelta(hours=17)
    fetched = pd.to_datetime(sources.retrieved_utc, utc=True, format="ISO8601")
    lines = [
        "# Spot FX data audit",
        "",
        f"* {ledger.n.sum():,} complete rolls in {(ledger.n > 0).sum()} of {len(ledger)} "
        f"pairs. {(~stale).sum()} reach {cuts} at 17:00 New York "
        f"({ny.tz_convert('UTC'):%H:%M} UTC). The first clean session is "
        f"{ledger.loc[ledger.n.gt(0), 'first'].min()}.",
        f"* Dukascopy BID supplied {native.sum()} histories. Yahoo hourly supplied "
        f"{fallback.sum()} ({', '.join(ledger.loc[fallback, 'asset']) or 'none'}). "
        "No Yahoo daily FX, carried hours, synthetic crosses, or cross-provider stitching.",
        f"* The longest uninterrupted segment falls short of 252 bars for "
        f"{', '.join(ledger.loc[short, 'asset']) or 'no pair'}. "
        f"{gaps.sum()} pairs contain {ledger.gaps_gt_7d.sum()} gaps exceeding "
        "seven calendar days. Method availability must be checked per pair and date.",
        "",
        "## Construction and limits",
        "",
        "[Source code](code/fx_source.py) uses the pinned C01 fx_fetch and fx.construct "
        f"directly for {', '.join(PAIRS)} from the A49 Hybrid inventory. "
        "Retrieval can follow the observation "
        "cutoff. The builder rejects every hourly bar ending after that cutoff. DXY "
        "follows the separate index clock.",
        "",
        "C01 pages backwards through [Dukascopy](https://freeserv.dukascopy.com/) hourly "
        "BID data, applies the chronological Hybrid quote guard and requires positive "
        "volume. The independent same-pair [Yahoo](https://query1.finance.yahoo.com/) "
        "comparison uses only 60-minute bars within 730 days, with quiet-hour filling "
        "disabled. A median absolute matched relative discrepancy above 1% over at least "
        "20 hours disqualifies the native chart. The entire hourly fallback can replace "
        "an absent feed or one ending more than a week early only if it supplies a newer "
        "complete session. The feed choice is a snapshot-level quality control. Historical "
        "venue selection and quoted highs or lows can change in a new vendor snapshot.",
        "",
        "A49 technicals.data.ny_daily requires 24 distinct aligned hours in "
        "[17:00, 17:00) America/New_York, including both endpoint hours. Monday starts "
        "on Sunday. A49 clean(..., fx=True) checks OHLC, nonzero range, prior-price "
        "bounds and repeated closes. Genuine dislocations can be removed by the quote "
        "guard. Short gaps can alter elapsed time to the next observed bar.",
        "",
        "## Verification",
        "",
        f"* {len(sources):,} payloads with SHA-256 checks on both the response and its gzip. "
        f"Retrieval ran from {fetched.min():%Y-%m-%d %H:%M} to "
        f"{fetched.max():%Y-%m-%d %H:%M} UTC. Per-pair receipt digests also bind "
        "timestamps, URLs and provider status. New "
        "snapshots have distinct cutoff directories. Replays read only the captured bytes.",
        f"* Seed {SEED}. C01's independent fx_check reconstructed "
        f"{audit_df.audited_bars.sum():,} sampled sessions directly from raw hourly "
        "payloads with Python zoneinfo. All four fields matched exactly. Every normalized "
        "cut was checked against the weekday label and local 17:00.",
        f"* On {len(prefix)} seeded Friday cuts, rebuilding daily sessions from only the "
        "selected provider's completed hours reproduced every OHLC observation through "
        "the cut. One second earlier the Friday roll was absent in every case. This test "
        "conditions on the provider chosen for the snapshot.",
        f"* {sum(n == 0 for n in counts.values())} of {len(counts)} counts match C01 at "
        "each earlier endpoint. A count match does not establish price equality. "
        "Moving hourly history windows and gaps in the provider's chart can change counts.",
        f"* {native.sum()-no_overlap.sum()} of {native.sum()} native pairs have at least "
        "20 overlapping hours for the independent comparison.",
        "",
        "## Short, gapped, stale or quarantined histories",
        "",
        "The final column measures the change in session count through C01's last "
        "observed date. The quarantine count "
        "includes hours from rolls already incomplete for another reason, counted "
        "once per affected session.",
        "",
        "| Pair | Last roll | Status | Bars | Longest segment | Gaps >7d | Quarantines | Δ C01 |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    changed = ledger.asset.isin([k for k, n in counts.items() if n])
    for row in ledger.loc[short | gaps | quarantines | stale | no_overlap | changed].itertuples():
        delta = f"{counts[row.asset]:+d}" if row.asset in counts else ""
        status = row.status if row.status != "stale" else f"stale by {row.stale_days}d"
        lines.append(f"| {row.asset} | {row.last} | {status} | {row.n:,} | "
                     f"{row.longest_segment:,} | {row.gaps_gt_7d} | {row.quarantine} | {delta} |")
    probe_file = target / "fx/krw_probe.csv"
    if probe_file.exists():
        lines.extend(["", "## USDKRW availability", ""])
        for item in pd.read_csv(probe_file).itertuples():
            result = "HTTP " + str(item.status) if str(item.status).isdigit() else str(item.status)
            lines.append(f"* [{item.month} BID hourly archive]({item.url}) returned {result}.")
            if str(item.status) in {"401", "403", "429", "451"}:
                lines.append("* Access check stopped at that response. This leaves the "
                             "binary archive unverified. The native chart returned no "
                             "usable hours and Yahoo's A49 comparison window is capped at "
                             "730 calendar days. A longer direct history of complete NY "
                             "rolls could not be established from these sources.")
    if len(substitutes):
        lines.extend(["", "## Whole-series substitutions", "",
                      "The A49 fallback replaces the entire native tape. A zero native count "
                      "means the chart supplied no complete 24-hour sessions.",
                      "", "| Pair | Native rolls | Native last | Yahoo rolls | Yahoo last |",
                      "|---|---:|---|---:|---|"])
        for row in substitutes.itertuples():
            lines.append(f"| {row.asset} | {row.native_n:,} | {row.native_last or '—'} | "
                         f"{row.yahoo_n:,} | {row.yahoo_last} |")
    dest.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", required=True, type=Path)
    p.add_argument("--cutoff", required=True, type=pd.Timestamp)
    p.add_argument("--target", type=Path)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--audit", action="store_true")
    p.add_argument("--compare", type=Path)
    p.add_argument("--notes", type=Path)
    p.add_argument("--probe-krw", action="store_true")
    args = p.parse_args()
    if args.notes and (not args.target or not args.audit):
        p.error("--notes requires --target and --audit")
    if args.target:
        build(args.raw, args.target, args.cutoff, args.fetch)
        if args.probe_krw:
            krw_probe(args.raw, args.target, args.cutoff)
        if args.audit:
            audit(args.raw, args.target, args.cutoff, args.compare)
            if args.notes:
                notes(args.target, args.notes)
    elif args.fetch:
        collect(args.raw, args.cutoff)
    else:
        p.error("supply --target for replay or --fetch for download")
