"""Compare pinned COT output to publisher futures-only CSV independently. No holdings written."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import sys

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from snapshot import get

TABLE, HIST = get("cftc", "cftc.json"), get("cftc", "hist.json")
AS_OF = TABLE["meta"]["report_date"]
START = min(h["d"][0] for h in HIST.values())
CODE, DATE = "cftc_contract_market_code", "report_date_as_yyyy_mm_dd"
DATA = {
    "legacy": ("6dca-aqww", {"nc": ("noncomm_positions_long_all", "noncomm_positions_short_all"),
                              "cm": ("comm_positions_long_all", "comm_positions_short_all")}),
    "tff": ("gpe5-46if", {"lev": ("lev_money_positions_long", "lev_money_positions_short"),
                          "am": ("asset_mgr_positions_long", "asset_mgr_positions_short"),
                          "dealer": ("dealer_positions_long_all", "dealer_positions_short_all")}),
    "disagg": ("72hh-3qpy", {"mm": ("m_money_positions_long_all", "m_money_positions_short_all"),
                              "sd": ("swap_positions_long_all", "swap__positions_short_all"),
                              "pm": ("prod_merc_positions_long", "prod_merc_positions_short")})
}


def pull(family):
    ds, cols = DATA[family]
    codes = [r["code"] for r in TABLE["rows"] if family in ("legacy", r["report"])]
    params = {"$select": ",".join([CODE, DATE, "open_interest_all"] + [x for c in cols.values() for x in c]),
              "$where": f"{CODE} in ({','.join(map(repr, codes))}) AND {DATE} between '{START}T00:00:00' AND '{AS_OF}T00:00:00'",
              "$limit": 50000}
    url = f"https://publicreporting.cftc.gov/resource/{ds}.csv"
    try:
        response = requests.get(url, params=params, headers={"User-Agent": "MacroDesk/C06"}, timeout=75)
        response.raise_for_status()
    except requests.RequestException as exc:
        print(f"{ds} source_blocked {type(exc).__name__} HTTP {getattr(exc.response, 'status_code', None)}")
        return {}
    frame = pd.read_csv(StringIO(response.text), dtype={CODE: str}, parse_dates=[DATE])
    assert len(frame) < 50000 and not frame.duplicated([CODE, DATE]).any()
    return dict(list(frame.sort_values(DATE).set_index(DATE).groupby(CODE)))


def pct(s):
    return round(float((s.rank().iloc[-1] - 1) * 100 / (s.count() - 1)), 1)


def z(s, x):
    return round(float((x - s.mean()) / s.std()), 2) if s.std() else None


def main():
    print("UTC", datetime.now(timezone.utc).isoformat(), "pinned", TABLE["meta"]["generated"], START, AS_OF)
    with ThreadPoolExecutor(max_workers=3) as pool:
        extracts = dict(zip(DATA, pool.map(pull, DATA)))
    print("codes", {k: len(v) for k, v in extracts.items()})
    checks, bad = Counter(), Counter()

    def check(category, expected, actual):
        checks[category] += 1
        if expected != actual:
            bad[category] += 1

    for row in TABLE["rows"]:
        key, code, family = row["key"], row["code"], row["report"]
        h = HIST[key]
        for report in [family, "legacy"]:
            full = extracts[report].get(code)
            if full is None:
                continue
            full = full.loc[:row["d"]]
            # Group by calendar week including Sunday, preserving the actual last report's date.
            weekly = full.groupby(full.index.to_period("W-SUN")).tail(1).tail(260)
            oi = weekly["open_interest_all"]
            check("calendar", weekly.index.strftime("%Y-%m-%d").tolist(), h["d"])
            check("OI history", oi.tolist(), h["oi"])
            check("OI", int(oi.iloc[-1]), row["oi"])
            check("OI Δ last", int(full["open_interest_all"].diff().iloc[-1]), row["oi_chg_last"])
            lag = min(full.index[:-1], key=lambda d: abs((full.index[-1] - d).days - 7))
            if (full.index[-1] - lag).days > 10:
                check("Δ wk date absent", None, row["wk_ago"])
                check("OI Δ wk absent", None, row["oi_chg"])
                lag = None
            else:
                check("Δ wk date", lag.strftime("%Y-%m-%d"), row["wk_ago"])
                check("OI Δ wk", int(oi.iloc[-1] - full.loc[lag, "open_interest_all"]), row["oi_chg"])
            for year in [1, 3, 5]:
                check("OI pct", pct(oi.tail(year * 52)), row[f"oi_p{year}y"])
            for group, (lng, sht) in DATA[report][1].items():
                g = row["g"][group]
                net = full[lng] - full[sht]
                n = net.loc[weekly.index]
                share = 100 * n / oi
                check("long", int(full[lng].iloc[-1]), g["long"])
                check("short", int(full[sht].iloc[-1]), g["short"])
                check("net", int(n.iloc[-1]), g["net"])
                check("weekly net history", n.tolist(), h[group])
                check("net/OI", round(float(share.iloc[-1]), 1), g["poi"])
                check("net/OI pct", pct(share.tail(156)), g["poi_p3y"])
                for year in [1, 3, 5]:
                    tail = n.tail(52 * year)
                    check("pct", pct(tail), g[f"p{year}y"])
                    check("z", z(tail, tail.iloc[-1]), g[f"z{year}y"])
                diff = n.iloc[-1] - net.loc[lag] if lag is not None else None
                check("Δ wk", int(diff) if diff is not None else None, g["chg"])
                check("Δ last", int(net.diff().iloc[-1]), g["chg_last"])
                check("flow z", z(n.diff().tail(156), diff) if diff is not None else None, g["fz"])
    print("comparisons", sum(checks.values()), dict(checks))
    print("mismatches", sum(bad.values()), dict(bad))
    return checks, bad


if __name__ == "__main__":
    main()
