"""Shared public inputs and chart defaults for the 16 December 2026 scan."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import gettempdir
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
END = pd.Timestamp("2026-12-15")
CACHE = Path(os.environ.get("D02_CACHE", Path(gettempdir()) / "d02-20261216"))
CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(CACHE / "mpl"))
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt

NAVY, TEAL, BLUE = "#142F49", "#007F79", "#366BB3"
RED, GOLD, INK = "#BE4939", "#BC7A16", "#1B344A"
plt.rcParams.update({
    "font.size": 11, "font.family": "DejaVu Sans", "text.color": INK,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 12, "axes.titlecolor": NAVY, "axes.labelcolor": INK,
    "axes.edgecolor": "#CAD5DD", "axes.spines.top": False,
    "axes.spines.right": False, "axes.spines.left": False, "axes.axisbelow": True,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#E1E8ED",
    "grid.linewidth": .75, "xtick.color": INK, "ytick.color": INK,
    "xtick.labelsize": 10, "ytick.labelsize": 10, "ytick.major.size": 0,
    "xtick.major.size": 3, "legend.frameon": False, "legend.fontsize": 10,
    "axes.prop_cycle": plt.cycler(color=[TEAL, BLUE, RED, GOLD, NAVY]),
    "lines.linewidth": 1.7, "figure.facecolor": "white", "savefig.facecolor": "white",
})

# Only public hosts approved for this scan, including redirects.
HOSTS = set("""
api.github.com raw.githubusercontent.com query1.finance.yahoo.com
home.treasury.gov www.federalreserve.gov www.cftc.gov www.rba.gov.au
www.bis.org data.bis.org stats.bis.org sdmx.oecd.org
""".split())


def _check(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in HOSTS:
        raise ValueError(f"Outside the scan's public data sources: {parts.hostname}")


class _PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, *, headers=None, timeout=60):
    """Cache outside the repo. Keep source, UTC retrieval time and byte hash per GET."""
    _check(url)
    key = sha256(json.dumps([url, headers], sort_keys=True).encode()).hexdigest()
    data_path, meta = CACHE / f"{key}.bin", CACHE / f"{key}.json"
    if data_path.exists() and meta.exists():
        body = data_path.read_bytes()
        if sha256(body).hexdigest() != json.loads(meta.read_text())["sha256"]:
            raise ValueError(f"Cache checksum mismatch: {url}")
        return body
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; public research scan)",
                                    **(headers or {})})
    with build_opener(_PublicRedirect()).open(request, timeout=timeout) as r:
        body = r.read()
        record = dict(url=url, final_url=r.url, last_modified=r.headers.get("Last-Modified"),
                      fetched_utc=datetime.now(timezone.utc).isoformat(),
                      sha256=sha256(body).hexdigest())
    if not body:
        raise ValueError(f"Empty response from {url}")
    data_path.write_bytes(body)
    meta.write_text(json.dumps(record, indent=2) + "\n")
    return body


def _series(s, name):
    s = pd.to_numeric(s, errors="coerce").dropna().astype(float).sort_index().loc[:END]
    if not len(s) or not s.index.is_unique:
        raise ValueError(f"Empty or duplicate dates: {name}")
    return s.rename(name)


def treasury(years):
    """US Treasury daily par yields in %, with 1996 as pre-sample history."""
    frames = []
    for year in range(1996, END.year + 1):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
               f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve"
               f"&field_tdr_date_value={year}&page&_format=csv")
        df = pd.read_csv(BytesIO(fetch(url)))
        df.index = pd.to_datetime(df["Date"], format="%m/%d/%Y")
        if not (df.index.year == year).all() or len(df) < 230:
            raise ValueError(f"Incomplete US yield curve for {year}")
        frames.append(df[f"{years} Yr"])
    return _series(pd.concat(frames), f"UST{years}")


def yahoo(symbol, start="1996-01-01"):
    """Unadjusted daily close on the vendor's exchange date. No implicit FX relabeling."""
    first = int(pd.Timestamp(start, tz="UTC").timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol, safe='')}"
           f"?period1={first}&period2=1797379200&interval=1d")
    data = json.loads(fetch(url))["chart"]["result"][0]
    if data["meta"]["symbol"] != symbol or data["meta"]["dataGranularity"] != "1d":
        raise ValueError(f"Unexpected daily price series for {symbol}")
    index = pd.to_datetime(data["timestamp"], unit="s", utc=True)
    dates = index.tz_convert(data["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
    return _series(pd.Series(data["indicators"]["quote"][0]["close"], index=dates), symbol)


def save(fig, name):
    path = ROOT / "charts" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight", pad_inches=.16, metadata={"Software": "Matplotlib"})
    plt.close(fig)
