"""Publish market histories to private Blob before staging the public Countries tree."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from time import sleep

ROOT = Path(__file__).parent
ENDPOINT = "https://macro-desk-lake.vercel.app/api/countries/history"
AUDIENCE = "macro-desk:countries-history:write"
# Keep published macroeconomic histories; market/curve/FX and unclassified
# observations default to private. New indicators need an identified source.
MACRO_BLOCKS = set("activity_detail consumer credit external external_vulnerability fiscal fiscal_detail growth_fast growth_slow housing inflation labour money_banking policy structure trade_detail".split())
# Published flow/quantity series in mixed blocks remain available to the public.
PUBLIC_MIXED = {"foreign_bond_holdings","fx_intervention","fx_turnover","financial_conditions_index",
                "financial_stress_index","equity_pe","electricity_consumption","electricity_generation",
                "energy_commodities_electricity_generation","gas_storage","oil_stocks","main_commodity_export",
                "rates_curve_policy_rate"}
MACRO_DERIVED = {"real_policy_rate", "core_cpi_3m_ann"}


def slug(country):
    return re.sub(r"[^a-z]+", "_", country.lower()).strip("_")


def macro_keys():
    with (ROOT / "source_map.csv").open() as f:
        rows = list(csv.DictReader(f))
    allowed = {(slug(r["country"]), r["indicator"]) for r in rows
               if r["block"] in MACRO_BLOCKS or r["indicator"] in PUBLIC_MIXED}
    allowed.add(("singapore", "government_operating_revenue_yoy"))
    # The A46 list comprises money/credit macro indicators built by the desk.
    with (ROOT / "a46_derived.csv").open() as f:
        allowed.update((slug(r["country"]),r["indicator"]) for r in csv.DictReader(f))
    allowed.update((slug(r["country"]),k) for r in rows for k in MACRO_DERIVED)
    return allowed


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def token():
    parts = urlsplit(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"])
    query = dict(parse_qsl(parts.query), audience=AUDIENCE)
    url = urlunsplit(parts._replace(query=urlencode(query)))
    req = Request(url, headers={"Authorization":"Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urlopen(req, timeout=20) as res:
        return json.load(res)["value"]


def send(item, bearer):
    country, digest, body = item
    req = Request(ENDPOINT + "?" + urlencode({"country":country, "sha":digest}), method="PUT", data=body,
                  headers={"Content-Type":"application/gzip", "Authorization":"Bearer " + bearer})
    for attempt in range(4):
        try:
            with urlopen(req, timeout=40) as res:
                if res.status != 204:
                    raise ValueError("Unexpected country history response")
                return
        except HTTPError as exc:
            if exc.code not in (408,429,500,502,503,504) or attempt == 3:
                raise
        except (URLError, TimeoutError):
            if attempt == 3:
                raise
        sleep(2**attempt)


def histories(out):
    paths = sorted((out / "hist").iterdir())
    if not paths:
        raise ValueError("No country history files supplied")
    for path in paths:
        if path.suffix != ".json" or not path.is_file() or path.is_symlink() or not re.fullmatch(r"[a-z]+(?:_[a-z]+)*", path.stem):
            raise ValueError("Unexpected country history filename")
        yield path, json.loads(path.read_bytes())


def audit(out):
    allowed = macro_keys()
    for path, hist in histories(out):
        if not isinstance(hist, dict) or any((path.stem, key) not in allowed for key in hist):
            raise ValueError(f"Market or unknown history in public file {path.name}")
        for key, record in hist.items():
            location = f"{path.name}/{key}"
            if not isinstance(record, dict) or set(record) != {"u", "f", "p"}:
                raise ValueError(f"Unexpected public macro history fields at {location}")
            for label in (record["u"], record["f"]):
                if not isinstance(label, str) or len(label) > 250 or not label.isprintable():
                    raise ValueError(f"Invalid public macro label at {location}")
            if not isinstance(record["p"], list):
                raise ValueError(f"Invalid public macro observations at {location}")
            previous = ""
            for row in record["p"]:
                if (not isinstance(row, list) or len(row) != 2 or not isinstance(row[0], str)
                        or date.fromisoformat(row[0]).isoformat() != row[0] or row[0] <= previous
                        or type(row[1]) not in (int, float) or not math.isfinite(row[1])):
                    raise ValueError(f"Invalid public macro observation at {location}")
                previous = row[0]
    # Both public indexes are snapshots. No dated level history may be nested
    # under a latest-value field or project-specific metadata.
    def inspect(value):
        if isinstance(value, dict):
            for child in value.values():
                inspect(child)
        elif isinstance(value, list):
            if any(isinstance(x, list) for x in value) or (value and all(isinstance(x, (int,float)) for x in value)):
                raise ValueError("Unexpected numeric series in Countries snapshot")
            for child in value:
                inspect(child)
    for name in ("snapshot.json", "countries.json"):
        inspect(json.loads((out / name).read_bytes()))


def publish(out, transport=send, issue=token):
    index_path = out / "countries.json"
    index = json.loads(index_path.read_bytes())
    allowed = macro_keys()
    updates, objects = [], []
    manifest = dict(index.get("privateHistory", {}))
    for path, hist in histories(out):
        private = {k:v for k,v in hist.items() if (path.stem,k) not in allowed}
        if not private:
            continue
        body = gzip.compress(compact(private), mtime=0)
        digest = hashlib.sha256(body).hexdigest()
        manifest[path.stem] = {"sha":digest,"keys":sorted(private)}
        objects.append((path.stem,digest,body))
        updates.append((path,{k:v for k,v in hist.items() if k not in private}))
    if objects:
        bearer = issue()
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda obj: transport(obj,bearer),objects))
    # Every upload must succeed before the first public file changes.
    index["privateHistory"] = manifest
    index_path.write_bytes(compact(index))
    for path, public in updates:
        path.write_bytes(compact(public))
    audit(out)
    print(f"Country history archive verified for {len(manifest)} economies")


def restore(out, previous):
    manifest = json.loads(previous.read_bytes()).get("privateHistory", {})
    if not manifest:
        return
    bearer = token()
    out.mkdir(parents=True, exist_ok=True)

    def fetch(item):
        country, receipt = item
        digest = receipt["sha"]
        if not re.fullmatch(r"[a-z]+(?:_[a-z]+)*", country) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid private country history receipt")
        req = Request(ENDPOINT + "?" + urlencode({"country":country,"sha":digest}),
                      headers={"Authorization":"Bearer " + bearer})
        with urlopen(req, timeout=40) as res:
            body = res.read(3_500_001)
        if len(body) > 3_500_000 or hashlib.sha256(body).hexdigest() != digest:
            raise ValueError("Country history checksum mismatch")
        private = json.loads(gzip.decompress(body))
        if sorted(private) != sorted(receipt["keys"]):
            raise ValueError("Country history has different series from the public receipt")
        path = out / (country + ".json")
        prior = json.loads(path.read_bytes()) if path.exists() else {}
        prior.update(private)
        path.write_bytes(compact(prior))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch,manifest.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("publish","audit","restore"))
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--previous",type=Path)
    args=parser.parse_args()
    if args.action == "restore":
        if not args.previous:
            parser.error("--previous is required to restore")
        restore(args.out, args.previous)
    else:
        (publish if args.action=="publish" else audit)(args.out)
