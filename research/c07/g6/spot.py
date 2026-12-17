"""Run python -m research.c07.g6.spot. Public inputs only, no level output."""
import io
import json
from datetime import datetime, UTC
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from urllib.request import urlopen

import numpy as np
import pandas as pd
from drivers_live import build as d
from technicals import feeds

RAW = "https://raw.githubusercontent.com/"
# Both market archive revisions are documented in flows/methods.md.
A = "zid036116-ship-it/-/db14202d8ffb2d7642d8e4e6e55d4cb7eaf88115/market_data/"
B = "achl0902-web/back-testing/b9d5215e664e3c321fc88c7ca92423ba27ceac9a/qld/data/macro/"
FLOW = "mayank201181/Claudemacrotrades/37558dd7f471d0a14d110c57810a7044052e6bc5/flows.json"


def read(path):
    with urlopen(RAW + quote(path), timeout=45) as response:
        return response.read()


def market(file, cut):
    table = pd.read_csv(io.BytesIO(read(file + ".csv")), index_col=0)
    closes = table["close"] if "close" in table else table.iloc[:, 0]
    dates = pd.to_datetime(closes.index, format="%Y-%m-%d", errors="coerce")
    series = pd.Series(pd.to_numeric(closes, errors="coerce").values, index=dates.date)
    return series[dates.notna()].dropna().sort_index().loc[:cut]


def hourly(key, now):
    # Dukascopy BID is a public independent session check, not the producer's Yahoo mark.
    with TemporaryDirectory() as folder:
        feeds.duka_request(key, Path(folder), int(now.timestamp()) - 1, 6500)
        q = feeds.duka_frame(key, Path(folder)).dropna().tz_convert(d.NY)
    q = q[(q.index.hour == 16) & (q.index.minute == 0) & (q.index.weekday < 5)]
    return pd.Series(q.close.values, index=q.index.date)


def tokyo(levels, now):
    keys = ["SPX", "SOX", "USDJPY", "UST10", "BRENT", "VIX"]
    keys_and_target = ["NKY"] + keys
    kinds = {k: d.YAHOO[k][2] for k in keys_and_target}
    result = d.tokyo_pairs("NKY", levels, kinds, keys, now)
    assert result["n"] == d.LONG and not result["missing"]
    # Separately compute returns by direct lookup of each required session.
    def change(k, end, prior):
        cal = d.symbol_calendar(k, "drivers")
        if not d.is_session(cal, end):
            return np.nan
        if prior:
            end = d.prior_close(end, cal, "daily")
        start = d.prior_close(end, cal, "daily")
        a, b = levels[k].get(start, np.nan), levels[k].get(end, np.nan)
        return (b / a - 1) * 100 if kinds[k] == "px" else (b - a) * (100 if kinds[k] == "yld" else 1)

    days = levels["NKY"].tail(110).index
    table = pd.DataFrame({(k, p): [change(k, day, p) for day in days]
                          for k in keys_and_target for p in ([False] if k == "NKY" else [True, False])},
                         index=days).dropna().tail(60)
    assert [str(table.index[i]) for i in (0, -1)] == [result["first"], result["to"]]
    y = table["NKY", False].to_numpy()
    for side, prior in [("known", True), ("later", False)]:
        for r in result["rows"]:
            assert abs(r[side] - np.corrcoef(y, table[r["key"], prior])[0, 1]) < .000051
        names = d.MODEL["NKY"]
        x = np.array([table[k, prior] for k in names]).T
        z = x - x.mean(axis=0)
        b = np.linalg.solve(z.T @ z, z.T @ (y - y.mean()))
        pp = np.cumprod(np.r_[1, 1 + y[-21:-1]/100]) @ x[-21:] * b
        np.testing.assert_allclose(pp, [result["model"][side][k] for k in names], atol=.000051)
    print("G6-16", result["first"], result["to"], "paired sessions", len(table),
          "correlations", 2*len(keys), "model contributions", 2*len(names))


def main():
    flow = json.loads(read(FLOW))
    cut = datetime.fromisoformat(flow["week_end"]).date()
    now = datetime.combine(cut, datetime.min.time(), tzinfo=UTC).replace(hour=23)
    levels = {key: market(file, cut) for key, file in {
        "SPX": A + "S_P500 标普500___GSPC", "NKY": A + "Nikkei225 日本日经225___N225",
        "UST10": A + "美债10年期收益率___TNX", "BRENT": A + "Brent原油__BZ_F",
        "SOX": B + "Y_SOX", "VIX": B + "VIXCLS"}.items()}
    levels["USDJPY"] = hourly("USDJPY", now)
    tokyo(levels, now)


if __name__ == "__main__":
    main()
