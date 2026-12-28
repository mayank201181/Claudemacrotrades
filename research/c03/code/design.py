"""C03 registry. Read-only verification after the registration commit."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "eed500e1b9c5bb4d12012614fe01866e47274f96"
C01 = "c6cfd84df28b3c2a50497035727c343dff599985"
C02 = "bf10242f71adf091f915c10e1e787cf5e51f063e"
CUTOFF = "2026-12-14T23:51:24Z"
START = "2012-01-01T00:00:00Z"
SPLIT = "2022-01-01T00:00:00Z"
SEED = 20261127
DRAWS = 1999
COUNTRY = dict(
    US="United States", EA="Euro area", GB="United Kingdom", JP="Japan",
    AU="Australia", NZ="New Zealand", CA="Canada", KR="South Korea",
    CN="China", IN="India", ID="Indonesia", PH="Philippines", TH="Thailand",
    TW="Taiwan", CH="Switzerland", NO="Norway", SE="Sweden",
)
DATA = dict(
    US_CPI="CPI m/m", US_CORE_CPI="Core CPI m/m", US_NFP="Nonfarm payrolls",
    US_CORE_PCE="Core PCE price index m/m", US_RETAIL="Retail sales m/m",
    US_ISM="ISM manufacturing PMI", EA_HICP="Flash HICP y/y", GB_CPI="CPI y/y",
    GB_SERVICES="Services CPI y/y", GB_PAY="Regular pay 3m y/y",
    GB_UNEMP="ILO unemployment 3m", JP_TOKYO_CPI="Tokyo CPI ex fresh food y/y",
    JP_CPI="National CPI ex fresh food y/y", AU_CPI_M="Monthly CPI y/y",
    AU_CPI_Q="Quarterly CPI q/q", AU_EMP="Employment change", AU_UNEMP="Unemployment",
    NZ_CPI="CPI q/q", NZ_UNEMP="Unemployment", CA_CPI="CPI m/m", CA_EMP="Employment change",
    KR_CPI="CPI y/y", KR_EXPORTS="Preliminary exports y/y", CN_CPI="CPI y/y",
    CN_PPI="PPI y/y", CN_PMI="Official manufacturing PMI", CN_TRADE="Trade balance",
    IN_CPI="CPI y/y", ID_CPI="CPI y/y", PH_CPI="CPI y/y", TH_CPI="CPI y/y",
    TW_EXPORTS="Exports y/y",
)
BANKS = dict(
    US_FED="Fed upper bound", EA_ECB="ECB main refinancing rate", GB_BOE="BoE Bank Rate",
    JP_BOJ="BoJ short-term rate", AU_RBA="RBA cash target", NZ_RBNZ="RBNZ OCR",
    CA_BOC="BoC overnight target", CH_SNB="SNB policy rate / prior target",
    NO_NORGES="Norges Bank policy rate", SE_RIKS="Riksbank policy rate",
    KR_BOK="BoK base rate", IN_RBI="RBI repo", ID_BI="BI policy rate",
    PH_BSP="BSP overnight RRP", TH_BOT="BoT policy rate",
)
EVENTS = DATA | BANKS
SPILL = ("US_CPI", "US_CORE_CPI", "US_NFP", "US_FED")
WORLD = ("DXY", "VIX", "BRENT")
POLICY = ("hiking", "hold", "cutting")
RISK = ("vix_high", "vix_low")
REGIMES = (
    "all", *POLICY, *RISK, "2012_2019", "2020_2026", "last_3y", "prior_3y",
    *(f"{p}_{r}" for p in POLICY for r in RISK),
)
PANELS = ("primary", "pre_only")
WINDOWS = ("D0", "D1", "D5", "D20", "DRIFT_1_5")
HORIZONS = {"D0": 0, "D1": 1, "D5": 5, "D20": 20}
FIELDS = ("event", "asset", "window", "regime", "panel", "stratum",
          "country", "market", "scope", "surprise_unit", "step", "move_unit")


def scale(event):
    if event in BANKS:
        return "bp", 10
    if event in ("US_NFP", "CA_EMP", "AU_EMP"):
        return "k_jobs", 100 if event == "US_NFP" else 10
    if event in ("US_ISM", "CN_PMI"):
        return "index_pt", 1
    if event == "CN_TRADE":
        return "USD_bn", 10
    return "pp", 0.1


def move_unit(asset):
    if asset.endswith(("_2Y", "_10Y")):
        return "bp"
    return "vol_pt" if asset == "VIX" else "log_pct"


def assets(event):
    cc = event[:2]
    home = [cc + "_2Y", cc + "_10Y"] + ([] if cc == "US" else [cc + "_FX"]) + [cc + "_EQ"]
    yield from home
    yield from WORLD
    if event in SPILL:
        for market in COUNTRY:
            if market != "US":
                for kind in ("2Y", "FX", "EQ"):
                    yield market + "_" + kind


def cell(event, asset, window, panel, stratum):
    market = "global" if asset in WORLD else asset[:2]
    scope = "global" if asset in WORLD else ("local" if market == event[:2] else "spillover")
    regime = stratum if panel == "primary" else "pre_only/" + stratum
    return (event, asset, window, regime, panel, stratum, event[:2], market,
            scope, *scale(event), move_unit(asset))


def cells():
    for event in EVENTS:
        for asset in assets(event):
            for panel in PANELS:
                for stratum in REGIMES:
                    for window in WINDOWS:
                        yield cell(event, asset, window, panel, stratum)


def candidate_bytes():
    f = io.StringIO(newline="")
    w = csv.writer(f, lineterminator="\n")
    w.writerow(FIELDS)
    w.writerows(cells())
    return f.getvalue().encode()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def registered():
    m = json.loads((ROOT / "manifest.json").read_text())
    for name, expected in m["sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("Registration hash mismatch for " + name)
    if candidate_bytes() != (ROOT / "candidates.csv").read_bytes():
        raise ValueError("Design and candidate list diverged")
    return m


if __name__ == "__main__":
    print(registered())
