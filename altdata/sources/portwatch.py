"""IMF PortWatch (portwatch.imf.org, IMF and University of Oxford): daily port calls and estimated trade volumes
from AIS ship positions, by economy (Daily_Trade_Data_REG) and by maritime chokepoint (Daily_Chokepoints_Data).
Public ArcGIS feature services, no key. Volumes are model estimates in metric tonnes (all cargo, oil included),
published about weekly with a lag of four to seven days; the latest days can be revised as late ship tracks land."""
import datetime as dt
import functools
import urllib.parse

import pandas as pd
from requests import HTTPError

from .http import get

BASE = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/{svc}/FeatureServer/0/query"
TYPES = ("container", "dry_bulk", "general_cargo", "roro", "tanker")
PASSAGES = {"Suez": "Suez Canal", "Bab el-Mandeb": "Bab el-Mandeb Strait", "Cape": "Cape of Good Hope"}


def _query(svc, where, fields, page=1000):
    rows, off = [], 0
    while True:
        q = dict(where=where, outFields=",".join(["date"] + fields), orderByFields="date ASC", resultOffset=off,
                 resultRecordCount=page, returnGeometry="false", f="json")
        d = get(BASE.format(svc=svc) + "?" + urllib.parse.urlencode(q), timeout=90).json()
        if "error" in d:
            raise RuntimeError(f"PortWatch {svc}: {d['error'].get('message')}")
        feats = d.get("features", [])
        rows += [f["attributes"] for f in feats]
        if not d.get("exceededTransferLimit") and len(feats) < page:
            break
        off += len(feats)
        if not feats or off > 20000:
            break
    if not rows:
        raise RuntimeError(f"PortWatch {svc}: no rows for {where}")
    return pd.DataFrame(rows)


def _table(svc, where, fields, prefix=None):
    try:
        df = _query(svc, where, fields + ([prefix+t for t in TYPES if prefix+t not in fields] if prefix else []))
    except (RuntimeError, HTTPError):
        if not prefix:
            raise
        df = _query(svc, where, fields)  # preserve the existing panels if the breakdown disappears
    df.index = [dt.date.fromisoformat(str(x)[:10]) if isinstance(x, str) else
                dt.datetime.fromtimestamp(x / 1000, dt.timezone.utc).date() for x in df["date"]]
    df.attrs["duplicate"] = set(df.index[df.index.duplicated()])
    return df[~df.index.duplicated(keep="last")].sort_index()


@functools.lru_cache(maxsize=None)
def _economy(iso3):
    return _table("Daily_Trade_Data_REG", f"ISO3='{iso3}'", ["import", "export", "portcalls"],
                  "export_" if iso3 == "WLD" else None)


def trade(iso3, flow):
    """flow: 'export' or 'import' (metric tonnes a day)."""
    frame = _economy(iso3)
    s = pd.to_numeric(frame[flow], errors="coerce").dropna()
    s.attrs["duplicate"] = frame.attrs.get("duplicate", set())
    if len(s) < 800:
        raise RuntimeError(f"PortWatch {iso3} {flow}: only {len(s)} days")
    return s.astype(float)


@functools.lru_cache(maxsize=None)
def _chokepoint(name):
    return _table("Daily_Chokepoints_Data", f"portname='{name}'", ["n_total", "n_tanker", "capacity"],
                  "n_" if name in PASSAGES.values() else None)


def chokepoint(name, field="n_total"):
    """Daily transits through a chokepoint (n_total = all ships, n_tanker = tankers, capacity = deadweight tonnes)."""
    frame = _chokepoint(name)
    s = pd.to_numeric(frame[field], errors="coerce").dropna()
    s.attrs["duplicate"] = frame.attrs.get("duplicate", set())
    if len(s) < 800:
        raise RuntimeError(f"PortWatch {name}: only {len(s)} days")
    return s.astype(float)
