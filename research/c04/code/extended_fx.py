"""C04 expanded spot FX. Raw archives and normalized bars stay outside Git.

Run with the same repository and pinned C01 tree as fx_source.py. This
extension is independent of the core pair list and never writes a core bar.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import gzip
import json
from pathlib import Path
import shutil

import pandas as pd

from research.c01 import fx, fx_fetch, fx_check
from technicals import data, feeds
if __package__:
    from . import fx_source as core
else:
    import fx_source as core

ASIA = set("CNH CNY HKD SGD INR IDR KRW TWD THB MYR PHP".split())
OTHER = {"MXN", "BRL", "ZAR", "HUF", "TRY"}
UNIVERSE = feeds.assets()
PAIRS = sorted(k for k, (group, _) in UNIVERSE.items()
               if k not in core.PAIRS and k != "DXY" and (
                   group == "FX G10" or (group == "FX Asia/EM"
                   and {k[:3], k[3:]} & (ASIA | OTHER))))
assert not set(PAIRS).intersection(core.PAIRS)
assert sum(group == "FX G10" and k != "DXY" and k in PAIRS + core.PAIRS
           for k, (group, _) in UNIVERSE.items()) == 45


def snapshot(raw: Path, cutoff: pd.Timestamp):
    return core._snapshot(Path(raw), pd.Timestamp(cutoff))


def _receipt(root, asset):
    """Check status receipts, raw compressed bytes and original response bodies."""
    digest = sha256()
    rows = []
    for folder in ["duka", "yahoo_hour"]:
        sub = root / "raw" / folder / asset
        for file in sorted(sub.glob("*.meta")):
            digest.update(file.relative_to(root).as_posix().encode() + b"\0" + file.read_bytes() + b"\0")
            obj = json.loads(file.read_text())
            path = file.with_suffix(".gz")
            payload = path.read_bytes()
            assert path.relative_to(root).as_posix() == obj["path"]
            assert sha256(payload).hexdigest() == obj["sha256"]
            assert sha256(gzip.decompress(payload)).hexdigest() == obj["body_sha256"]
            rows.append(dict(asset=asset, **obj))
        assert len(list(sub.glob("*.gz"))) == len(list(sub.glob("*.meta")))
    for provider in ["chart", "yahoo"]:
        file = root / "raw/status" / provider / (asset + ".json")
        status = json.loads(file.read_text())
        assert status["asset"] == asset and status["provider"] == provider
        digest.update(file.relative_to(root).as_posix().encode() + b"\0" + file.read_bytes() + b"\0")
    return digest.hexdigest(), rows


def collect(raw: Path, cutoff: pd.Timestamp):
    """Reuse matching immutable C01 receipts. New snapshots request only expansion pairs."""
    root = snapshot(raw, cutoff)
    root.mkdir(parents=True, exist_ok=True)
    marker = root / "complete.json"
    current = json.loads(marker.read_text()) if marker.exists() else {}
    if set(PAIRS).issubset(current):
        return
    prior = Path(raw).parent / "fx" / root.name
    shared = prior / "complete.json"
    original = json.loads(shared.read_text()) if shared.exists() else {}
    reused = sorted((set(PAIRS) & set(original)) - set(current))
    for asset in reused:
        for source in ["duka", "yahoo_hour"]:
            rel = Path("raw") / source / asset
            if (prior / rel).exists():
                shutil.copytree(prior / rel, root / rel, dirs_exist_ok=True)
        for provider in ["chart", "yahoo"]:
            rel = Path("raw/status") / provider / (asset + ".json")
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(prior / rel, root / rel)
        if _receipt(root, asset)[0] != original[asset]:
            raise ValueError("Mismatched cached FX receipt for " + asset)
    pending = sorted(set(PAIRS) - set(reused) - set(current))
    print("Cache hits", len(reused), "New requested pairs", pending, flush=True)
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(fx_fetch.backfill, root, provider, pending)
                for provider in ("chart", "yahoo")]
        for job in jobs:
            job.result()
    manifest = {s: _receipt(root, s)[0] for s in PAIRS}
    tmp = marker.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    tmp.replace(marker)


# Distinct USD quote symbols for direct onshore currencies whose native chart
# is absent or stale. Do not query another domain if this host refuses access.
ALIASES = sorted({"USDBRL", "USDINR", "USDCNY", "USDIDR", "USDMYR", "USDPHP", "USDTWD"})


def collect_alternates(raw: Path, cutoff: pd.Timestamp):
    """Check direct quote symbols without merging tapes or carrying hours."""
    from urllib.parse import quote
    root = snapshot(raw, cutoff)
    aux = root / "alternate"
    aux.mkdir(parents=True, exist_ok=True)
    status = aux / "receipts.json"
    if status.exists():
        return
    log = {}
    # A refused primary request never triggers a second attempt via an alias.
    for check in (root / "raw/status/yahoo").glob("*.json"):
        reason = json.loads(check.read_text())["reason"]
        if any(s in reason for s in ("401", "403", "429", "451", "cooling down")):
            status.write_text("{}\n")
            return
    for s in ALIASES:
        symbol = s[3:] + "=X"
        path = f"yahoo_hour/{s}/{fx.NOW:%Y%m%dT%H%M}_direct.json.gz"
        url = feeds.market_sources.YAHOO + quote(symbol, safe="") + "?interval=60m&range=730d"
        row = dict(url=url, symbol=symbol, status="ok")
        log[s] = row
        try:
            body = fx_fetch.archive(aux, path, url, {"User-Agent": "Mozilla/5.0"})
            info = json.loads(body)["chart"]["result"][0]["meta"]
            if not feeds.yahoo_matches(s, info) or info.get("dataGranularity") not in ("60m","1h"):
                raise ValueError("Quote or time interval mismatch")
            row["response_symbol"] = info["symbol"]
        except (ValueError, OSError, TypeError, KeyError, IndexError, RuntimeError) as exc:
            code = getattr(exc, "code", None)
            row["status"] = type(exc).__name__ + (" " + str(code) if code else "")
            if code in (401, 403, 429, 451):
                break
        print(s, row, flush=True)
    status.write_text(json.dumps(log, sort_keys=True, indent=2) + "\n")


def _check_alternates(root: Path, sources: list):
    aux = root / "alternate"
    info = json.loads((aux / "receipts.json").read_text())
    for asset, record in info.items():
        for file in sorted((aux / "raw/yahoo_hour" / asset).glob("*.meta")):
            details = json.loads(file.read_text())
            path = file.with_suffix(".gz")
            assert details["path"] == path.relative_to(aux).as_posix()
            assert details["url"] == record["url"]
            blob = path.read_bytes()
            assert sha256(blob).hexdigest() == details["sha256"]
            assert sha256(gzip.decompress(blob)).hexdigest() == details["body_sha256"]
            details["path"] = path.relative_to(root).as_posix()
            sources.append(dict(asset=asset, **details))
    return info


def _compatible(first, second):
    """A49 identity check whenever there are at least 20 same-hour observations."""
    left, right = (s.close.loc[~s.index.duplicated(keep="last")] for s in (first, second))
    paired = pd.concat([left, right], axis=1, join="inner").dropna()
    ok = len(paired) < 20 or (paired.iloc[:, 0] / paired.iloc[:, 1] - 1).abs().median() <= .01
    return len(paired), ok


def _normalize(asset, root, alternatives, log):
    target, _ = data.clock(asset, fx.NOW)
    detail = []
    for provider in ("chart", "yahoo"):
        entry = json.loads((root / "raw/status" / provider / (asset + ".json")).read_text())
        if entry["reason"]:
            detail.append(provider + " " + entry["reason"])
    native = fx.hourly_duka(root, asset, log)
    yahoo = fx.hourly_yahoo(root, asset)
    overlap, ok = _compatible(native, yahoo)
    if not ok:
        detail.append("Native chart rejected on same-hour identity")
        native = fx.empty()
    d = fx.daily(asset, native, target, log)
    y = fx.daily(asset, yahoo, target, log)
    alias_n = None
    alt = alternatives.get(asset)
    alt_chosen = False
    if alt and alt["status"] == "ok":
        other = fx.hourly_yahoo(root / "alternate", asset)
        if _compatible(other, yahoo)[1] and _compatible(other, native)[1]:
            b = fx.daily(asset, other, target, [])
            alias_n = len(b)
            if len(b) > len(y) and (y.empty or b.index[-1] >= y.index[-1]):
                y = b
                alt_chosen = True
                detail.append("Longer verified same-pair hourly alias")
        else:
            detail.append("Rejected alternative quote on same-hour identity")
    use_yahoo = len(y) and (d.empty or
                            (d.index[-1] < target - pd.Timedelta(days=7) and y.index[-1] > d.index[-1]))
    source = "Dukascopy BID"
    bars = d
    prefix_end = ""
    if use_yahoo:
        bars = y
        source = "Yahoo 60m alias" if alt_chosen else "Yahoo 60m"
        if len(d) and (y.index[0] - d.index[-1]).days > 14:
            bars = pd.concat([d, y])
            prefix_end = str(d.index[-1].date())
            source = "Dukascopy BID then " + source
            detail.append("Separate native segment ends " + prefix_end +
                          ", direct hourly fallback starts " + str(y.index[0].date()))
    if bars.empty:
        detail.append("No complete direct 24-hour NY rolls")
        source = ""
    else:
        source += " hourly to 17:00 America/New_York"
    assert bars.index.is_unique and bars.index.is_monotonic_increasing
    assert (bars.index.weekday < 5).all() and (bars.index <= target).all()
    assert bars[feeds.OHLC].gt(0).all().all()
    elapsed = bars.index.to_series().diff().dt.days
    lengths = elapsed.groupby(elapsed.gt(14).cumsum()).size()
    stale = (target - bars.index[-1]).days if len(bars) else None
    if stale:
        detail.append(f"stale by {stale} calendar days vs expected NY close")
    status = "unavailable" if bars.empty else "stale" if stale else "fresh"
    cut = (bars.index + pd.Timedelta(hours=17)).tz_localize(core.NY).tz_convert("UTC")
    assert (cut <= fx.NOW).all()
    out = bars.rename_axis("date").reset_index()
    out["cut_utc"] = cut.strftime("%Y-%m-%dT%H:%M:%SZ")
    row = dict(asset=asset, asset_class="FX", source=source, status=status, detail=" | ".join(detail),
               first=str(bars.index[0].date()) if len(bars) else "",
               last=str(bars.index[-1].date()) if len(bars) else "", n=len(bars),
               unit=f"{asset[3:]}/{asset[:3]}", expected=str(target.date()),
               bar_type="ohlc" if len(bars) else "unavailable",
               last_available_utc=out.cut_utc.iat[-1] if len(out) else "",
               stale_days=stale, gaps_gt_7d=int(elapsed.gt(7).sum()),
               gaps_gt_14d=int(elapsed.gt(14).sum()), longest_segment_14d=int(lengths.max()) if len(lengths) else 0,
               latest_segment_14d=int(lengths.iloc[-1]) if len(lengths) else 0,
               native_n=len(d), yahoo_n=len(y), alias_n=alias_n,
               overlap_hours=overlap, native_prefix_end=prefix_end,
               quarantine=sum(evt[2] == "quarantine" for evt in log))
    return out, row


def build(raw: Path, target: Path, cutoff: pd.Timestamp, fetch: bool):
    """Write strict 17:00 New York sessions for the expansion only."""
    raw, target = Path(raw), Path(target)
    if fetch:
        collect(raw, cutoff)
        collect_alternates(raw, cutoff)
    root = snapshot(raw, cutoff)
    marker = json.loads((root / "complete.json").read_text())
    rows, sources, cleaning = [], [], []
    alt = _check_alternates(root, sources)
    for asset in PAIRS:
        digest, records = _receipt(root, asset)
        if digest != marker[asset]:
            raise ValueError("Changed source archive for " + asset)
        sources.extend(records)
        log = []
        bars, row = _normalize(asset, root, alt, log)
        path = target / "bars" / (asset + ".csv")
        data.atomic_csv(bars, path)
        row.update(bars_sha256=sha256(path.read_bytes()).hexdigest(), fx_receipts_sha256=digest)
        rows.append(row)
        cleaning.extend(log)
        print(asset, row["n"], row["first"], row["last"], row["status"], flush=True)
    ledger = pd.DataFrame(rows)
    data.atomic_csv(ledger, target / "coverage_extended_fx.csv")
    for row in sources:
        row["path"] = root.name + "/" + row["path"]
        row["fetched_utc"] = row.pop("retrieved_utc")
    data.atomic_csv(pd.DataFrame(sources), target / "sources_extended_fx.csv")
    data.atomic_csv(pd.DataFrame(cleaning, columns=["asset", "date", "action", "reason"]),
                    target / "extended_fx/cleaning.csv")
    return ledger


def audit(raw: Path, target: Path, cutoff: pd.Timestamp, compare: Path | None = None):
    """Rebuild sampled rolls from raw prices. Check both sides of each provider change."""
    from datetime import datetime, timedelta
    from random import Random
    from zoneinfo import ZoneInfo
    root = snapshot(raw, cutoff)
    table = pd.read_csv(target / "coverage_extended_fx.csv", keep_default_na=False)
    rng = Random(core.SEED)
    ny = ZoneInfo(core.NY)
    assert table.asset.tolist() == PAIRS
    audit_rows = []
    for row in table.itertuples():
        file = target / "bars" / (row.asset + ".csv")
        assert sha256(file.read_bytes()).hexdigest() == row.bars_sha256
        if compare:
            assert file.read_bytes() == (compare / "bars" / file.name).read_bytes()
        bars = pd.read_csv(file, float_precision="round_trip", parse_dates=["date"],
                           index_col="date")
        assert len(bars) == row.n and bars.index.is_unique and bars.index.is_monotonic_increasing
        if bars.empty:
            continue
        cut = pd.to_datetime(bars.cut_utc, utc=True).dt.tz_convert(core.NY)
        assert cut.dt.strftime("%Y-%m-%d").tolist() == bars.index.strftime("%Y-%m-%d").tolist()
        assert cut.dt.strftime("%H:%M:%S").eq("17:00:00").all()
        assert (cut <= cutoff).all() and (bars.index.weekday < 5).all()
        size = int(row.native_n) if row.native_prefix_end else (
            len(bars) if row.source.startswith("Dukascopy") else 0)
        if row.native_prefix_end:
            assert bars.index[size - 1] == pd.Timestamp(row.native_prefix_end)
            assert (bars.index[size] - bars.index[size - 1]).days > 14
        epochs = [("Dukascopy", bars.iloc[:size]), ("Yahoo 60m", bars.iloc[size:])]
        for provider, section in epochs:
            if section.empty:
                continue
            stamps = set(rng.sample(list(section.index), min(25, len(section))))
            stamps.update([section.index.min(), section.index.max()])
            hours = {}
            for label in sorted(stamps):
                end = datetime(label.year, label.month, label.day, 17, tzinfo=ny)
                start = end - timedelta(days=1)
                times = list(range(int(start.timestamp()), int(end.timestamp()), 3600))
                assert len(times) == 24
                hours[label] = times
            path = root / "alternate" if provider.startswith("Yahoo") and "alias" in row.source else root
            original = fx_check.raw_sample(path, row.asset, provider,
                                           {t for times in hours.values() for t in times})
            for day, times in hours.items():
                observed = [original[t] for t in times]
                reconstructed = [observed[0][0], max(z[1] for z in observed),
                                 min(z[2] for z in observed), observed[-1][3]]
                assert reconstructed == bars.loc[day, feeds.OHLC].tolist(), (row.asset, day)
            audit_rows.append(dict(asset=row.asset, provider=provider, n=len(section),
                                   first=str(section.index.min().date()), last=str(section.index.max().date()),
                                   verified=len(stamps), gap_before=(section.index.min()-bars.index[size-1]).days
                                   if size and provider.startswith("Yahoo") else None))
    df = pd.DataFrame(audit_rows)
    assert df.n.sum() == table.n.sum()
    data.atomic_csv(df, target / "extended_fx/audit.csv")
    if compare:
        for key in ["coverage_extended_fx.csv", "sources_extended_fx.csv", "extended_fx/cleaning.csv"]:
            assert (target / key).read_bytes() == (compare / key).read_bytes(), key
    print("Verified sessions", int(df.verified.sum()), "Source epochs", len(df),
          "Second build compared", bool(compare), flush=True)
    return df


def notes(target: Path, output: Path):
    """Report instrument counts, clock audits and source availability only."""
    f = pd.read_csv(target / "coverage_extended_fx.csv", keep_default_na=False)
    a = pd.read_csv(target / "extended_fx/audit.csv")
    urls = pd.read_csv(target / "sources_extended_fx.csv")
    times = pd.to_datetime(urls.fetched_utc, utc=True, format="ISO8601")
    assert f.asset.tolist() == PAIRS and a.n.sum() == f.n.sum()
    native = f.native_prefix_end.ne("")
    g10 = [s for s in f.asset if UNIVERSE[s][0] == "FX G10"]
    stale = f.status.eq("stale")
    missing = f.status.eq("unavailable")
    fresh = f.status.eq("fresh")
    prefix = f.loc[native]
    lines = [
        "# Extended spot FX",
        "",
        f"* {len(f)} additional direct pairs include {len(g10)} G10 crosses and USD pairs, "
        f"plus {len(f)-len(g10)} Asian and other emerging-market pairs. Combined with the "
        f"{len(core.PAIRS)} core pairs, these cover the full A49 spot inventory. DXY has "
        "a separate exchange clock.",
        f"* {f.n.sum():,} clean sessions. {fresh.sum()} tapes reach {f.expected.iat[0]} "
        f"at 17:00 New York, {stale.sum()} are stale and {missing.sum()} have no "
        f"complete session ({', '.join(f.loc[missing,'asset']) or 'none'}). The first "
        f"completed bar in this extension is {f.loc[f.n.gt(0),'first'].min()}.",
        f"* {int(a.verified.sum()):,} independent reconstructions matched the four price "
        f"fields exactly, using up to 25 seeded observations plus each endpoint in "
        f"{len(a)} separate source histories. Seed {core.SEED}.",
        "",
        "## Session and source rules",
        "",
        "[The adapter](code/extended_fx.py) reuses the C01 hourly readers, chronological "
        "Dukascopy quote guard and A49 NY roll and cleaning functions. A completed session "
        "requires 24 aligned hourly bars in the half-open interval from 17:00 on the "
        "preceding day through 17:00 New York, including both endpoint hours. Monday "
        "opens Sunday evening. Each bar uses direct quotes from a single source. "
        "There are no synthetic crosses, carried hours, fixings, daily Yahoo FX candles or "
        "price interpolation.",
        "",
        f"Downloaded and reused {len(urls)} public responses captured between "
        f"{times.min():%Y-%m-%d %H:%M} and {times.max():%Y-%m-%d %H:%M} UTC. "
        "All observation windows stop at the original information cutoff. Both archived "
        "and uncompressed SHA-256 hashes are checked on replay.",
        "",
        "The preferred source is Dukascopy hourly BID with positive volume. Reject its "
        "chart when at least 20 matched hourly closes differ from the same-pair Yahoo "
        "series by more than 1% in median absolute relative terms. If missing or more "
        "than seven calendar days stale, use a newer complete Yahoo hourly tape capped at "
        "730 days. A separately verified Yahoo symbol can replace the primary Yahoo series "
        "only if it contributes more complete sessions without moving the last one earlier. "
        "Quote comparisons and feed choice apply to the downloaded snapshot.",
        "",
        "## Separate provider histories",
        "",
        "The core uses a single provider per pair. This extension retains an older "
        "verified BID history only if it ends more than 14 calendar days before the "
        "newer provider begins. The atlas resets both paths and volatility estimates at "
        "these gaps. Each date belongs to a single provider. No comparison window or "
        "subsequent path may span the boundary.",
        "",
        "| Pair | BID first | BID last | BID rolls | Yahoo first | Yahoo last | Yahoo rolls | Gap in days |",
        "|---|---|---|---:|---|---|---:|---:|",
    ]
    for asset in prefix.asset:
        left, right = list(a.loc[a.asset.eq(asset)].itertuples())
        assert left.provider == "Dukascopy" and right.provider == "Yahoo 60m" and right.gap_before > 14
        lines.append(f"| {asset} | {left.first} | {left.last} | {left.n:,} | "
                     f"{right.first} | {right.last} | {right.n:,} | {int(right.gap_before):,} |")
    lines += [
        "",
        "## Stale or unavailable tapes",
        "",
        "The last segment counts completed rolls following the most recent gap exceeding "
        "14 days. A long earlier history cannot repair a short current segment. Staleness "
        "is measured against the expected weekday close, so holidays can contribute.",
        "",
        "| Pair | Last roll | Days stale | All rolls | Last segment |",
        "|---|---|---:|---:|---:|",
    ]
    for row in f.loc[stale | missing].itertuples():
        age = int(float(row.stale_days)) if row.stale_days != "" else "—"
        lines.append(f"| {row.asset} | {row.last or 'unavailable'} | {age} | {row.n:,} | "
                     f"{row.latest_segment_14d:,} |")
    lines += [
        "",
        "## Limits on additional history",
        "",
        "* The table gives counts for verified, direct hourly Yahoo quote symbols "
        "alongside those for the selected Yahoo tape. Aliases share a vendor and "
        "cannot provide independent price confirmation.",
        "* [FXCM's public H1 sample](https://github.com/fxcm/MarketData#candledata) "
        "and [this HistData instrument list](https://github.com/philipperemy/FX-1-Minute-Data/blob/master/pairs.csv) "
        "omit USDIDR and USDMYR. The [Cboe FX product catalogue](https://datashop.cboe.com/fx-top-of-order-book-historical-data) "
        "lists its IDR, INR, PHP, KRW and TWD dollar contracts as one-month NDFs. "
        "Those contracts are outside this spot universe.",
        "* Stooq presented a browser verification challenge. The independent "
        "Dukascopy binary archive had already returned HTTP 429 in the [core data check](fx_notes.md). "
        "Neither was pursued. The ordinary public chart endpoint is distinct.",
        "",
        "| Pair | Yahoo rolls | Alternate ticker | Alternate rolls |",
        "|---|---:|---|---:|",
    ]
    for row in f.loc[f.alias_n.ne("")].itertuples():
        candidates = urls.loc[(urls.asset == row.asset) & urls.path.str.contains("/alternate/")]
        url = candidates.url.iat[0]
        lines.append(f"| {row.asset} | {row.yahoo_n} | [{row.asset[3:]}=X]({url}) "
                     f"| {int(float(row.alias_n))} |")
    output.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--cutoff", required=True, type=pd.Timestamp)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--notes", type=Path)
    args = parser.parse_args()
    if args.notes and not (args.target and args.audit):
        parser.error("--notes requires --target and --audit")
    if args.target:
        build(args.raw, args.target, args.cutoff, args.fetch)
        if args.audit:
            audit(args.raw, args.target, args.cutoff, args.compare)
            if args.notes:
                notes(args.target, args.notes)
    elif args.fetch:
        collect(args.raw, args.cutoff)
        collect_alternates(args.raw, args.cutoff)
    else:
        parser.error("Specify --fetch for download or --target for offline replay")
