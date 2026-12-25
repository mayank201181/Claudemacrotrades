"""Replay checks and source notes for the wider market histories."""
from __future__ import annotations

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from cash_source import _supplement
from extended_cash import GAS, HISTORICAL, MARKETS, gas_curve


def read(folder, asset):
    return pd.read_csv(folder / "bars" / f"{asset}.csv", index_col="date", parse_dates=True,
                       float_precision="round_trip")


def verify_references(core, wide, archive, supplemental, fetch):
    # Read public source excerpts captured separately from the Yahoo tape.
    # Only links and diagnostic counts enter the research tree.
    ref = json.loads((supplemental / "checked_sources.json").read_text())
    links = {}
    for key, report in ref.items():
        asset, event = key.split("_")
        path = core if (core / "bars" / f"{asset}.csv").exists() else wide
        x = read(path, asset).close.tail(120)
        day = dict(start=x.index[0], trough=x.idxmin(),
                   jump=x.pct_change().abs().idxmax(), end=x.index[-1])[event]
        values = set(re.findall(r"(?<![\d.])\d+\.\d+(?!\d)", report.replace(",", "")))
        assert f"{x.at[day]:.2f}" in values, key
        assert (day.strftime("%Y%m%d") in re.sub(r"\D", "", report) or
                day.strftime("%b %d %Y") in report.replace(",", "")), key
        links[key] = report.split("URL: ")[1].splitlines()[0]
    for asset in ("N225", "TAIEX"):
        x = read(core, asset).close.tail(120)
        day = x.pct_change().abs().idxmax()
        official = _supplement(asset, archive / asset, day, fetch).close
        common = official.to_frame("publisher").join(x).dropna()
        assert day in common.index and len(common) >= 5
        assert np.isclose(official.at[day], x.at[day], atol=.006, rtol=0)
        print(asset, "same observations to rounding",
              np.isclose(common.close, common.publisher, atol=.006, rtol=0).sum(), len(common))
    print("Reference closes confirmed", len(links) + 2)
    return links


def inspect(raw, folder, cutoff, twin=None, notes=None, core=None, references=None, fetch=False):
    cov = pd.read_csv(folder / "coverage_extended.csv").set_index("asset")
    assert cov.index.is_unique and set(cov.index) == {m.asset for m in MARKETS}
    valid = cov.loc[cov.n > 0]
    diagnostics = []
    for k, entry in valid.iterrows():
        x = read(folder, k)
        assert x.index.is_unique and x.index.is_monotonic_increasing
        assert x.close.gt(0).all() and np.isfinite(x.close).all()
        assert len(x) == entry.n and str(x.index[0].date()) == entry["first"]
        assert str(x.index[-1].date()) == entry["last"]
        assert (entry.status == "fresh") == (entry["last"] == entry.expected)
        assert (pd.to_datetime(x.available_utc, utc=True) <= cutoff).all()
        path = Path("bars") / f"{k}.csv"
        if twin:
            assert (folder / path).read_bytes() == (twin / path).read_bytes()
        jumps = x.close.pct_change().abs()
        days = x.index.to_series().diff().dt.days
        diagnostics.append(dict(asset=k, max_gap_days=int(days.max()), max_jump=jumps.max(),
            largest_day=jumps.idxmax().date(), last_gap_days=days.iat[-1],
            sha256=sha256((folder / path).read_bytes()).hexdigest()))
    if twin:
        for key in ("sources_extended", "cleaning_extended", "gas_rolls", "coverage_extended"):
            name = f"{key}.csv"
            assert (folder / name).read_bytes() == (twin / name).read_bytes()
    diag = pd.DataFrame(diagnostics).set_index("asset")
    diag.to_csv(folder / "cash_extended_diagnostics.csv")
    archive = raw / cutoff.strftime("%Y%m%dT%H%M%SZ")
    gas = gas_curve(archive, False)
    ng = read(folder, "NATGAS")
    rolls = pd.read_csv(folder / "gas_rolls.csv", float_precision="round_trip",
                        parse_dates=["expiry", "old_session", "new_session", "pair_day"])
    assert (rolls.expiry < rolls.new_session).all() and (rolls.old_session <= rolls.expiry).all()
    assert (rolls.pair_day.fillna(rolls.expiry) <= rolls.expiry).all()
    assert np.allclose(ng.close, ng.unscaled_close * ng.raw_to_adjusted, rtol=1e-14)
    check = []
    for row in rolls.itertuples():
        if row.method == "open_link":
            assert np.isclose(ng.at[row.old_session, "close"], ng.at[row.new_session, "open"], rtol=1e-14)
        else:
            pair = gas.loc[row.pair_day]
            assert np.isclose(row.link, pair.f1 / pair.f2, rtol=1e-14)
            days = gas.f1.dropna().index
            within = days[days.to_period("M") == row.expiry.to_period("M")]
            check.append(within[-3] == row.expiry)
    methods = rolls.method.value_counts()
    print(f"Verified {len(valid)} panels and {len(rolls)} gas rolls.")
    missing = cov.loc[cov.status == "unavailable"]
    sources = pd.read_csv(folder / "sources_extended.csv")
    wanted = sources.loc[sources.key.isin(missing.index), ["key", "url", "status"]].copy()
    wanted["suggested_file"] = wanted.key + ".csv"
    wanted.to_csv(folder / "cash_wanted.csv", index=False)
    if references and core:
        links = verify_references(core, folder, references / "reference", references, fetch)
        if notes:
            notes.write_text(f"""# Additional index, sector, credit and commodity histories

The wider adapter checks {len(cov)} identifiers. It retained {len(valid)} series, with {int(valid.status.eq("fresh").sum())} current at their own local cutoffs. The public chart replies for {len(missing)} identifiers lacked usable history or the requested instrument. Coverage names both the ticker and its instrument type. No spot FX enters this adapter.

## Interpreting the histories

- Cash benchmarks are the named index in its native currency. Index publishers can backfill history or revise definitions. In particular, the S&P real estate history predates its separate sector classification. The KBW regional bank index begins at {cov.at["KRX", "first"]} after two unexplained changes of scale. Other products do not fill holes in this series.
- ETFs use the split-adjusted closing price without reinvestment. Each remains a separate product. The eleven Select Sector SPDRs cover the US sectors. IGV and XSW provide software exposure. LQD and HYG are bond fund prices with rate and credit sensitivity. The semiconductor fund SMH begins after the [HOLDRS exchange](https://www.vaneck.com/distributions/etfs/smh-holdrs-transaction-tax-information-Dec2011-pdf/). Earlier products sharing a ticker are excluded.
- The [Dow industrial history]({HISTORICAL["DJI"][1]}) begins with the industrial series identified in its [documentation](https://vincentarelbundock.github.io/Rdatasets/doc/stevedata/DJIA.html). Saturday observations are retained. Its largest closure gap spans {int(diag.at["DJI","max_gap_days"])} calendar days. The direct exchange chart takes over at its first usable date. No missing day is interpolated.
- [Coin Metrics PriceUSD]({HISTORICAL["BTCUSD"][1]}) extends bitcoin before the exchange chart. Exchange composition and endpoint conventions differ somewhat. Coverage reports the overlap test. Full UTC days include weekends. The final admitted date is {cov.at["BTCUSD", "last"]}.
- NYMEX natural gas uses [EIA F1]({GAS.format(1)}) and [F2]({GAS.format(2)}) through {gas.f1.last_valid_index().date()}. {cov.at["NATGAS","detail"].split("Continuous adjusted gas. ")[-1]} The [NYMEX rule](https://www.cmegroup.com/rulebook/NYMEX/2/220.pdf) uses three business days before the delivery month. Approximate this using regular US exchange holidays. The third-last observed monthly EIA close matches in {sum(check)} of {len(check)} months. As in [WTI](cash_notes.md), the forward scale uses {methods.get("expiry",0)} same-day settlement ratios, {methods.get("prior_pair",0)} earlier pairs and {methods.get("open_link",0)} roll-night open links. Open links suppress real overnight moves too. This is a continuous index. The separate unscaled column holds the raw quote. Silver retains vendor rolls.

## Quote verification

The [Yonhap starting observation]({links["KOSPI_start"]}), [Bank of Korea local trough]({links["KOSPI_trough"]}), [largest daily move]({links["KOSPI_jump"]}) and [last close]({links["KOSPI_end"]}) all agree at two decimals with the KOSPI observations in the recent 120 sessions. Separate checks of the largest absolute daily changes matched the closes in [SPX]({links["SPX_jump"]}), [NDX]({links["NDX_jump"]}), [SOX]({links["SOX_jump"]}), [Nikkei](https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_en.csv) and [TWSE](https://www.twse.com.tw/rwd/en/TAIEX/MI_5MINS_HIST?response=json). Independent quote checks cover these specific dates only.

Two intraday charts ended before the final auction. For [KOSDAQ]({links["KOSDAQ_end"]}) and [NZX50]({links["NZX50_end"]}), both next-session prior-close fields matched the published closing reports. No quote traded in the subsequent session was used.

The replay audit in `code/cash_extended_audit.py` compares dates, counts, roll links, endpoint availability and byte-level replay outputs. The optional source comparison also uses private snapshots of public reference reports. Raw prices stay outside the repository.
""")
    return diag


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("raw", "folder", "cutoff"):
        p.add_argument(name, type=pd.Timestamp if name == "cutoff" else Path)
    for name in ("twin", "notes", "core", "references"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--fetch", action="store_true")
    inspect(**vars(p.parse_args()))
