"""Current-state mapping, approximate signed carry and the prespecified W2 comparison."""
import json
from math import erfc, sqrt
import numpy as np
import pandas as pd

from inputs import ASIA, CACHE, CROSS, END, G10, PROXY
from inference import current, read, write

AREA = dict(USD="US", EUR="XM", GBP="GB", JPY="JP", CHF="CH", CAD="CA", AUD="AU", NZD="NZ",
            NOK="NO", SEK="SE", KRW="KR", MYR="MY", INR="IN", IDR="ID", THB="TH", CNH="CN")
PROPOSED = pd.Timestamp("2026-12-24")
EXIT = pd.Timestamp("2027-01-08")
FWD_DAYS = (EXIT - PROPOSED).days
SESSIONS = len(pd.bdate_range(PROPOSED, EXIT, inclusive="right").difference(
    pd.to_datetime(["2026-12-25", "2027-01-01"])))
assert SESSIONS == 9 and FWD_DAYS == 15


def public_rates():
    policy = pd.read_csv(CACHE / "policy.zip", encoding="latin1", usecols=[3, 4, 5, 6])
    policy.columns = ["freq", "area", "date", "rate"]
    policy = policy[policy.freq.eq("D: Daily") & policy.date.le(str(END.date()))].dropna()
    policy["area"] = policy.area.str.split(":").str[0]
    policy = policy.sort_values("date").groupby("area").last()
    rows = []
    for currency, area in AREA.items():
        v = policy.loc[area]
        rows.append((currency, v.date, v.rate, "policy.zip", "BIS WS_CBPOL daily " + area +
                     (" onshore policy proxy only" if currency == "CNH" else "")))
    sg = pd.read_csv(CACHE / "sg_rates.csv")
    last = sg[sg.publication_date.le(str(END.date()))].sort_values("value_date").iloc[-1]
    rows.append(("SGD", last.value_date, last.sora_pct, "sg_rates.csv",
                 f"MAS SORA via Numbers.sg, published {last.publication_date}"))
    tw = json.loads((CACHE / "tw_rates.json").read_text())
    assert tw["market"]["date"] == str(END.date())
    rows.append(("TWD", tw["market"]["date"], tw["market"]["overnightRate"], "tw_rates.json",
                 "CBC interbank overnight via Taiwan Funding Stress Dashboard"))
    rates = pd.DataFrame(rows, columns=["currency", "date", "annual_pct", "file", "description"])
    rates["age_days_at_23_dec"] = (END - pd.to_datetime(rates.date)).dt.days
    rates["n"] = 1
    receipts = read("sources").set_index("file")
    rates["source_url"] = rates.file.map(receipts.url)
    rates["fetched_utc"] = rates.file.map(receipts.fetched_utc)
    assert rates.source_url.notna().all() and rates.age_days_at_23_dec.ge(0).all()
    write(rates, "rates")
    return rates.set_index("currency")


def carry(p, rates):
    base = dict(carry_start=str(PROPOSED.date()), carry_end=str(EXIT.date()), days=FWD_DAYS)
    if p == "DXY":
        return dict(**base, cost_pct=np.nan, funding="basket")
    pay = p[:3] if p in CROSS else "USD"
    receive = p[3:] if p in CROSS else p.replace("USD", "")
    cost = (rates.at[pay, "annual_pct"] - rates.at[receive, "annual_pct"]) * FWD_DAYS / 365
    return dict(**base, funding=f"pay {pay}, receive {receive}", cost_pct=cost,
                pay_date=rates.at[pay, "date"], receive_date=rates.at[receive, "date"],
                pay_pct=rates.at[pay, "annual_pct"], receive_pct=rates.at[receive, "annual_pct"])


def state_map(ranking):
    splits = current(read("splits"))
    out = []
    for r in ranking.itertuples():
        for key, threshold, high, low in [("usd21", 0, "up", "down/flat"), ("ma200", 0, "above", "below/equal"),
                                         ("rv", 1, "above", "below/equal"), ("net", 0, "long", "short/flat")]:
            v = getattr(r, key)
            side = "unavailable" if pd.isna(v) else high if v > threshold else low
            sample = splits.loc[(splits.asset == r.asset) & (splits.feature == key)]
            day = r.usd21_asof if key == "usd21" else r.released if key == "net" else r.pre
            row = dict(asset=r.asset, window="W1", span=r.span, sample="2005-25", state=key,
                       value=v, asof=day, bucket=side)
            for prefix, which in [("same", side), ("opposite", low if side == high else high)]:
                if side == "unavailable":
                    row[prefix + "_n"] = 0
                    continue
                item, = sample.loc[sample.bucket.eq(which)].to_dict("records")
                for field in ["scaled_n", "L_n", "H_n", "scaled_other_n", "gap_pp", "other_gap_pp",
                              "excess_pp", "median_pct"]:
                    row[prefix + "_" + ("n" if field == "scaled_n" else field)] = item[field]
            out.append(row)
    return pd.DataFrame(out)


def walk(ranking):
    src = read("touches")
    w = src[(src.window == "W2") & (src["sample"] == "2005-25") & (src.unit == "pct") & (src.barrier >= 1)]
    rows = []
    for r in ranking.head(3).itertuples():
        em = r.rv20 * sqrt(SESSIONS / 252)
        for k in w[w.asset == r.asset].itertuples():
            rows.append(dict(asset=r.asset, window=k.window, span=k.span, sample="2005-25", n=k.turn_n,
                             barrier_pct=k.barrier, L=k.turn_L, H=k.turn_H, L_pct=k.turn_L_pct, H_pct=k.turn_H_pct,
                             current_entry=PROPOSED.date(), current_exit=EXIT.date(), rv_asof=r.pre, rv_n=20,
                             annual_rv_pct=r.rv20, scheduled_sessions=SESSIONS, em_pct=em,
                             walk_per_side_pct=100 * erfc(k.barrier / (sqrt(2) * em))))
    return pd.DataFrame(rows)


def compute():
    z = read("tests").merge(read("targets"), on="asset", validate="1:1").sort_values("rank")
    rates = public_rates()
    cost = pd.DataFrame([carry(a, rates) for a in z.asset])
    z = pd.concat([z.reset_index(drop=True), cost], axis=1)
    z["region"] = ["G10" if p in G10 else "Asia" if p in ASIA else "cross" if p in CROSS else "index"
                   for p in z.asset]
    z["direction"] = np.where(z.asset.isin(CROSS), "base lower", "USD lower")
    z["historical_proxy"] = z.asset.isin(PROXY + ["DXY"])
    assert z.cost_pct.isna().equals(z.asset.eq("DXY"))
    near = read("nearest")
    assert (near.groupby("asset").size() == 5).all()
    for name in ["L", "H"]:
        z[f"nearest_{name}"] = z.asset.map((near[name] >= near.em - 1e-10).groupby(near.asset).sum())
    z["nearest_n"] = z.asset.map(near.groupby("asset").size())
    mapping = state_map(z)
    for k, part in mapping.groupby("state"):
        for f in ["bucket", "same_n", "same_scaled_other_n", "same_excess_pp"]:
            z[k + "_" + f] = z.asset.map(part.set_index("asset")[f])
    write(mapping, "state_map")
    write(walk(z), "walk")
    order = ["rank", "asset", "region", "direction", "window", "span", "sample", "n", "test_other_n",
             "floor_pp", "excess_pp", "early", "early_n", "late", "late_n", "L_end", "L_end_pct",
             "median_pct", "adverse_pct", "p", "q", "grade", "close_pp", "resid_pp", "resid_n",
             "cost_pct", "pre", "level", "clock", "ma200", "mean200", "usd21", "rv", "net"]
    write(z[order + [c for c in z if c not in order]], "ranking")


if __name__ == "__main__":
    compute()
