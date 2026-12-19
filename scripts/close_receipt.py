"""Seal one NY17 observation per FX pair. Run with python -I -S, no project imports.

The producer writes *only* to the ephemeral runner directory. A separate
isolated process uses the existing vault secret. The artifact never contains
a level, return, unkeyed price hash, key, price bin number or input text.
"""
import base64
from datetime import UTC, date, datetime
import hmac
import json
import math
import os
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

TABS = ("technicals", "hybrid", "vol", "history", "drivers")
RADIUS = 50  # five log bp in one-tenth bp ticks
SOURCES = {"technicals", "duka", "yahoo", "cross", "excluded"}
NY = ZoneInfo("America/New_York")


def tag(key, message):
    return base64.b64encode(hmac.digest(key, message.encode("ascii"), "sha256")).decode("ascii")


def clean_day(value):
    return isinstance(value, str) and date.fromisoformat(value).isoformat() == value


def run_stamp():
    run = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    if not re.fullmatch(r"[1-9]\d*-[1-9]\d*", run):
        raise ValueError("invalid run")
    return run


def private_file(tab):
    if tab not in TABS:
        raise ValueError("unknown tab")
    return Path(os.environ["RUNNER_TEMP"]) / ("private-ny17-" + tab + ".json")


def stage(tab, edition, rows):
    """No cache, checkout or public output. Use an exclusive, owner-only file."""
    path = private_file(tab)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(dict(edition=edition, rows=rows), f, allow_nan=False)


def seal(tab, raw, key, run, now):
    if tab not in TABS or len(key) != 32 or not re.fullmatch(r"[1-9]\d*-[1-9]\d*", run):
        raise ValueError("invalid context")
    edition = raw["edition"]
    if not (edition == run if tab == "history" else re.fullmatch("[0-9a-f]{64}", edition)):
        raise ValueError("invalid edition")
    # Domain separation from the cache cipher. The version id distinguishes
    # rolling key changes from actual price disagreements.
    master = hmac.digest(key, b"MacroDesk/NY17/receipts/v1", "sha256")
    result = dict(v=1, tab=tab, run=run, edition=edition, kid=tag(master, "version"),
                  at=now.astimezone(UTC).isoformat(timespec="seconds"), rows={})
    for symbol, (day, source, stale, close) in raw["rows"].items():
        if not re.fullmatch("[A-Z]{6}", symbol) or source not in SOURCES or type(stale) is not bool:
            raise ValueError("invalid observation")
        if day is not None and not clean_day(day):
            raise ValueError("invalid day")
        row = result["rows"][symbol] = dict(d=day, src=source, stale=stale)
        if day is None or close is None or source == "excluded":
            continue
        cut = datetime.fromisoformat(day + "T17:00").replace(tzinfo=NY)
        if (cut > now or cut.weekday() >= 5 or (cut.month, cut.day) in {(12, 25), (1, 1)}
                or type(close) not in (int, float) or not math.isfinite(close) or close <= 0):
            continue
        scope = hmac.digest(master, (symbol + "/" + day).encode("ascii"), "sha256")
        row["equal"] = tag(scope, "close/" + format(close, ".9g"))
        # Equality at published quote precision, plus a tolerance for ordinary
        # bid / last-print differences. Only the tier reaches health.json.
        tick = round(math.log(close) * 100_000)
        row["center"] = tag(scope, "tick/" + str(tick))
        row["band"] = sorted(tag(scope, "tick/" + str(i)) for i in range(tick-RADIUS, tick+RADIUS+1))
    if not 1 <= len(result["rows"]) <= 180:
        raise ValueError("invalid coverage")
    return result


def main(tab):
    root = Path(os.environ["RUNNER_TEMP"])
    path = private_file(tab)
    try:
        raw = json.loads(path.read_bytes())
    finally:
        path.unlink(missing_ok=True)
    key = base64.b64decode(os.environ["HYBRID_CACHE_KEY"], validate=True)
    receipt = seal(tab, raw, key, run_stamp(), datetime.now(UTC))
    with (root / "ny17-receipt.json").open("x", encoding="ascii") as f:
        json.dump(receipt, f, separators=(",", ":"), allow_nan=False)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception:
        # Avoid dumping secrets, source data or parser exceptions to Actions.
        sys.exit("NY17 receipt unavailable")
