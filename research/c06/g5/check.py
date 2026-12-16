"""Run from the repository root. Inspect pinned public aggregates without production helpers."""
import base64
import gzip
import json
import math
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from scipy.special import ndtr, owens_t

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snapshot import get, REFS

TENORS = [5, 10, 21, 42, 63, 126, 252]
COHORTS = ["2Y", "1Y", "6M", "3M"]


def unpack(doc):
    rows = json.loads(gzip.decompress(base64.b64decode(doc["data"])))
    return [dict(zip(doc["columns"], r, strict=True)) for r in rows]


def score_contracts():
    result = {}
    for span in COHORTS:
        doc = get("hybrid", f"evolving/attention/{span}.json")
        rows = [r for r in doc["rows"] if "vol" not in {r["ac"], r["bc"]}]
        result[span] = dict(headlines=Counter(r["signal"] for r in rows),
                            matching_rows=Counter(k for r in rows for k in r["signals"]),
                            printed_curve_and_own_leg=[[r["a"],r["b"],r["tenor"]] for r in rows if
                                {r["a"],r["b"]} in ({"US5Y","US5Y30Y"},{"US30Y","US5Y30Y"},
                                    {"US2Y","US2Y10Y"},{"US10Y","US2Y10Y"},{"US2Y","US2Y30Y"},{"US30Y","US2Y30Y"})],
                            all_tenors=sorted({r["tenor"] for r in doc["rows"]}))
        for r in doc["rows"] + doc["related_rows"]:
            assert abs(r["dj"] - r["dleg"] - r["dex"]) < 2e-6
            assert abs(r["dex"] - (r["exr"] - r["exf"])) < 2e-6
            if "rho_flip" in r["signals"]:
                assert r["rf"] * r["rr"] <= 0 and abs(r["rr"]) >= .1999 and abs(r["drho"]) >= .2999
            if "correl_rise" in r["signals"]:
                assert r["exf"] <= 0 <= r["exr"] and r["dex"] >= .05
            if "correl_fall" in r["signals"]:
                assert r["exr"] <= 0 <= r["exf"] and r["dex"] <= -.05
    return result


def standalone():
    # Both anchor orders are needed. Selection is one contract per unordered pair and tenor.
    chart = unpack(get("hybrid", "evolving/charts/KOSPI__STI.json"))
    qualified = []
    for order, (a, b) in enumerate([("KOSPI", "STI"), ("STI", "KOSPI")]):
        for side, direction in ((1, "up"), (-1, "down")):
            s = get("hybrid", f"evolving/{a}_{direction}.json")
            ti = s["tenors"].index(63)
            cells = {s["cohorts"][r["si"]]: r for r in unpack(s)
                     if s["candidates"][r["ci"]] == b and r["ti"] == ti}
            f, r = cells["full"], cells["1Y"]
            if any(x["stale"] or (x["effJ"] or 0) < 8 for x in (f, r)):
                continue
            def joint(x):
                return x["j"] / x["n"]
            def excess(x):
                return (x["j"] * x["n"] - x["a"] * x["c"]) / x["n"] ** 2
            if max(joint(r), joint(f)) < .03:
                continue
            sample = [joint(x) for x in sorted(chart, key=lambda x: x["month"])
                      if (x["ord"], x["side"], x["ti"]) == (order, side, ti) and x["n"] >= 20]
            if len(sample) < 24:
                continue
            p = 50 * sum(int(y <= sample[-1]) + int(y < sample[-1]) for y in sample) / len(sample)
            if 2 < p < 98:
                continue
            dj, dx = joint(r) - joint(f), excess(r) - excess(f)
            def z(prefix, change):
                lo, hi = r[prefix+"lo"], r[prefix+"hi"]
                return 3.92 * abs(change) / (hi - lo) if lo is not None and hi > lo else 0
            depth = max(z("joint", dj), z("exc", dx))
            if depth < 1.96:
                continue
            joint_flag = (dj >= .2 and (r["jointlo"] or 0) > 0) or (dj <= -.2 and (r["jointhi"] or 0) < 0)
            flip = excess(r)*excess(f) < 0 and (
                (dx >= .05 and (r["exclo"] or 0) > 0) or (dx <= -.05 and (r["exchi"] or 0) < 0))
            rho = f["rho"] * r["rho"] < 0 and abs(r["rho"]) >= .2 and abs(f["rho"]-r["rho"]) >= .3
            qualified.append(dict(a=a, b=b, tenor=s["tenors"][ti], side=direction, p=round(p, 3),
                                  months=len(sample), max_z=round(depth, 3), other_flag=bool(joint_flag or flip or rho)))
    return qualified


def digital():
    """Owen's T identity for two Gaussian tails. Rebuild strikes, orientation and realised gaps."""
    data = get("hybrid", "implied.json")
    rows = data["eligible"] + [x for page in data["eligible_pages"] for x in get("hybrid", page)["rows"]]
    anchors = {}
    errors = []
    for r in rows:
        a, b, cross = r["a"], r["b"], r["cross"]
        assert set([a.replace("USD", ""), b.replace("USD", "")]) == {cross[:3], cross[3:]}
        assert min(r["n_a"], r["n_b"], r["n_cross"]) >= 3
        years = (date.fromisoformat(r["expiry"]) - date.fromisoformat(r["quote_date"])).days / 365
        assert years == r["t_years"] and r["age_days"] <= data["max_age_days"]
        va, vb, vc = r["iv_a"], r["iv_b"], r["iv_cross"]
        rho = (va*va+vb*vb-vc*vc)/(2*va*vb) * (1 if a[:3] == b[:3] or a[-3:] == b[-3:] else -1)
        assert abs(rho - r["rho"]) < 1e-12
        ca, cb = [1 if r[x+"dir"] == "up" else -1 for x in "ab"]
        corr = ca * cb * rho
        def cut(c, v, strike):
            return -c*(math.log1p(c*strike/100)+.5*v*v*years)/(v*math.sqrt(years))
        x, y = cut(ca, va, r["amove"]), cut(cb, vb, r["bmove"])
        scale = math.sqrt(1 - corr*corr)
        p = (ndtr(x)+ndtr(y))/2 - owens_t(x, (y/x-corr)/scale) - owens_t(y, (x/y-corr)/scale)
        if x*y < 0:
            p -= .5
        errors.append(abs(p-r["implied_joint"]))
        key = (a, r["adir"])
        if key not in anchors:
            d = get("hybrid", f"evolving/{a}_{key[1]}.json")
            anchors[key] = {(d["candidates"][z["ci"]], d["tenors"][z["ti"]], d["cohorts"][z["si"]].lower()):z
                            for z in unpack(d)}
        for horizon in ("full","2y","1y"):
            cell = anchors[key][b,r["tenor"],horizon]
            assert cb == cell["side"] and r["bmove"] == cell["move"]
            real = cell["j"]/cell["n"]
            assert abs(p-real-r["gap_"+horizon]) < 1e-9
    return dict(cells=len(rows), max_probability_error=float(max(errors)), priced_forward=sum(
        r.get("forward_joint") is not None for r in rows), fresh_triangles=data["coverage"]["fresh_triangles"],
        stale_triangles=data["coverage"]["stale_triangles"], by_tenor=Counter(r["tenor"] for r in rows))


def volatility(meta):
    n = Counter()
    for symbol in ("EURUSD","AUDUSD","US2Y","BRENT_FUT"):
        d=get("vol",f"assets/{symbol}.json")["tenors"]["21"]
        mark=d["iv_info"]
        n[symbol+"_21_"+d["hits"]["basis"]]+=1
        if mark.get("n"):
            n[symbol+"_21_spot_fallback"]+=mark["n"]-mark["n_forward"]
            n[symbol+"_21_forward_matched"]+=mark["n_forward"]
    for t in TENORS:
        d = get("vol", f"snap/{t}.json")
        for row in unpack(d):
            if row["mark"] != "completed":
                continue
            n["completed"] += 1
            vals = dict(zip(d["fields"], row["values"]))
            for i, ranks in enumerate(row["ranks"]):
                for j, p in enumerate(ranks):
                    if p is None:
                        continue
                    count = row["counts"][i][j]
                    assert 0 <= p <= 100 and count > 0
                    assert abs(p*count/50-round(p*count/50)) < .00001
                    n["midrank_grid"] += 1
            v = vals["iv"]
            if v is None:
                n["no_eligible_iv"] += 1
                assert vals["ratio"] is None and vals["iv_rv"] is None
                continue
            n["iv"] += 1
            if row["iv_n"]:
                assert row["iv_n"] >= 3
                assert row["iv_date"] == meta[row["symbol"]]["dtcc_last_print"][str(t)]
                age = (date.fromisoformat(d["as_of"])-date.fromisoformat(row["iv_date"])).days
                assert 0 <= age <= 7
                n["dtcc"] += 1
            if vals["iv_rv"] is not None:
                assert math.isclose(v/vals["rv"], vals["iv_rv"], abs_tol=1e-6)
                n["iv_over_rv"] += 1
            if vals["ratio"] is not None:
                assert math.isclose(v*math.sqrt(2*t/(math.pi*252))/vals["range"], vals["ratio"], abs_tol=1e-6)
                n["ratio"] += 1
    for group in ("short","gamma","vega"):
        d = get("vol", f"term/{group}.json")
        for r in unpack(d):
            levels = dict(zip(d["tenors"], r["levels"]))
            for short, long, metric, slope, day, _ in r["slopes"]:
                if slope is None:
                    continue
                j = int(metric == "rv")
                s, l = levels[short], levels[long]
                if s[j+3] == l[j+3] == day:
                    assert abs(s[j]-l[j]-slope) < 2e-8
                    n["matched_"+metric+"_slopes"] += 1
                else:
                    assert day <= min(s[j+3], l[j+3])
                    n["prior_common_"+metric+"_slopes"] += 1
    return n


def range_dates(meta):
    paths = [f"ranks/{t}_{s}.json" for t in TENORS for s in COHORTS[:4 if t <= 21 else 2]]
    def rows(name):
        return unpack(get("vol", name))
    def gap(r):
        return r.get("metric", "range") not in {"terminal_abs", "terminal_hit"} and r["end"] > meta[r["symbol"]]["range_last"]
    with ThreadPoolExecutor(3) as pool:
        published = [r for table in pool.map(rows, paths) for r in table]
    wrong = Counter(r["symbol"] for r in published if gap(r))
    brief = get("vol", "brief.json")
    return dict(files=len(paths), rows=len(published), wrong_end=wrong,
                dates={s:[meta[s]["last_date"],meta[s]["range_last"]] for s in wrong},
                brief=[r["symbol"] for k in ["travelling_more","travelling_less"] for r in brief[k] if gap(r)])


def main():
    data = {b:get(b, b+".json") for b in ("hybrid","vol")}
    meta = {b:{r["symbol"]:r for r in d["universe"]} for b,d in data.items()}
    h,v = meta["hybrid"],meta["vol"]
    shared = sorted(s for s in set(h)&set(v) if h[s].get("fx_history") == "ny17-v1")
    diff = [s for s in shared if h[s]["last_date"] != v[s]["last_date"] or h[s]["fx_coverage"] != v[s]["fx_coverage"]]
    other = {s:[h[s]["last_date"],v[s]["last_date"],h[s]["provider"],v[s]["provider"]]
             for s in sorted(set(h)&set(v)-set(shared))
             if h[s]["last_date"] != v[s]["last_date"] or s in ("XAUUSD","XAGUSD","COPPER")}
    corr = get("hybrid","evolving/corr_shift.json")
    n_rounded = 0
    for row in corr["all"]:
        assert (row["n20"],row["n250"]) == (20,250)
        assert abs(row["delta"]-(row["r20"]-row["r250"]))<.00011
        z = (math.atanh(row["r20"])-math.atanh(row["r250"]))/math.sqrt(1/17+1/247)
        same = (math.erfc(abs(z)/math.sqrt(2))<.05) == row["sig"]
        n_rounded += same
    stale = {b:{r["id"]:r["last"] for r in get(b,"freshness.json")["series"] if r["status"]=="stale"} for b in data}
    result = dict(cuts={b:[d["as_of"], REFS[b]] for b,d in data.items()}, stale=stale,
                  shared_ny_fx=len(shared), fx_coverage_differences=diff, other_cuts=other,
                  correlation_shift=dict(eligible_pairs=corr["pairs"],unrelated_nominal_significant=corr["significant"],
                                         top50_correct_flags_from_rounded_rhos=n_rounded),
                  attention=score_contracts(), standalone=standalone(), dual_digital=digital(),
                  vol=volatility(v), evolving=range_dates(v))
    saved = json.dumps(result, indent=2, sort_keys=True)+"\n"
    (HERE/"checks.json").write_text(saved)
    print(saved)


if __name__=="__main__":
    main()
