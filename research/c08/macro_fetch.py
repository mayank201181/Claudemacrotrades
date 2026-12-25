"""Download public macro vintages once. Only receipts and calendar facts go to Git."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from time import sleep

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache" / "macro"
CUT = pd.Timestamp("2026-12-16")
OECD = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,"
REV = OECD + "DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/"
CLI = OECD + "DSD_STES@DF_CLI,4.1/.M.LI.IX._Z.AA.IX._Z.H?format=csvfile"
IP = OECD + "DSD_KEI@DF_KEI,/.M.PRVM.IX.BTE.Y._Z?format=csvfile"
IP_Q = OECD + "DSD_KEI@DF_KEI,/AUS+NZL+CHE.Q.PRVM.IX.BTE.Y._Z?format=csvfile"
G17 = "https://www.federalreserve.gov/releases/g17/"
ALFRED = "https://alfred.stlouisfed.org/release/downloaddates?ff=txt&rid=13"
NBER = "https://www.nber.org/research/business-cycle-dating/business-cycle-dating-committee-announcements"
NBER_HISTORY = "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions"
EABCN = "https://eabcn.org/dbc/peaksandtroughs/chronology-euro-area-business-cycles"
COUNTRIES = "80d9f8f7e589d6fbc9c4e85a56e189579ee82b69"


BELL = ("https://raw.githubusercontent.com/RealMaxPower/bellwether/"
        "e7401282468e66e7e3ba9c5198cc5abcd0c31cf8/data/")
GSO = ("https://raw.githubusercontent.com/thanhqtran/gso-macro-monitor/"
       "5c29e5daaf3829a4d27f942c78c8ffd224175e50/extracted_database.json")


def urls():
    yield "g17dates", G17 + "release_dates.htm"
    yield "g20251203", G17 + "20251203/default.htm"
    yield "g20251223", G17 + "20251223/default.htm"
    for key in ("pmi-historical", "pmi-wayback", "pmi-curated", "pmi-subindices-wayback"):
        yield key + ".json", BELL + key + ".json"
    yield "extracted_database.json", GSO
    yield "govrevdata", G17 + "ipdisk/revh_sa.txt"
    yield "govrevhist", "https://www.federalreserve.gov/Releases/g17/revhist.htm"
    yield "oecdclih", CLI
    yield "oecdkh", IP
    yield "oecdkqh", IP_Q
    # C01/C04 OECD revisions archive. Fetch 30 months of input history
    # before each edition-year to cover exact year-ago denominators.
    yield "revision_q", REV + "AUS+NZL+CHE.Q.PRVM.IX.BTE.?format=csvfile&startPeriod=1995"
    for y in range(1999, CUT.year + 1):
        editions = "+".join(f"{y}{m:02}" for m in range(1, 13))
        yield f"revision_{y}", (
            REV + f".M.LI_AA+PRVM.IX.BTE+_T.{editions}?format=csvfile"
            f"&startPeriod={y-3}-07&endPeriod={y}-12"
        )


def download():
    CACHE.mkdir(exist_ok=True, parents=True)
    for name, url in urls():
        path = CACHE / name
        if path.exists():
            continue
        for attempt in range(4):
            if url.startswith(OECD):
                sleep(3.4)
            try:
                r = requests.get(url, timeout=100)
                r.raise_for_status()
                if url.startswith(OECD) and not r.content.startswith(b"DATAFLOW,"):
                    raise ValueError("Invalid SDMX CSV")
                path.write_bytes(r.content)
                print(name, len(r.content), flush=True)
                break
            except (requests.RequestException, ValueError) as exc:
                print(name, exc, flush=True)
                if attempt == 3:
                    raise
                sleep(max(10 * (attempt + 1), int(getattr(getattr(exc, "response", None),
                                                         "headers", {}).get("Retry-After", 0))))


def receipts():
    return [
        {"file": name, "source": url, "sha256": sha256((CACHE / name).read_bytes()).hexdigest()}
        for name, url in urls()
    ]


if __name__ == "__main__":
    download()
