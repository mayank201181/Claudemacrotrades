"""Check clocks, source identity and causal roll links. Never calculate projections."""
from __future__ import annotations
import argparse
from hashlib import sha256
from pathlib import Path
import pandas as pd
import numpy as np
from cash_source import SYMBOLS, _settlements, chart, Y


def inspect(raw, folder, cutoff, twin=None, notes=None):
    cov = pd.read_csv(folder / "coverage_cash.csv").set_index("asset")
    if set(cov.index) != set(SYMBOLS):
        raise ValueError("Wrong core cash scope")
    rows = []
    for key in SYMBOLS:
        path = Path("bars") / f"{key}.csv"
        panel = pd.read_csv(folder / path, index_col="date", parse_dates=True,
                            float_precision="round_trip")
        assert len(panel) == cov.at[key, "n"] and np.isfinite(panel.close).all()
        assert panel.index.max().date().isoformat() == cov.at[key, "last"]
        assert panel.index.is_monotonic_increasing and panel.index.is_unique
        assert (pd.to_datetime(panel.available_utc, utc=True) <= cutoff).all()
        assert np.allclose(panel.close, panel.unscaled_close * panel.raw_to_adjusted,
                           atol=1e-12, rtol=1e-14)
        if twin:
            assert (folder / path).read_bytes() == (twin / path).read_bytes()
        rows.append({"asset": key, "rows": len(panel), "opens": int(panel.open.notna().sum()),
                     "saturdays": int((panel.index.weekday == 5).sum()),
                     "over_14_day_gaps": int(panel.index.to_series().diff().dt.days.gt(14).sum()),
                     "negative_closes": int(panel.close.lt(0).sum()),
                     "bars_sha256": sha256((folder / path).read_bytes()).hexdigest()})
    if twin:
        for name in ("coverage_cash", "cash_rolls", "cleaning_cash", "sources_cash"):
            assert (folder / f"{name}.csv").read_bytes() == (twin / f"{name}.csv").read_bytes()
    out = pd.DataFrame(rows).set_index("asset")
    archive = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    eia = _settlements(archive, False)
    yahoo = chart(archive, "WTI", Y["WTI"], cutoff, False)[0]
    both = yahoo.close.rename("front").to_frame().join(eia).dropna(subset=["f1", "front"])
    half_tick = int(((both.f1 - both.front).abs() <= .0051).sum())
    rolls = pd.read_csv(folder / "cash_rolls.csv", parse_dates=["expiry", "pair_day",
                        "old_session", "new_session"], float_precision="round_trip")
    assert (rolls.expiry < rolls.new_session).all() and (rolls.old_session <= rolls.expiry).all()
    assert (rolls.pair_day.fillna(rolls.expiry) <= rolls.expiry).all()
    assert (rolls.link > 0).all()
    oil = pd.read_csv(folder / "bars" / "WTI.csv", index_col="date", parse_dates=True,
                      float_precision="round_trip")
    linked = rolls[rolls.method.eq("open_link")]
    assert np.allclose(oil.loc[linked.old_session].close.to_numpy(),
                       oil.loc[linked.new_session].open.to_numpy(), rtol=1e-14)
    for event in rolls.loc[rolls.method.ne("open_link")].itertuples():
        pair = eia.loc[event.pair_day]
        assert np.isclose(event.link, pair.f1 / pair.f2, rtol=1e-14)
    # Calendar diagnostic only. Missing EIA settlements can change the observed
    # fourth-last session. They must never change the trading calendar retrospectively.
    calendar = eia.f1.dropna().index
    expiry = rolls.expiry[rolls.expiry <= calendar.max()]
    matches = []
    for date in expiry:
        live = calendar[(calendar.to_period("M") == date.to_period("M")) & (calendar.day <= 25)]
        matches.append(live[-4] == date)
    print(f"{len(rows)} series verified. Negative raw and adjusted WTI signs retained."
          f" Historical Saturday sessions in Japan {out.loc['N225', 'saturdays']}.")
    print(f"Matched {half_tick}/{len(both)} Yahoo and EIA closes within half a tick."
          f" Calendar diagnostic {sum(matches)}/{len(matches)}.")
    print(rolls.method.value_counts().to_dict())
    out.to_csv(folder / "cash_diagnostics.csv")
    vintage = pd.Timestamp(cov.at["N225", "first"])
    methods = rolls.method.value_counts()
    full_note = f"""# Equity, volatility and commodity histories

## Core daily sources

The observation cutoff is {cutoff.strftime('%Y-%m-%d %H:%M:%S %Z')}. The {len(cov)} series in this block have {int((cov.status == 'fresh').sum())} current endpoints. The coverage table lists the observed dates and exceptions. Source replies, contract links and unscaled levels stay out of the repository.

- Cash indices, the ICE dollar index and front futures use unadjusted daily exchange closes from the [Yahoo chart service](https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?interval=1d&range=1mo). DXY is an exchange index. The cash adapter rejects Yahoo daily spot FX. The history uses the present-day list of indices. SPX includes its historical predecessor and DXY includes reconstructed dates before its launch. DAX reinvests dividends. A price overlay across those series does not imply identical return accounting.
- The date is the exchange session label. A49 clocks and available exchange schedules cap the sample. We keep actual closes when the source has no range, reject invalid and repeated stale observations from the third identical close, and never manufacture an open. SPX has {out.at["SPX", "rows"]:,} usable closes but only {out.at["SPX", "opens"]:,} observed opens on internally consistent non-flat candles. No missing session is interpolated.
- For [Nikkei](https://indexes.nikkei.co.jp/en/nkave/archives/data?list=daily), the publisher's own monthly pages provide the early series from {vintage.date()} through February 1989. These include {out.at["N225", "saturdays"]:,} bona fide Saturday observations under the [historic JPX trading schedule](https://www.jpx.co.jp/english/equities/trading/domestic/tvdivq0000006blj-att/tradinghours_eg.pdf). The publisher takes precedence for this period. The overlap comparison in coverage measures same-date differences from the vendor copy. The [Nikkei daily file](https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv) and [TWSE](https://www.twse.com.tw/rwd/en/TAIEX/MI_5MINS_HIST?response=json) supply the latest complete N225 and TAIEX candles.
- ASX200 starts at its [published launch](https://www.spglobal.com/spdji/en/documents/additional-material/brochure-spdji-asx.pdf), {cov.at["ASX200", "first"]}. The vendor backfill before that date is excluded.

## Boundary checks

A forming Yahoo daily observation is excluded using the provider session end and the response capture clock. For a missing endpoint the same market's last published closing field must agree on native one-minute and five-minute responses. For cash equities it must match each completed intraday series' terminal value. A subsequent session can supply a prior-close field only if the earlier endpoint can be identified. All these checks use the same provider.

For futures and DXY the evening quote can belong to the next session even while its daily label still shows the preceding date. We use only the previous-close field, require its presence inside the observed closing-window range on both resolutions and reject the subsequent session price. The windows end at 14:30 New York for WTI and Brent, 13:00 for copper, 13:30 for gold and 17:00 for DXY. For the contracts we also reconcile the prior settlement against the new quote minus the displayed change. The change field for DXY uses another reference, so it does not enter the check. This treatment identifies a close without treating it as an executable fill. Exchange timestamps and delayed quote timestamps need not coincide.

## WTI adjustment

Use the [EIA NYMEX archive](https://www.eia.gov/dnav/pet/xls/PET_PRI_FUT_S1_D.xls) from its first complete F1 and F2 pair, {cov.at["WTI", "first"]}, to {eia.f1.last_valid_index().date()}. Use the native CL front quote afterwards. Of {len(both):,} common settlement dates, {half_tick:,} match to half a tick. The EIA quote prevails for the entire overlap.

- Apply the [exchange expiry rule](https://www.cmegroup.com/rulebook/NYMEX/2/200.pdf) and [EIA definitions](https://www.eia.gov/dnav/pet/tbldefs/pet_pri_fut_tbldef2.asp). Take the third business day before the 25th, first moving a non-business 25th to the preceding business day. The regular US equity exchange holiday calendar approximates the original NYMEX holiday schedule. The fourth-last observed EIA front settlement through the 25th agrees in {sum(matches)} of {len(matches)} covered months. Missing settlement days and schedule differences can affect the other months. We did not infer a better roll date by fitting price changes.
- On the first observed session after expiry, multiply the running scale by the old-to-new settlement ratio. This uses {methods.get("expiry",0)} same-day pairs and {methods.get("prior_pair",0)} most recent earlier pairs within five sessions and seven calendar days. After EIA history ends, {methods.get("open_link",0)} links use the prior raw close over the next observed open, omitting the entire roll-night gap. Earlier prices are never rescaled retrospectively. The adjustment preserves the sign of every quote, including {out.at["WTI", "negative_closes"]} negative close.
- BRENT is the Brent Last Day Financial front contract. BRENT, COPPER and GOLD_FUT keep the vendor's own switches. Their gaps can influence matches. Neither treatment is a fully financed or investible futures return series.

The audit in `code/cash_verify.py` checks the cutoff, row counts, chronology and every roll multiplier. With a second build supplied, it also compares the bars and metadata byte for byte.
"""
    if notes:
        notes.write_text(full_note)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("cutoff", type=pd.Timestamp)
    p.add_argument("--twin", type=Path)
    p.add_argument("--notes", type=Path)
    inspect(**vars(p.parse_args()))
