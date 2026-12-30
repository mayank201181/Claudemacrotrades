"""Compare the independently computed raw-file audit with the published tables.

This is a reconciliation step only. It reads the frozen study's exports and the
blind analyst's final cells. Neither analysis imports the other's implementation.
"""
import numpy as np
import pandas as pd

from design import ROOT, TABLES, save


def compare():
    blinded = pd.read_csv(TABLES / "blind.csv")
    base = pd.read_csv(TABLES / "base.csv").set_index(["market", "horizon", "period"])
    tests = pd.read_csv(ROOT / "tests.csv").fillna({"index": ""}).set_index(
        ["market", "event", "metric", "horizon", "denominator", "index"], verify_integrity=True)
    price = pd.read_csv(TABLES / "implied.csv").set_index(
        ["market", "index", "horizon", "event", "period"], verify_integrity=True)
    result = []
    for r in blinded.itertuples():
        era = {"all": "all", "through_2018": "early", "2019_2026": "late"}[r.period]
        pre = "" if era == "all" else era + "_"
        h = r.horizon
        sig = r.test.removeprefix("vix1d_cash").lstrip("_") or "all"
        sig = {"us_news": "us_event", "rv_low_1y": "rv_low", "last_big_1": "big1"}.get(sig, sig)
        audit = dict(market=r.market, test=r.test, sample=r.sample, denominator=r.scale_sessions,
                     horizon=h, period=era, blind_n=r.n)
        n = hits = p = None
        if sig == "unconditional":
            rec = base.loc[(r.market, h, era)]
            n, hits, p = rec.cases, rec.hits, rec.normal
        elif r.test.startswith("vix1d_cash"):
            if r.sample == "eligible":
                # For option flags the first run published the eligible net
                # and n, but only the exposed component averages.
                rec = tests.loc[(r.market, sig, "net_gap", h, r.scale_sessions, "VIX1D_CASH")]
                n = rec[pre+"n_base"]
                audit["long_net_diff_bp"] = rec[pre+"normal"] - r.long_net_bp
            else:
                rec = price.loc[(r.market, "VIX1D_CASH", h, sig, era)]
                n, p = rec.n, rec.normalised_hit
                hits = round(p * n)
                audit.update(realised_diff_bp=rec.avg_abs_bp-r.realized_abs_bp,
                             premium_diff_bp=rec.implied_abs_bp-r.premium_bp,
                             cost_diff_bp=rec.total_cost_bp-r.cost_bp,
                             long_net_diff_bp=rec.mean_net_bp-r.long_net_bp,
                             short_net_diff_bp=rec.mean_short_bp-r.short_net_bp)
        else:
            rec = tests.loc[(r.market, sig, "odds", h, r.scale_sessions, "")]
            if r.sample == "eligible":
                n, p = rec[pre+"n_base"], rec[pre+"normal"]
                hits = round(p*n)
            else:
                n, p, hits = rec[pre+"n"], rec[pre+"raised"], rec[pre+"raw_sum"]
        audit["n_diff"] = n-r.n
        if p is not None:
            audit.update(hits_diff=hits-r.hits, probability_diff=p-r.probability)
        result.append(audit)
    out = pd.DataFrame(result)
    save(out, "blind_differences.csv")
    print("Blind cells", len(out))
    print(out.filter(like="diff").abs().max().to_string())
    errors = ((out.n_diff != 0) | (out.hits_diff.abs() > 0) | (out.probability_diff.abs() > 1e-8)
              | (out.filter(like="_diff_bp").abs().max(axis=1) > 1e-5))
    print("Differences beyond publication rounding", int(errors.sum()))
    if errors.any():
        print(out.loc[errors].head(10).to_string(index=False))
        raise AssertionError("Review and report the differences")


if __name__ == "__main__":
    compare()
