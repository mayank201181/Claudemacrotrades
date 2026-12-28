"""Fill only absent daily lows for early event windows. Never feeds a predictor.

Run after daily.csv and before episodes.py. Use the public archive's own day
labels. The schema resembles MetaTrader, but broker and roll are undocumented.
Keep the archive distinct from actual Dukascopy or NY-session quotes.
"""
from pathlib import Path
import hashlib
import io
import re
import sys
import urllib.request

import pandas as pd


ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "work/literature/early"
URL = ("https://raw.githubusercontent.com/proverbconsulting-collab/"
       "Prediksi-Harga-Harian-USD-JPY/6457d7ed236e3478dfee46c02d00b85cb5e45788/dataset.csv")
DIGEST = "133dfa4e4aeda3caebd46b697d21e7256b63df5c89d382d0e5de8b2e67140547"
SOURCE = "USDJPY OHLC archive (roll unknown)"
FED = "https://www.federalreserve.gov/monetarypolicy/files/FOMC19920205material.pdf"
# Short extracts generated from p. 3 (PDF page 4, W. McDonough) with pypdf.
# Pass --check-fed to re-fetch and verify these fragments using that package.
FED_HASH = 'daf98d5c1143109901a085053a6a5ef41752bbf935e90f0986341cfa8f1c5d17'
FED_TEXT = (
    'On January 17,',
    'We entered first at 127.20 yen and went as low as 125.40, with the average yen rate at 126.09.',
    'The operation began in the afternoon of a Friday',
)


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Public Academic FX archive coverage check"})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read()


def execution_check(bars, days):
    if "--check-fed" in sys.argv:
        from pypdf import PdfReader
        pdf = download(FED)
        assert hashlib.sha256(pdf).hexdigest() == FED_HASH
        text = " ".join(PdfReader(io.BytesIO(pdf)).pages[3].extract_text().split())
        assert all(fragment in text for fragment in FED_TEXT)
    date = pd.to_datetime(FED_TEXT[0][3:-1] + " 1992", format="%B %d %Y")
    assert days.loc[date, "episode"] == 1
    entry, low, average = map(float, re.findall(r"\d+\.\d+", FED_TEXT[1]))
    assert bars.loc[date, "low"] <= low <= average <= entry <= bars.loc[date, "high"]
    notes = (
        f"McDonough p. 3, coordinated US-Japanese operation, Friday afternoon in NY. "
        f"Fed desk first sold at {entry:.2f}, down to {low:.2f}, average {average:.2f} JPY/USD. "
        f"All inside archive range. Desk fills do not establish the session low. SHA256 {FED_HASH}."
    )
    return dict(source="Fed desk prices", url=FED, start=date.date(), end=date.date(),
                rows=1, notes=notes)


def archive():
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / "pinned.csv"
    if not path.exists():
        raw = download(URL)
    else:
        raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected archived daily USDJPY file")
    if not path.exists():
        path.write_bytes(raw)
    frame = pd.read_csv(io.BytesIO(raw))
    frame.index = pd.DatetimeIndex(frame.date.str[:10], name="date")
    assert frame.index.is_unique and frame.index.is_monotonic_increasing
    assert (pd.to_datetime(frame.time, unit="s") == frame.index).all()
    return frame[["open", "high", "low", "close"]]


def main():
    bars = archive()
    days = pd.read_csv(ROOT / "daily.csv", parse_dates=["date"]).set_index("date")
    windows = pd.concat([days.iloc[i:i+10] for i, flag in enumerate(days.episode) if flag == 1])
    # Limit the fallback to the previously audited year. Leave all other gaps intact.
    targets = windows[windows.low.isna() & (windows.index.year == 1992)].index
    picked = bars.loc[targets]
    assert (picked.high > picked.low).all()
    for name in ["open", "close"]:
        assert picked[name].between(picked.low, picked.high).all()
    out = picked[["low"]].assign(low_source=SOURCE)
    assert (out.low <= days.loc[targets, "close"]).all()

    # Report spot-checks without overriding the vendor ranges with H.10 marks.
    year = days.loc["1992"]
    bounds = bars.loc[year.index]
    noon_inside = year.close.between(bounds.low, bounds.high)
    excess = (year.close.loc[targets] - picked.high).clip(lower=0)
    overlap = days.loc["1991"].query("low_source == 'Dukascopy UTC'").low.dropna()
    deviation = (bars.low.loc[overlap.index] - overlap).median()
    notes = (
        "Supplemental post-event lows only. Public proverbconsulting-collab daily archive, "
        "MetaTrader-format, feed and roll unspecified. "
        f"H.10 noon inside {noon_inside.sum()}/{len(year)} daily ranges for 1992, "
        f"{noon_inside.loc[targets].sum()}/{len(out)} in event windows, "
        f"maximum noon above high {excess.max():.2f} yen. "
        f"Median low minus Dukascopy UTC low {deviation:+.3f} yen on "
        f"{len(overlap)} overlapping 1991 sessions. Treat as approximate. SHA256 {DIGEST}."
    )
    row = dict(source=SOURCE, url=URL, start=targets.min().date(), end=targets.max().date(),
               rows=len(out), notes=notes)
    out.to_csv(ROOT / "early_lows.csv", float_format="%.5f")
    pd.DataFrame([row, execution_check(bars, days)]).to_csv(ROOT / "early_lows_coverage.csv", index=False)
    print(notes)


if __name__ == "__main__":
    main()
