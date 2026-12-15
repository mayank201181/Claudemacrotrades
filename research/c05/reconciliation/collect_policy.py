"""BIS WS_CBPOL observations for an offline Carver carry sensitivity."""

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import urllib.parse
from pathlib import Path

from collect_tl1 import Capture

AREAS = dict(
    USD="US",
    JPY="JP",
    EUR="XM",
    GBP="GB",
    AUD="AU",
    NZD="NZ",
    CAD="CA",
    CHF="CH",
    CNH="CN",
    KRW="KR",
    INR="IN",
    TWD="TW",
    IDR="ID",
    SGD="SG",
)


def policy_url(end):
    query = urllib.parse.urlencode(
        dict(startPeriod=end - dt.timedelta(days=180), endPeriod=end, detail="dataonly", format="csv")
    )
    return "https://stats.bis.org/api/v1/data/WS_CBPOL/D." + "+".join(AREAS.values()) + "/all?" + query


def collect(labels, cache):
    if cache.resolve().is_relative_to(Path(__file__).resolve().parents[3]):
        raise ValueError("Keep observations outside the checkout")
    end = dt.datetime.fromisoformat(json.loads(labels.read_text())["generated_utc"]).date()
    url = policy_url(end)
    get = Capture(cache / "raw", {"User-Agent": "C05-public-observation-audit/1.0"})
    panel = {}
    key = hashlib.sha256(url.encode()).hexdigest()
    try:
        data = get(url, tries=1).decode("utf-8-sig")
        for r in csv.DictReader(io.StringIO(data)):
            area, d, v = r["REF_AREA"], r["TIME_PERIOD"], r["OBS_VALUE"]
            if area in AREAS.values() and v and math.isfinite(float(v)) and dt.date.fromisoformat(d) <= end:
                panel.setdefault(area, {})[d] = float(v)
        if not panel:
            raise ValueError("No BIS observations")
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        print("source_blocked", type(exc).__name__, getattr(exc, "code", None))
        panel = {}
    (cache / "policy.json").write_text(json.dumps(panel))
    (cache / "receipt.json").write_text(json.dumps({"key": key, "included": bool(panel)}))
    print({k: (len(x), min(x), max(x)) for k, x in panel.items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--labels", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    collect(**vars(p.parse_args()))
