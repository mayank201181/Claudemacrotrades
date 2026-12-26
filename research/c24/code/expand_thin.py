"""Print dates behind already-reported small diagnostic cells, with no regrading.

The frozen scan already expands all primary and directional cells. Here we
expose the paired subsamples, the US-only arm and the common SPX clocks too.
The full-tenor coverage check has no event hypothesis and gets its own ledger.
"""
import numpy as np
import pandas as pd

from design import ROOT, TABLES, WORK, era, save, tagged
from implied import attach, read_iv
from luck import chance, matched


def expand():
    p = pd.read_pickle(WORK / "panel.pkl")
    prior = pd.read_csv(ROOT / "thin.csv", dtype=str, keep_default_na=False)
    extra = []
    special = {"paired_iv", "exclusive_us", "common_strip"}
    prior = prior[~prior.metric.isin(special)]

    def add(t, event, h, period, metric, base, source, index=""):
        assert 3 <= len(t) <= 9 and metric in special and np.isfinite(base)
        hit = t[f"hit{h}"]
        assert hit.notna().all()
        iid = chance(hit.to_numpy(), base)
        for _, row in t.iterrows():
            extra.append(dict(metric=metric, event=event, item=1 if metric == "exclusive_us" else 7,
                              horizon=h, denominator=21, index=index, market=row.market,
                              period=period, n=len(t), date=row.date, end=row[f"end{h}"],
                              signed_path_z=" / ".join(f"{row[f'zplus{j}']:+.3f}" for j in range(1,h+1)),
                              big=int(row[f"hit{h}"]), hits=int(hit.sum()), normal=base,
                              chance_two_sided_iid=iid, status="thin, descriptive only", normal_source=source))

    arms = pd.read_csv(TABLES / "own_vs_us.csv")
    for r in arms[arms.us_n.between(3, 9) & arms.market.ne("ALL")].itertuples():
        h = r.horizon
        a = p[(p.market == r.market) & era(p, r.period) & p[f"hit{h}"].notna()
              & p[f"own_vs_us_{h}"].notna()]
        us = a[a[f"own_vs_us_{h}"].eq(0)]
        assert len(us) == r.us_n and np.isclose(us[f"hit{h}"].mean(), r.us_raw)
        add(us, "us_event", h, r.period, "exclusive_us", a[f"hit{h}"].mean(),
            "eligible own-only or US-only")
    quotes = read_iv()
    iv_cases = pd.read_csv(TABLES / "matched_iv.csv")
    tenor = pd.read_csv(TABLES / "tenor_check.csv")
    clock = {}
    details = []
    for (m, name), group in quotes.groupby(["market", "index"]):
        if name == "VIX1D":
            continue
        b = p[p.market == m]
        curve = attach(b, m, name, group)
        if name in ["VIX1D_CASH", "VIX9D_CASH", "VIX_CASH"]:
            clock[name] = curve
        selected = iv_cases[iv_cases.market.eq(m) & iv_cases["index"].eq(name)
                            & iv_cases.paired.between(3, 9)]
        for r in selected.itertuples():
            h = r.horizon
            key = tagged(r.event, h)
            a = curve[curve[key].notna() & curve[f"hit{h}"].notna()]
            on = a[key].to_numpy() == 1
            groups = (((a.year - 2000)*5 + a.dow)*4 + a.match_bin)*4 + a.iv_match
            ref = matched(a[f"hit{h}"].to_numpy(), groups.to_numpy(), on)
            valid = np.isfinite(ref) & era(a[on], r.period)
            t = a[on][valid]
            assert len(t) == r.paired and np.isclose(t[f"hit{h}"].mean(), r.raised)
            assert np.isclose(ref[valid].mean(), r.controls)
            add(t, r.event, h, r.period, "paired_iv", ref[valid].mean(),
                "IV-matched unflagged days", name)

        # Full-tenor descriptive coverage, outside the 1/3/5 search.
        for r in tenor[tenor.market.eq(m) & tenor["index"].eq(name)
                       & tenor.n.between(3, 9)].itertuples():
            h = r.sessions
            sq = b.move.pow(2).rolling(h).mean().shift(-h)
            ok = (b["roll"].rolling(h).sum().shift(-h) == 0) & (
                b.available.shift(-h) <= pd.Timestamp("2026-12-24 22:00"))
            ok &= ~((b.year < 2019) & (b.year.shift(-h) >= 2019))
            ratio = sq.where(ok).reindex(curve.index) / curve.daily_bp.pow(2)
            ratio = ratio[era(curve, r.period)].dropna()
            assert len(ratio) == r.n and np.isclose(ratio.mean(), r.realised_variance_over_implied)
            for i, v in ratio.items():
                window = p.loc[i+1:i+h]
                assert window.market.eq(m).all()
                details.append(dict(market=m, index=name, period=r.period, n=r.n, sessions=h,
                                    date=p.at[i, "date"], end=p.at[i+h, "date"],
                                    realised_variance_over_implied=v,
                                    signed_path_z=" / ".join(f"{z:+.3f}" for z in window.actual_z),
                                    status="coverage check only, no event comparison or timing p"))
    a = clock["VIX1D_CASH"]
    a = a[a.net1.notna() & a.index.isin(clock["VIX9D_CASH"].index)
          & a.index.isin(clock["VIX_CASH"].index)]
    strip = pd.read_csv(TABLES / "spx_strip.csv")
    for r in strip[strip.n.between(3, 9)].itertuples():
        eligible = a[a[tagged(r.event, 1)].notna()]
        hit = eligible[eligible[tagged(r.event, 1)] == 1]
        assert len(hit) == r.n and np.isclose(hit.hit1.mean(), r.hit)
        add(hit, r.event, 1, "all", "common_strip", eligible.hit1.mean(),
            "common SPX strip dates", "VIX1D_CASH")
    tail = pd.DataFrame(extra).reindex(columns=prior.columns)
    for field in ["date", "end"]:
        tail[field] = tail[field].dt.strftime("%Y-%m-%d")
    save(pd.concat([prior, tail], ignore_index=True), "thin.csv", location=ROOT)
    save(pd.DataFrame(details), "tenor_thin.csv")
    print("Expanded diagnostic rows", tail.metric.value_counts().to_dict(), "tenor rows", len(details))


if __name__ == "__main__":
    expand()
