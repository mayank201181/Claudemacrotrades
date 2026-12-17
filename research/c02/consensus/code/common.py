"""C02b uses the original saved forecasts. No calls to the C02 models."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
C02 = ROOT.parent
LONDON = ZoneInfo("Europe/London")
MODEL = {"cpi_yoy": "drivers", "core_yoy": "drivers", "services_yoy": "drivers",
         "awe_whole_3m": "pay_bridge", "unemployment": "lf_flows", "claimant_change": "claim_flows"}
LAGS = {k: (2 if k in ("awe_whole_3m", "unemployment") else 1) for k in MODEL}
FF = {"CPI y/y": "cpi_yoy", "Core CPI y/y": "core_yoy", "Unemployment Rate": "unemployment",
      "Claimant Count Change": "claimant_change"}
PROJECTION = ["month", "target", "actual", "model", "model_id", "split"]


def expect(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def csv_data(rows, fields=None):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fields or list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def utc(s):
    dt = datetime.fromisoformat(s)
    expect(dt.tzinfo is not None, f"Naive datetime {s}")
    return dt.astimezone(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def month_index(label):
    y, m = map(int, label.split("-"))
    return y*12+m-1


def month_label(n):
    return f"{n//12:04}-{n%12+1:02}"


def ref(target, event):
    return month_label(month_index(event.astimezone(LONDON).strftime("%Y-%m"))-LAGS[target])


def unit(k):
    return "k" if k == "claimant_change" else "%"


def periods():
    for m in range(month_index("2012-01"), month_index("2026-10")+1):
        for k in MODEL:
            if m <= month_index("2026-11")-LAGS[k]:
                yield month_label(m), k


def primary_ledgers(directory):
    """Byte-check the two original ledgers. Only project registered release-model columns."""
    receipt = json.loads((C02/"receipt.json").read_bytes())
    selected = {}
    for part, section in (("development", "development_files"), ("holdout", "holdout_files")):
        path = directory/(part+".csv")
        data = path.read_bytes()
        expect(sha(data) == receipt[section][path.name], f"Ledger digest mismatch {path}")
        ledger = csv.DictReader(io.StringIO(data.decode()))
        for line in ledger:
            k, m = line["target"], line["origin"]
            if k not in MODEL or MODEL[k] != line["model"]:
                continue
            expect((m, k) not in selected, f"Duplicate {m} {k}")
            expect((m < "2024-01") == (part == "development"), "Split mismatch")
            expect(all(Decimal(line[f]).is_finite() for f in ("actual", "forecast")), "Missing saved data")
            selected[m, k] = dict(month=m, target=k, actual=line["actual"], model=line["forecast"],
                                  model_id=line["model"], split="dev" if part == "development" else "holdout")
    expect(set(selected) == set(periods()), "Missing or extra C02 projected rows")
    return [selected[key] for key in periods()]


def read_projection(directory, manifest):
    if directory:
        rows = primary_ledgers(directory)
    else:
        # Reproduce from exact model/actual strings in the public export, without reading any losses.
        rows = [{k: r[k] for k in PROJECTION} for r in read_csv(ROOT/"monthly.csv")]
    expect(sha(csv_data(rows, PROJECTION)) == manifest["projection_sha256"], "C02 projection changed")
    return rows


def registry():
    m = json.loads((ROOT/"manifest.json").read_bytes())
    for name, digest in m["registered_files"].items():
        expect(sha((ROOT/name).read_bytes()) == digest, f"Registered file changed {name}")
    expect(sha((C02/"receipt.json").read_bytes()) == m["receipt_sha256"], "Changed original receipt")
    expect(m["definitions_sha256"] == m["registered_files"]["definitions.md"], "Definition mismatch")
    for name in ("nowcast", "candidates"):
        file = C02/("nowcast.json" if name == "nowcast" else "candidates.csv")
        expect(sha(file.read_bytes()) == m[name+"_sha256"], "Changed C02 input "+name)
    expect(m["model_id"] == MODEL and m["projection_fields"] == PROJECTION, "Projection fields")
    receipt = json.loads((C02/"receipt.json").read_bytes())
    for k in ("development", "holdout"):
        name = k+".csv"
        expect(receipt[k+"_files"][name] == m["ledger_sha256"][name], "Ledger registration")
    return m
