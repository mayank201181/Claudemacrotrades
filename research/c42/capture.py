"""Rebuild the outside-Git cache using the pinned public C33, C24, C23 and C18 readers."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import argparse
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

from name_day import CLASS, FLOOR

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
WORK = Path(os.environ.get("C42_WORK", ROOT.parent / "scratch/c42")).resolve()
if WORK.is_relative_to(ROOT):
    raise ValueError("Inputs must stay outside Git")
WORK.mkdir(exist_ok=True, parents=True)
CACHE = WORK / "inputs"
END = "2026-12-24"
NY = "America/New_York"
C33 = "b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba"
C24 = "9565b1ed99593c02856414964d0bfcf63778697b"
FR = "37f708e6ad774557d35e7b6e31600def8ff10ab6"
PARLIAMENT = "https://raw.githubusercontent.com/Bornholm/dura-lex/" + FR + "/web/data/votes/"
FED = "https://www.federalreserve.gov/"
LINKS = {
    "GPR": FED+"econres/ifdp/files/ifdp1222.pdf",
    "Fed events": FED+"econres/notes/feds-notes/how-u-s-bank-stock-prices-respond-to-geopolitical-risk-accessible-20260602.htm",
    "swap history": FED+"monetarypolicy/bst_liquidityswaps.htm",
    **{d: FED+"newsevents/pressreleases/monetary"+d+".htm"
       for d in ("20200315c", "20200319b", "20200320a", "20230319a")},
    **{k: PARLIAMENT + k + ".json" for k in ("XIV", "XV", "XVI", "XVII")},
}
sys.path.insert(0, str(ROOT))


def git(commit, path):
    return subprocess.check_output(["git", "show", commit+":"+path], cwd=ROOT)


def prior(commit, path):
    return pd.read_csv(BytesIO(git(commit, path)), keep_default_na=False)


def readers():
    pins = WORK / "pins/research/c33"
    pins.mkdir(parents=True, exist_ok=True)
    for module in ("acquire", "intraday_inputs", "more_inputs"):
        path = module + ".py"
        (pins / path).write_bytes(git(C33, "research/c33/" + path))
    os.environ["C33_WORK"] = str(CACHE)
    sys.path.insert(0, str(pins))
    import acquire
    acquire.ROOT = ROOT
    m, _ = acquire.stage()
    return acquire, m.pinned_loaders()[0]


def prefetch():
    # Download bodies only. No transforms, testing, price filtering or study statistics.
    from hybrid.market_sources import TREASURY
    acq, reader = readers()
    urls = list(prior(C33, "research/c33/sources/market_receipts.csv").url)
    urls += [TREASURY + "par-real-yield-curve-rates-" + p + ".csv"
             for p in ("2003-2023", "2024", "2025", "2026")]
    urls += list(LINKS.values())
    for url in urls:
        u = urlsplit(url)
        if u.scheme != "https" or u.hostname not in acq.HOSTS or u.username:
            raise ValueError("Unexpected URL")
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda u: reader.get(u, timeout=150), sorted(set(urls), key=lambda u: u[::-1])))


def dates_test(fx, fetch):
    """Compare the same Yahoo daily return with three independent return dates."""
    result = []
    for m in fx.FX:
        aux = m in fx.OTHER | fx.PROXY
        ref = fx.fixing(m) if aux else fx.oanda(m)
        ref = ref.loc["2005":] if not aux else ref
        freq = "daily"
        if m == "USDCNH":
            freq = "hourly NY17 (daily history unavailable)"
            y = fx.yahoo_hourly(m).close
        else:
            raw = fetch.yahoo(m + "=X")
            dates = pd.to_datetime(raw["timestamp"], unit="s", utc=True)
            dates = dates.tz_convert(raw["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
            y = pd.Series(raw["indicators"]["quote"][0]["close"], index=dates)
            y = y.loc[~y.index.duplicated(keep="last")]
        business = pd.bdate_range("2000-01-03", END)
        a = np.log(y.reindex(business)).diff()
        b = np.log(ref.close.reindex(business)).diff()
        table = pd.DataFrame(dict(yahoo=a, prior=b.shift(1), same=b, following=b.shift(-1))).dropna()
        for period, block in (("early", table.loc[:"2018"]), ("late", table.loc["2019":])):
            rho = block.corr().yahoo.drop("yahoo")
            result.append(dict(market=m, period=period, reference=ref.source.iat[0], yahoo=freq,
                               n=len(block), **rho.to_dict(),
                               highest=rho.idxmax() if len(block) >= 30 else "insufficient"))
    pd.DataFrame(result).to_csv(OUT / "fx_dates.csv", index=False, float_format="%.6f")


def capture():
    from hybrid.us_inflation import treasury
    acq, fetch = readers()
    import markets
    import markets_fx
    import more_inputs
    markets.fx = acq.build_fx
    markets.main()
    more_inputs.auxiliary_cash()
    dates_test(markets_fx, fetch)
    data = acq.DATA
    real = treasury(fetch.get, True, date(2003, 1, 1), date.fromisoformat(END))[10]
    tips = pd.Series(real, name="close").sort_index().to_frame()
    tips = tips.assign(segment=1, prev_adjust=0., roll=0, zone=NY, cut="15:30",
                       pub_cut="18:00", lag=0, source="Treasury real par 10Y")
    tips.to_csv(CACHE / "bars/REAL10.csv", index_label="date")
    for url in LINKS.values():
        fetch.get(url, timeout=150)
    # The exported input receipts give exact times and digest checks, no quotes.
    r = pd.DataFrame(fetch.RECEIPTS.values())[["url", "utc", "sha256"]]
    aux = pd.read_csv(data/"range_sources.csv").rename(columns={"retrieved_utc": "utc"})
    receipts = pd.concat([r, aux[r.columns]]).drop_duplicates("url").sort_values("url")
    receipts.to_csv(OUT / "receipts.csv", index=False)
    for fn in ("roll_days", "roll_checks", "fx_clock", "market_segments", "yield_ranges", "market_checks"):
        frame = pd.read_csv(data/(fn + ".csv"))
        if "market" in frame:
            frame = frame[frame.market.isin(CLASS)]
        frame.to_csv(OUT/(fn + ".csv"), index=False)
    ref = prior(C33, "research/c33/markets.csv").set_index("market")
    assert set(ref.index) == set(CLASS) and ref.floor.to_dict() == FLOOR
    meta = pd.read_csv(data/"coverage.csv").set_index("market").loc[list(CLASS)]
    for f in ("class", "floor", "round_trip", "units", "cost_basis", "source_context", "cost_grid"):
        meta[f] = ref[f]
    # Real yields are reserved for the split test. Double the US10Y allowance.
    tip_path = CACHE / "bars/REAL10.csv"
    meta.loc["REAL10"] = {**meta.loc["US2Y"].to_dict(), "basis": "Treasury real par 10Y",
                          "first": tips.index[0], "last": tips.index[-1], "n": len(tips),
                          "round_trip": 2 * ref.at["US10Y", "round_trip"],
                          "cost_basis": "Assumed twice nominal US10Y",
                          "tape_sha256": sha256(tip_path.read_bytes()).hexdigest()}
    meta.to_csv(CACHE/"specs.csv")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--prefetch", action="store_true")
    p.add_argument("--offline", action="store_true")
    args = p.parse_args()
    if args.prefetch:
        prefetch()
    elif args.offline:
        with patch("requests.sessions.Session.request", side_effect=RuntimeError("Missing cached body")):
            capture()
    else:
        capture()
