"""Acquire pinned public Japan marks. No event dates or returns are read here."""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
from urllib.request import Request, urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "jgb"
INPUTS = ROOT / "inputs"
PIN = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
PST = "a62269d27707806ba61f516791b71a9cd14cf268"
MOF = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
BASE = f"https://raw.githubusercontent.com/pst-group/pysystemtrade/{PST}/"
YIELDS = ["5Y", "10Y", "20Y", "30Y"]
END = pd.Timestamp("2026-12-25")
FILES = {
    "mof": (f"git:{PIN}:jp/mof_jgb_yields.csv",
            "85710e5037db557a8e1a81455f477c0e07738e3b041c7dda6d7c8248eda15908"),
    "dec": (MOF + "jgbcme.csv",
            "2c961f633a6c1b9465890cb855b7f7cb1d42db553f9f987999d3f933c85afa5d"),
    "dated": (BASE + "data/futures/multiple_prices_csv/JGB.csv",
              "2f12c32c5430ea740b56ab8379a57682626c3fb2f1a5ed05337d584a9548e9da"),
    "instrument": (BASE + "data/futures/csvconfig/instrumentconfig.csv",
                   "33d4cecb6eacebf8400e23727036b28cfead50b7c74030f28487e0c119a5776b"),
    "clock": (BASE + "syscore/dateutils.py",
              "ffd25f0f9c3f299fc4db4c8595e7d56759a31d94795a7f4d9956a2d8dae9faab"),
}


def fetch(key):
    url, digest = FILES[key]
    path = CACHE / (key + ".raw")
    if path.exists():
        raw = path.read_bytes()
    elif url.startswith("git:"):
        raw = subprocess.check_output(["git", "show", url[4:]], cwd=ROOT.parents[1])
    else:
        with urlopen(Request(url, headers={"User-Agent": "C27-public-study/1.0"}), timeout=50) as r:
            assert r.url == url and r.status == 200
            raw = r.read()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Different {key} vintage. Use committed inputs/jgb_marks.csv.gz."
                         " December's moving MOF file rolls each month.")
    if not path.exists():
        path.write_bytes(raw)
    stamp = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
    return raw, dict(series=key, source=url, fetched_utc=stamp, sha256=digest, bytes=len(raw))


def mof(raw):
    frame = pd.read_csv(BytesIO(raw), skiprows=1, encoding="cp932", na_values=["-"])
    # Current CSV also contains a text note and a blank row. Never skip a dated row.
    frame = frame[frame.Date.str.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", na=False)].copy()
    frame.index = pd.to_datetime(frame.Date, format="%Y/%m/%d")
    assert frame.index.is_unique and frame.index.is_monotonic_increasing
    return frame.loc["2015-12-01":END, YIELDS].astype(float)


def dated(raw):
    frame = pd.read_csv(BytesIO(raw), parse_dates=["DATETIME"], dtype={"PRICE_CONTRACT": str})
    # PST assigns daily observations a notional 23:00 tag. It is not a time zone.
    frame = frame[frame.DATETIME.dt.strftime("%H:%M:%S") == "23:00:00"].copy()
    frame.index = frame.DATETIME.dt.normalize()
    frame = frame.loc["2015-12-01":END, ["PRICE", "PRICE_CONTRACT"]]
    assert frame.index.is_unique and frame.index.is_monotonic_increasing
    assert frame.PRICE_CONTRACT.str.fullmatch(r"20\d{2}(03|06|09|12)00").all()
    assert frame.PRICE.between(50, 250).all()
    return frame.rename(columns={"PRICE": "future_price", "PRICE_CONTRACT": "contract"})


def main():
    CACHE.mkdir(exist_ok=True, parents=True)
    INPUTS.mkdir(exist_ok=True)
    docs, receipts = {}, []
    for key in FILES:
        docs[key], rec = fetch(key)
        receipts.append(rec)
    assert b"JGB,Standardized 6% 10-Year Japanese Government Bond" in docs["instrument"]
    assert b"NOTIONAL_CLOSING_TIME_AS_PD_OFFSET" in docs["clock"]
    cash = pd.concat([mof(docs["mof"]), mof(docs["dec"])], verify_integrity=True)
    assert cash.index.is_monotonic_increasing
    assert cash.index[-1] == pd.Timestamp("2026-12-24")
    assert (cash.index.weekday < 5).all() and cash.notna().all().all()
    fut = dated(docs["dated"])
    marks = cash.join(fut, how="left")
    marks.index.name = "date"
    # Keep a frozen, normalized snapshot. The rolling current-month source will change.
    target = INPUTS / "jgb_marks.csv.gz"
    normalized = marks.to_csv(float_format="%.8g", lineterminator="\n").encode()
    if target.exists():
        import gzip
        if gzip.decompress(target.read_bytes()) != normalized:
            raise ValueError("Changed normalized marks")
    else:
        import gzip
        target.write_bytes(gzip.compress(normalized, mtime=0))
    receipt = INPUTS / "jgb_sources.csv"
    if not receipt.exists():
        pd.DataFrame(receipts).to_csv(receipt, index=False)
    print("Cash session coverage", len(cash), cash.index.min().date(), cash.index.max().date())
    print("Dated future marks on cash dates", marks.future_price.count(),
          marks.future_price.last_valid_index().date(), "last")


if __name__ == "__main__":
    main()
