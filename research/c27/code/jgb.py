"""C27 Japan event study. Daily observations only. Run after freezing this file."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "inputs"
TABLE = ROOT / "tables"
END = pd.Timestamp("2026-12-25")
START = pd.Timestamp("2016-01-01")
YCC_EXIT = pd.Timestamp("2024-03-19")
WINDOWS = ("D0", "D1", "D01")
TERMS = ("5Y", "10Y", "20Y", "30Y")
CASH = [x.lower() + "_bp" for x in TERMS] + ["10s30s_bp"]
OUTPUTS = CASH + ["future_points", "usdjpy_pct", "h10_pct"]
FIELDS = ["event_id", "date", "period", "kind", "timing", "cut", "change", "expected",
          "guidance", "mpm", "before_tn", "after_tn", "delta_tn", "source_id"]


def data():
    marks = pd.read_csv(INPUT / "jgb_marks.csv.gz", index_col="date", parse_dates=["date"],
                        dtype={"contract": str})
    extended = pd.read_csv(INPUT / "jgb_extended.csv.gz", index_col="date", parse_dates=["date"],
                           dtype={"contract": str})
    assert extended.index.equals(marks.index)
    original = marks.future_price.notna()
    assert extended.loc[original, ["contract", "future_price"]].equals(
        marks.loc[original, ["contract", "future_price"]])
    marks = marks[list(TERMS)].join(extended)
    fx = pd.read_csv(INPUT / "fx_daily.csv.gz", parse_dates=["date"],
                     usecols=["date", "clock", "JPY"])
    rates = {}
    for key in ["NY17", "H10"]:
        # FX input stores USD per JPY. Positive USDJPY change = weaker yen.
        x = fx.loc[fx.clock.eq(key)].set_index("date").JPY.loc["2015-12-01":END]
        assert x.index.is_unique and x.index.is_monotonic_increasing
        rates[key] = 1.0 / x
        assert rates[key].dropna().between(50, 300).all()
    assert marks.index.is_unique and marks.index.is_monotonic_increasing
    assert marks.index.max() <= END and marks[list(TERMS)].notna().all().all()
    assert marks.index.min() < START
    return marks, rates


def releases():
    r = pd.read_csv(INPUT / "jp_events.csv", keep_default_na=False)
    r["date"] = pd.to_datetime(r.date, format="%Y-%m-%d", errors="raise")
    if "mpm" not in r:
        r["mpm"] = "unknown"
    r = r.sort_values("date").reset_index(drop=True)
    assert r.event_id.is_unique and r.date.is_unique
    assert r.date.between(START, END).all()
    assert r.kind.isin(["schedule", "midquarter", "policy", "operation"]).all()
    assert r.timing.isin(["pre_close", "at_close", "after_close", "unknown"]).all()
    assert r.cut.isin(["yes", "no", "unknown"]).all()
    assert r.expected.isin(["yes", "no", "unknown", "mixed"]).all()
    assert r.mpm.isin(["yes", "no", "unknown"]).all()
    assert r.source_id.ne("").all()
    assert r.loc[r.expected.ne("unknown"), "prior_id"].ne("").all()
    for col in ["before_tn", "after_tn", "delta_tn"]:
        r[col] = pd.to_numeric(r[col].replace("", np.nan), errors="raise")
    both = r.dropna(subset=["before_tn", "after_tn", "delta_tn"])
    assert np.allclose(both.after_tn - both.before_tn, both.delta_tn)
    return tag_sizes(r[FIELDS].copy())


def tag_sizes(r):
    """A repeated guidance and schedule decision is one effective monthly step."""
    eligible = (r.cut.eq("yes") & r.delta_tn.lt(0) & r.kind.ne("operation")
                & ~r.period.str.contains("2027", regex=False)
                & r.period.ne("") & r.date.lt(pd.Timestamp("2026-12-25")))
    order = r.kind.map({"schedule": 0, "midquarter": 1, "policy": 2, "operation": 3})
    chosen = (r[eligible].assign(priority=order).sort_values(["priority", "date"])
              .drop_duplicates("period").index)
    r["monthly_peer"] = r.index.isin(chosen)
    r["near_200bn"] = r.monthly_peer & r.delta_tn.round(9).between(-0.25, -0.15)
    r["exact_200bn"] = r.monthly_peer & np.isclose(r.delta_tn, -0.2)
    return r


def endpoints(index, date, window):
    """D0 and D1 use adjacent local sessions. D01 requires a real D0 mark."""
    i = index.searchsorted(date)
    exact = i < len(index) and index[i] == date
    prev = index[i-1] if i else pd.NaT
    d0 = date if exact else pd.NaT
    j = i + int(exact)
    d1 = index[j] if j < len(index) else pd.NaT
    if window == "D0":
        return prev, d0
    if window == "D1":
        return d0 if exact else prev, d1
    if window == "D01":
        return prev, d1 if exact else pd.NaT
    raise ValueError(window)


def observed_days(index, d):
    return {t for w in ("D0", "D1") if pd.notna(t := endpoints(index, d, w)[1])}


def controls(marks, r, implementation):
    """A control window cannot share a cash-session return with an identified cut."""
    index = marks.index
    ds = index[(index >= START) & (index.to_period("Q") < END.to_period("Q"))]
    q = pd.Series(ds, index=ds.to_period("Q")).groupby(level=0).last()
    rows = []
    for quarter, date in q.items():
        days = observed_days(index, date)
        seen = r[r.date.map(lambda d: not days.isdisjoint(observed_days(index, d)))]
        cuts = seen.loc[seen.cut.eq("yes")]
        guided = date in set(implementation.date)
        rows.append(dict(event_id=f"QE-{quarter}", date=date, period=str(quarter),
                         kind="quarter_end", timing="calendar", overlap="|".join(seen.event_id),
                         overlap_cut="|".join(cuts.event_id), guided_step=guided,
                         no_cut=cuts.empty, no_event=seen.empty, no_cut_or_step=cuts.empty and not guided))
    return pd.DataFrame(rows)


def implementation_dates(marks, g):
    """Calendar diagnostic only. No missing announcement dates are inferred."""
    rows = []
    for a in g.itertuples():
        start = pd.Timestamp(a.start_date)
        if not pd.Timestamp("2024-10-01") <= start <= pd.Timestamp("2026-10-01"):
            continue
        assert start.is_quarter_start and pd.Timestamp(a.decision_date) < start
        d = marks.index[marks.index.searchsorted(start) - 1]
        assert d.to_period("Q") + 1 == start.to_period("Q")
        assert np.isclose(a.after_tn - a.before_tn, a.delta_tn)
        rows.append(dict(event_id=f"Boundary-{a.period}", date=d, period=a.period,
                         kind="implementation_proxy", timing="calendar", start_date=start,
                         decision_date=pd.Timestamp(a.decision_date), before_tn=a.before_tn,
                         after_tn=a.after_tn, delta_tn=a.delta_tn, source_id=a.source_id))
    out = pd.DataFrame(rows)
    assert out.date.is_unique
    return out.sort_values("date").reset_index(drop=True)


def cash_change(marks, start, stop):
    out = {c: np.nan for c in CASH + ["future_points"]}
    out.update(future_contract="", future_source="", future_status="no_cash_window")
    if pd.isna(start) or pd.isna(stop):
        return out
    a, b = marks.loc[start], marks.loc[stop]
    for term in TERMS:
        out[term.lower()+"_bp"] = round(100 * (b[term] - a[term]), 8)
    out["10s30s_bp"] = round(out["30y_bp"] - out["10y_bp"], 8)
    panel = marks.loc[start:stop]
    # Missing marks, including a missing intervening close, never become zeros.
    if panel[["contract", "future_price"]].isna().any().any():
        out["future_status"] = "missing_daily_mark"
    elif panel.future_source.nunique(dropna=False) != 1 or panel.future_source.isna().any():
        out["future_status"] = "source_boundary"
    elif panel.contract.nunique() != 1:
        out["future_status"] = "roll"
    else:
        out.update(future_contract=str(a.contract)[:6], future_source=a.future_source,
                   future_status="same_expiry",
                   future_points=round(b.future_price - a.future_price, 8))
    return out


def fx_change(s, date, w, prefix):
    start, stop = endpoints(s.index, date, w)
    ok = pd.notna(start) and pd.notna(stop) and s.loc[start:stop].notna().all()
    return {prefix+"_start": start, prefix+"_end": stop,
            prefix+"_pct": 100 * (s.loc[stop] / s.loc[start] - 1) if ok else np.nan}


def clock_label(timing, w):
    if timing == "calendar":
        return "calendar_only"
    if timing == "unknown":
        return "timing_unverified" if w != "D1" else "next_close"
    if timing == "at_close":
        return dict(D0="at_fix", D1="first_post", D01="includes_fix")[w]
    if timing == "after_close":
        return dict(D0="pre_news", D1="first_post", D01="includes_pre_news")[w]
    return dict(D0="first_post", D1="following", D01="two_daily_changes")[w]


def windows(marks, rates, rows):
    result = []
    for event in rows.to_dict("records"):
        d = event["date"]
        for w in WINDOWS:
            start, stop = endpoints(marks.index, d, w)
            result.append(dict(**event, window=w,
                               cash_clock=clock_label(event["timing"], w),
                               cash_start=start, cash_end=stop,
                               **cash_change(marks, start, stop),
                               **fx_change(rates["NY17"], d, w, "usdjpy"),
                               **fx_change(rates["H10"], d, w, "h10")))
    out = pd.DataFrame(result)
    assert not out.duplicated(["event_id", "window"]).any()
    return out


def groups(events, qe, impl):
    yield "qe_all", qe
    yield "qe_no_cut", qe[qe.no_cut]
    # Secondary regime checks retain the same overlap exclusions as the pooled base.
    yield "qe_no_cut_pre_exit", qe[qe.no_cut & qe.date.lt(YCC_EXIT)]
    yield "qe_no_cut_post_exit", qe[qe.no_cut & qe.date.ge(YCC_EXIT)]
    yield "qe_no_event", qe[qe.no_event]
    yield "qe_no_cut_or_step", qe[qe.no_cut_or_step]
    yield "guided_200bn_proxy", impl[np.isclose(impl.delta_tn, -0.2)]
    yield "guided_400bn_proxy", impl[np.isclose(impl.delta_tn, -0.4)]
    yield "releases", events
    yield "noncut", events[events.cut.eq("no")]
    yield "unclassified", events[events.cut.eq("unknown")]
    cuts = events[events.cut.eq("yes")]
    yield "cuts", cuts
    # An operation can reduce one bucket while leaving total monthly targets unknown.
    plans = cuts[cuts.kind.ne("operation")]
    yield "cuts_ex_operation", plans
    for kind in ["schedule", "midquarter", "policy", "operation"]:
        yield "cut_"+kind, cuts[cuts.kind.eq(kind)]
    # Prior press evidence on a single offer cannot classify a schedule.
    for name, subset in [("cuts_ex_operation", plans),
                         ("cut_schedule", plans[plans.kind.eq("schedule")])]:
        for label in ["yes", "no", "mixed", "unknown"]:
            yield f"{name}_expected_{label}", subset[subset.expected.eq(label)]
    for feature, categories in {
            "expected": ["yes", "no", "mixed", "unknown"],
            "timing": ["pre_close", "at_close", "after_close", "unknown"],
            "guidance": ["preannounced", "new", "unknown"],
            "mpm": ["yes", "no", "unknown"]}.items():
        for key in categories:
            yield f"cut_{feature}_{key}", cuts[cuts[feature].eq(key)]
    for name in ["monthly_peer", "near_200bn", "exact_200bn"]:
        peers = cuts[cuts[name]]
        yield name, peers
        if name == "near_200bn":
            yield name+"_non_mpm", peers[peers.mpm.eq("no")]
            yield name+"_schedule", peers[peers.kind.eq("schedule")]
            for timing in ["pre_close", "at_close", "after_close", "unknown"]:
                yield name+"_"+timing, peers[peers.timing.eq(timing)]
    yield "exact_400bn", cuts[cuts.monthly_peer & np.isclose(cuts.delta_tn, -0.4)]


def summaries(events, qe, impl):
    rows = []
    for name, group in groups(events, qe, impl):
        benchmark = "qe_no_cut_or_step" if name.startswith("guided_") else "qe_no_cut"
        base = qe[qe.no_cut_or_step if benchmark == "qe_no_cut_or_step" else qe.no_cut]
        for w in WINDOWS:
            sample = group[group.window.eq(w)]
            control = base[base.window.eq(w)]
            for output in OUTPUTS:
                s = sample[output].dropna()
                b = control[output].dropna()
                rows.append(dict(group=name, window=w, asset=output, n_windows=len(sample),
                                 n=len(s), up=int(s.gt(0).sum()), flat=int(s.eq(0).sum()),
                                 down=int(s.lt(0).sum()), median=s.median(), mean=s.mean(),
                                 minimum=s.min(), maximum=s.max(), control=benchmark,
                                 control_n=len(b), control_median=b.median(),
                                 median_minus_control=s.median()-b.median(),
                                 dates="|".join(sample.loc[s.index, "date"].dt.strftime("%Y-%m-%d"))))
    return pd.DataFrame(rows)


def bucket_windows(events, maturity):
    """Match bucket changes and returns by actual notice date and effective period."""
    b = maturity.sort_values("date").copy()
    b["date"] = pd.to_datetime(b.date)
    buckets = ["le1", "gt1_le3", "gt3_le5", "gt5_le10", "gt10_le25", "gt25"]
    assert np.allclose(b[buckets].sum(axis=1), b.nominal_total_bn)
    assert np.allclose(b.nominal_total_bn.diff(), b.change_nominal_total_bn, equal_nan=True)
    assert np.allclose(b[["change_" + k for k in buckets]].sum(axis=1, min_count=6),
                       b.change_nominal_total_bn, equal_nan=True)
    subset = ["date", "period", "change_nominal_total_bn", "change_linker"] + [
        "change_" + k for k in buckets]
    out = events.merge(b[subset], how="inner", on=["date", "period"], validate="many_to_one")
    assert len(out) == len(b) * len(WINDOWS) and out.kind.eq("schedule").all()
    out["nominal_minus_headline_bn"] = out.change_nominal_total_bn - out.delta_tn * 1000
    out["nominal_exact_200bn"] = out.change_nominal_total_bn.eq(-200)
    return out


def first_cash(events):
    """Use one correctly timed cash leg per cut, never impute a missing publication hour."""
    cuts = events[events.cut.eq("yes")]
    first = cuts[cuts.cash_clock.eq("first_post")]
    columns = ["event_id", "date", "period", "kind", "mpm", "timing", "expected", "guidance",
               "delta_tn", "near_200bn", "exact_200bn", "window", "cash_start", "cash_end"] + CASH
    assert first.event_id.is_unique
    return first[columns]


def save(name, frame):
    frame.to_csv(TABLE / ("jgb_" + name + ".csv"), index=False, date_format="%Y-%m-%d",
                 float_format="%.10g", lineterminator="\n")


def main():
    TABLE.mkdir(exist_ok=True)
    marks, rates = data()
    r = releases()
    guide = pd.read_csv(INPUT / "jp_guidance.csv")
    impl = implementation_dates(marks, guide)
    qe = controls(marks, r, impl)
    assert len(qe) == 43 and len(impl) == 9
    events, controls_out, proxy = [windows(marks, rates, x) for x in (r, qe, impl)]
    stats = summaries(events, controls_out, proxy)
    save("windows", events)
    save("quarter_ends", controls_out)
    save("implementation", proxy)
    save("stats", stats)
    save("first_cash", first_cash(events))
    save("buckets", bucket_windows(events, pd.read_csv(INPUT / "jp_maturities.csv")))
    print("Verified releases, quarter ends, implementation proxies:", len(r), len(qe), len(impl))


if __name__ == "__main__":
    main()
