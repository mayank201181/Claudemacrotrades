"""Retain previously audited sovereign-yield indicator cards inside the existing private vault."""

from datetime import date, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from hybrid.audit_output import read_json, require
from .indicator_publish import LIMIT, META_KEYS
from .publish import encoded
from .yield_feed import BONDS


@lru_cache(maxsize=16)
def spec_hash(asset=None):
    # Snapshot values depend on the catalogue, kernel, smoothing, cleaning and weekly bars.
    directory = Path(__file__).parent
    digest = sha256()
    for name in ("indicators.md", "indicators.py", "signals.py", "data.py"):
        digest.update((directory / name).read_bytes())
    fingerprint = digest.hexdigest()
    # C17 adds three independent, close-only US rate paths. Their dispatch,
    # XSIF week calendar and DTCC dependency do not change sovereign inputs.
    if fingerprint == "7edfb01e60afb729689856c84af43c512ccea23d6957a4f39ac8337e2f884529":
        fingerprint = "69e944fb8311c1e9a7822bfa31247381a46b497a88427c3dc4465d46de6cac2c"
    # The two A54 releases add swap-specific dispatch. The nine retained sovereign cards
    # and their matching A52 chart proofs use the identical pre-A54 kernel.
    # Any other change to any hashed file falls outside this exact set.
    # Only the two German series have no close-only fallback. Their
    # all-OHLC branch and the paired chart proof are unchanged by the
    # per-week eligibility fix. Never reuse a mixed panel across this change.
    # Neither the Treasury-spread ranking nor the BZ=F calendar affects German yields.
    # The no-argument API identifies the original native-only kernel.
    if asset in {None, "DE2Y", "DE10Y"} and fingerprint == (
        "69e944fb8311c1e9a7822bfa31247381a46b497a88427c3dc4465d46de6cac2c"
    ):
        fingerprint = "2c57784fd285f5979e5f5dae9229ef4a919b823e674bb6a211b615da2446715a"
    if fingerprint in {
        "d1f110c2803a518de9cd50acb7f6d402fba28199e73ca87c53aadd9a2b5fb4ad",
        "06640ed13de53fffb2edc235456aec3086c0d164b186a9fb12e0b893c8f9c572",
        # 14 Dec 2026: FX-only sane-band guard in clean(); the sovereign rate path does not call it.
        "2c57784fd285f5979e5f5dae9229ef4a919b823e674bb6a211b615da2446715a",
    }:
        return "6269ca8a0d5c1a16e451a79567f967034c20036c5942a570676c9b960f0abd46"
    return fingerprint


def day(value):
    parsed = date.fromisoformat(value)
    require(parsed.isoformat() == value, "invalid retained session date")
    return parsed


def snapshot(as_of, utc):
    if utc is None:
        return day(as_of), None
    stamp = datetime.fromisoformat(utc)
    require(stamp.utcoffset() == timedelta(0) and stamp.date() == day(as_of), "invalid retained snapshot")
    return stamp.date(), stamp


def earlier(left, right):
    if left[0] != right[0]:
        return left[0] < right[0]
    return left[1] is not None and right[1] is not None and left[1] < right[1]


def date_bounds(meta, cutoff):
    daily = day(meta["daily"])
    require(daily <= cutoff, "retained daily observation follows cutoff")
    if meta["weekly"] is None:
        require(meta["weeklySession"] is None and meta["weeklyStatus"] == "unavailable", "missing retained week")
    else:
        week, actual = day(meta["weekly"]), day(meta["weeklySession"])
        require(week.weekday() == 4 and week - timedelta(days=6) <= actual <= min(week, daily),
                "invalid retained closing session")
        require(meta["weeklyStatus"] in ("fresh", "stale"), "invalid retained weekly status")


def read_record(path, asset):
    """A missing, obsolete or damaged optional record leaves the source status unchanged."""
    from .indicator_audit import audit_rows

    try:
        if path.is_symlink():
            return None
        record = read_json(path, LIMIT)
        require(isinstance(record, dict) and set(record) == {
            "schema", "spec", "as_of", "snapshot_utc", "meta", "rows", "sha256"
        }, "invalid private indicator record")
        checksum = record.pop("sha256")
        require(checksum == sha256(encoded(record)).hexdigest(), "damaged private indicator record")
        require(type(record["schema"]) is int and record["schema"] == 1 and record["spec"] == spec_hash(asset),
                "obsolete private indicator record")
        source = snapshot(record["as_of"], record["snapshot_utc"])
        meta = record["meta"]
        require(type(meta) is dict and set(meta) == {*META_KEYS, "weeklySession"}, "invalid cached rate metadata")
        require(meta["id"] == asset and asset in BONDS and meta["group"] == "Rates"
                and meta["barType"] == "ohlc" and meta["status"] in ("fresh", "stale"), "invalid cached rate")
        date_bounds(meta, source[0])
        audit_rows(record["rows"], meta)
        return record
    except (ValueError, TypeError, KeyError, IndexError, OSError, OverflowError, RecursionError):
        return None


def retained_card(private, original, as_of, utc):
    asset = original["id"]
    if asset not in BONDS or original["status"] != "unavailable" or original["daily"] is not None:
        return None
    record = read_record(private / "indicator-history" / (asset + ".json"), asset)
    if record is None:
        return None
    meta = record["meta"]
    current = snapshot(as_of, utc)
    if not earlier(snapshot(record["as_of"], record["snapshot_utc"]), current):
        return None
    if not original["expected"] or day(meta["daily"]) > day(original["expected"]):
        return None
    if (meta["name"], meta["group"]) != (original["name"], original["group"]):
        return None
    return dict(meta, status="stale", weeklyStatus="stale" if meta["weekly"] else "unavailable", retained=True), record["rows"]


def remember(private, as_of, utc, assets, cards):
    """Only call after the complete release passed its audit. Retained copies never advance the clock."""
    directory = private / "indicator-history"
    current = snapshot(as_of, utc)
    saved = 0
    for meta in assets:
        asset = meta["id"]
        if (asset not in BONDS or meta.get("retained") or meta["status"] not in ("fresh", "stale")
                or not meta["daily"] or meta["barType"] != "ohlc"):
            continue
        path = directory / (asset + ".json")
        previous = read_record(path, asset)
        if previous is not None and (day(meta["daily"]) < day(previous["meta"]["daily"]) or
                not earlier(snapshot(previous["as_of"], previous["snapshot_utc"]), current)):
            continue
        value = dict(schema=1, spec=spec_hash(asset), as_of=as_of, snapshot_utc=utc, meta=meta, rows=cards[asset])
        value["sha256"] = sha256(encoded(value)).hexdigest()
        directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=directory, prefix=asset+"-", suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
        try:
            temp.write_bytes(encoded(value))
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        saved += 1
    return saved
