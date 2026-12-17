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

RAW = "https://raw.githubusercontent.com/"
# Both market archive revisions are documented in flows/methods.md.
A = "zid036116-ship-it/-/db14202d8ffb2d7642d8e4e6e55d4cb7eaf88115/market_data/"
B = "achl0902-web/back-testing/b9d5215e664e3c321fc88c7ca92423ba27ceac9a/qld/data/macro/"
FLOW = "mayank201181/Claudemacrotrades/{}/flows.json"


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
    from technicals import feeds
    with TemporaryDirectory() as folder:
        feeds.duka_request(key, Path(folder), int(now.timestamp()) - 1, 6500)
        q = feeds.duka_frame(key, Path(folder)).dropna().tz_convert(d.NY)
    q = q[(q.index.hour == 16) & (q.index.minute == 0) & (q.index.weekday < 5)]
    return pd.Series(q.close.values, index=q.index.date)


def tokyo(levels, now):
    keys = d.BASE_DRIVERS + d.EXTRA["NKY"]
    keys_and_target = ["NKY"] + keys
    kinds = {k: "yld" if k == "US2Y" else d.YAHOO[k][2] for k in keys_and_target}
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
    shifts = {}
    for side, prior in [("known", True), ("later", False)]:
        corr = {k: abs(np.corrcoef(y, table[k, prior])[0, 1]) for k in keys}
        for r in result["rows"]:
            assert r["rank_" + side] == 1 + sum(z > corr[r["key"]] for z in corr.values())
            assert abs(r[side] - np.corrcoef(y, table[r["key"], prior])[0, 1]) < .000051
        names = d.MODEL["NKY"]
        x = np.array([table[k, prior] for k in names]).T
        z = x - x.mean(axis=0)
        b = np.linalg.solve(z.T @ z, z.T @ (y - y.mean()))
        pp = np.cumprod(np.r_[1, 1 + y[-21:-1]/100]) @ x[-21:] * b
        np.testing.assert_allclose(pp, [result["model"][side][k] for k in names], atol=.000051)
        for k, value in zip(names, pp):
            rank = 1 + sum(abs(p) > abs(value) for p in pp)
            shifts[k] = shifts.get(k, 0) + (-rank if prior else rank)
    assert result["model"]["rank_change"] == shifts
    print("G6-16", result["first"], result["to"], "paired sessions", len(table),
          "correlations", 2*len(keys), "model contributions", 2*len(names))


def publisher(levels, now):
    """Use the same calendar filtering and audited writer for real and synthetic replays."""
    from unittest.mock import patch
    from contextlib import redirect_stderr
    from drivers_live.audit import audit

    # Archives can carry Treasury yields over bond holidays.
    symbols = {}
    for k, series in levels.items():
        if k in d.YAHOO:
            cal, due = d.symbol_calendar(k, "drivers"), d.completed_day(k, now)
            symbols[d.YAHOO[k][1]] = series[[day <= due and d.is_session(cal, day) for day in series.index]]

    with TemporaryDirectory() as folder, redirect_stderr(io.StringIO()), patch.multiple(
            d, NOW=now, yahoo=symbols.__getitem__, ust2y=lambda: levels["US2Y"],
            ecb2y=lambda: levels["DIFF_EUR"], jgb2y=lambda: levels["DIFF_JPY"],
            cftc_usd=lambda *_: {}), patch.object(d.time, "sleep", lambda _: None):
        doc = d.build(folder)
        audit(Path(folder) / "drivers.json")
        return doc


def frozen(levels, now):
    doc = publisher(levels, now)
    target = next(t for t in doc["targets"] if t["key"] == "SPX")
    out, model = target["freeze"], target["model"]
    assert "reason" not in out, out.get("reason")
    keys = ["SPX", *model["drivers"]]
    table = pd.DataFrame({k: levels[k] for k in keys}).dropna()
    calendars = {d.symbol_calendar(k, "drivers") for k in keys}
    table = table[[all(d.is_session(c, day) for c in calendars) for day in table.index]].tail(82)
    assert [str(table.index[i]) for i in (0, -22, -1)] == [out["first"], out["base"], out["to"]]
    z = table.diff()
    z["UST10"] *= 100
    z[["SPX", "BRENT"]] = table[["SPX", "BRENT"]].pct_change() * 100
    prior = z.iloc[1:-21]
    x = (prior - prior.mean()).to_numpy()
    beta = np.linalg.solve(x[:, 1:].T @ x[:, 1:], x[:, 1:].T @ x[:, 0])
    w = table.SPX.iloc[-22:-1].to_numpy() / table.SPX.iloc[-22]
    pp = w @ z[model["drivers"]].tail(21).to_numpy() * beta
    np.testing.assert_allclose(beta, [p["beta"] for p in out["parts"]], atol=.00000051)
    np.testing.assert_allclose(pp, [p["contrib"] for p in out["parts"]], atol=.00051)
    assert abs(model["resid_1m"] - out["residual"] - out["delta"]) < .0001
    print("G6-17 SPX", out["first"], out["base"], out["to"], "frozen slopes and contributions", len(pp))


def peers(levels, now):
    from drivers_live import laggard as lag

    names = ["USDJPY", "GBPUSD", "EURUSD", "AUDUSD", "USDCAD", "USDCHF"]
    series = {k: levels[k] if k in levels else hourly(k, now) for k in names}
    sign = {k: lag.FX[k][1] for k in names}
    df, raw = lag.panel(series, "%", with_raw=True)
    results = lag.analyse(df, "%", dict.fromkeys(names, "g10"), sign, raw=raw, observed=raw)
    # Alternate real panel with observed NY closes throughout. In production
    # the strict sample starts at FX_NATIVE_FROM and can initially be shorter.
    def returns(q, h):
        return np.log(q / q.shift(h)).mul(pd.Series(sign))

    checked = 0
    for target, result in results.items():
        for name, h in lag.HORIZONS:
            v = result["h"][name]
            r = returns(df, h).tail(lag.FIT)
            impact = (r.iloc[-1] / r.std()).drop(target).abs()
            assert v["largest"] == impact.idxmax()
            for panel, key, remove in ((raw, "observed", []), (df, "without", [v["largest"]])):
                include = [k for k in names if k not in [target] + remove]

                def paired(r):
                    z = r / r.std()
                    return z[target], z[include].sum(axis=1, min_count=3) / z[include].count(axis=1)

                y, x = paired(returns(panel.iloc[::-5].iloc[::-1], 1).tail(lag.FIT//5+1))
                mask = x.notna() & y.notna()
                b = np.clip(np.polyfit(x[mask], y[mask], 1)[0], 0, 3)
                own, basket = paired(returns(panel, h).tail(lag.FIT))
                residual = own - b * basket
                if not np.isfinite(residual.iloc[-1]):
                    assert "reason" in v[key]
                    continue
                assert abs(v[key]["z"] - residual.iloc[-1]/residual.std()) < .00501
                checked += 1
    assert checked
    print("G6-18 Dukascopy through", df.index[-1].date(), "FX refit checks", checked)


def origins(flow):
    from flows.audit import validate
    from flows.matched import flow_pct, change

    validate(flow)
    # The public tape has aggregate amounts only. Check the eight-week
    # bridge independently against 40 weekdays, including both origins.
    end = pd.Timestamp(flow["week_end"])
    for key in ("Japan", "Europe"):
        def history(freq):
            return pd.Series({pd.Timestamp(r["date"]): r["series"][key]["value"] for r in flow[freq]})
        weekly = history("weekly").tail(8)
        daily = history("daily").loc[:end].tail(40)
        assert daily.index.equals(pd.bdate_range(end=end, periods=40)) and daily.notna().all()
        assert abs(change(weekly) - (daily.iloc[20:].sum() - daily.iloc[:20].sum())) < 3e-8
    # Two published snapshots also permit a real one-day denominator check.
    # No assumption that every class qualified for all eight weeks.
    first = json.loads(read(FLOW.format("67979a819e21ef16b4828fadf3b6c7fc9232db6e")))
    validate(first)
    c = first["coverage"]
    assert c["classes"] == flow["coverage"]["classes"] and c["as_of"] == flow["daily"][-2]["date"]
    daily = flow["daily"][-1]["series"]
    share = flow_pct([daily[k]["value"] for k in ("Japan", "Europe")], [c["unhedged"]])
    expected = daily["total"]["value"] * 100 / (c["Japan"] + c["Europe"] - c["hedged"])
    assert abs(share - expected) < 1e-7
    print("G6-19 through", flow["week_end"], "two aggregate cash bridges, opening ratio",
          c["as_of"], flow["as_of"], "classes reported", c["classes"])


def main():
    flow = json.loads(read(FLOW.format("37558dd7f471d0a14d110c57810a7044052e6bc5")))
    cut = datetime.fromisoformat(flow["week_end"]).date()
    now = datetime.combine(cut, datetime.min.time(), tzinfo=UTC).replace(hour=23)
    levels = {key: market(file, cut) for key, file in {
        "SPX": A + "S_P500 标普500___GSPC", "NKY": A + "Nikkei225 日本日经225___N225",
        "UST10": A + "美债10年期收益率___TNX", "BRENT": A + "Brent原油__BZ_F",
        "US2Y": B + "DGS2", "GOLD": B + "Y_GOLD", "COPPER": B + "Y_COPPER",
        "SOX": B + "Y_SOX", "VIX": B + "VIXCLS"}.items()}
    levels["USDJPY"] = hourly("USDJPY", now)
    tokyo(levels, now)
    frozen(levels, now)
    peers(levels, now)
    origins(flow)


if __name__ == "__main__":
    main()
