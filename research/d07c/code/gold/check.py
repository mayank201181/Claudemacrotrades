"""Offline independent checks on the published D07c gold files. No research code imports."""
from datetime import date
from hashlib import sha256
from itertools import combinations
from math import comb, isclose, isnan, log, sqrt
from pathlib import Path
from statistics import NormalDist, fmean, median, stdev

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import t as student

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "gold"


def read(name):
    return pd.read_csv(OUT / name, float_precision="round_trip")


def same(a, b):
    assert isclose(a, b, rel_tol=2.e-9, abs_tol=1.e-9) or (isnan(a) and isnan(b)), (a, b)


def close(a, b):
    np.testing.assert_allclose(a, b, atol=1.e-9, rtol=2.e-9, equal_nan=True)


def verify_inputs():
    for fname, pin in [
        ("definitions.md", "b6672fcad83aebd16b143b13898cedf0f615f4107d12bdc0c5de317d41370334"),
        ("long_survey.md", "c98b7d9edf02a55299bac88f1b02046b8cd774c6345fed7979c757aa936afa89"),
    ]:
        assert sha256((OUT / fname).read_bytes()).hexdigest() == pin
    receipts = read("sources.csv")
    assert receipts.file.is_unique and receipts.sha256.str.fullmatch("[0-9a-f]{64}").all()
    assert pd.to_datetime(receipts.fetched_utc, utc=True).dt.date.eq(date(2026, 12, 21)).all()
    assert receipts.url.str.match(r"^https://(query1\.finance\.yahoo\.com|raw\.githubusercontent\.com|cdn\.cboe\.com)/").all()
    assert set(receipts.loc[receipts.status != 200, "file"]) == {"gvz.csv"}
    for f in ["gold.png", "gold_paths.png", "gold_search.png"]:
        with Image.open(ROOT / "charts" / f) as picture:
            assert picture.width > 1300 and picture.height > 850
            picture.verify()


def survey_checks(other):
    h = read("survey.csv.gz")
    assert h.year.tolist() == list(range(1969, 2026))
    assert ((h.base < h.end) & (h.end < h.entry)).all()
    close(h.nominal_bp63, 100 * (h.nominal_end - h.nominal_start))
    for tag in ["start", "end"]:
        cutoff = h.base if tag == "start" else h.end
        q = 2 if tag == "start" else 3
        assert h[f"pg_{tag}_edition"].eq(h.year.astype(str) + "Q" + str(q)).all()
        close(h[f"pg_{tag}_pct"], 100 * (h[f"pg_{tag}_to"] / h[f"pg_{tag}_from"] - 1))
        ready = pd.to_datetime(h[f"pg_{tag}_usable"])
        assert ready.le(pd.to_datetime(cutoff)).all()
        quarter = pd.PeriodIndex(h[f"pg_{tag}_edition"], freq="Q")
        lag = ready - quarter.to_timestamp(how="end").normalize()
        assert lag.dt.days.ge(63).all()
        releases = pd.to_datetime(h[f"pg_{tag}_released"])
        assert (releases.isna() | (releases <= ready)).all()
        cpi = h[h.year >= 1992]
        assert cpi[f"cpi10_{tag}_released"].le(cutoff.loc[cpi.index]).all()
        assert cpi[f"cpi10_{tag}_edition"].eq(cpi.year.astype(str) + "Q" + str(q+1)).all()
    for indicator in ["pg", "cpi10"]:
        diff = h[f"{indicator}_end_pct"] - h[f"{indicator}_start_pct"]
        close(h[f"{indicator}_bp63"], np.round(h.nominal_bp63 - 100 * diff, 7))
        common = h[h.year >= 1999]
        assert (common[f"{indicator}_agree"] == ((common[f"{indicator}_bp63"] > 0)
                                                == (common.tips_bp63 > 0))).all()
    close(h.pm_net_pct, 100 * (h.pm_exit - h.pm_entry - .2414) / h.pm_entry)
    close(h.april_net_pct, 100 * (h.april_exit - h.april_entry - .2414) / h.april_entry)
    for name, start, ending, signal in [("early", 1969, 1974, "pg"), ("pgdp", 1975, 1999, "pg"),
                                        ("cpi10", 1992, 1999, "cpi10")]:
        sample = h[h.year.between(start, ending)].set_index("year")
        series = sample.pm_net_pct
        up = sample[f"{signal}_bp63"] > 0
        for suffix, selected in [("up", series[up]), ("other", series[~up]), ("all", series)]:
            other[f"gold_pre_{name}_{suffix}"] = selected
        if name == "pgdp":
            other["gold_pre_pgdp_april"] = sample.april_net_pct[up].dropna()
    other["gold_pre_fitted1999"] = h[(h.year == 1999) & (h.tips_bp63 > 0)].set_index("year").pm_net_pct

    sup = read("long_surveys.csv").set_index("year")
    assert sup.index.tolist() == list(range(1979, 2026))
    close(sup.pm_net_pct, h.set_index("year").pm_net_pct.loc[sup.index])
    mi = sup[sup.mi_status == "available"]
    assert (mi.mi_start < mi.mi_end).all()
    assert (sup.mi_start_age.between(31, 120) & sup.mi_end_age.between(31, 120)
            & (sup.mi_start != sup.mi_end)).equals(sup.mi_status == "available")
    for tag, cutoff in [("start", "base"), ("end", "end")]:
        lag = pd.to_datetime(mi[cutoff]) - pd.to_datetime(mi[f"mi_{tag}"])
        assert lag.dt.days.eq(mi[f"mi_{tag}_age"]).all()
    close(mi.mi_bp63, np.round(mi.nominal_bp63 - 100 * (mi.mi_end_pct - mi.mi_start_pct), 7))
    bc = sup[sup.bc_bp63.notna()]
    assert (bc.bc_start_usable <= bc.base).all() and (bc.bc_end_usable <= bc.end).all()
    close(bc.bc_bp63, np.round(bc.nominal_bp63 - 100 * (bc.bc_end_pct - bc.bc_start_pct), 7))
    for name, data, key in [("mi", mi.loc[:1999], "mi_bp63"), ("bc_gnp", bc[bc.bc_status == "GNP"], "bc_bp63"),
                            ("bc_cpi", bc[bc.bc_status == "CPI"], "bc_bp63")]:
        s = data.pm_net_pct
        for suffix, vals in [("up", s[data[key] > 0]), ("other", s[data[key] <= 0]), ("all", s)]:
            other[f"gold_pre_{name}_{suffix}"] = vals
    return h


def black(k, volatility, days):
    # Put-call parity from a cumulative normal calculated with stdlib.
    nd = NormalDist()
    width = .01 * volatility * sqrt(days / 365)
    d2 = -log(k) / width - .5 * width
    put = k * nd.cdf(-d2) - nd.cdf(-d2-width)
    return 100 * (put + 1 - k)


def option_checks(other, ages, peers):
    opts = read("options.csv")
    for d in opts.itertuples():
        assert d.vol_date < d.entry and d.days == (date.fromisoformat(d.exit)-date.fromisoformat(d.entry)).days
        assert (d.vol_source == "GVZ") == (d.year >= 2008)
        same(d.fee_pct, .05)
        mark = black(1, d.vol_pct, d.days) - black(1.04, d.vol_pct, d.days)
        same(d.model_pct, mark)
        same(d.debit_pct, mark + .05)
        expected = ages.at[d.year, "gross"] if d.asset == "Gold" else peers.at[("XAUUSD", d.year), "gross_pct"]
        same(d.move_pct, expected)
        value = max(expected, 0) - max(expected - 4, 0)
        same(d.intrinsic_pct, value)
        same(d.pnl_pct, value - d.debit_pct)
        same(d.net_r, value / d.debit_pct - 1)
        assert d.up == ages.at[d.year, "up"] and d.within_limit == (d.debit_pct <= 4/3)
    for name, data in opts.groupby("asset"):
        annual = data.set_index("year")
        other[f"gold_{name}_call_up"] = annual[annual.up].pnl_pct
        other[f"gold_{name}_call_all"] = annual.pnl_pct
    cur = read("current.csv").iloc[0]
    assert cur.pre == cur.vol_date == cur.same_real_date == "2026-12-18"
    assert cur.entry == "2026-12-21" and cur.expiry == "2027-01-29"
    assert cur.late_report <= cur.late_released <= cur.pre
    for lag in (21, 63):
        same((cur.same_real_pct - cur[f"same_real{lag}_base"]) * 100, cur[f"same_real{lag}_bp"])
    for lo, hi, target in [(cur.vol_pct, cur.vol_pct, cur.debit_pct),
                           (cur.flat_target_vol, cur.flat_target_vol, 4/3),
                           (cur.vol_pct, cur.upper_target_vol, 4/3)]:
        same(black(1, lo, cur.days) - black(1.04, hi, cur.days) + .05, target)
    same(cur.max_r, (4 - cur.debit_pct) / cur.debit_pct)
    same(cur.debit_above_limit_bp, 100 * (cur.debit_pct - 4/3))


def transfer_checks(other, paths):
    f = read("fixed_contract.csv").dropna(subset=["contract"])
    f.index = pd.to_datetime(f.entry).dt.year
    assert (f.contract == (f.index + 1) * 10000 + 400).all()
    close(f.fixed_gross, (f.final / f.initial - 1) * 100)
    close(f.fixed_cost, 24.14 / f.initial)
    other["gold_up63_april"] = (f.fixed_gross - f.fixed_cost)[f.bp63 > 0]
    x = read("transfers.csv.gz")
    assert x.groupby(["asset", "year"]).size().eq(1).all()
    for row in x.itertuples():
        expected = paths.loc[row.year]
        assert (row.entry, row.exit, row.up) == (expected.entry, expected.exit, expected.up)
        if row.underlying == "SI":
            asset_cost = 400 * (.004 + 1.27 / 1000) / row.start
        elif row.underlying == "PHLX":
            asset_cost = .1
        else:
            asset_cost = (48.28 if row.underlying == "Gold" else 24.14) / row.start
        same(asset_cost, row.asset_cost_pct)
        pip = {"USD": 0, "EUR": .0001, "AUD": .0001, "JPY": .01}[row.currency]
        same(row.fx_cost_pct, 100 * 1.2 * pip / row.fx_entry)
        first, last = row.start, row.end
        if row.currency == "JPY":
            first *= row.fx_entry
            last *= row.fx_exit
        else:
            first /= row.fx_entry
            last /= row.fx_exit
        gross = 100 * ((last - first) / first)
        same(gross, row.gross_pct)
        same(gross - asset_cost - row.fx_cost_pct, row.net_pct)
    for asset, series in x.groupby("asset"):
        y = series.set_index("year")
        assert y.index.tolist() == list(range(2006 if asset.startswith("XAUUSD") else 2000, 2026))
        other[f"gold_{asset}_all"] = y.net_pct
        other[f"gold_{asset}_up"] = y[y.up].net_pct
    return x.set_index(["asset", "year"])


def path_checks():
    paths = read("paths.csv").set_index("year")
    assert paths.index.tolist() == list(range(2000, 2026))
    ledgers = read("path_marks.csv.gz")
    for year, d in ledgers.groupby("year"):
        row = paths.loc[year]
        arr = d.gross_pct.tolist()
        dates = d.date.tolist()
        k = arr.index(min(arr))
        assert row.entry == dates[0] and row.exit == dates[-1] and len(arr)-1 == row.sessions
        assert row.up == (row.bp63 > 0) and row.dipped == (min(arr) < 0)
        assert row.trough == dates[k] and row.to_trough == k
        same(row.mae, arr[k])
        same(row.net, arr[-1] - row.cost)
        expected = min((100+v)/(100+max(arr[:i+1]))-1 for i, v in enumerate(arr))
        same(row.drawdown, 100 * expected)
        step = [100 * (b-a)/(100+a) for a, b in zip(arr, arr[1:])]
        same(row.worst_day, min(step))
        assert row.worst_day_date == dates[step.index(min(step)) + 1]
        above = [i for i, v in enumerate(arr) if i > k and v >= 0 and row.dipped]
        assert row.recovered == bool(above) and row.censored == (row.dipped and not above)
        if above:
            assert row.to_recover == above[0] - k and row.recovery == dates[above[0]]
        else:
            assert pd.isna(row.to_recover) and pd.isna(row.recovery)
        count = longest = 0
        for val in arr:
            count = count + 1 if val < 0 else 0
            longest = max(count, longest)
        assert longest == row.longest_underwater
    for summary in read("risk.csv").itertuples():
        part = paths if summary.period == "all" else paths[paths.period == summary.period]
        part = part if summary.rule == "all" else part[part.up == (summary.rule == "up")]
        assert len(part) == summary.n and part.dipped.sum() == summary.dips
        assert part.recovered.sum() == summary.recovered and part.censored.sum() == summary.censored
        same(part.drawdown.min(), summary.worst_dd)
        same(part.to_recover.dropna().median(), summary.median_recovery)
        close(np.percentile(part.mae, [0, 10, 25, 50, 75]), [summary.mae_worst, summary.mae_q10,
                                                          summary.mae_q25, summary.mae_median, summary.mae_q75])
    return paths


def count_tail(a, k, cutoff):
    # Independent enumeration via recursive pruning for the largest year-label spaces.
    x = sorted(a)

    def above(count, choose, goal):
        if choose == 0:
            return int(goal <= 1.e-9)
        if sum(x[count-choose:count]) < goal - 1.e-9:
            return 0
        if sum(x[:choose]) >= goal - 1.e-9:
            return comb(count, choose)
        return above(count-1, choose, goal) + above(count-1, choose-1, goal-x[count-1])
    return above(len(x), k, cutoff)


def null_checks(paths, survey):
    observed = read("primary.csv").set_index("sample").loc["holdout"]
    held = paths[paths.up & (paths.period == "holdout")]
    assert held.shape[0] == observed.n == 5
    same(held.net.mean(), observed["mean"])
    same(observed.matched_p, (1001-observed.matched_below) / 1001)
    same(observed.shuffle_p, (1001-observed.shuffle_below) / 1001)
    for test in read("filter.csv").itertuples():
        if test.proxy == "TIPS":
            d = paths.loc[test.first:test.last]
            values = d.net.to_numpy()
            labels = d.up.to_numpy()
        else:
            d = survey[survey.year.between(test.first, test.last)]
            values = d.pm_net_pct.to_numpy()
            labels = d["pg_bp63" if test.proxy == "PGDP" else "cpi10_bp63"].to_numpy() > 0
        k = int(labels.sum())
        assert (test.signals, test.n, test.total_count) == (k, len(d), comb(len(d), k))
        same(test.up, fmean(values[labels]))
        same(test.non_up, fmean(values[~labels]))
        same(test.calendar, fmean(values))
        same(test.lift, fmean(values[labels]) - fmean(values))
        same(test.net_per_year_cash_zero, sum(values[labels]) / len(d))
        assert test.at_least == count_tail(values, k, sum(values[labels]))
        same(test.label_p, test.at_least / test.total_count)
        rotations = [np.mean(np.roll(values, j)[labels]) for j in range(len(labels))]
        same(test.rotation_p, sum(v >= test.up - 1.e-9 for v in rotations) / len(labels))
    exact = read("matched_exact.csv").iloc[0]
    ctrl = read("matched_cells.csv.gz")
    assert not set(ctrl.entry) & set(paths.entry)
    assert set(ctrl.entry.str[5:7]) == {"12"} and (ctrl.entry >= "2017-01-01").all()
    close(ctrl.net, ctrl.gross - ctrl.cost)
    assert pd.to_datetime(ctrl.entry).dt.weekday.eq(ctrl.weekday).all()
    assert exact.dates == ctrl.entry.nunique()
    assert exact.dates_overlapping_holdout == ctrl.loc[ctrl.overlap, "entry"].nunique()
    assert all(v.overlap == any(v.entry <= w.exit and v.exit >= w.entry for w in held.itertuples())
               for v in ctrl.itertuples())
    total, expected = np.zeros(1), 0.
    for (stratum, dow), cell in ctrl.groupby(["stratum", "weekday"]):
        k = sum(str(w.sessions) + "d" == stratum and date.fromisoformat(w.entry).weekday() == dow
                for w in held.itertuples())
        assert k == cell.needed.iat[0] and k >= 1
        choices = np.array([fmean(t) * k for t in combinations(cell.net, k)])
        # Enumerate all 24 million matched combinations in slices.
        expected += choices.mean()
        if k == 1:
            total = (total[:, None] + choices).ravel()
        else:
            assert k == 2
            last = choices
    above = sum(np.count_nonzero(total + x >= held.net.sum()-1.e-9) for x in last)
    assert exact.at_least == above and exact.combinations == len(last)*len(total)
    same(exact.exact_p, above / exact.combinations)
    same(exact.exact_null_mean_pct, expected / len(held))


def check_sample(rec, values, suffix):
    n = len(values)
    assert rec["n" + suffix] == n and rec["hits" + suffix] == sum(v > 0 for v in values)
    if not n:
        assert isnan(rec["mean" + suffix])
        return
    same(rec["mean" + suffix], fmean(values))
    same(rec["median" + suffix], median(values))
    same(rec["worst" + suffix], min(values))
    if n >= 2:
        same(rec["drop_best" + suffix], fmean(sorted(values)[:-1]))
        if max(values) > min(values):
            same(rec["t" + suffix], fmean(values) * sqrt(n) / stdev(values))


def registry(other, paths):
    variants = read("variants.csv.gz")
    windows = read("windows.csv.gz")
    assert len(variants) == 6238 and variants.variant.is_unique
    assert variants.primary.sum() == 1 and variants[variants.primary].variant.iat[0] == "gold_up63"
    assert variants.neighbor.sum() == 80
    assert len(windows) == 910 and len(windows.drop_duplicates(["entry", "exit"])) == 910
    assert (windows.entry > windows.rate_date).all() and (windows.exit > windows.entry).all()
    close(windows.cost, 48.28/windows.initial)
    close(windows.net, 100*(windows.final - windows.initial - .4828)/windows.initial)
    for n in [21, 42, 53, 63, 73, 84, 126]:
        assert (windows["base"+str(n)] < windows.rate_date).all()
        close(windows["bp"+str(n)], np.round(100*(windows.rate-windows["yield"+str(n)]), 7))
    blocks = {k: v.to_dict("list") for k, v in windows.groupby(["shift", "horizon"])}
    ref = blocks[0, "jan_end"]
    assert ref["entry"] == paths.entry.tolist() and ref["exit"] == paths.exit.tolist()
    close(paths.net, ref["net"])
    assert len(blocks) == 35
    core = variants[variants.family == "grid"]
    assert core[["shift", "horizon", "lag", "cutoff", "screen"]].drop_duplicates().shape[0] == 6125
    for rec in variants.to_dict("records"):
        key = rec["variant"]
        if rec["family"] in ("grid", "seasonal"):
            block = blocks[rec["shift"], rec["horizon"]]
            yearly = {}
            for i, year in enumerate(block["year"]):
                if rec["comparison"] == "le":
                    accept = block["bp63"][i] <= 0
                elif rec["comparison"] == "gt":
                    condition = block["bp"+str(int(rec["lag"]))][i] > rec["cutoff"]
                    z, w = block["z21"][i], block["w5"][i]
                    screen = {"none": True, "z_high": z>1, "z_other": z<=1,
                              "w_up": w>0, "w_other": w<=0}[rec["screen"]]
                    accept = condition and screen
                else:
                    assert rec["comparison"] == "all"
                    accept = True
                if accept:
                    yearly[year] = block["net"][i]
            assert rec["neighbor"] == (abs(rec["shift"]) <= 1 and rec["horizon"] in
                ("jan_end", "jan_end_m3", "jan_end_p3") and rec["lag"] in (53, 63, 73)
                and abs(rec["cutoff"]) <= 10 and rec["screen"] == "none"
                and rec["comparison"] == "gt" and key != "gold_up63")
            recent = [v for y, v in yearly.items() if y >= 2017]
            assert rec["n_since17"] == len(recent)
            if recent:
                same(rec["lift_since17"], fmean(recent) - fmean(block["net"][-9:]))
        else:
            yearly = other.pop(key).to_dict()
        values, years = list(yearly.values()), list(yearly)
        n = 0 if rec["pre_only"] else int(np.ceil(.30 * len(values)))
        test_years, held = years[len(years)-n:], values[len(years)-n:]
        assert (pd.isna(rec["years"]) if not years else rec["years"] == "|".join(map(str, years)))
        assert (pd.isna(rec["held_years"]) if not n else rec["held_years"] == "|".join(map(str, test_years)))
        check_sample(rec, values, "_all")
        check_sample(rec, [] if rec["pre_only"] else values[:len(values)-n], "_is")
        check_sample(rec, held, "")
    assert not other
    valid = variants.n.ge(3) & variants.t.notna()
    assert variants[~valid].p_for_bh.eq(1.).all()
    close(variants.loc[valid, "p_for_bh"], student.sf(variants.loc[valid, "t"], variants.loc[valid, "n"] - 1))
    for line in read("plateau.csv").itertuples():
        rows = core[core.neighbor].copy() if line.scope == "neighbors" else core.copy()
        field, labels = {"own_holdout": ("", "held_years"), "2017_25": ("_since17", "years"),
                         "full": ("_all", "years")}[line.period]
        if line.deduplicate:
            if line.period == "2017_25":
                rows["years"] = rows.years.fillna("").map(
                    lambda s: tuple(y for y in s.split("|") if y and int(y) >= 2017))
            rows = rows.drop_duplicates(["shift", "horizon", labels])
        test = rows[rows["n" + field] >= 3]
        assert len(rows) == line.candidates and len(test) == line.eligible
        assert (test["mean"+field] > 0).sum() == line.positive
        if field:
            assert (test["lift"+field] > 0).sum() == line.above_calendar


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions to verify the gold files.")
    verify_inputs()
    paths = path_checks()
    other = {}
    survey = survey_checks(other)
    peers = transfer_checks(other, paths)
    option_checks(other, paths, peers)
    null_checks(paths, survey)
    registry(other, paths)
    print("Gold verified • 6,238 rows, surveys, matched tail, year labels, paths, peers and option marks")
