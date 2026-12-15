"""Stage first-party FRED/ALFRED files in a new private C04 work directory.

Call prepare after stage.restore and before the history builders. The UTC cut
comes from raw/as_of.txt. Each source must be a file already supplied for this
cut under staged/history, a digest-verified fixed history from --prior or a
successful --fetch from its official URL. Downloads stop on the first failure.
No alternate host, redirect or prior current series is used.

Without --fetch, use only supplied files or verify the existing capture. The
private staged/fred_receipts.csv records every file, cutoff and digest. Public
CSV exports do not identify when each historical observation was released.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

import pandas as pd
import requests


REPO = Path(__file__).resolve().parents[3]


def guard_receipt(info, code, *, fetch, indexed):
    """A refusal is terminal. A recorded outage can accompany an offline replay."""
    if not info:
        return
    status = str(info.get("status", ""))
    if status == "200" or (not fetch and indexed and status == "503"):
        return
    reason = "Access refused" if status in {"401", "403", "407", "429", "451"} else "Source unavailable"
    raise RuntimeError(f"{reason} for {code} ({status}). No fallback or alternate endpoint.")


def inventory(include_boom=False):
    """Only the ongoing series and release calendars need new weekly inputs.

    The boom supplement uses the dated histories for its historical episodes.
    A cold pull also renews those snapshots in case a publisher revised them.
    """
    if __package__:
        from . import fiscal, funding, history_us, long_activity, macro_extra
    else:
        import fiscal, funding, history_us, long_activity, macro_extra
    groups = {
        "long_activity": list(long_activity.KEYS),
        "history_us": list(history_us.REGISTRY),
        "fiscal": list(fiscal.URL),
        "funding": list(funding.CODES),
        "macro_extra": list(macro_extra.HEADERS),
    }
    if include_boom:
        if __package__:
            from . import boom_extra
        else:
            import boom_extra
        groups["boom_extra"] = list(boom_extra.FRED_IDS.values())
    # GZ and EBP come directly from the Board. H.15 is shared with macro_source.
    fixed = (set(history_us.REGISTRY) | {k for k in long_activity.KEYS if k.endswith("NNBR")}
             | (set(macro_extra.HEADERS)-{macro_extra.CPI}) | {"IOER"}
             | set(groups.get("boom_extra", ())))
    result = {}
    for group, codes in groups.items():
        for code in codes:
            cal = code in fiscal.CALENDAR
            url = fiscal.URL[code] if cal else "https://fred.stlouisfed.org/graph/fredgraph.csv?id="+code
            spec = result.setdefault(code, dict(
                series=code, filename=code+(".txt" if cal else ".csv"), live=code not in fixed,
                category="ALFRED calendar" if cal else "FRED series",
                url=url, modules=[]))
            spec["modules"].append(group)
    return result


def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, records):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8", newline="") as handle:
        out = csv.DictWriter(handle, fieldnames=list(records[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(records)


def fingerprint(data):
    return sha256(data).hexdigest()


def asof(work):
    stamp = pd.Timestamp((work/"raw/as_of.txt").read_text().strip())
    if stamp.tz is None:
        raise ValueError("Use a timezone-aware cutoff")
    return stamp.tz_convert("UTC")


def original_index(prior, spec, module):
    """Return the precise source previously recorded for an indexed public table."""
    code = spec["series"]
    stamp = asof(prior).strftime("%Y%m%dT%H%M%SZ")
    raw, h = prior / "raw", prior / "history"
    filename = code + ("_0.txt" if module == "history_us" else ".txt")
    mapping = {
        "history_us": (h/"sources_us.csv", "key", code),
        "long_activity": (h/"sources_activity.csv", "series", code),
        "macro_extra": (h/"macro_extra/sources.csv", "code", code),
        "funding": (prior/"funding/sources_funding.csv", "code", code),
        "fiscal": (h/"sources_fiscal.csv", "code", code),
        "boom_extra": (raw/"boom_extra/snapshots"/stamp/"sources.csv", "path", filename),
    }
    receipt, column, wanted = mapping[module]
    records = [r for r in read_csv(receipt) if r[column] == wanted]
    captured = raw / module / "index" / filename
    data = captured.read_bytes()
    matched = [r for r in records if r["sha256"] == fingerprint(data)]
    if len(matched) != 1:
        raise ValueError("Need an exact indexed receipt for "+code)
    for row in records:
        if row.get("direct_status"):
            guard_receipt({"status": row["direct_status"]}, code, fetch=False, indexed=True)
        if row.get("kind") == "direct":
            guard_receipt(row, code, fetch=False, indexed=True)
    return data, captured.relative_to(prior).as_posix(), matched[0]


def normalize_index(data, spec):
    """Retain every date, decimal string and explicit hole. No extrapolation."""
    text = data.decode("utf-8-sig")
    code = spec["series"]
    url = re.search(r"^URL: (\S+)", text, flags=re.M)[1]
    if spec["category"] == "ALFRED calendar":
        if url != spec["url"]:
            raise ValueError("ALFRED source mismatch "+code)
        dates = re.findall(r"^\s*(\d{4}-\d\d-\d\d)\s*$", text.split("Release Dates:")[-1], flags=re.M)
        if not dates or dates != sorted(set(dates)):
            raise ValueError("Calendar is absent, out of sequence or repeated")
        return data, dict(original_url=url, first=dates[0], last=dates[-1], rows=len(dates), updated_utc="")
    base = "https://fred.stlouisfed.org/data/"+code
    if url not in (base, base+".txt") or f"| Series ID | {code} |" not in text:
        raise ValueError("FRED source mismatch "+code)
    a, b = re.search(r"\| Date Range \| ([\d-]+) to ([\d-]+) \|", text).groups()
    update, abbr = re.search(r"\| Last Updated \| (.+?) (C[DS]T) \|", text).groups()
    timestamp = pd.to_datetime(update, format="%Y-%m-%d %I:%M %p").tz_localize("America/Chicago")
    if abbr != timestamp.tzname():
        raise ValueError("FRED source zone mismatch "+code)
    pairs = re.findall(r"(?m)^\| (\d{4}-\d\d-\d\d) \| ([0-9.+-]+) \|$", text)
    if not pairs or pairs[0][0] != a or pairs[-1][0] != b:
        raise ValueError("Missing FRED date boundaries "+code)
    dates = [d for d, value in pairs]
    frequency = re.search(r"\| Frequency \| ([^|]+) \|", text)[1]
    sampling = {"Monthly":"MS","Annual, Fiscal Year":None,"Quarterly":"QS","Daily":"B","Daily, 7-Day":"D"}
    if sampling[frequency]:
        expected = pd.date_range(a, b, freq=sampling[frequency]).strftime("%Y-%m-%d").tolist()
        if dates != expected:
            raise ValueError("Incomplete calendar "+code)
    elif [int(d[:4]) for d in dates] != list(range(int(a[:4]), int(b[:4])+1)):
        raise ValueError("Incomplete fiscal years "+code)
    payload = ("observation_date,"+code+"\n"+"".join(f"{d},{v}\n" for d, v in pairs)).encode()
    return payload, dict(original_url=url, first=a, last=b, rows=len(pairs),
                         updated_utc=timestamp.tz_convert("UTC").isoformat())


def historical(prior, spec):
    if spec["live"]:
        raise ValueError("Current series cannot use a prior archive")
    file = prior/"staged/history"/spec["filename"]
    receipt = prior/"staged/fred_receipts.csv"
    if receipt.exists():
        rows = read_csv(receipt)
        if not any(r["series"] == spec["series"] for r in rows) and not file.exists():
            return None  # e.g. an optional supplement absent from the earlier snapshot
        row = checked_file(file, asof(prior), rows)
        return file.read_bytes(), row["original_url"], row["source_sha256"]
    original, _, _ = original_index(prior, spec, spec["modules"][0])
    data, details = normalize_index(original, spec)
    if pd.Timestamp(details["updated_utc"]) > asof(prior):
        raise ValueError("Historical source date exceeds prior cutoff")
    return data, details["original_url"], fingerprint(original)


def network(spec):
    """Normal official GET. Refuse redirects and non-200 responses. No retries."""
    url = spec["url"]
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in ("fred.stlouisfed.org", "alfred.stlouisfed.org"):
        raise ValueError("Unexpected host")
    response = requests.get(url, timeout=40, allow_redirects=False)
    guard_receipt({"status": response.status_code}, spec["series"], fetch=True, indexed=False)
    data = response.content
    return data, url, fingerprint(data)


def verify(spec, data):
    """Confirm official CSV and calendar syntax before actual per-loader tests."""
    code = spec["series"]
    if spec["category"] == "ALFRED calendar":
        if __package__:
            from . import fiscal
        else:
            import fiscal
        idx = fiscal._dates(data.decode("utf-8-sig"), dict(code=code))
    else:
        frame = pd.read_csv(StringIO(data.decode("utf-8-sig")), dtype=str)
        if list(frame) not in (["observation_date", code], ["DATE", code]):
            raise ValueError("Unexpected publisher file or HTML error page for "+code)
        idx = pd.DatetimeIndex(pd.to_datetime(frame.iloc[:,0], format="%Y-%m-%d"))
        if idx.empty or idx.hasnans or not idx.is_unique or not idx.is_monotonic_increasing:
            raise ValueError("Invalid calendar "+code)
        values = pd.to_numeric(frame[code].replace(".", None)).dropna()
        if values.empty or values.abs().eq(float("inf")).any():
            raise ValueError("Invalid readings "+code)
    return idx[0].date().isoformat(), idx[-1].date().isoformat()


def checked_file(path, stamp, rows=None):
    """Check the per-cut private ledger when present, including on loader replay."""
    ledger = path.parent.parent / "fred_receipts.csv"
    if rows is None:
        if not ledger.exists():
            return None  # a standalone loader may receive a publisher file directly
        rows = read_csv(ledger)
    records = [r for r in rows if r["series"] == path.stem]
    if len(records) != 1:
        raise ValueError("Missing or duplicate FRED receipt for "+path.name)
    row = records[0]
    if (path.is_symlink() or row["path"] != "staged/history/"+path.name or pd.Timestamp(row["cutoff"]) != stamp
            or row["sha256"] != fingerprint(path.read_bytes())):
        raise ValueError("FRED file, cutoff or digest mismatch for "+path.name)
    return row


def prepare(work, prior=None, *, include_boom=False, fetch=False):
    """Verify or create one immutable private capture. Never fetch on replay.

    Supply only current publisher files in the new stage. The receipt identifies
    supplied files separately because their original retrieval times are unknown.
    """
    work = Path(work).resolve()
    target = work/"staged/history"
    if work.is_relative_to(REPO) or not target.resolve().is_relative_to(work):
        raise ValueError("Keep raw inputs under a private work directory outside the checkout")
    if Path(os.environ.get("C04_STAGED_HISTORY", target)).resolve() != target:
        raise ValueError("All loaders need the same staging location under work/staged/history")
    cutoff = asof(work)
    catalog = inventory(include_boom)
    order = sorted(catalog, key=lambda code: (not catalog[code]["live"], code))
    # An indexed raw folder can shadow staged data in older standalone loaders.
    # Keep those files in their original archive, never in a fresh acquisition.
    for module in sorted({m for spec in catalog.values() for m in spec["modules"]}):
        if any((work/"raw"/module/"index").glob("*")):
            raise ValueError("Existing index in "+module+". Use a fresh work directory or replay offline.")
    ledger = target.parent/"fred_receipts.csv"
    if ledger.exists():
        rows = read_csv(ledger)
        return [checked_file(target/catalog[code]["filename"], cutoff, rows) for code in order]
    if prior is not None:
        prior = Path(prior).resolve()
        if prior == work or asof(prior) > cutoff:
            raise ValueError("Supply a separate prior work directory")
    pending = {}
    receipts = []
    for code in order:
        spec = catalog[code]
        dest = target/spec["filename"]
        if dest.is_symlink():
            raise ValueError("Expected a regular staging file for "+code)
        if dest.is_file():
            data = dest.read_bytes()
            url, origin, kind = spec["url"], fingerprint(data), "supplied file"
        else:
            saved = historical(prior, spec) if prior is not None and not spec["live"] else None
            if saved is not None:
                data, url, origin = saved
                kind = "fixed historical snapshot"
            elif fetch:
                data, url, origin = network(spec)
                kind = "publisher"
            else:
                raise FileNotFoundError("Missing private input "+str(dest))
            pending[dest] = data
        first, last = verify(spec, data)
        receipts.append(dict(series=code, path=dest.relative_to(work).as_posix(), source=kind,
                             original_url=url, source_sha256=origin, sha256=fingerprint(data),
                             staged_utc=datetime.now(timezone.utc).isoformat(), first=first,
                             last=last, cutoff=cutoff.isoformat()))
    target.mkdir(parents=True, exist_ok=True)
    for file, blob in pending.items():
        with file.open("xb") as fh:
            fh.write(blob)
    write_csv(ledger, receipts)
    return receipts


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--prior", type=Path, help="Previous private archive for fixed histories only")
    p.add_argument("--fetch", action="store_true", help="Fetch missing inputs directly from FRED or ALFRED")
    p.add_argument("--include-boom", action="store_true")
    print("Verified private publisher inputs", len(prepare(**vars(p.parse_args()))))
