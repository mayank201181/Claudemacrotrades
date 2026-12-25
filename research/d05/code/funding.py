"""D05 §7. From research/d05, after prices.py, run python code/funding.py.

Use the NY Fed effective-date calendar for the last five funding days. Index
SOFR and both GC fixings by *availability* for the conditioning step only.
No rates, gaps or repo takedowns are filled. Public source receipts include the
as-fetched digest of rolling Board releases. Verify the selected observations
separately as those releases can roll without changing this study.

Input dates and conventions
* SOFR, BGCR (broad GC) and TGCR (tri-party GC) are effective-date rates in %.
  A fixing becomes usable on the following observed NY Fed business date.
  This rule models the publication lag without claiming historical first-release
  vintages. Omit the 18 Dec 2026 fixing, unavailable at the 18 Dec NY close.
* The administered rate uses the same effective date as the fixing. It is IOER
  through 28 Jul 2021 and IORB since. The standing facility postdates the
  earlier repo programmes. Retain pre-launch total awards when reported,
  but never include them in standing usage. RPONTTLD is total overnight repo,
  all collateral, used as a same-day proxy from 29 Jul 2021. A tiny test
  transaction also counts. Never infer zero when an award is absent.
* The H.4.1 Wednesday stock agrees with 274 of 277 published overlapping
  operation-day totals. Differences in USD bn (operations less stock) were
  +0.007 on 2023-03-22, -0.057 on 2024-09-25 and -0.067 on 2026-10-21.
  The full USD 74.6bn on 31 Dec 2025 matches. No stock replaces a flow.
* Levels and changes in the event files are bp for SOFR over reserve, % and
  bp respectively for BGCR and TGCR, USD bn for standing usage. to_last
  and to_peak start at the last known observation at the pre-event close
  and end at the final fixing and maximum in the final five, respectively.
  last_to_first_jan runs from the final fixing to the first January fixing.
  RV uses changes. Zero trailing median leaves the ratio undefined.
* The separate Dec 18 comparison uses the last NY funding close on or
  before that date, not the later eve of the five-day event. Its same-day
  repo figure cannot be paired with that day's as-yet unpublished fixing.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import os
import re
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from common import nearest, split, states

WORK, CODE = Path("work/funding"), Path("code")
CUT = pd.Timestamp("2026-12-18")
FIX = pd.Timestamp("2026-12-17")
LAUNCH = pd.Timestamp("2021-07-29")
YEARS = range(2018, 2026)
INK, TEAL, RUST, GRID = "#16324f", "#007f79", "#b34727", "#dce5eb"
RECEIPTS = CODE / "funding_sources.csv"


def save(x, label):
    first = [k for k in ["effective", "window", "turn_day", "state_series", "change_unit"]
             if k in x and not (label == "dec18" and k == "effective")]
    x = x[first + [k for k in x if k not in first]]
    x.to_csv(CODE / f"funding_{label}.csv", index=False, float_format="%.10g",
             date_format="%Y-%m-%d", lineterminator="\n")


def sources():
    files = {}
    (WORK / "pinned").mkdir(parents=True, exist_ok=True)
    for row in pd.read_csv(RECEIPTS).itertuples():
        host = urlparse(row.url).hostname
        assert row.url.startswith("https://") and host in {
            "www.federalreserve.gov", "www.bis.org", "raw.githubusercontent.com"}
        pin = host == "raw.githubusercontent.com"
        if pin:
            assert re.fullmatch(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/.+",
                                row.url, re.I)
            assert pd.Timestamp(row.commit_utc) <= pd.Timestamp("2026-12-18T22:00:00Z")
        dest = (WORK / "pinned" if pin else WORK) / row.file
        if not dest.exists():
            r = requests.get(row.url, timeout=60, allow_redirects=False)
            if r.status_code != 200 or (pin and sha256(r.content).hexdigest() != row.sha256):
                raise ValueError(f"Absent or changed public source {row.file} ({r.status_code})")
            dest.write_bytes(r.content)
        if pin and sha256(dest.read_bytes()).hexdigest() != row.sha256:
            raise ValueError(f"Changed archive {row.file}")
        files[row.file] = dest
    return files


def frb(files):
    """Access the Board, including the old IOER regime, on effective dates."""
    root = ET.fromstring(ZipFile(files["prates.zip"]).read("PRATES_data.xml"))
    rates = {}
    for s in root.findall(".//{*}Series"):
        rates[s.get("SERIES_NAME")] = pd.Series({
            pd.Timestamp(o.get("TIME_PERIOD")): float(o.get("OBS_VALUE"))
            for o in s.findall("./{*}Obs") if o.get("OBS_STATUS") == "A"})
    ioer = rates["RESBME_N.D"]
    iorb = rates["RESBM_N.D"]
    assert ioer.index.max() == LAUNCH - pd.Timedelta(days=1) and iorb.index.min() == LAUNCH
    reserve = pd.concat([ioer, iorb]).sort_index().loc["2018-04-02":CUT]
    assert reserve.index.is_unique and reserve.index.max() == CUT
    note = files["sofr26"].read_text()
    assert "interest rate paid on reserve balances to 4.15 percent, effective December 10, 2026" in note
    assert "standing overnight repurchase agreement operations at a rate of 4.25 percent" in note
    assert reserve.loc[CUT] == reserve.loc[FIX] == 4.15
    launch = files["srf21"].read_text()
    assert "July 28, 2021" in launch and "daily overnight repo operations" in launch
    return reserve


def h41_check(file, total):
    # H.4.1 is a Wednesday balance, not operation-day volume. Cross-check only.
    with ZipFile(file) as z:
        with z.open("H41_data.xml") as stream:
            use, weds = False, {}
            for phase, el in ET.iterparse(stream, events=["start", "end"]):
                tag = el.tag.split("}")[-1]
                if tag == "Series" and phase == "start":
                    use = el.get("SERIES_NAME") == "RESPPALGTRO_N.WW"
                    if use:
                        assert el.get("UNIT_MULT") == "1000000" and el.get("CURRENCY") == "USD"
                elif use and phase == "end":
                    if tag == "Obs" and el.get("OBS_STATUS") == "A":
                        weds[pd.Timestamp(el.get("TIME_PERIOD"))] = float(el.get("OBS_VALUE")) / 1000
                    elif tag == "Series":
                        break
                if phase == "end":
                    el.clear()
    gap = (total.loc[LAUNCH:] - pd.Series(weds)).dropna().round(3)
    assert gap.loc["2025-12-31"] == gap.loc["2026-12-16"] == 0
    assert len(gap) == 277
    assert gap[gap.ne(0)].rename(index=lambda z: z.strftime("%Y-%m-%d")).to_dict() == {
        "2023-03-22": .007, "2024-09-25": -.057, "2026-10-21": -.067}
    return gap


def series(file):
    x = pd.read_csv(file, index_col=0, parse_dates=[0], na_values=["."]).iloc[:, 0].dropna()
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x


def compare(a, b, count):
    gap = (a - b).dropna()
    assert len(gap) == count and gap.eq(0).all(), (a.name, count, len(gap), gap.abs().max())


def panel(files):
    manifest = json.loads(files["NYmanifest.json"].read_text())
    raw = files["NY.json"].read_bytes()
    assert manifest["sha256"] == sha256(raw).hexdigest() and manifest["n_bytes"] == len(raw)
    obs = pd.DataFrame(json.loads(raw)["refRates"])
    obs["effectiveDate"] = pd.to_datetime(obs.effectiveDate)
    obs = obs[obs.type.isin(["SOFR", "BGCR", "TGCR"])]
    rates = obs.pivot(index="effectiveDate", columns="type", values="percentRate").sort_index()
    rates["SOFR99"] = pd.to_numeric(obs[obs.type == "SOFR"].set_index(
        "effectiveDate").percentPercentile99, errors="coerce")
    assert rates.shape == (2133, 4) and rates.index.max() == pd.Timestamp("2026-10-15")
    parts = []
    for name, archive, n in [("SOFR", "viso.csv", 2132), ("BGCR", "vibg.csv", 945),
                             ("TGCR", "vitg.csv", 945), ("SOFR99", "vi99.csv", 2130)]:
        second = series(files[archive]).loc[:FIX]
        compare(rates[name], second, n)
        # Preserve explicit holes in the NY Fed's own full sample.
        extra = second[second.index > rates.index.max()]
        parts.append(pd.concat([rates[name], extra]).rename(name))
    data = pd.concat(parts, axis=1)
    assert data.index.is_unique and data.index.is_monotonic_increasing
    assert data.index.max() == FIX and len(data) == 2176
    assert data[["SOFR", "BGCR", "TGCR"]].notna().all().all()
    assert data.index.to_series().diff().dt.days.max() <= 4
    repo = series(files["rp.csv"]).loc[:CUT]
    update = json.loads(files["bh.json"].read_text())
    assert pd.Timestamp(update["updated"]) <= pd.Timestamp("2026-12-18T22:00:00Z")
    assert "RPONTTLD" in files["bhread.md"].read_text()
    for key, base, n in [("sofr", data.SOFR, 249), ("repo", repo, 249)]:
        sample = pd.DataFrame(update["series"][key])
        sample.index = pd.to_datetime(sample[0])
        assert sample.index.is_unique and sample.index.is_monotonic_increasing
        compare(base, sample[1], n)
        if key == "repo":
            repo = pd.concat([repo, sample[1].loc[sample.index > repo.index.max()]])
    assert repo.index.max() == CUT and (repo >= 0).all()
    gap = h41_check(files["h41xml.zip"], repo)
    assert repo.loc[LAUNCH:].index.equals(data.loc[LAUNCH:].index.append(pd.DatetimeIndex([CUT])))

    data.index.name = "effective"
    data["assumed_fix_publication"] = data.index[1:].append(pd.DatetimeIndex([CUT]))
    data = data.reindex(data.index.append(pd.DatetimeIndex([CUT])))
    data["reserve_type"] = np.where(data.index < LAUNCH, "IOER", "IORB")
    data["reserve"] = frb(files)
    assert data.reserve.notna().all()
    for f in ["SOFR", "BGCR", "TGCR"]:
        data[f + "_over_reserve_bp"] = (100 * (data[f] - data.reserve)).round(8)
    data["SOFR99_minus_SOFR_bp"] = (100 * (data.SOFR99 - data.SOFR)).round(8)
    data["overnight_repo_total_bn"] = repo
    data["standing_proxy_bn"] = repo.loc[LAUNCH:]
    data["h41_wed_total_gap_bn"] = gap
    assert data.loc[:FIX].SOFR.notna().all() and pd.isna(data.loc[CUT, "SOFR"])
    assert data.loc[data.index < LAUNCH, "standing_proxy_bn"].isna().all()
    return data


def study(frame):
    """D-5 close is before the final five fixing dates D-4...D.

    The last observable rate then has D-6 effective date. Use its published
    level as the reference for all changes. Repo use is observed same day,
    so its baseline is D-5. For SOFR1M contracts use reported net long minus
    short as money-market context only, including in the distance.
    """
    factors, splits, nearby = [], [], []
    turns = {y: frame.loc[str(y)].tail(5) for y in YEARS}
    daily = []
    for y, t in turns.items():
        assert len(t) == 5 and t.index.month.min() == 12
        daily.append(t.assign(window=str(y), turn_day=range(-4, 1)))
    now = frame.tail(6).assign(window="current", turn_day=np.nan)
    daily = pd.concat(daily + [now])
    assert daily.loc[daily.window != "current", "standing_proxy_bn"].count() == 25
    assert daily.loc[daily.window != "current", "SOFR"].count() == 40
    save(daily.rename_axis("effective").reset_index().rename(columns={
        "reserve": "reserve_pct", **{k: k + "_pct" for k in ["SOFR", "TGCR", "BGCR", "SOFR99"]}
    }), "daily")
    for key, kind, unit in [("SOFR_over_reserve_bp", "spread", "bp"),
                            ("BGCR", "yield", "bp"), ("TGCR", "yield", "bp"),
                            ("standing_proxy_bn", "spread", "USD_bn")]:
        is_rate = key != "standing_proxy_bn"
        raw = frame[key].dropna()
        release = frame.loc[raw.index, "assumed_fix_publication"] if is_rate else raw.index
        released = raw.set_axis(pd.DatetimeIndex(release))
        dates = pd.Series(raw.index, index=released.index)
        state = states("SOFR1M", px=released, kind=kind)
        assert state.index[-1] == CUT
        state["pre_effective"] = dates
        state["state_series"] = key
        state["change_unit"] = unit
        state["tff_proxy"] = "SOFR1M"
        assert (state.pre_effective <= state.pre).all()
        sample = []
        for y, window in turns.items():
            if not is_rate and y < LAUNCH.year:
                continue
            d0, end = window.index[0], window.index[-1]
            before = frame.index[frame.index.get_loc(d0) - 1]
            s = state.loc[before]
            r = window[key]
            assert len(r) == r.count() == 5 and before < d0
            assert s.pre_effective == frame.index[frame.index.get_loc(d0) - (2 if is_rate else 1)]
            jan = frame.loc[str(y + 1)].index[0]
            scale = 100 if kind == "yield" else 1
            def delta(x):
                return round((x - s.level) * scale, 8)

            sample.append(dict(year=y, **s.to_dict(), first=d0, last=end, peak_date=r.idxmax(),
                               to_last=delta(r.iloc[-1]), to_peak=delta(r.max()),
                               last_level=r.iloc[-1], peak_level=r.max(),
                               first_jan=jan, last_to_first_jan=round((frame.at[jan, key] - r.iloc[-1])*scale, 8)))
        a = pd.DataFrame(sample)
        live = state.loc[CUT]
        facts = pd.concat([a, pd.DataFrame([dict(year=2026, **live.to_dict())])], ignore_index=True)
        factors.append(facts)
        outcomes = ["to_last", "to_peak", "last_to_first_jan"]
        counts = split(a, outcomes)
        for (feature, _), cell in counts.groupby(["feature", "outcome"]):
            assert cell[cell.bucket.isin([">", "<="])].n.sum() == a[feature].count()
        splits.append(counts.assign(state_series=key, change_unit=unit))
        n = nearest(a, live, outcomes, k=8)
        assert len(n) == len(a)
        n.insert(0, "rank", range(1, len(n)+1))
        nearby.append(n[["state_series", "change_unit", "rank", "distance", "blocks", "matched",
                         "possible", "year", "pre", "pre_effective", "level", "w", "m",
                         "ma50", "ma200", "rv", "y5", "y21", "net", "first", "last",
                         "to_last", "to_peak", "last_level", "peak_level", "first_jan",
                         "last_to_first_jan"]])
    events = pd.concat(factors, ignore_index=True)
    save(events, "windows")
    save(pd.concat(splits, ignore_index=True), "splits")
    save(pd.concat(nearby, ignore_index=True), "nearest")
    return daily, events


def calendar_check(frame):
    """Compare the current information set at the same calendar cut each year."""
    observations = []
    for year in [*YEARS, CUT.year]:
        close = frame.loc[:f"{year}-12-18"].index[-1]
        eligible = frame[frame.assumed_fix_publication.le(close)]
        rec = eligible.iloc[-1]
        assert rec.assumed_fix_publication == close and rec.name < close
        current = dict(year=year, close=close, effective=rec.name, reserve=rec.reserve_type,
                       reserve_pct=rec.reserve, SOFR_pct=rec.SOFR,
                       SOFR_spread_bp=rec.SOFR_over_reserve_bp, BGCR_pct=rec.BGCR,
                       BGCR_spread_bp=rec.BGCR_over_reserve_bp, TGCR_pct=rec.TGCR,
                       TGCR_spread_bp=rec.TGCR_over_reserve_bp,
                       SOFR_5fix_bp=rec.SOFR_over_reserve_bp - eligible.iloc[-6].SOFR_over_reserve_bp,
                       same_day_standing_proxy_bn=frame.at[close, "standing_proxy_bn"])
        if year < CUT.year:
            end = frame.loc[str(year)].iloc[-1]
            current.update(last=end.name, last_SOFR_spread_bp=end.SOFR_over_reserve_bp,
                           last_BGCR_spread_bp=end.BGCR_over_reserve_bp,
                           to_last_bp=end.SOFR_over_reserve_bp-rec.SOFR_over_reserve_bp)
        observations.append(current)
    x = pd.DataFrame(observations)
    save(x, "dec18")
    return x.set_index("year")


def fx_dates(files):
    """Two named one-week value-date examples. No hypothetical forward prices.

    Use Strata's joint financial-centre T+2 and one calendar week. Neither
    example needs a roll of the far date. This is not a first-turn-date claim.
    """
    defs = files["calfx"].read_text()
    assert "startDate.plus(marketTenor.getTenor())" in files["calspot"].read_text()
    calendar = files["caldates"].read_text()
    assert all(method in calendar for method in
               ["generateEuropeanTarget()", "generateUsNewYork()", "generateTokyo()"])
    board = files["holidays"].read_text()
    assert "December 25" in board and "January 1" in board
    rows = []
    for pair, centres, dates in [
        ("USDJPY", "JPTO_USNY", ["2026-12-31", "2027-01-02", "2027-01-03"]),
        ("EURUSD", "EUTA_USNY", ["2026-12-26"]),
    ]:
        assert f"DaysAdjustment.ofBusinessDays(2, {centres})" in defs
        holidays = ["2026-12-25", "2027-01-01", *dates]
        both = pd.offsets.CustomBusinessDay(holidays=holidays)
        for trade in [CUT, pd.Timestamp("2026-12-23")]:
            spot = trade + 2 * both
            far = spot + pd.Timedelta(weeks=1)
            assert both.is_on_offset(trade) and both.is_on_offset(far)
            assert (spot.year != far.year) == (trade.day == 23)
            rows.append(dict(pair=pair, centres=centres, trade=trade, spot=spot, far=far,
                             crosses_year=spot.year != far.year, points_status="unavailable"))
    x = pd.DataFrame(rows)
    assert x.groupby("trade").far.nunique().eq(1).all()
    save(x, "fx_dates")
    return x.iloc[:2]


def chart(daily):
    os.environ.setdefault("MPLCONFIGDIR", str((WORK / "mpl").resolve()))
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_rgb
    from matplotlib.patches import Rectangle

    history = daily[daily.window != "current"]
    fig = plt.figure(figsize=(12, 5.6), facecolor="white")
    fig.text(.03, .93, "Year-end dollar funding", color=INK, fontsize=19, weight="bold")
    fig.text(.03, .872, "Five final NY Fed business dates per year. T is the last December fixing. "
             "Reserve rate is IOER through 2020 and IORB thereafter.", fontsize=10, color=INK)
    panels = [
        (.155, .243, "SOFR − reserve rate  ·  bp", "SOFR_over_reserve_bp"),
        (.420, .243, "Broad GC − reserve rate  ·  bp", "BGCR_over_reserve_bp"),
        (.685, .290, "Standing repo proxy  ·  USD bn", "standing_proxy_bn"),
    ]
    for j, (x, width, title, key) in enumerate(panels):
        ax = fig.add_axes([x, .163, width, .57])
        ax.set(xlim=(0, 5), ylim=(8, 0))
        ax.set_axis_off()
        ax.text(0, -.97, title, color=INK, fontsize=10.5, weight="bold", clip_on=False)
        for i, label in enumerate(["T−4", "T−3", "T−2", "T−1", "T"]):
            ax.text(i + .5, -.30, label, ha="center", va="center", fontsize=9,
                    color=INK, weight="bold" if i == 4 else "normal")
        for row, y in enumerate(YEARS):
            t = history[history.window == str(y)]
            if j == 0:
                fig.text(.03, .733 - (row+.5)*.57/8, str(y), color=INK, fontsize=11,
                         va="center", weight="bold")
                first, end = t.index[0].day, t.index[-1].day
                fig.text(.074, .733 - (row+.5)*.57/8, f"{first}–{end} Dec", color=INK,
                         fontsize=9, va="center")
            if t[key].isna().all():
                ax.add_patch(Rectangle((0, row + .03), 5, .94, color="#f1f4f7", ec="none"))
                ax.text(2.5, row+.5, "Before launch", ha="center", va="center", fontsize=9,
                        color="#596d80")
                continue
            for col, v in enumerate(t[key]):
                if j == 2:
                    alpha = min(1, np.log1p(v)/np.log1p(75))
                    label = f"{v:.3f}".rstrip("0").rstrip(".") if v else "0"
                else:
                    alpha = min(1, abs(v)/14)
                    label = f"{v:+.0f}".replace("-", "−") if v else "0"
                base = np.array(to_rgb("#f1f4f7"))
                tint = np.array(to_rgb(RUST if v > 0 else TEAL))
                color = (1-alpha)*base + alpha*tint
                # Use the darker face on mid tints to keep contrast at small sizes.
                fg = "white" if alpha > .80 else "#0b1a29"
                ax.add_patch(Rectangle((col+.013, row+.025), .974, .95, color=color, ec="none"))
                ax.text(col+.5, row+.5, label, ha="center", va="center", fontsize=10,
                        color=fg,
                        weight="bold" if col == 4 else "normal")
    fig.text(.03, .100, "GC uses BGCR. Warmer cells show higher rates or use. Rate shades saturate at ±14 bp. "
             "Repo shading uses log(1 + USD bn).", fontsize=9, color=INK)
    fig.text(.03, .052, "NY Fed reference rates and overnight awards (RPONTTLD) via public archives   /   "
             "Federal Reserve Board PRATES   /   2018–2025", fontsize=9, color="#52677c")
    Path("charts").mkdir(exist_ok=True)
    fig.savefig("charts/funding.png", dpi=170, facecolor="white")
    plt.close(fig)


def note(daily, events, cal, fx):
    y = events[events.state_series == "SOFR_over_reserve_bp"].set_index("year")
    hist, now = y.loc[2018:2025], y.loc[2026]
    n = len(hist)
    above = hist.last_level.gt(0)
    lower, flat = [hist.loc[g, "to_last"] for g in (hist.w < 0, hist.w == 0)]
    hist_up = int((hist.w > 0).sum())
    assert (n, int(above.sum()), hist_up) == (8, 3, 0)
    assert hist[above].index.tolist() == [2018, 2024, 2025]
    assert now.w == 2 and now.m == 0 and now.ma50 == now.ma200 == 1
    assert hist.loc[2021:2022, "to_last"].eq(0).all()
    assert now.net < 0 and now.report == pd.Timestamp("2026-12-16")
    assert now.released == CUT and now.pre_effective == FIX
    relevant = daily.loc[FIX]
    assert relevant.BGCR_over_reserve_bp == relevant.TGCR_over_reserve_bp == -1
    assert daily.loc[CUT, "standing_proxy_bn"] == 1.002
    early = cal.loc[2018:2025]
    pos = early[early.SOFR_spread_bp > 0]
    assert pos.index.tolist() == [2018, 2025]
    assert pos.BGCR_spread_bp.tolist() == pos.TGCR_spread_bp.tolist() == [8, 1]
    assert cal.loc[2026, "SOFR_5fix_bp"] == now.w
    pieces = []
    for d in [hist.loc[i, "last"] for i in [2018, 2024, 2025]] + [FIX, CUT]:
        f = daily.loc[d]
        repo = "pre-launch" if pd.isna(f.standing_proxy_bn) else f"{f.standing_proxy_bn:.3f}"
        rate = "—" if pd.isna(f.SOFR) else f"{f.SOFR:.2f} / {f.SOFR_over_reserve_bp:+.0f}"
        gc = "—" if pd.isna(f.BGCR) else f"{f.BGCR:.2f} / {f.TGCR:.2f}"
        pieces.append(f"| {d:%d %b %Y} | {f.reserve:.2f} | {rate} | {gc} | {repo} |")
    table = "\n".join(pieces)
    headline = (f"At the 18 Dec NY close, SOFR was {now.level:.0f} bp over IORB and both GC rates "
                "1 bp below. In both prior years with positive SOFR spreads (2/8), GC was also above "
                "the reserve rate.")
    caveat = ("Last available fixing at or before each 18 Dec close, 2018–25. IOER through 2020. "
              "Two positive comparisons and no verified one-week FX points.")
    digest = dict(topic="Year-end funding", headline=headline, n=n, caveat=caveat,
                  assets=["SOFR", "IORB", "BGCR", "TGCR", "SRF"], as_of=str(CUT.date()))
    (WORK / "digest.json").write_text(json.dumps(digest, ensure_ascii=False, indent=2)+"\n")
    section = f"""## 7. Funding · wait for broad GC to confirm

**Wait before paying up for dollars.** On the [latest fixing available by each 18 Dec NY close](code/funding_dec18.csv), SOFR exceeded the reserve rate in {len(pos)}/{n} prior years. Both GC rates cleared it too (+8 bp in 2018, +1 bp in 2025). This year SOFR is {now.level:.0f} bp over IORB while both GC rates are 1 bp below. Reconsider if both cross IORB and Fed repo use persists. [BIS](https://www.bis.org/publications/financial-markets-remain-vulnerable-year-end-stress) found relatively steady FX swaps during the late-2018 SOFR spike.

**USD/JPY and EUR/USD 1W points are unverified.** Under [joint T+2 calendars](code/funding_fx_dates.csv), an 18 Dec quote spans {fx.iloc[0].spot:%d}–{fx.iloc[0].far:%d %b}. Check the 23 Dec quote for {fx.iloc[1].spot:%d %b}–{fx.iloc[1].far.day} Jan, which crosses the turn.

| Selected effective dates | Reserve % | SOFR % / spread bp | Broad / tri-party GC % | Fed overnight repo, $bn |
|---|---:|---:|---:|---:|
{table}

SOFR finished above IOER (2018–20) or IORB (2021–25) on **{above.sum()}/{n}** final December fixings. Same-day RPONTTLD covers all collateral and serves as a proxy for standing use since the [July 2021 launch](https://www.federalreserve.gov/newsevents/pressreleases/monetary20210728b.htm). The latest SOFR and GC fixings, effective 17 Dec, were stale by 1 day at the Friday close. The 18 Dec fixings are due on 21 Dec.

**Pre-window split.** Before the last five funding days, the latest published fixing is T−6, where T is the final December fixing. The median spread change from T−6 to T was **{lower.median():+.1f} bp** after a five-fixing decline (n={len(lower)}) and **{flat.median():+.1f} bp** after a flat week (n={len(flat)}). No rising weeks (n={hist_up}). This earlier 18 Dec snapshot shows {now.w:+.0f} bp over five fixes and flat over 21. Leveraged funds were net short {abs(now.net):,.0f} one-month SOFR futures on 16 Dec (18 Dec release), a rates proxy.

[All 40 dates](code/funding_daily.csv) · [States](code/funding_windows.csv) · [Splits](code/funding_splits.csv) · [Nearest years and outcomes](code/funding_nearest.csv) · [NY Fed archives and Board sources](code/funding_sources.csv)

![Final five business dates by year, SOFR and broad GC spreads and standing repo use](charts/funding.png)
"""
    (WORK / "section.md").write_text(section)
    (WORK / "wanted.md").write_text(
        "- **Funding.** Direct NY Fed reference-rate and operation files are outside the allowlist. "
        "FRED and ALFRED returned 503. Public archives cover the fixings and total overnight awards. "
        "No verified USD/JPY or EUR/USD spot-week points, current or historical. "
        "BoE returned 403 and Yahoo 429. ECB FM returned no observations for EURSW_, EUR1W_BGN "
        "or JPYSW_. Broader ECB FM, EMMS and MMSR catalogue requests were blocked.\n")


if __name__ == "__main__":
    files = sources()
    data = panel(files)
    daily_frame, event_frame = study(data)
    chart(daily_frame)
    note(daily_frame, event_frame, calendar_check(data), fx_dates(files))
