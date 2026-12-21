"""No refitting abroad. Keep direct evidence, reconstructed flows and pilot clocks separate."""
from __future__ import annotations

import zipfile

import numpy as np
import pandas as pd

from india import nsdl_history, equity_secondary
from inference import evaluate
from kgrid import external_variant, states, write
from panels import RAW, START, OLD, horizon, local_yahoo, raw_json, table
from taiwan import corrected
from set_receipts import extract


def asia_close(country):
    frame = pd.read_csv(RAW / "tha2_7_asia_eq_daily.csv", parse_dates=["date"])
    return frame.loc[frame.economy.eq(country)].set_index("date").close.sort_index()


def compare(label, left, right):
    both = pd.concat([left.rename("proxy"), right.rename("reference")], axis=1, join="inner").dropna()
    delta = (both.proxy - both.reference).abs()
    return dict(series=label, first=both.index.min(), last=both.index.max(), n=len(both),
                same_sign=int((np.sign(both.proxy) == np.sign(both.reference)).sum()),
                correlation=both.proxy.corr(both.reference), median_abs_diff=delta.median(),
                max_abs_diff=delta.max())


def indonesia(audit):
    """Treat net foreign shares × price as a proxy, never as reported foreign rupiah."""
    with zipfile.ZipFile(RAW / "idx_bundle.zip") as z:
        base = z.namelist()[0]
        cash = pd.read_csv(z.open(base + "data/indices/ihsg.csv"), parse_dates=["date"],
                           index_col="date").value.sort_index()
        rows = []
        for path in sorted(z.namelist()):
            if not (path.startswith(base + "data/idx/prices/") and path.endswith(".csv")):
                continue
            g = pd.read_csv(z.open(path), usecols=["date", "foreign_buy", "foreign_sell", "close",
                                                   "volume", "value", "non_regular_volume", "non_regular_value"])
            assert g.date.is_unique
            rows.append(g)
        assert len(rows) == 991
    data = pd.concat(rows, ignore_index=True)
    data["date"] = pd.to_datetime(data.date)
    assert data[["foreign_buy", "foreign_sell"]].notna().all().all()
    assert (data.foreign_buy <= data.volume).all() and (data.foreign_sell <= data.volume).all()
    volume = data.volume + data.non_regular_volume
    all_value = data.value + data.non_regular_value
    pricing = {"regular_vwap": data.value / data.volume.where(data.volume.gt(0)),
               "all_vwap": all_value / volume.where(volume.gt(0)),
               "close": data.close.where(data.close.gt(0))}
    net = data.foreign_buy - data.foreign_sell
    monthly = pd.read_csv(RAW / "tha2_7_id_equity_flow.csv", parse_dates=["date"])
    monthly = monthly[monthly.freq.eq("M")].set_index("date").net
    # All-board investor table extracted from daily IDX PDF reports, in IDR.
    ref = raw_json("idf1_10_foreign-2026-10-02.json")
    assert ref["validation"]["session_continuity"] and ref["validation"]["ytd_continuity"]
    daily = pd.DataFrame(ref["daily"]).set_index("as_of").net_foreign_value_idr / 1e9
    daily.index = pd.to_datetime(daily.index)
    assert daily.index.equals(cash.loc[daily.index[0]:daily.index[-1]].index)
    warm = asia_close("ID")
    gap = local_yahoo("JCI.json").loc["2019"].drop(warm.index, errors="ignore").round(3)
    assert gap.index.tolist() == [pd.Timestamp("2019-10-24")]
    warm = warm.combine_first(gap)
    price = pd.concat([warm[warm.index < cash.index[0]], cash])
    comparisons = []
    yield "idx_cash", "IDX all-board reports", price, daily
    for method, mark in pricing.items():
        assert not (net.ne(0) & mark.isna()).any()
        proxy = (net * mark).groupby(data.date).sum(min_count=1) / 1e9
        assert proxy.index.equals(cash.index) and proxy.notna().all()
        audit += [compare(method + " vs BI monthly IDR bn", proxy.resample("MS").sum(), monthly),
                  compare(method + " vs IDX daily IDR bn", proxy, daily)]
        for period, a, b in (("daily", proxy, daily), ("monthly", proxy.resample("MS").sum(), monthly)):
            c = pd.concat([a.rename("derived_bn"), b.rename("reported_bn")], axis=1, join="inner")
            c["date"] = c.index
            c["method"], c["period"] = method, period
            comparisons.append(c)
        yield "idx_" + method, "estimate " + method, price, proxy
    write(pd.concat(comparisons, ignore_index=True), "idx_validation.csv.gz")


def thailand():
    data = pd.DataFrame(extract(RAW / "set_bundle.zip", RAW / "tha2_7_asia_eq_daily.csv"))
    data["date"] = pd.to_datetime(data.date)
    data = data.set_index("date")
    series = pd.to_numeric(data.net_mthb, errors="coerce")
    assert series.index[series.isna()].tolist() == [pd.Timestamp("2026-09-17")]
    prices = data.close.astype(float).combine_first(asia_close("TH"))
    assert prices.loc[series.index.min():].index.equals(series.index)
    yield "set_wire", "InfoQuest SET only", prices, series
    # Short illustrative fixture. Kept separate from any independently dated observations.
    report = raw_json("tha5_1_investorType.json")["byDate"]
    rows = {}
    for d, p in report.items():
        row = p["rows"]["FOREIGN"]
        assert p["meta"]["source"] == "settrade:Investor-Type-Daily"
        assert abs(row["buyValue"] - row["sellValue"] - row["netValue"]) < .02
        rows[pd.Timestamp(d)] = row["netValue"]
    yield "set_fixture", "SETTrade fixture", asia_close("TH"), pd.Series(rows).sort_index()


def transfers():
    variants, coverage, dates, audit = [], [], [], []
    checkpoints, contrasts = [], []

    def test(market, tag, instrument, unit, price, flow, scope, delay=0, weak=True):
        """Eligible dates only at the 10th sale. Unscreened diagnostic looks are also logged."""
        s = states(price, flow)
        full = horizon(s, delay)
        triggers = s.age.eq(10)
        screen = triggers & s.weak if weak else triggers
        if delay == 0 and scope in ("transfer", "proxy"):
            # Audit all checkpoints including those rejected by one of the two averages.
            fields = ["date", "pre", "prior", "avg50", "avg200", "weak", "sale10"]
            checkpoints.append(full.loc[triggers, fields].assign(variant="i04_" + tag + "_d0", unit=unit))
        eligible = full.loc[screen]
        sample = eligible[eligible.gross.notna()].copy()
        slug = "i04_" + tag + f"_d{delay}" + ("" if weak else "_ungated")
        row = external_variant(sample, slug, market, instrument, delay, 60, False, len(eligible)-len(sample))
        if not weak:
            row.update(fast=0, slow=0)
        variants.append(row)
        if scope in ("transfer", "proxy", "route check") and len(sample):
            # Same weak-trend counterfactual as D07b. Report any sparse calendar cells.
            controls = full[s.weak & s.age.lt(10) & s.flow.notna() & full.gross.notna()]
            result = evaluate(slug, sample.rename_axis(None), controls.rename_axis(None),
                              direction=1, lag_days=100, description=instrument)
            assert result.summary.loc[result.summary["sample"].eq("holdout"), "n"].item() == row["n"]
            contrasts.append(result.summary[result.summary["sample"].ne("pre")])
        pool = s.loc[flow.index.min():flow.index.max()]
        coverage.append(dict(variant=slug, market=market, scope=scope, unit=unit, source=instrument,
                             first=pool.index[0], last=pool.index[-1], flows=int(pool.flow.count()),
                             marks=len(pool), longest=int(pool.age.max()), last_close=s.index[-1],
                             checkpoints=int(triggers.sum()), eligible=len(eligible),
                             completed=len(sample), hits=row["hits_all"], mean_net_pct=row["mean_all"],
                             held_n=row["n"], held_hits=row["hits"], held_mean_net_pct=row["mean"]))
        eligible = eligible.copy()
        eligible["variant"], eligible["unit"] = slug, unit
        eligible["sample"] = "open"
        eligible.loc[sample.index, "sample"] = "is"
        eligible.loc[sample.tail(row["n"]).index, "sample"] = "holdout"
        if len(eligible):
            dates.append(eligible)

    def transfer(market, tag, instrument, unit, price, flow, scope):
        for delay in (0, 1):
            test(market, tag, instrument, unit, price, flow, scope, delay)

    archive = raw_json("asiaflows_state.json")["raw"]

    def daily(name):
        frame = pd.DataFrame.from_dict(archive[name], orient="index").sort_index()
        frame.index = pd.to_datetime(frame.index)
        return frame

    tw, tw_flows = corrected()
    tw_pair = daily("twse")
    tw_recent = (tw_pair.foreign - tw_pair.foreign_dealers) / 1e6
    audit.append(compare("TW vs BFI82U ex-dealers TWD m", tw_flows, tw_recent))
    assert audit[-1]["max_abs_diff"] < .00051
    tw_alt = pd.DataFrame(raw_json("twf1_1_chips-history.json")["rows"]).set_index(0)[1] * 100
    tw_alt.index = pd.to_datetime(tw_alt.index)
    audit.append(compare("TW vs secondary history TWD m", tw_flows, tw_alt))
    transfer("TAIEX", "twse", "TWSE Foreign_Investor", "TWD m", tw, tw_flows, "transfer")
    nsdl = daily("nsdl").equity_inr
    nse = pd.read_csv(RAW / "nsx1_2_official_daily_prices.csv.gz", parse_dates=["date"],
                      index_col="date").NIFTY_50.dropna().sort_index()
    old_nifty = asia_close("IN").loc[:"2018"]
    nse_yf = local_yahoo("NIFTY.json")
    extra = nse_yf.loc[:"2018"].drop(old_nifty.index, errors="ignore").round(2)
    assert extra.index.tolist() == [pd.Timestamp("2016-12-12")]
    index = pd.concat([old_nifty, extra, nse]).sort_index()
    total = nsdl.combine_first(nsdl_history())
    secondary = equity_secondary()
    outside = total.index.difference(index.index)
    assert outside.tolist() == list(pd.to_datetime(["2005-11-03", "2006-06-24", "2008-04-18"]))
    exceptions = [dict(date=d, treatment="report off calendar", net_inr_cr=total.at[d]) for d in outside]
    exceptions += [dict(date=d, treatment="extra close", index_close=extra.at[d]) for d in extra.index]
    write(exceptions, "nifty_calendar.csv")
    transfer("NIFTY", "nsdl_full", "NSDL total", "INR crore", index, total.drop(outside), "transfer")
    transfer("NIFTY", "nsdl_secondary", "NSDL Stock Exchange", "INR crore", index, secondary, "route check")
    transfer("NIFTY", "nsdl", "NSDL 2024+", "INR crore", nse, nsdl, "coverage pilot")
    for tag, label, price, flow in thailand():
        transfer("SET", tag, label, "THB m", price, flow, "pilot" if tag == "set_fixture" else "transfer")
    for tag, label, price, flow in indonesia(audit):
        scope = "transfer" if tag == "idx_cash" else "proxy"
        transfer("JCI", tag, label, "IDR bn", price, flow, scope)
        if scope == "proxy":
            # Initial calendar check lacked the pre-2020 MA warm-up and displayed all checkpoints.
            for screen in (True, False):
                test("JCI", tag + "_pilot", label, "IDR bn", price.loc["2020":], flow,
                     "calendar pilot", weak=screen)

    # Early data checks displayed +60 outcomes before correcting clocks. Keep these inside BH.
    tw_yf = local_yahoo("TAIEX.json")
    tw_mix = (tw_pair.foreign / 1e6).combine_first(tw_alt).reindex(tw_yf.index).dropna()
    kr_archive = table("kr0104_0_foreign_flow.csv").foreign_net_eok.loc[START:OLD]
    for screen in (True, False):
        for market, tag, name, unit, px, f in (
            ("TAIEX", "tw_yf", "secondary + dealers", "TWD m", tw_yf, tw_mix),
            ("NIFTY", "in_yf", "NSDL Yahoo clock", "INR crore", nse_yf, nsdl),
            ("KOSPI", "kr_archive", "secondary archive", "KRW 100m",
             table("kospi_long.csv").kospi.loc["1999":OLD], kr_archive),
        ):
            test(market, tag, name, unit, px, f, "calendar pilot", weak=screen)
    write(pd.concat(checkpoints, ignore_index=True), "transfer_checkpoints.csv.gz")
    write(coverage, "transfer_summary.csv.gz")
    write(pd.concat(dates, ignore_index=True), "transfer_events.csv.gz")
    write(audit, "transfer_validation.csv")
    write(pd.concat(contrasts, ignore_index=True), "transfer_nulls.csv.gz")
    return variants


if __name__ == "__main__":
    transfers()
