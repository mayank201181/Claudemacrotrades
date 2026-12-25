"""Private historical research inputs from the staged JST Macrohistory R6 file.

Data and adaptations: CC BY-NC-SA 4.0. No commercial redistribution.
Citations: Jordà, Schularick & Taylor (2017) and Jordà, Knoll, Kuvshinov,
Schularick & Taylor (2019). See phase2/jst_sources.md for the terms.
Only historical reference years enter this extractor. No forecasting code.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

FILENAME = "JSTdatasetR6.dta"
SOURCE = "https://www.macrohistory.net/database/"
LICENCE = "CC BY-NC-SA 4.0"
RATES = ("stir", "ltrate")
EQUITY_FLAGS = ("eq_tr_interp", "eq_capgain_interp", "eq_dp_interp")
HOUSING_FLAGS = ("rent_ipolated", "housing_capgain_ipolated")
# IDs, panel columns, units for changes, human names, source definitions.
TAPES = (
    ("GDPG", "real_gdp_growth_pct", "pp", "real GDP growth",
     "Growth of rgdpmad times pop. Historical boundary changes matter."),
    ("INFL", "inflation_pct", "pp", "consumer inflation",
     "Annual percentage change in cpi, using consecutive observations."),
    ("INVEST", "investment_gdp_pct", "pp", "investment / GDP",
     "iy times 100. Economy-wide investment, including varying historical definitions."),
    ("DEBT", "debt_gdp_pct", "pp", "public debt / GDP", "debtgdp times 100."),
    ("FISCAL", "fiscal_gdp_pct", "pp", "fiscal balance / GDP",
     "100 times revenue less expenditure divided by nominal gdp. Negative denotes deficit."),
    ("SHORT", "short_rate_bp", "bp", "short rate", "stir in percent per annum, multiplied by 100."),
    ("LONG", "long_rate_bp", "bp", "long yield", "ltrate in percent per annum, multiplied by 100."),
    ("SLOPE", "slope_bp", "bp", "long less short yield",
     "100 times ltrate less stir on common reference years. Instruments vary."),
    ("FX", "fx_lcu_usd", "%", "local units per US dollar",
     "xrusd as supplied, including historical currency scales and fixed-rate periods."),
    ("HOUSE", "house_price", "%", "nominal house prices",
     "hpnom nominal price index, separate from total returns."),
    ("EQTR", "equity_tr_index", "%", "nominal equity total return index",
     "Constructed from eq_tr excluding flagged interpolations. Index restarts after gaps."),
    ("HTR", "housing_tr_index", "%", "nominal housing total return index",
     "Constructed from housing_tr excluding flagged capital or rental interpolation. Index restarts after gaps."),
)


def _growth(x, frame):
    """Percentage change requiring an adjacent reference year in this country."""
    prior = x.shift()
    same = frame.iso.eq(frame.iso.shift()) & frame.year.diff().eq(1)
    return 100.0 * (x / prior - 1.0).where(same & x.gt(0) & prior.gt(0))


def _compound(frame, name, column, flags):
    """Each run starts immediately before its first valid return, without a fake price row."""
    interpolated = frame[list(flags)].eq(1).any(axis=1)
    r = frame[column].mask(interpolated)
    if r.le(-1).any() or not np.isfinite(r.dropna()).all():
        raise ValueError(f"Invalid nominal gross factor for {name}")
    valid = r.notna()
    restart = valid & (~valid.shift(fill_value=False) |
                       frame.iso.ne(frame.iso.shift()) | frame.year.diff().ne(1))
    segment = restart.groupby(frame.iso).cumsum().where(valid).astype("Int64")
    idx = (1.0 + r).groupby([frame.iso, segment], sort=False).cumprod() * 100.0
    if not valid.equals(idx.notna()) or not np.isfinite(idx.dropna()).all():
        raise ValueError("Invalid annual index")
    retained = valid & ~restart
    if not np.allclose((idx / idx.shift())[retained], (1 + r)[retained], rtol=1e-12, atol=1e-12):
        raise ValueError("A return series crosses a gap")
    return {name + "_return_pct": r * 100.0,
            name + "_tr_index": idx,
            name + "_run": segment,
            name + "_interpolation_flag": interpolated.astype(int)}


def normalize(src: Path):
    # The published download has an Excel-looking filename, but its staged
    # bytes contain a Stata file. Stata missing values remain missing.
    frame = pd.read_stata(src, convert_categoricals=False).sort_values(
        ["iso", "year"], ignore_index=True)
    required = {"country", "year", "iso", "pop", "rgdpmad", "gdp", "cpi", "iy",
                "debtgdp", "revenue", "expenditure", "ca", "tloans", "tbus",
                "unemp", "xrusd", "hpnom", "eq_tr", "housing_tr", "crisisJST",
                "peg", *RATES, *EQUITY_FLAGS, *HOUSING_FLAGS}
    if required - set(frame.columns):
        raise ValueError(f"Missing R6 fields {sorted(required - set(frame.columns))}")
    if frame.duplicated(["iso", "year"]).any() or frame[["iso", "year", "country"]].isna().any().any():
        raise ValueError("Invalid JST country-year key")
    if not frame.iso.str.fullmatch("[A-Z]{3}").all() or frame.groupby("iso").country.nunique().ne(1).any():
        raise ValueError("Inconsistent JST country codes")
    if not frame.year.eq(frame.year.astype(int)).all():
        raise ValueError("Unexpected reference year")
    frame["year"] = frame.year.astype(int)
    for field in required - {"year", "country", "iso"}:
        frame[field] = frame[field].astype("float64")
    for field in ("cpi", "rgdpmad", "pop", "hpnom", "gdp", "xrusd"):
        if frame[field].le(0).any():
            raise ValueError(f"Nonpositive {field} in source")
    for field in (*EQUITY_FLAGS, *HOUSING_FLAGS, "peg", "crisisJST"):
        if not frame[field].dropna().isin([0, 1]).all():
            raise ValueError(f"Unexpected {field} in source")
    df = frame[["year", "country", "iso"]].copy()
    df.insert(1, "date", frame.year.astype(str) + "-01-01")
    # Real per-capita output uses Maddison's PPP series throughout. No splice
    # with the alternative index. Population scaling cancels in growth rates.
    df["population_growth_pct"] = _growth(frame["pop"], frame)
    df["real_gdp_per_capita_growth_pct"] = _growth(frame.rgdpmad, frame)
    df["real_gdp_growth_pct"] = _growth(frame.rgdpmad * frame["pop"], frame)
    df["inflation_pct"] = _growth(frame.cpi, frame)
    df["investment_gdp_pct"] = 100.0 * frame.iy
    df["debt_gdp_pct"] = 100.0 * frame.debtgdp
    for field, stem in [("ca", "current_account"), ("tloans", "credit"), ("tbus", "business_credit"),
                        ("revenue", "revenue"), ("expenditure", "expenditure")]:
        df[stem + "_gdp_pct"] = 100.0 * frame[field] / frame.gdp
    df["fiscal_gdp_pct"] = 100.0 * (frame.revenue - frame.expenditure) / frame.gdp
    df["unemployment_pct"] = frame.unemp
    df["short_rate_bp"] = 100.0 * frame.stir
    df["long_rate_bp"] = 100.0 * frame.ltrate
    df["slope_bp"] = df.long_rate_bp - df.short_rate_bp
    df["crisis"] = frame.crisisJST
    df["peg"] = frame.peg
    df["fx_lcu_usd"] = frame.xrusd.mask(frame.iso.eq("USA"))
    df["house_price"] = frame.hpnom
    for name, col, flags in [("equity", "eq_tr", EQUITY_FLAGS), ("housing", "housing_tr", HOUSING_FLAGS)]:
        for k, v in _compound(frame, name, col, flags).items():
            df[k] = v
    return df


def _ranges(years):
    """Display exact interruptions without creating rows in the private tapes."""
    years = sorted(years)
    spans = []
    for y in years:
        if not spans or y != spans[-1][1] + 1:
            spans.append([y, y])
        else:
            spans[-1][1] = y
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in spans)


def build(staged: Path, target: Path):
    """Return series coverage. The private panel and annual tapes stay outside Git."""
    panel = normalize(Path(staged) / FILENAME)
    target = Path(target)
    folder = target / "annual"
    folder.mkdir(exist_ok=True, parents=True)
    panel.to_csv(target / "jst_panel.csv", index=False, float_format="%.17g")
    records = []
    for iso, group in panel.groupby("iso", sort=True):
        country = group.country.iat[0]
        for stem, field, unit, name, note in TAPES:
            asset = f"JST_{iso}_{stem}_A"
            usable = group.loc[group[field].notna(), ["year", "date", field]]
            first = last = ""
            if len(usable):
                first, last = usable.date.iloc[0], usable.date.iloc[-1]
                years = set(usable.year.astype(int))
                holes = set(range(min(years), max(years) + 1)) - years
                if holes:
                    note += " Internal gaps in " + _ranges(holes) + "."
                if stem in ("EQTR", "HTR"):
                    runs = group["equity_run" if stem == "EQTR" else "housing_run"].nunique()
                    note += f" Separate runs {runs}."
                usable.rename(columns={field: "close"})[["date", "close"]].to_csv(
                    folder / (asset + ".csv"), index=False, float_format="%.17g")
            elif iso == "USA" and stem == "FX":
                note = "US dollar is the numeraire. Constant identity omitted."
            else:
                note += " No valid source observations."
            records.append(dict(asset=asset, frequency="annual", unit=unit,
                                name=f"{country} {name}", source=SOURCE,
                                detail=f"JST R6, {LICENCE}. {note}", first=first, last=last, n=len(usable)))
    ledger = pd.DataFrame(records)
    ledger.to_csv(target / "coverage_jst.csv", index=False)
    return ledger


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("staged", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    print("Staged JST SHA-256", sha256((args.staged / FILENAME).read_bytes()).hexdigest())
    print(build(**vars(args)).groupby("unit").n.agg(["size", "sum"]))
