"""Recreate the D16 USD spread inputs with pinned public sources. Run this first."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
import json
from subprocess import check_output
from urllib.request import Request, build_opener

from common import D, CACHE, Direct, FED, fetch, END, AUDIT, h15
import numpy as np
import pandas as pd
import pandas_market_calendars as pmc

D16 = "173b257d30600dd44e8abeda7598ecd012220f6b"
ROOT = D / ".cache/t04_src"
ROOT.mkdir(exist_ok=True)
C = D / "cases"
ALL = pmc.get_calendar("SIFMA_US").valid_days("1996-12-01", "2027-01-31").tz_localize(None)
I = ALL[ALL <= END]
TENORS = [10, 5, 30]


def original(name):
    path = f"{D16}:research/d16/details/t07_{name}.csv"
    return check_output(["git", "show", path], cwd=D)


def d16(name, **kw):
    return pd.read_csv(BytesIO(original(name)), **kw)


def save(frame, name):
    frame.to_csv(C / f"t04_{name}.csv", float_format="%.9g", index=False)


def acquire(name, url):
    path = ROOT / name
    if name == "H15.zip":
        path = fetch(name, FED)
    assert url.startswith("https://") and path.parent in [ROOT, CACHE]
    meta = path.with_name(name + ".meta")
    if not path.exists():
        req = Request(url, headers={"User-Agent": "D17-public-research/1.0", "Accept": "*/*"})
        with build_opener(Direct).open(req, timeout=60) as response:
            data = response.read()
        info = dict(file=name, url=url, fetched=datetime.now(UTC).isoformat(timespec="seconds"),
                    sha256=sha256(data).hexdigest())
        path.write_bytes(data)
        meta.write_text(json.dumps(info))
    doc = json.loads(meta.read_text())
    assert doc["url"] == url and doc["sha256"] == sha256(path.read_bytes()).hexdigest()
    return doc


def source_table():
    a, b = d16("sources"), d16("shared")
    need = ["swap.xlsx", "swap-source.md", "evirtz-doc.md", "H15.zip", "extrap.csv",
            "dtcc_2024.csv", "dtcc_2025.csv", "dtcc_2026.csv", "tape_README.md", "nfp_first-print.csv", "annual.txt",
            "bis_liftoff.html"]
    return pd.concat([a[a.file.isin(need)], b[b.file.str.startswith("par-yield-")]])


def download():
    table = source_table()
    with ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(acquire, table.file, table.url))
    sources = pd.DataFrame(rows)
    sources["D16_sha256"] = table.sha256.to_numpy()
    sources["byte_match"] = sources.sha256 == sources.D16_sha256
    print(sources[["file", "byte_match"]])
    assert set(sources.loc[~sources.byte_match, "file"]) <= {"par-yield-curve-rates-2026.csv", "H15.zip"}
    save(sources, "sources")


INPUTS = "55fe61521967e75be12c27cf8aa4107548578d0a"
NFP_FILE = "us_surveys/us_calendar_tradingview_20261226.csv"
FEED = "DTCC Public Price Dissemination, CFTC cumulative rates reports (pddata.dtcc.com)"


def treasury():
    frames = []
    for f in sorted(ROOT.glob("par-yield-curve-rates-*.csv")):
        z = pd.read_csv(f, index_col=0)
        z.index = pd.to_datetime(z.index, format="%m/%d/%Y")
        z.columns = z.columns.str.lower()
        frames.append(z[["5 yr", "10 yr", "20 yr", "30 yr"]].astype(float))
    z = pd.concat(frames).sort_index().reindex(I)
    z.columns = ["Y5", "Y10", "Y20", "Y30direct"]
    f = pd.read_csv(ROOT / "extrap.csv", index_col=0)
    f.index = pd.to_datetime(f.index, format="%m/%d/%Y")
    f = f.reindex(I)
    proxy = (f.iloc[:, -2] + f.iloc[:, -1]).where(z.Y30direct.isna())
    assert proxy.count() == 994
    assert (z.Y20 - f.iloc[:, -2]).where(proxy.notna()).abs().max() < .011
    z["Y30"] = z.Y30direct.combine_first(proxy)
    assert z[["Y5", "Y10", "Y30"]].notna().all(axis=None)
    # 30 Dec is the sole addition since D16. Keep D16's denominator immutable.
    annual = "par-yield-curve-rates-2026.csv"
    lines = (ROOT / annual).read_bytes().splitlines(True)
    old = b"".join([lines[0]] + [line for line in lines[1:] if line[:10] <= b"12/29/2026"])
    assert sha256(old).hexdigest() == source_table().set_index("file").at[annual, "sha256"]
    return z


def dates(y10):
    assert sha256(original("calendar") + original("press")).hexdigest() == (
        "c50b448cf40b883ce73b3b19c27d20ba987334faa9d2950d7388a528192c19f9")
    cal = d16("calendar", parse_dates=["start", "S1", "S5", "S10", "jobs_date"])
    cal = cal.loc[cal.event == "month"].reset_index(drop=True)
    assert len(cal) == 349
    for h in [1, 4, 5, 6, 10]:
        first = ALL.searchsorted(pd.PeriodIndex(cal.month, freq="M").start_time)
        assert (ALL[first-1] == cal.start).all()
        if f"S{h}" in cal:
            assert (ALL[first+h-1] == cal[f"S{h}"]).all()
        cal[f"S{h}"] = ALL[first+h-1]
    # D16 uses actual release dates in history. Do not call this a vintage signal.
    fir = pd.read_csv(ROOT / "nfp_first-print.csv", parse_dates=["published"]).published
    obs = cal[cal.month <= "2026-11"]
    assert set(fir[fir >= "1998-01-01"]) == set(obs.jobs_date.dropna())
    dated = pd.read_csv(BytesIO(check_output(["git", "show", f"{INPUTS}:{NFP_FILE}"], cwd=D)))
    payrolls = dated[dated.title.eq("Non Farm Payrolls")].date
    assert {"2027-01-08T13:30:00.000Z", "2026-12-04T13:30:00.000Z"} <= set(payrolls)
    assert (cal.jobs_5 == ((cal.start < cal.jobs_date) & (cal.jobs_date <= cal.S5))).all()
    d = 100 * (y10 - y10.rolling(50).mean())
    np.testing.assert_allclose(cal.distance_10y_MA50_bp, d.reindex(cal.start), atol=1e-6)
    cal["year"] = cal.month.str[:4].astype(int)
    cal["jan"] = cal.month.str.endswith("-01")
    cal["above"] = cal.distance_10y_MA50_bp.gt(0).where(cal.status == "complete").astype("boolean")
    cal["d16_gate"] = cal.jobs_5 & cal.above
    return cal


def build(z, n, lib, sofr):
    # All raw rates and CMT in percent, spreads in bp.
    libcol = {5: 3, 10: 5, 30: 7}[n]
    old = h15(f"RIFLDIY{n:02d}_N.B").reindex(I)
    recent = lib.set_index(f"Date.{libcol}")[f"IRS_{n}y_LIBOR"].dropna().astype(float)
    assert not recent.index.hasnans and recent.index.is_unique and sofr.index.is_unique
    libor = old.where(I <= "2016-10-28", recent.reindex(I))
    z[f"Fed{n}"] = old
    z[f"Xlib{n}"] = recent.reindex(I)
    z[f"Xois{n}"] = sofr[f"IRS_{n}yrs_SOFR"].astype(float).reindex(I)
    for label, quote in [("LIB", libor), ("OIS", z[f"Xois{n}"]), ("F15_", old),
                         ("evirtz_", z[f"Xlib{n}"])]:
        z[label + str(n)] = (100 * (quote - z[f"Y{n}"])).round(8)


def move(x, h, starts):
    """The D16 all-session test. A single missing observation voids the path."""
    full = x.rolling(h+1).count().eq(h+1)
    return x.diff(h).where(full).shift(-h).round(6).reindex(starts).to_numpy()


def reproduce(z, cal, n):
    orig = d16("paths")
    previous = d16("pre")
    rows = []
    for label in ["Swap", "LIB", "OIS", "F15_", "evirtz_"]:
        asset = label + str(n)
        ref = orig[(orig.asset == asset) & (orig.kind != "Labor")]
        p = previous[(previous.asset == asset) & (previous.kind != "Labor")]
        assert list(ref.month) == list(cal.month) == list(p.month)
        for s, g in cal.groupby(np.where(cal.year <= 2021, "LIB", "OIS") if label == "Swap"
                                else [label] * len(cal)):
            a = s + str(n)
            assert ref.set_index("month").loc[g.month].series.eq(a).all()
            for field, sample, series in [("pre_close", p, z[a].reindex(g.start) / 100)] + [
                    (f"bp{h}", ref, move(z[a], h, g.start)) for h in [1, 2, 5, 10]]:
                orig_values = sample.set_index("month").loc[g.month, field].to_numpy()
                np.testing.assert_allclose(series, orig_values, rtol=6e-7, atol=1e-8)
                rows.append(dict(asset=asset, source=a, field=field, starts=len(g),
                                 observed=np.isfinite(orig_values).sum(), holes=np.isnan(orig_values).sum(),
                                 match_including_missing=True))
    # Verify counts separately to catch confusion between "all" and "other".
    mixed = np.where(cal.year <= 2021, move(z[f"LIB{n}"], 5, cal.start),
                     move(z[f"OIS{n}"], 5, cal.start))
    test = d16("comparison")
    for gate, key, bucket in [(cal.status.eq("complete"), "none", "all"),
                              (cal.d16_gate.fillna(False), "jobs5_and_10y", "yes_above")]:
        r = test[(test.asset == f"Swap{n}") & (test.split == key) &
                 (test.bucket == bucket) & (test.h == 5)].iloc[0]
        for side, keep in [("jan", cal.jan), ("other", ~cal.jan), ("all", True)]:
            x = mixed[(gate & keep).to_numpy(dtype=bool) & np.isfinite(mixed)]
            result = [len(x), sum(x > 0), sum(x < 0), sum(x == 0), np.median(x)]
            np.testing.assert_allclose(result, [r[f"{side}_{k}"] for k in
                                     ["n", "up", "down", "flat", "median_bp"]], atol=1e-6)
            print(n, key, side, result)
    return rows


def replay():
    download()
    z = treasury()
    cal = dates(z.Y10)
    lib, sofr = (pd.read_excel(ROOT / "swap.xlsx", sheet_name=sheet, index_col=idx)
                 for sheet, idx in [("LIBOR", None), ("SOFR", 0)])
    build(z, 10, lib, sofr)
    checked = reproduce(z, cal, 10)
    # Only extend after every original 10y month and the exact condition match.
    build(z, 30, lib, sofr)
    checked += reproduce(z, cal, 30)
    save(pd.DataFrame(checked), "replay")
    build(z, 5, lib, sofr)
    return z, cal


EXTRA = {
    "alt.xlsx": "https://raw.githubusercontent.com/evirtz/us-swap-spread-strategies/"
                "28d86c6f39304a75f227a5101f7b8ad28bfc18f7/data/raw/"
                "US_Daily_Raw_Final_Models_With%20Libor.xlsx",
    "method.html": "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
                   "TextView?type=daily_treasury_yield_curve",
    "fed_notes.html": "https://www.federalreserve.gov/feeds/h15.html",
    "fed_advice.html": "https://www.federalreserve.gov/releases/h15/h15_technical_qa.htm",
    "dtcc_last.json": "https://api.github.com/repos/closeofbusiness/market-plumbing/commits?"
                      "path=data/swap_tape/ledger_2026.csv&per_page=1&until=2026-12-30T23:59:59Z",
}


def audit(z, cal):
    """No source extension or replacement across benchmarks."""
    extra = [acquire(k, v) for k, v in EXTRA.items()]
    assert json.loads((ROOT / "dtcc_last.json").read_bytes())[0]["sha"] in (
        source_table().set_index("file").at["dtcc_2026.csv", "url"])
    save(pd.concat([pd.read_csv(C / "t04_sources.csv"), pd.DataFrame(extra)]), "sources")
    ledger = pd.concat([pd.read_csv(ROOT / f"dtcc_{year}.csv", comment="#", parse_dates=["date_utc"])
                        for year in [2024, 2025, 2026]])
    # Verify the suspicious 5y column against short-tenor columns, then quarantine it.
    sheets = pd.read_excel(ROOT / "swap.xlsx", sheet_name="SOFR", index_col=0)
    dup = pd.DataFrame({"row": True, "date": sheets.index,
                        "duplicates_1m_3m_6m": sheets[["IRS_1m_SOFR", "IRS_3m_SOFR", "IRS_6m_SOFR"]]
                        .eq(sheets.IRS_5yrs_SOFR, axis=0).any(axis=1)})
    check = dup.groupby(dup.date.dt.year)[["row", "duplicates_1m_3m_6m"]].sum()
    assert check.duplicates_1m_3m_6m.sum() == 1286
    save(check.rename_axis("year").reset_index(), "5y_quality")
    alt = pd.read_excel(ROOT / "alt.xlsx", sheet_name="SOFR", index_col=0)
    z["Direct10"] = alt["10yr swap spreads"].dropna().reindex(I)
    overlap = []
    for n in TENORS:
        valid = ledger[(ledger.measure == "swap_spread") & ledger.tenor_y.eq(str(n)) &
                       ledger.status.eq("ok") & ledger.n.ge(10)]
        z[f"Tape{n}"] = valid.set_index("date_utc").spread_quoted_bp.reindex(I)
        full = ledger[(ledger.measure == "swap_spread") & ledger.tenor_y.eq(str(n)) &
                      ledger.n_fullday.ge(10)]
        z[f"FullUTC{n}"] = full.set_index("date_utc").fullday_quoted_bp.reindex(I)
        for label, diff in [
            ("LIBOR Fed vs workbook", (z[f"Fed{n}"] - z[f"Xlib{n}"]) * 100),
            ("SOFR workbook vs " + FEED, z[f"OIS{n}"] - z[f"Tape{n}"])
        ]:
            x = diff.dropna().abs()
            overlap.append(dict(tenor=n, comparison=label, first=x.index.min(), last=x.index.max(),
                                n=len(x), mean_abs_bp=x.mean(), p95_abs_bp=x.quantile(.95)))
    save(pd.DataFrame(overlap), "overlap")
    z.rename(columns={"Xois5": "Rejected_Xois5", "OIS5": "Rejected_OIS5"}, inplace=True)
    records = []
    for key, x in z.items():
        first, last = x.first_valid_index(), x.last_valid_index()
        for day in AUDIT:
            state = "closed" if day not in I else "unknown" if pd.isna(x[day]) else "observed"
            records.append(dict(market=key, date=day, status=state, value=x.get(day),
                                unit="pct" if key.startswith(("Y", "Fed", "X", "Rejected_X")) else "bp",
                                first=first, last=last, internal_blanks=x.loc[first:last].isna().sum(),
                                source=FEED if key.startswith(("Tape", "FullUTC")) else "see t04_sources.csv"))
    save(pd.DataFrame(records), "audit")
    ref = z.Y10
    latest = pd.DataFrame({
        "date": I, "y10_pct": ref.values,
        "MA50_pct": ref.rolling(50).mean().values,
        "distance_bp": (100 * (ref - ref.rolling(50).mean())).values,
        "next_close_must_exceed_pct": ref.rolling(49).mean().values,
        "LIB_spread_bp": z.LIB10.values, "SOFR_spread_bp": z.OIS10.values})
    save(latest[latest.date >= AUDIT[0]], "today")
    print(latest.tail(1).to_string(index=False))
    screens = []
    for kind in ["comparison", "state"]:
        x = d16(kind)
        for asset, g in x.groupby("asset"):
            screens.append(dict(d16_table=kind, asset=asset, specifications=len(g),
                                nonempty_January_tails=g["tail"].count()))
    save(pd.DataFrame(screens), "prior_search")
    # The dated futures snapshot is contextual. Do not extend it into a live estimate.
    position = d16("audit", parse_dates=["date"])
    position = position.loc[position.market.eq("TFF 043602"),
                            ["date", "value_pct_or_contracts", "status", "source_or_position_date"]]
    position = position.set_index("date").reindex(AUDIT)
    position.loc[END, "status"] = "beyond_D16_snapshot_unknown"
    save(position.rename_axis("date").reset_index(), "position")
    # Use D16's dated headline audit. Each item was available after the signal.
    press = d16("press", parse_dates=["date"])
    p = cal[cal.jan].merge(press.loc[press.date.dt.month.eq(1)].assign(year=press.date.dt.year),
                           how="left", on="year")
    p["reported_NY_day"] = p.date - pd.to_timedelta(p.source.eq("CLS").astype(int), unit="D")
    p["in_S1_S5"] = (p.reported_NY_day.between(p.S1, p.S5)
                     .where(p.reported_NY_day.notna()).astype("boolean"))
    p["pre_entry_signal"] = False
    save(p[["month", "start", "S1", "S5", "d16_gate", "date", "reported_NY_day", "in_S1_S5",
            "source", "item", "reported", "excluded_because", "pre_entry_signal"]], "issuance")


if __name__ == "__main__":
    frame, roster = replay()
    audit(frame, roster)
