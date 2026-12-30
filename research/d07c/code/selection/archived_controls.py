"""Additional reported comparisons found during independent coverage review.

Append historical labels. Never change the original 13,447 candidate IDs,
the ten headline slots, the target definitions, or the stored block weights.
All times and outcomes use D07 conventions, including its calendar keys.
"""
from hashlib import sha256
import json
import re
from unittest.mock import patch

import numpy as np
import pandas as pd

ORIGINAL = 13447


def korea(m, read):
    import common
    import markets
    import t03

    checks = read("t03_checks")
    # D07 t03.checks. A signal can enter only after the last retained +60 exit.
    d = read("t03_events")
    weak = d[d.asset.eq("KOSPI") & d.day.eq(11) & d.both_low].sort_values("event")
    after = pd.Timestamp.min
    selected = []
    for signal in weak.itertuples():
        if signal.event > after:
            selected.append(signal.event)
            after = pd.Timestamp(signal.end60)
    group = "Space entries past prior +60"
    meta = checks.loc[checks.comparison == group].iloc[0]
    m.add("t03_checks", "KOSPI sale 11", group, "+60", weak[weak.event.isin(selected)], meta)

    # t03.inputs verifies that the 5,419 KRX flow dates coincide precisely
    # with this cash index calendar. Include streak days in the unconditional set.
    k = common.price("KOSPI")
    flow_dates = k.loc["2005":].index
    assert len(flow_dates) == 5419 and flow_dates[0] == pd.Timestamp("2005-01-03")
    below = k.le(k.rolling(50).mean()) & k.le(k.rolling(200).mean())
    matching = flow_dates[below.shift().loc[flow_dates].to_numpy(dtype=bool)]
    baseline = "All same-trend sessions"
    for asset, px in [("KOSPI", k), ("USDKRW", markets.h10("KO"))]:
        outcomes = t03.outcomes(px, matching).rename_axis("event").reset_index()
        for h in (5, 20, 60):
            ref = checks[checks.asset.eq(asset) & checks.horizon.eq(h) & checks.comparison.eq(baseline)]
            assert len(ref) == 1
            m.add("t03_checks", asset, baseline, f"+{h}", outcomes, ref.iloc[0])


def oil(m, read, code):
    import t05

    # D07 t05.eia_note printed a Next median for both benchmarks. Check
    # the published Brent column directly at the two-decimal display precision.
    d = read("t05_events")
    eia = d[d["sample"].eq("Brent · EIA 18–31 Dec")].copy()
    for key in ("first_week", "non_wed"):
        eia[key] = eia[key].astype(bool)
    lines = (code / "t05_audit.md").read_text().splitlines()
    table = {row[0]: row[-1] for line in lines if line.startswith("| ")
             for row in [[x.strip() for x in line.strip("|").split("|")]] if len(row) == 7}
    for label, frame in t05.eia_periods(eia).items():
        cell = table[label].replace("−", "-")
        value, n = re.fullmatch(r"([+\-0-9.]+)% \((\d+)\)", cell).groups()
        assert abs(float(value) - frame.Next.median()) <= .00500001
        m.add("t05_eia_next", "Brent", label, "Next", frame, {"n": int(n)})
    assert m.verified["t05_eia_next"] == 21
    matched = read("t05_matched")
    for h in (1, 5, 20):
        m.add("t05_matched_base", "Brent", "paired primary", f"base_{h}", matched, {"n": 39})
    core = d[d["sample"].eq("Brent · export facilities")]
    for h in (1, 5, 20):
        m.add("t05_d0_clock", "Brent", "alternate clock", f"D0_plus{h}", core, {"n": 46})
    for h, med in [(5, .16), (20, -1.71)]:
        assert abs(core[f"first_to_{h}"].median() - med) < .005
        m.add("t05_first_flat", "Brent", "all, including first flat", f"first_to_{h}", core, {"n": 46})


def append(m, read, code, shared):
    import sources

    assert len(m.cells) == ORIGINAL
    hashes = pd.concat([read("market_coverage"), read("reference_coverage")]).set_index("asset").sha256
    original = read("market_sources").set_index("file")
    for name in ("KOSPI", "USDKRW"):
        raw = (shared / "prices" / f"{name}.csv").read_bytes()
        assert sha256(raw).hexdigest() == hashes[name]
        (sources.OUTPUT / f"{name}.csv").write_bytes(raw)
    raw = (shared / "cache/h10.zip").read_bytes()
    assert sha256(raw).hexdigest() == original.at["h10.zip", "sha256"]
    (sources.CACHE / "h10.zip").write_bytes(raw)

    d = read("t01_events")
    weak = d[d["sample"].str.contains("D06") & d.state_200_50_21.eq("BBD")]
    m.add("t01_dxy", "USDCNH window", "BBD", "Dec_DXY", weak, {"n": 8, "down": 6})
    m.many("t01_clock", "USDCNH", "alternate 2010 date", ["Plus5", "Plus20"], read("t01_clock"))

    d = read("t02_events")
    scan = d[d["sample"].eq("TAIEX · Scanner")].copy()
    below = scan[scan.ma50.eq(0) & scan.ma200.eq(0)]
    for field, up in [("December %", 3), ("+20 %", 2)]:
        m.add("t02_scanner_check", "TAIEX", "below both", field, below, {"n": 3, "up": up})
    yr = pd.to_datetime(scan.pre).dt.year
    m.add("t02_scanner_check", "TAIEX", "2018–25 excluding 2020", "+20 %",
          scan[(yr >= 2018) & (yr != 2020)], {"n": 7, "up": 6})
    paired = scan[scan.twse_20_pct.notna()]
    assert len(paired) == 12 and paired["+20 %"].gt(0).equals(paired.twse_20_pct.gt(0))
    m.many("t02_scanner_check", "TAIEX", "paired with TWSE", ["+20 %", "twse_20_pct"], paired)

    korea(m, read)
    oil(m, read, code)

    d = read("t06_highs")
    hits = d[d.qualified]
    for h, med, n in [(10, .57, 123), (20, .44, 122)]:
        field = f"eur_on_dx_{h}"
        assert abs(hits[field].median() - med) <= .005
        m.add("t06_exits", "EURUSD", "qualified at DXY dates", field, hits, {"n": n})

    d = read("t07_events")
    dec = d[d["sample"].eq("USDIDR · late December")]
    m.add("t07_december_checks", "USDIDR", "up YTD and 21", "Dec",
          dec[dec.fx_ytd_pct.gt(0) & dec.m.gt(0)], {"n": 11, "down": 10})
    m.add("t07_december_checks", "USDIDR", "JISDOR dates", "Dec",
          dec[dec.jis_ret.notna()], {"n": 13, "down": 11})
    paired = read("t07_curve_checks").pivot(index="event", columns="source", values="+20").dropna()
    assert np.sign(paired.DJPPR).eq(np.sign(paired.IBPA)).sum() == 20
    for source in ["DJPPR", "IBPA", "IBPA clock sensitivity"]:
        m.add("t07_curve_checks", "Indonesian 10y", "common +20", source, paired.reset_index(), {"n": 21})

    # Keep the original calendar forecast matched samples. Errors remain
    # signed differences in absolute errors, never absolute errors alone.
    for name, mae, n in [("taiwan", 6.396, 102), ("malaysia", .098, 53)]:
        d = read("t10_" + name).rename(columns={"release_date": "event"})
        paired = d[d.reference_month < "2026-11"].dropna(subset=["model", "actual", "calendar_forecast"])
        controls = [("model at one decimal", paired.model.round(1), mae, .0005)]
        if name == "taiwan":
            controls.append(("without lagged orders", paired.without_lag, 7.14, .005))
        for label, fit, published, tolerance in controls:
            loss = (fit - paired.actual).abs()
            assert len(paired) == n and abs(loss.mean() - published) <= tolerance
            m.add("t10_auxiliary", name, label, "absolute error gap", paired,
                  values=loss - (paired.calendar_forecast - paired.actual).abs())

    d = read("t12_intraday")
    other = d[d.complete & d.asset.eq("EURGBP") & d.revision_pp.le(0)]
    m.add("t12_other_finals", "EURGBP", "non-upgrade", "after30_to_ny", other, {"n": 52, "down": 28})
    assert len(m.slope_panels) == 168
    for sample, label, h, z, expected in m.slope_panels:
        m.add("t12_slope_panels", sample, label, h, z, expected)

    # As in T02, retain both legs on the sign comparison's common dates.
    d = read("t11_events")
    paired = d[d.spot_Jan.notna()].copy()
    paired["event"] = pd.to_datetime(paired.pre)
    assert len(paired) == 20 and np.sign(paired.spot_Jan).eq(np.sign(paired.Jan)).all()
    m.many("t11_paired_january", "GC and spot", "January common dates", ["Jan", "spot_Jan"], paired)


def asia(m, read, out):
    """Recreate D07 T08's ordinary-date baseline, including the final 2026 marks."""
    import common
    import curves
    import markets
    import sources

    receipts = []
    hashes = pd.concat([read("market_coverage"), read("reference_coverage")]).set_index("asset").sha256
    manifest = read("market_sources").set_index("file")
    currencies = ["IDR", "PHP", "TWD", "KRW", "MYR", "THB", "INR"]
    files = ["ECB_USD.csv", "USDIDR", "USDPHP"] + [
        f"USD{cc}.json" for cc in currencies if cc != "KRW"]
    for filename in files:
        row = manifest.loc[filename]
        # D07 raw ECB receipts are unchanged. Yahoo metadata varies.
        pin = None if filename.endswith(".json") else row.sha256
        record = sources.fetch((filename, row.url, pin))
        name = filename.removesuffix(".json")
        receipts.append(dict(**record, status=200, normalized=hashes.get(name, "EUR leg")))
    twd = pd.concat([markets.h10("TA").loc[:"2026-11-30"], markets.yahoo("USDTWD").loc["2026-12-01":]])
    idr = markets.idr()
    idr.at[sources.END] = markets.yahoo("USDIDR").at[sources.END]
    # As with TWD, the same endpoint can spell INR=X as USDINR=X. Only
    # the ticker label differs here. Require D07's exact normalized prices.
    quote, = json.loads((sources.CACHE / "USDINR.json").read_text())["chart"]["result"]
    meta = quote["meta"]
    assert meta["symbol"] in ("INR=X", "USDINR=X") and meta["currency"] == "INR"
    assert meta["dataGranularity"] == "1h"
    with patch.dict(markets.SPOT, {"USDINR": meta["symbol"]}):
        panels = {"IDR": idr, "INR": markets.inr(), "TWD": twd}
    for cc in ("MYR", "THB", "PHP"):
        panels[cc] = curves.other_asia(cc)[0]
    for cc, values in panels.items():
        name = "USD" + cc
        path = sources.OUTPUT / (name + ".csv")
        values.rename_axis("date").rename("value").to_csv(path, float_format="%.12g")
        assert sha256(path.read_bytes()).hexdigest() == hashes[name], name
    receipt_path = out / "asia.csv"
    original = pd.DataFrame(receipts)
    if receipt_path.exists():
        keys = ["file", "url", "status", "normalized"]
        pd.testing.assert_frame_equal(pd.read_csv(receipt_path)[keys], original[keys])
    else:
        original.to_csv(receipt_path, index=False)

    # t08.markets and t08.context. No interpolated or carried-forward marks.
    levels = {cc: 1 / common.price("USD" + cc) for cc in currencies}
    panel = pd.concat({**levels, "DXY": common.price("DXY")}, axis=1, join="inner").sort_index()
    changes = panel[currencies].pct_change(fill_method=None).iloc[1:].mean(axis=1, skipna=False)
    panel["Asia"] = 100 * (1 + changes.reindex(panel.index, fill_value=0)).cumprod()
    for r in read("t08_baseline").itertuples():
        h = r.horizon
        move = (panel.shift(-h) / panel.shift() - 1).loc["2005-07-05":].dropna()
        assert move.index[[0, -1]].tolist() == [pd.Timestamp(r.first_event), pd.Timestamp(r.last_event)]
        assert (move.Asia * move.DXY < 0).sum() == r.opposite
        z = (100 * move).rename_axis("event").reset_index()
        for asset in ("Asia", "DXY"):
            ref = {"n": r.n, "median": getattr(r, asset + "_median")}
            m.add("t08_baseline", asset, f"ordinary dates +{h}", asset, z, ref)
