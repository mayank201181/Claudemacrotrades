"""Investigate public macro vintages and official statement paths. Optional source audit.
Usage: python macro_probe.py --root /workspace/work/c01/macro [--target NAME URL ...]
"""

import hashlib
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

FRED = "https://fred.stlouisfed.org"
ALFRED = "https://alfred.stlouisfed.org"
OECD = "https://sdmx.oecd.org/public/rest"
FED = "https://www.federalreserve.gov/monetarypolicy"
URLS = {
    "fred_cpi": f"{FRED}/graph/fredgraph.csv?id=CPIAUCNS",
    "alfred_cpi": f"{ALFRED}/series?seid=CPIAUCNS",
    "alfred_download": f"{ALFRED}/series/downloaddata?seid=CPIAUCNS",
    "alfred_cli": f"{ALFRED}/series?seid=USALOLITONOSTSAM",
    "fred_cli": f"{FRED}/graph/fredgraph.csv?id=USALOLITONOSTSAM",
    "fred_clioecd": f"{FRED}/graph/fredgraph.csv?id=OECDLOLITONOSTSAM",
    "flows": f"{OECD}/dataflow/all",
    "fed_calendar": f"{FED}/fomccalendars.htm",
    "fed_omo": f"{FED}/openmarket.htm",
    "fed_archive": f"{FED}/openmarket_archive.htm",
    "alfred_release_dates": f"{ALFRED}/release/downloaddates?ff=txt&rid=10",
    "cpi_history": "https://raw.githubusercontent.com/shilewenuw/FileHost/master/cpi.csv",
    "revxml": f"{OECD}/dataflow/OECD.SDD.STES/DSD_STES_REVISIONS@DF_STES_REVISIONS/4.0?references=all",
    "clixml": f"{OECD}/dataflow/OECD.SDD.STES/DSD_STES@DF_CLI/4.1?references=all",
    "pricesxml": f"{OECD}/dataflow/OECD.SDD.TPS/DSD_PRICES@DF_PRICES_ALL/1.0?references=all",
    "cpi_vintage": f"{OECD}/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/USA.M.CP...?format=csvfile&startPeriod=1997-01",
    "cli_vintage": f"{OECD}/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/USA+OECD.M.LI_AA...?format=csvfile&startPeriod=1998-01",
    "oecd_cpi": f"{OECD}/data/OECD.SDD.TPS,DSD_PRICES@DF_PRICES_ALL,1.0/USA.M.N.CPI.IX._T.N._Z?format=csvfile&startPeriod=1997-01",
    "cli_history": f"{OECD}/data/OECD.SDD.STES,DSD_STES@DF_CLI,4.1/USA.M.LI.IX._Z.AA.IX._Z.H?startPeriod=2026-09&includeHistory=true",
    "cli_histrev": f"{OECD}/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/USA.M.LI_AA...202611+202612?startPeriod=2026-09&includeHistory=true",
    "fed_hist": f"{FED}/fomchistorical2000.htm",
    "fed_hist2": f"{FED}/fomchistorical2010.htm",
    "fed_targets": f"{FRED}/graph/fredgraph.csv?id=DFEDTAR",
    "fed_upper": f"{FRED}/graph/fredgraph.csv?id=DFEDTARU",
    "fred_cpi_calendar": f"{FRED}/releases/calendar?rid=10",
    "alfred_cpi_calendar": f"{ALFRED}/release?rid=10",
}


def main():
    p = ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--target", nargs=2, action="append")
    args = p.parse_args()
    targets = dict(args.target) if args.target else URLS
    root = args.root / "probes"
    root.mkdir(exist_ok=True, parents=True)

    def fetch(name):
        url = targets[name]
        path = root / name
        if path.exists():
            return
        try:
            r = requests.get(url, timeout=50)
            print(
                name,
                r.url,
                r.status_code,
                len(r.content),
                r.content[:90],
                r.headers.get("Date"),
                flush=True,
            )
            if r.ok:
                path.write_bytes(r.content)
            (root / f"{name}.info").write_text(
                f"{url}\n{r.status_code}\n{hashlib.sha256(r.content).hexdigest()}\n"
            )
        except requests.RequestException as exc:
            print(name, exc)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, targets))


if __name__ == "__main__":
    main()
