"""Read-only comparisons *after* both scores are sealed. Never import these in run.py."""
from io import BytesIO
import json

import numpy as np
import pandas as pd

from experiment import crosses, day
from panel import vendor
from run import save
from sources import END, ROOT, archive, get, sha

BASE = "https://raw.githubusercontent.com/"
ETF = BASE + "ETFMD/d-capitalism/b5b09fed262f6b356a1e6be73d07dbfb5877f1cb/data/"
DIVE = (BASE + "thekimk/DIVE-Research/6e065afbb7055c14e9462cb1816df462795089c4/"
        "Brand/EUNJI_JO/KAU_Prediction/data/raw/")
WGBI = (BASE + "fullsack73/wgbi-external-debt-illusion/d91eb3e8318d4cf74fb6c6ff087852ae1d53a34e/"
        "data/raw/ecos_usdkrw_daily.csv")
WHITE_CAT = BASE + "Raphathewhitecat/Market-Dashboard-White-Cat-/"
MIRRORS = {
    "etf_fx": ETF + "etfbt/r/F_USDKRW.json",
    "etf_eq": ETF + "crash/kospi.json",
    "dive_fx": DIVE + "ecos_usd.csv",
    "dive_eq": DIVE + "krx_indices.csv",
    "wgbi_fx": WGBI,
    "white_14": WHITE_CAT + "5073578c2b8b78dfa1ffdff83098e9f6b81c556d/data/latest.json",
    "white_15": WHITE_CAT + "38c43296e596528c8b84c6dee751b034c380e03e/data/latest.json",
}


def download():
    if not (ROOT / "scores.json").exists():
        raise RuntimeError("Refuse to use D02 before scoring")
    for key, url in MIRRORS.items():
        if get(key, url) is None:
            raise RuntimeError(f"Source unavailable: {key}")


def read_mirrors():
    def payload(key):
        return get(key, MIRRORS[key])

    def series(key, field):
        df = pd.read_csv(BytesIO(payload(key)), dtype={"date": str})
        return pd.Series(df[field].to_numpy(), index=pd.to_datetime(df.date))

    f, e = (json.loads(payload(key)) for key in ("etf_fx", "etf_eq"))
    assert f["k"] == "F:USDKRW"
    fx = pd.Series(f["c"], index=pd.to_datetime(np.cumsum([f["d0"], *f["dd"]]), unit="D"))
    eq = pd.Series(e["v"], index=pd.Timestamp(e["s"]) + pd.to_timedelta(np.cumsum(e["d"]), unit="D"))
    assert day(fx.index[-1]) == "2026-12-11" and day(eq.index[-1]) == END
    white_fx, white_ks = {}, {}
    prev = fx.iloc[-1]
    for date in ["2026-12-14", "2026-12-15"]:
        report = json.loads(payload("white_" + date[-2:]))
        assert pd.Timestamp(report["asOf"]) == pd.Timestamp(date) + pd.Timedelta(days=1)
        row, = [r for g in report["groups"] for r in g["r"] if r[0] == "원/달러"]
        level = float(row[1].replace(",", ""))
        assert np.isclose(level - prev, int(row[2]) * float(row[3]))
        prev = level
        white_fx[pd.Timestamp(date)] = level
        chart, = [c for c in report["charts"] if c["n"] == "KOSPI"]
        white_ks[pd.Timestamp(date)] = float(chart["s"][-1])
    return dict(etf_fx=fx, etf_eq=eq, white_fx=pd.Series(white_fx), white_eq=pd.Series(white_ks),
                dive_fx=series("dive_fx", "USD"), dive_eq=series("dive_eq", "KOSPI"),
                wgbi_fx=series("wgbi_fx", "usdkrw"))


def level_check(study, check, dp, detailed=True):
    """Compare at display precision only. The study used unrounded source values."""
    assert study.index.is_unique and check.index.is_unique
    pairs = pd.concat([study, check], axis=1, keys=["study", "other"]).dropna()
    delta = (pairs.study.round(dp) - pairs.other.round(dp)).round(6)
    diff = delta[delta != 0]
    return dict(first=day(delta.index.min()), last=day(delta.index.max()), common=len(delta),
                mismatches=len(diff), max_abs=float(delta.abs().max()),
                median_abs=float(delta.abs().median()),
                gaps={day(i): v for i, v in diff.items()} if detailed else None)


def triggers(s, fx, eq, since):
    """Contemporaneous primary filters only. No outcomes or cooldown on comparator feeds."""
    f, k = fx.reindex(s.index), eq.reindex(s.index)
    valid = f.notna() & k.notna()
    shared = (s.index >= since) & valid & valid.shift(1, fill_value=False)
    other = shared & crosses(f, 15, True) & crosses(k, 20, False)
    same_clock = shared & crosses(s.fx, 15, True) & crosses(s.kospi, 20, False)
    kept_clock = shared & s.raw_15_20
    return dict(common_days=int(shared.sum()), mirror=int(other.sum()), raw_study=int(kept_clock.sum()),
                price_trigger_disagreements=[day(x) for x in s.index[other ^ same_clock]],
                only_mirror=[day(x) for x in s.index[other & ~kept_clock]],
                only_study=[day(x) for x in s.index[kept_clock & ~other]])


def check():
    locked = (ROOT / "scores.json").read_bytes()
    download()
    z = read_mirrors()
    f = pd.concat([pd.read_csv(ROOT / (k + ".csv"), parse_dates=["date"], index_col="date",
                               float_precision="round_trip")
                   for k in ["development", "holdout"]])
    levels = {}
    for name, data in z.items():
        fx = name.endswith("_fx")
        levels[name] = level_check(f.fx if fx else f.kospi, data, 1 if fx else 2)
    d02_fx = pd.concat([z["etf_fx"], z["white_fx"]])
    d02_eq = z["etf_eq"]
    checks = dict(d02=triggers(f, d02_fx, d02_eq, "2008-01-01"),
                  dive=triggers(f, z["dive_fx"], z["dive_eq"], "2003-01-01"),
                  wgbi_fx_study_eq=triggers(f, z["wgbi_fx"], f.kospi, "2003-01-01"))
    # Same underlying official history. These are clock checks, not independent observations.
    bok = pd.Series(archive("bok")["rates"])
    bok.index = pd.to_datetime(bok.index)
    extra = archive("bok_late")["usdkrw_d"]
    assert extra["meta"]["stat"] == "731Y003" and extra["meta"]["items"] == ["0000003"]
    alt = pd.Series(dict(extra["obs"]))
    alt.index = pd.to_datetime(alt.index)
    idx = pd.Series(dict(archive("kospi")["series"]))
    idx.index = pd.to_datetime(idx.index)
    yfx = vendor("y_fx_1d")
    other = dict(bok_alternate=level_check(bok.reindex(f.index), alt, 1),
                 ecoseq=level_check(f.kospi, idx, 2),
                 yahoo_fx_label=level_check(bok.reindex(f.index), yfx, 1, detailed=False),
                 official_vs_d02_fx=level_check(bok.reindex(f.index), d02_fx, 1))
    # Document what was available on the date of the incomplete signal.
    last = f.loc[END]
    checkpoint = dict(date=END, fx=last.fx, kospi=last.kospi, usdkrw_1d_pct=last.rx,
                      kospi_1d_pct=last.rk, rv20_pct=last.rv20 * 100, decile=int(last.decile),
                      upper=round(last.fx * 1.014, 6), lower=round(last.fx * .986, 6))
    assert (ROOT / "scores.json").read_bytes() == locked
    result = dict(levels=levels, triggers=checks, other=other, cutoff=checkpoint,
                  sealed_scores_sha256=sha(locked))
    print("Comparator receipt", save("crosscheck.json", result))


if __name__ == "__main__":
    check()
