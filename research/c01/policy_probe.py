"""Optional public-source diagnostics for policy.py. No signals or returns."""

import argparse
import csv
import hashlib
import http.client
import io
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError

BIS_URL = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D."
URLS = {
    "bis_recent": BIS_URL + "CA+NZ+US+CH+AU?startPeriod=2026-11-01&format=csv",
    "bis_date": BIS_URL + "?lastNObservations=1&format=csv",
    "bis_au": BIS_URL + "AU?startPeriod=1999&format=csv",
    "bis_xm": BIS_URL + "XM?startPeriod=1999&format=csv",
    "bis_countries": BIS_URL + "AU+CA+CH+CN+GB+JP+KR+NO+NZ+SE+SG+US+XM?startPeriod=1999&format=csv",
    "bis_bulk": "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip",
    "bis_meta": "https://data.bis.org/topics/CBPOL",
    "bis_doc": "https://www.bis.org/pages/statistics/cbpol-doc.pdf",
    "meet": "https://codeload.github.com/henryrweiland/Central-Bank-Meeting-Dates/zip/refs/heads/main",
    "ird": "https://raw.githubusercontent.com/Interest-Rate-Decision/central-bank-interest-rates/main/data/decisions.csv",
    "ird_meta": "https://raw.githubusercontent.com/Interest-Rate-Decision/central-bank-interest-rates/main/README.md",
    "statement": "https://raw.githubusercontent.com/JBenchimol/monetary-policy-statement-database/main/README.md",
    "corpus": "https://raw.githubusercontent.com/MyOpenFund/central-bank-corpus/main/README.md",
    "jk": "https://raw.githubusercontent.com/marekjarocinski/jkshocks_update_ecb/main/shocks_ecb_mpd_me_d.csv",
    "bis_main": "https://www.bis.org/statistics/cbpol.htm",
    "rba": "https://www.rba.gov.au/statistics/cash-rate/",
    "boe": "https://www.bankofengland.co.uk/boeapps/database/Bank-Rate.asp",
    "ecb": "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?format=csvdata",
}


def run(urls, root):
    root.mkdir(parents=True, exist_ok=True)

    def test(entry):
        name, url = entry
        if name == "boe":
            return (name, url, "source_blocked (403)", "")
        path = root / name
        try:
            if path.exists():
                data = path.read_bytes()
            else:
                with urllib.request.urlopen(url, timeout=40) as response:
                    data = response.read()
                path.write_bytes(data)
            print(
                name,
                len(data),
                zipfile.ZipFile(io.BytesIO(data)).namelist()[:3]
                if data.startswith(b"PK")
                else repr(data[:160]),
                flush=True,
            )
            return (name, url, "ok", hashlib.sha256(data).hexdigest())
        except HTTPError as e:
            print(name, e, e.read(100), flush=True)
            return (name, url, str(e), "")
        except (TimeoutError, URLError, http.client.HTTPException) as e:
            print(name, e, flush=True)
            return (name, url, str(e), "")

    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(test, urls.items()))
    with (root / "probe.csv").open("w") as file:
        writer = csv.writer(file)
        writer.writerow(["name", "url", "status", "sha256"])
        writer.writerows(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--keys", nargs="+", choices=list(URLS), required=True)
    args = cli.parse_args()
    run({k: URLS[k] for k in args.keys or URLS}, args.root / "probe")
