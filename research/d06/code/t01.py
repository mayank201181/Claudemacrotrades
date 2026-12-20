"""D06 year-end windows. Run from research/d06 after sources.py and markets.py."""
from hashlib import sha256
from html import unescape
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

from common import (BRICK, CODE, END, GREY, NAVY, TEAL, WORK, _asof, _rates,
                    finish, fmt, price, publish, record, states, table)
from markets import ohlc
from sources import CACHE, verify
from t02_sources import wires


ROOT = WORK / "t01" / "story"
TITLES = {
    "USDSGD": "USDSGD", "USDCAD": "USDCAD", "USDIDR": "USDIDR", "USDINR": "USDINR",
    "USDTWD": "USDTWD", "USDCNH": "USDCNH", "AUDJPY": "AUDJPY", "EURUSD": "EURUSD",
    "US10Y": "US 10y", "US2Y": "US 2y", "JP10Y": "JGB 10y", "Brent": "Brent",
    "NIFTY": "Nifty 50", "KOSPI": "KOSPI",
}
YIELDS = {"US2Y", "US10Y", "JP10Y"}
HORIZONS = ("Dec", "Jan")
CLOCKS = {
    "USDINR": "Fed H.10 noon New York",
    "USDIDR": "ECB EUR cross reference",
    "USDTWD": "Fed H.10 noon New York",
    "USDSGD": "Fed H.10 noon through 2004, then broker New York bar",
    "AUDJPY": "synchronous AUDUSD × USDJPY",
    "Brent": "nearby futures daily closes, subject to rolls",
    "JP10Y": "MoF 15:00 Tokyo valuations, published the following business day",
    "US2Y": "Treasury CMT", "US10Y": "Treasury CMT",
    "NIFTY": "local cash index", "KOSPI": "local cash index",
}
DEFINITION = ("From the last observed mark before 22 Dec to the last on or before 30 Dec (Dec) "
              "and to the first January mark of the following year (Jan). Both use the same entry.")
SOURCE = CODE / "t01_sources.csv"
NEWS = CODE / "t01_stories.csv"


def write(frame, stem):
    frame.to_csv(CODE / f"t01_{stem}.csv", index=False, date_format="%Y-%m-%d",
                 float_format="%.12g")


def verify_context():
    """Use the archive for dated topic labels only. Do not visit embedded links."""
    ROOT.mkdir(exist_ok=True, parents=True)
    sources = pd.read_csv(SOURCE).set_index("file", verify_integrity=True)
    stories = pd.read_csv(NEWS, parse_dates=["publication_day"]).set_index("article_id")
    evidence = {}
    for key, row in sources.iterrows():
        if key == "wires.zip":
            check = pd.read_csv(CODE / "t02_sources.csv").set_index("file").loc[key]
            assert check.sha256 == row.sha256 and check.url == row.url
            continue
        path = ROOT / key
        host = urlsplit(row.url)
        assert host.scheme == "https" and host.hostname in {
            "www.bis.org", "raw.githubusercontent.com", "www.mof.go.jp"}
        assert Path(key).name == key
        if key == "jgb_qa.html" and (WORK / "t12" / key).is_file():
            path = WORK / "t12" / key
        if not path.exists():
            r = requests.get(row.url, timeout=90, allow_redirects=False,
                             headers={"User-Agent": "D06-public-research/1.0"})
            if r.status_code != 200:
                raise ValueError(f"{key} HTTP {r.status_code}")
            path.write_bytes(r.content)
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != row.sha256:
            assert host.hostname in {"www.bis.org", "www.mof.go.jp"}
            print(f"{key} page has changed. Checking cited text.")
        text = " ".join(unescape(re.sub(r"<[^>]+>", " ", raw.decode("utf8"))).split())
        if key.startswith("financial-"):
            assert all(s in text for s in ("05 March 2019", "US dollar against the euro and yen",
                                            "dealers are reluctant to expand their balance sheets"))
            evidence["bis"] = row.url
        elif key == "jgb_qa.html":
            assert "9:30 a.m. on the next business day" in text and "closing time (3pm)" in text
            evidence["mof"] = row.url
        elif key == "kasb.md":
            assert "2023-I-KQA006" in text and "2023-07-27" in text
            assert "배당기준일(예: 12월 말)" in text and "이후 배당기준일에" in text
            evidence["kasb"] = row.url
        else:
            raise AssertionError(key)

    seen = set()
    with ZipFile(wires()) as z:
        for f in z.namelist():
            if "/headlines/" not in f or not f.endswith(".parquet"):
                continue
            if not any(f"publication_year={y}/" in f for y in stories.publication_day.dt.year.unique()):
                continue
            fields = ["article_id", "publication_day", "provider", "headline_semantics", "headline"]
            data = pq.read_table(BytesIO(z.read(f)), columns=fields)
            hits = data.filter(pc.is_in(data["article_id"], value_set=pa.array(stories.index)))
            for item in hits.to_pylist():
                code = item["article_id"]
                s = stories.loc[code]
                assert s.publication_day == pd.Timestamp(item["publication_day"]) < END
                assert s.provider == item["provider"] == "reuters"
                assert item["headline_semantics"] == "exact_string_from_attributed_metadata"
                assert code not in seen and item["headline"]
                seen.add(code)
    assert seen == set(stories.index)
    return evidence, stories


def setup(asset, x):
    """Use the D05 common US 2y control, with domestic rates for JGBs."""
    local = x.index < END if asset == "USDIDR" else None
    if asset == "USDSGD":
        local = x.index.year < 2005
    kind = "yield" if asset in YIELDS else "price"
    y = price("JP2Y" if asset == "JP10Y" else "US2Y")
    z = states(asset, px=x, kind=kind, y2=y if asset == "JP10Y" else None, local=local)
    if asset == "JP10Y":
        # MoF reports today's yield tomorrow at 09:30. Only yesterday's
        # observable control can be included at today's retrospective mark.
        lagged = _asof(_rates(y), z.index, z.index - pd.Timedelta(days=1), maxlag=5)
        z[lagged.columns] = lagged
        assert z.ydate.dropna().lt(z.ydate.dropna().index.to_series()).all()
    for n in (5, 21):
        z[f"y{n}_start"] = z.ydate.map(y.index.to_series().shift(n))
    z["rate"] = y.name
    if asset == "AUDJPY":
        # These two futures series do not form a direct cross contract.
        for leg, ccy in [("AUDUSD", "AUD"), ("USDJPY", "JPY")]:
            aux = states(leg)[["net", "pctile", "report", "released"]].add_prefix(f"{ccy}_")
            z = z.join(aux)
    return z


def move(x, start, end, rate=False):
    if rate:
        return round(100 * (x.at[end] - x.at[start]), 8)
    return 100 * (x.at[end] / x.at[start] - 1)


def sample(asset):
    x = price(asset)
    z = setup(asset, x)
    first = 2011 if asset == "USDCNH" else 2000
    unit = "bp" if asset in YIELDS else "%"
    ledger = []
    for year in range(first, 2026):
        pre = x.index[x.index < pd.Timestamp(year, 12, 22)][-1]
        dec = x.index[x.index <= pd.Timestamp(year, 12, 30)][-1]
        jan = x.index[x.index >= pd.Timestamp(year + 1, 1, 1)][0]
        assert pre.year == dec.year == year and jan.year == year + 1
        assert pre.month == dec.month == 12 and jan.month == 1
        assert 19 <= pre.day <= 21 and 26 <= dec.day <= 30 and 1 <= jan.day <= 6
        marks = x.loc[:pre].tail(200)
        assert len(marks) == 200 and x.at[pre] != marks.mean()
        assert int(z.at[pre, "ma200"]) == (x.at[pre] > marks.mean())
        row = dict(z.loc[pre], year=year, unit=unit, event=pd.Timestamp(year, 12, 22),
                   context=f"to {dec:%d %b} / {jan:%d %b}", span200_start=marks.index[0])
        for key, end in zip(HORIZONS, (dec, jan)):
            row[key] = move(x, pre, end, asset in YIELDS)
            row[key + "_end"] = end
            row[key + "_sessions"] = x.index.get_loc(end) - x.index.get_loc(pre)
        ledger.append(row)
    df = pd.DataFrame(ledger)
    assert len(df) == 2026 - first and df.pre.is_unique and df.Jan_end.max() < END
    assert df[["Dec", "Jan", "ma200"]].notna().all().all()
    snap = z.iloc[-1].copy()
    assert snap.pre == END - pd.Timedelta(days=int(asset == "JP10Y"))
    snap["unit"] = unit
    # For a Monday observation the boundary solves P = (sum_199 + P)/200.
    # The JGB curve lacks a released Friday mark, so omit that forecast.
    snap["next_ma_cross"] = x.tail(199).mean() if snap.pre == END else np.nan
    if asset == "USDCNH":
        snap["next_50_cross"] = x.tail(49).mean()
        snap["next_21_base"] = x.iloc[-21]
        snap["next_21_start"] = x.index[-21]
        assert x.index[-21] == pd.Timestamp("2026-11-20")
    clock = CLOCKS.get(asset, "New York close")
    rate = "JGB 2y, lagged to publication" if asset == "JP10Y" else "US 2y"
    window = (f"{first}–2025. {DEFINITION} {TITLES[asset]} in {unit}, {clock}. "
              f"Rate control is the {rate}. The 22 Dec event date is the calendar boundary.")
    ranks = record("01", asset, df, snap, HORIZONS, window)
    assert len(ranks) == 7
    return df, snap


def by_trend(frames, refs):
    rows = []
    for asset, d in frames.items():
        for side, group in d.groupby("ma200"):
            for h in HORIZONS:
                x = group[h]
                rows.append(dict(asset=asset, ma200=int(side), horizon=h, n=len(x),
                                 same_as_latest=int(refs[asset].ma200 == side), unit=group.unit.iloc[0],
                                 up=(x > 0).sum(), flat=(x == 0).sum(), down=(x < 0).sum(),
                                 up_pct=100 * (x > 0).mean(), median=x.median(), window=DEFINITION))
    df = pd.DataFrame(rows)
    assert len(df) == len(TITLES) * 4
    assert df.n.eq(df.up + df.flat + df.down).all() and df.n.sum() == 706
    write(df, "trend")
    return df.set_index(["asset", "ma200", "horizon"])


def broker_activity(frames):
    """Median daily broker activity after entry divided by prior 20-day median."""
    obs = []
    for a in ("USDSGD", "USDCAD", "USDCNH", "AUDUSD", "USDJPY", "EURUSD", "NIFTY", "KOSPI"):
        cash = a in {"NIFTY", "KOSPI"}
        if cash:
            obj, = json.loads((CACHE / (a + ".json")).read_text())["chart"]["result"]
            labels = pd.to_datetime(obj["timestamp"], unit="s", utc=True)
            local = labels.tz_convert(obj["meta"]["exchangeTimezoneName"])
            v = pd.Series(obj["indicators"]["quote"][0]["volume"],
                          index=local.tz_localize(None).normalize())
        else:
            v = ohlc(a).volume
        label = "AUDJPY" if a in {"AUDUSD", "USDJPY"} else a
        x = price(label)
        for r in frames[label].itertuples():
            if not cash and r.year < 2005:
                continue
            before = v.reindex(x.loc[:r.pre].tail(20).index)
            after = v.reindex(x.loc[r.pre:r.Dec_end].index[1:])
            valid = before.gt(0).all() and after.gt(0).all()
            ratio = after.median() / before.median() if valid else np.nan
            obs.append(dict(instrument=a, year=r.year, baseline_start=before.index[0],
                            pre=r.pre, first_mark=after.index[0], end=r.Dec_end,
                            sessions=len(after), usable=int(valid), activity_ratio=ratio))
    df = pd.DataFrame(obs)
    write(df, "activity")
    return df


def cnh_paths(frame):
    """Use only post-entry candles. Historical entry prices are the preceding closes."""
    bars, dxy = ohlc("USDCNH"), price("DXY")
    rows = []
    for t in frame[frame.ma200.eq(0)].itertuples():
        window = bars.loc[t.pre:t.Dec_end].iloc[1:]
        window = window[window.index.strftime("%m-%d") != "12-25"]
        assert len(window) == t.Dec_sessions and window.index[0] > t.pre
        assert window.index[-1] == t.Dec_end and window.volume.gt(0).all()
        assert np.isclose(bars.at[t.pre, "close"], t.level)
        rows.append(dict(year=t.year, pre=t.pre, level=t.level, mean50=t.mean50,
                         m_start=t.m_start, m=t.m, dec_end=t.Dec_end, jan_end=t.Jan_end,
                         dec=t.Dec, jan=t.Jan, dxy_dec=move(dxy, t.pre, t.Dec_end),
                         high=100 * (window.high.max() / t.level - 1),
                         low=100 * (window.low.min() / t.level - 1)))
    out = pd.DataFrame(rows)
    assert out.high.ge(out.dec - 1e-7).all() and out.low.le(out.dec + 1e-7).all()
    write(out, "cnh")
    return out


def equity_paths(frames):
    nifty, korea = price("NIFTY"), price("KOSPI")
    common = korea.index.intersection(nifty.index)
    rows = []
    for k, n in zip(frames["KOSPI"].itertuples(), frames["NIFTY"].itertuples()):
        assert n.year == k.year
        start = common[common < pd.Timestamp(k.year, 12, 22)][-1]
        short = korea.index[korea.index <= pd.Timestamp(k.year, 12, 26)][-1]
        end = common[common <= pd.Timestamp(k.year, 12, 30)][-1]
        assert k.pre < short <= k.Dec_end and k.pre < end <= min(k.Dec_end, n.Dec_end)
        rows.append(dict(year=k.year, kospi_pre=k.pre, nifty_pre=n.pre, kospi_above=int(k.ma200),
                         nifty_above=int(n.ma200), early_end=short,
                         kospi_by_26=move(korea, k.pre, short), kospi_end=k.Dec_end, kospi=k.Dec,
                         nifty_end=n.Dec_end, nifty=n.Dec, excess_pp=n.Dec-k.Dec,
                         common_pre=start, common_end=end,
                         common_excess_pp=move(nifty, start, end)-move(korea, start, end)))
    out = pd.DataFrame(rows)
    write(out, "equity")
    return out


def line_items(stats, refs):
    mechanisms = {
        "USDSGD": "[Thin FX trading](code/t01_note.md#holiday-activity)",
        "USDCAD": "[Thin FX trading](code/t01_note.md#holiday-activity)",
        "USDIDR": "[Holiday lull](code/t01_note.md#flow-evidence)",
        "USDINR": "story unknown",
        "USDTWD": "[Thin Asian trading](code/t01_note.md#flow-evidence)",
        "USDCNH": "[RMB cash demand](code/t01_note.md#flow-evidence)",
        "AUDJPY": "[Thinner trading in both legs](code/t01_note.md#holiday-activity)",
        "EURUSD": "[Dollar prefunding](code/t01_note.md#flow-evidence)",
        "US10Y": "[Dealer inventory constraints](code/t01_note.md#flow-evidence)",
        "US2Y": "[Dealer funding costs](code/t01_note.md#flow-evidence)",
        "JP10Y": "[Holiday lull](code/t01_note.md#flow-evidence)",
        "Brent": "[Thin oil trading](code/t01_note.md#flow-evidence)",
        "NIFTY": "[Lighter turnover](code/t01_note.md#holiday-activity)",
        "KOSPI": "[Ex-dividend price drops](code/t01_note.md#cash-index-timing)",
    }
    rows = []
    for a, label in TITLES.items():
        t = refs[a]
        state = "Above" if t.ma200 else "Below"
        if t.pre < END:
            state += "*"
        counts = " / ".join(str(stats.loc[(a, s, "Dec")].n) for s in (0, 1))
        values = []
        for s in (0, 1):
            for h in HORIZONS:
                cell = stats.loc[(a, s, h)]
                pct = int(np.floor(cell.up_pct + .5))
                v = f"{pct}% · {fmt(cell['median'])}"
                values.append(f"**{v}**" if s == t.ma200 else v)
        rows.append([label, state, counts, *values, mechanisms[a]])
    return table(["Market", "Latest", "n below / above", "Below · Dec", "Below · Jan",
                  "Above · Dec", "Above · Jan", "Possible driver"], rows)


def plot(stats, refs):
    """Two panels on a common percentage scale. Fills distinguish the latest state."""
    names = list(TITLES)
    y = np.arange(len(names))
    fig, axes = plt.subplots(1, 2, sharey=True, figsize=(9.6, 6.7))
    fig.subplots_adjust(left=.249, right=.969, top=.76, bottom=.156, wspace=.152)
    separation = {a: abs(stats.at[(a, 1, "Dec"), "up_pct"] - stats.at[(a, 0, "Dec"), "up_pct"])
                  for a in names}
    top = sorted(names, key=separation.get, reverse=True)[:2]
    fig.text(.029, .955, f"{TITLES[top[0]]} and {TITLES[top[1]]} have the widest December splits",
             weight="bold", fontsize=15, color=NAVY)
    fig.text(.029, .911, "Share of higher closes or yields from the last mark before 22 Dec, by position vs the 200-day mean.",
             fontsize=10, color=GREY)
    items = [Line2D([0], [0], color=c, linestyle="none", marker="o", markersize=7,
                    markerfacecolor=fill, markeredgewidth=1.4, label=title)
             for c, fill, title in [(BRICK, BRICK, "Below"), (TEAL, TEAL, "Above"),
                                    (NAVY, NAVY, "Latest state"), (NAVY, "white", "Opposite state")]]
    fig.legend(handles=items, loc="center left", ncol=4, bbox_to_anchor=(.016, .866),
               handletextpad=.26, columnspacing=1.5, fontsize=9.5)
    for ax, h, title in zip(axes, HORIZONS, ("Last close on or before 30 Dec", "First January close")):
        ax.set_xlim(-3.5, 103.5)
        ax.set_ylim(len(names) - .48, -.52)
        ax.set_yticks([])
        ax.set_xticks(np.arange(0, 101, 25), [f"{v}%" for v in range(0, 101, 25)])
        ax.tick_params(axis="x", pad=5, labelsize=9)
        ax.spines["bottom"].set_visible(False)
        ax.grid(axis="x")
        ax.axvline(50, color="#aec0c8", lw=1.15, zorder=1)
        ax.set_title(title, fontsize=10.5, color=NAVY, pad=9, loc="left")
        for i, a in enumerate(names):
            pts = [stats.at[(a, s, h), "up_pct"] for s in (0, 1)]
            if i % 2 == 0:
                ax.axhspan(i-.45, i+.45, color="#f0f5f7", zorder=0)
            shift = .22 if abs(pts[1]-pts[0]) < 4 else 0
            ax.plot(pts, [i-shift, i+shift], color="#a4b7c1", lw=1.6, zorder=2)
            for side, color in [(0, BRICK), (1, TEAL)]:
                ax.scatter(pts[side], i + (shift if side else -shift),
                           facecolor=color if refs[a].ma200 == side else "white",
                           edgecolor=color, s=42, lw=1.35, zorder=3)
    a0 = axes[0]
    axis = a0.get_yaxis_transform()
    for i, a in enumerate(names):
        label = TITLES[a] + ("*" if a == "JP10Y" else "")
        observations = " / ".join(str(stats.at[(a, s, "Dec"), "n"]) for s in (0, 1))
        a0.text(-.648, i, label, transform=axis, ha="left", va="center", fontsize=9.25,
                weight="bold" if a in top else "normal")
        a0.text(-.202, i, observations, transform=axis, ha="center", va="center", fontsize=9.1,
                color=GREY)
    a0.text(-.648, 1.026, "Market", transform=a0.transAxes, fontsize=9.5, weight="bold")
    a0.text(-.202, 1.026, "n below / above", transform=a0.transAxes, ha="center",
            fontsize=8.5, weight="bold")
    fig.text(.029, .061, "2000–25, except USDCNH from 2011. The 18 Dec 2026 state is provisional. *JGBs through 17 Dec, stale by 1 day.",
             fontsize=8.6, color=GREY)
    finish(fig, "01", "Sources include OANDA, Fed, ECB, US Treasury, Japan MoF, Yahoo, Naver and NSE price archives. See the ledger for fixing clocks.")


def legs_table(d, target):
    rows = []
    for ccy in ("AUD", "JPY"):
        field = ccy + "_net"
        for use in [True, False]:
            x = d[d[field].gt(0) if use else d[field].le(0)]
            rows.append([ccy, "Long" if use else "Flat or short", len(x),
                         fmt(x.Dec.median()), fmt(x.Jan.median())])
    last = [f"{ccy} {fmt(target[ccy + '_net']/1000, 1)}k" for ccy in ("AUD", "JPY")]
    return (f"Separate leveraged-fund net positions in the AUD and JPY futures, each against USD. "
            f"As of {target.AUD_report:%d %b %Y}, published {target.AUD_released:%d %b}, "
            f"{' and '.join(last)}. The cross has no single TFF series. "
            "These splits on the individual legs are supplemental. They do not enter its distance. "
            "Medians in % for AUDJPY, from the last mark before 22 Dec through the last mark on or "
            "before 30 Dec and the first January mark.\n\n" +
            table(["Contract", "Prior position", "n", "Dec", "Jan"], rows))


def latest(refs):
    rows = []
    for a, t in refs.items():
        digits = 3 if a in YIELDS else 2 if a in ("NIFTY", "KOSPI", "Brent", "USDIDR") else 5
        values = [fmt(t[key], digits, False) for key in ("level", "mean200", "next_ma_cross")]
        rows.append([TITLES[a], t.pre.strftime("%d %b"), *values,
                     "Above" if t.ma200 else "Below", fmt(t.w), fmt(t.m)])
    return table(["Market", "2026 mark", "Level", "200d mean", "Next crossover", "State",
                  "5 marks", "21 marks"], rows)


def activity_table(volume):
    rows = []
    for key, data in volume.groupby("instrument", sort=False):
        active = data.dropna(subset=["activity_ratio"])
        ratio = active.activity_ratio
        rows.append([TITLES.get(key, key), f"{active.year.min()}–{active.year.max()}",
                     len(active), f"{(ratio<1).sum()}/{len(active)}", f"{ratio.median():.2f}×"])
    return table(["Series", "Range", "n", "Lighter", "Median ratio"], rows)


def compose_note(frames, refs, sources, stories, volume, cnh, equ):
    below = equ.query("kospi_above == 0")
    pair = below.query("nifty_above == 1")
    fx = refs["USDCNH"]
    us_up = cnh[cnh.dxy_dec > 0]
    spread = cnh.dec - cnh.dxy_dec
    legs = legs_table(frames["AUDJPY"], refs["AUDJPY"])
    cnh_rows = [[str(r.year), f"{r.pre:%d %b}", fmt(100 * (r.level / r.mean50 - 1), 2),
                 fmt(r.m, 2), f"{r.dec_end:%d %b}",
                 fmt(r.dec, 3), fmt(r.high, 3), fmt(r.low, 3), fmt(r.dxy_dec, 3),
                 f"{r.jan_end:%d %b}", fmt(r.jan, 3)] for r in cnh.itertuples()]
    cash_rows = [[r.year, f"{r.kospi_pre:%d %b}", f"{r.kospi_end:%d %b}", f"{r.nifty_end:%d %b}",
                  fmt(r.kospi), fmt(r.nifty), fmt(r.excess_pp), fmt(r.common_excess_pp)]
                 for r in pair.itertuples()]
    wire_rows = [[s.asset, f"{s.publication_day:%Y-%m-%d}", s.context, i[:16]]
                 for i, s in stories.iterrows()]
    assert pair.kospi_pre.eq(pair.nifty_pre).all()
    assert below.kospi.lt(0).sum() == 9 and below.kospi_by_26.lt(0).sum() == 5
    assert len(pair) == 4 and pair.excess_pp.gt(0).all() and pair.common_excess_pp.gt(0).all()
    assert len(cnh) == 8 and cnh.dec.lt(0).all() and cnh.high.gt(0).all()
    assert cnh.level.lt(cnh.mean50).all() and cnh.m.lt(0).all()
    assert fx.ma50 == 1 and fx.m > 0 and fx.next_50_cross < fx.next_21_base < fx.next_ma_cross
    missing = " · ".join(f"{a} {', '.join(str(y) for y in d.year)}"
                         for a, d in volume[volume.usable.eq(0)].groupby("instrument"))
    sections = [
        "# 01 · Year-end trend states and calendar checks",
        "[Scan](../stands_out.md) · [Both trend states](t01_trend.csv) · [All dated windows](t01_events.csv) · "
        "[C12 splits and nearest years](t01_states.md) · [Market sources](market_sources.csv) · "
        "[Context sources](t01_sources.csv)",
        "## Friday snapshot",
        f"**{DEFINITION}** December years 2000–25, with USDCNH starting in 2011. "
        "All available trading dates are specific to each instrument. January may include 1 Jan for Nifty. "
        "Use the 200-observation simple average including the starting mark. All historical entries sit strictly "
        "on one side of the average. A hit means any positive change in the quoted pair, index, future or yield. "
        "Prices use simple returns in %, yields use differences in bp. Zero changes count in n and appear in the "
        "[flat column](t01_trend.csv).",
        "The levels and averages below are quoted directly, with yields in %. The five- and 21-mark moves end "
        "at the stated valuation. With one new close, the 200-day mean equals that close exactly when the close "
        "equals the average of the previous 199 marks. These are mechanical boundaries for 21 Dec, rounded for display. "
        "Recompute with the actual entry. A new Japan curve observation is still due for Friday.",
        latest(refs),
        "### Clocks and discontinuities",
        "- USDCNH, USDCAD, EURUSD and AUDJPY target the New York 17:00 close. AUDJPY uses the product of "
        "both legs on their common dates. The early C12 archive uses the last available 16:xx New York minute. "
        "USDSGD uses the Fed H.10 noon reference through 2004, then the New York bar. The 2004/05 SGD window "
        "crosses the source change. Broker histories omit Christmas Day and New Year's Day placeholders.\n"
        "- For the historical seasonals USDINR and USDTWD use Fed H.10 noon, and USDIDR uses the ECB cross "
        "of IDR and USD per EUR. Friday's three spot marks are from the hour to 17:00 New York. The latest "
        "moving averages and measured moves mix the clocks described in [market coverage](market_coverage.csv). "
        "References are indicative and can differ from a tradable forward or NDF.\n"
        "- Treasury constant maturities use the US 2y as the common rate control. Other markets also use US 2y "
        "except Japan. Earlier closes use the preceding available US rate. "
        f"[Japan MoF]({sources['mof']}) values the curve at 15:00 JST and releases it at 09:30 next business day. "
        "The 17 Dec mark is stale by 1 day. At historical entry the JGB 10y state uses the retrospective "
        "market valuation, with its domestic 2y control lagged to the latest publication. A release-only "
        "implementation could not observe that day's official 10y at entry.\n"
        "- Brent uses nearby futures marks and can change delivery month between the endpoints. "
        "[Topic 5](t05_audit.md) examines the contract distinction at the latest close. "
        "Nifty and KOSPI use their respective unhedged local price indices, excluding dividend reinvestment.",
        "## USDCNH paths",
        f"USDCNH closed at {fx.level:.5f} on 18 Dec. A single additional 17:00 NY close below "
        f"**{fx.next_ma_cross:.5f}** would keep it below the mean. In all eight years starting below the mean, "
        f"USDCNH fell by the last close on or before 30 Dec. Two declines were under 2 return bp. "
        f"Each window included a quote above entry. The median adverse high was {fmt(cnh.high.median(), 3)}%, "
        f"the largest {fmt(cnh.high.max(), 3)}%. No entry spreads, carry or barrier execution are observed.",
        f"**Friday differs from all {len(cnh)} entries.** Every prior entry below the 200-day mean also "
        f"sat below the 50-day mean and had fallen over 21 sessions. On 18 Dec, USDCNH was above its "
        f"50-day mean of {fx.mean50:.5f} and up {fx.m:.2f}% from {fx.m_start:%d %b}. "
        f"At the 21 Dec 17:00 NY close, the 50-day crossover is {fx.next_50_cross:.6f} "
        f"(mean of the last 49 marks) and the 21-session base is {fx.next_21_base:.5f} "
        f"({fx.next_21_start:%d %b}). Getting below both requires a fall of about "
        f"{100 * (1 - fx.next_50_cross / fx.level):.2f}% from Friday. That move would precede the "
        "seasonal entry. The eight cases cannot separate the effect of the longer trend from the shorter ones.",
        "Vs 50d is the entry close relative to its 50-day mean in %. Prior 21 ends at entry. "
        "All remaining changes are % from the pre-22 Dec NY close. High and low use subsequent broker "
        "daily candles through the December exit inclusive. DXY compares its daily marks on the same endpoint "
        "dates, at a different fixing time. The January outcome uses the same December start. "
        "[Exact dates](t01_cnh.csv)",
        table(["Year", "From", "Vs 50d", "Prior 21", "Dec exit", "Dec", "High", "Low", "DXY",
               "Jan exit", "Jan"], cnh_rows),
        f"DXY fell in {(cnh.dxy_dec < 0).sum()}/{len(cnh)} of these December windows. "
        f"Where DXY rose (n={len(us_up)}), the USDCNH declines measured "
        f"{' and '.join(fmt(-100*x, 2, False) for x in us_up.dec)} return bp. "
        f"The USDCNH change was more negative than DXY in {(spread < 0).sum()}/{len(spread)}. "
        "This comparison does not estimate an FX hedge ratio. The 2014 offshore archive has two gaps "
        "in June and July, affecting that year's prior average. It was an above-mean entry. No CNY backfill.",
        "## Cash index timing",
        f"With KOSPI below its 200-day average (n={len(below)}), a move from its last pre-22 Dec close "
        f"to the last close by 26 Dec was negative in {below.kospi_by_26.lt(0).sum()} years "
        f"(median {fmt(below.kospi_by_26.median(), 3)}%). Extending to the final close by 30 Dec made "
        f"that {below.kospi.lt(0).sum()} years ({fmt(below.kospi.median(), 3)}%). The late sessions matter. "
        f"[KASB, 27 Jul 2023, 2023-I-KQA006 §§1–5]({sources['kasb']}) describes the former fiscal year-end "
        "dividend record-date practice and the 2023 reform allowing dates after declaration. A stock going "
        "ex-dividend can mechanically lower the price index. This endpoint check cannot attribute the decline "
        "to dividends or quantify the total return.",
        "KOSPI below and Nifty above their respective 200-day means coincided in four years. Both start on "
        "the date shown, using local closes. Excess is Nifty less KOSPI, in percentage points, through each "
        "market's own last close by 30 Dec. The last column also aligns the exit to the last common trading "
        "date by 30 Dec. Local close times still differ. [All 26 years](t01_equity.csv)",
        table(["Year", "Start", "KR end", "IN end", "KOSPI %", "Nifty %", "Excess pp", "Common pp"],
              cash_rows),
        f"Nifty beat in {pair.excess_pp.gt(0).sum()}/{len(pair)} with median excess {fmt(pair.excess_pp.median())} pp. "
        f"Using the common date, the median was {fmt(pair.common_excess_pp.median())} pp. "
        "These are local currency price moves. The 2002 decline accounts for the largest spread.",
        "## Holiday activity",
        "For each year, divide median daily activity from the first mark **after** the last pre-22 Dec close "
        "through the final mark by 30 Dec by the median of the 20 sessions ending at that pre-close. "
        "Lighter means the ratio is below one. FX uses OANDA daily bar volume as a broker update proxy "
        "from 2005, avoiding the earlier sparse daily bars. The two AUDJPY legs use the cross's common dates. "
        "The equity series use Yahoo daily index volume where every required observation is positive. "
        "Reduced activity is consistent with thinner holiday trading. It does not measure dealer depth or "
        "predict a direction. [Yearly ratios](t01_activity.csv)",
        activity_table(volume),
        f"Volume missing or nonpositive during at least one required session for {missing}. "
        "These omissions affect this activity check only.",
        "## Flow evidence",
        f"[BIS Quarterly Review, 5 Mar 2019]({sources['bis']}) describes year-end dollar prefunding against EUR "
        "and JPY and pressure on Treasury repo when dealers curb inventories. This gives a funding channel "
        "for EURUSD, AUDJPY and US yields without establishing a direction for the spot pairs or either tenor.",
        "The public wire archive provides the following dated Reuters headline metadata. These are examples "
        "of flows or thin trading. RMB demand is evidence about the yuan market generally, without a direct "
        "measure of offshore settlement flow. For the USDINR seasonal, story unknown. "
        "[Full IDs](t01_stories.csv) · [Archive receipt](t01_sources.csv)",
        table(["Market", "Date", "Reported context", "Article ID prefix"], wire_rows),
        "## AUDJPY futures legs",
        legs,
    ]
    (CODE / "t01_note.md").write_text("\n\n".join(sections) + "\n")


def main():
    verify()
    sources, stories = verify_context()
    frames, refs = {}, {}
    for a in TITLES:
        frames[a], refs[a] = sample(a)
    stats = by_trend(frames, refs)
    cnh = cnh_paths(frames["USDCNH"])
    equ = equity_paths(frames)
    activity = broker_activity(frames)
    compose_note(frames, refs, sources, stories, activity, cnh, equ)
    plot(stats, refs)
    n = len(cnh)
    cross = refs["USDCNH"].next_ma_cross
    assert refs["USDCNH"].ma200 == 0 and (cnh.dec.abs() < .02).sum() == 2
    assert refs["KOSPI"].ma200 == 0 and refs["NIFTY"].ma200 == 1
    body = "\n\n".join([
        f"**USDCNH fell in {cnh.dec.lt(0).sum()}/{n} years** when starting below its 200-day mean "
        f"at the last NY close before 22 Dec. The median move to the last close by 30 Dec was "
        f"{fmt(cnh.dec.median())}%. All {n} windows included a quote above entry (median high "
        f"{fmt(cnh.high.median())}%). Two declines were under 2 return bp. "
        f"A 21 Dec 17:00 NY close below **{cross:.5f}** meets the 200-day condition. "
        f"All {n} also started below the 50-day mean and down over 21 sessions. Friday met neither "
        f"of those two conditions. Matching both requires a Monday close below about "
        f"**{refs['USDCNH'].next_50_cross:.5f}**.",
        "**2000–25, USDCNH from 2011.** Both returns start at the last mark before 22 Dec. Dec ends at "
        "the last mark on or before 30 Dec, Jan at the first January mark. Each cell shows **% higher · "
        "median change** in % or yield bp. Flats count in n. Bold uses the provisional 18 Dec 2026 state.",
        line_items(stats, refs),
        "\\*JGBs are through 17 Dec, stale by 1 day. INR and TWD history uses NY noon, IDR the ECB reference, "
        "SGD NY noon through 2004. Brent can roll across contracts. Seasonal drivers are hypotheses.",
        "**KOSPI** fell in 5/10 years through the last close by 26 Dec versus 9/10 by 30 Dec "
        "when below its mean at the last close before 22 Dec. Ex-dividend dates can distort the price return. "
        "When Nifty also started above its mean, it beat KOSPI through the December exit in 4/4 years. "
        "[Paths, clocks, flows and dividend timing](code/t01_note.md) · [Counts and flats](code/t01_trend.csv)",
    ])
    publish("01", title="Year-end returns by 200-day trend", body=body,
            headline=(f"Below its 200-day mean, USDCNH fell {n}/{n} times from the last NY close before "
                      f"22 Dec to the last on or before 30 Dec, 2011–25. Median {fmt(cnh.dec.median())}%, "
                      f"median intraday high {fmt(cnh.high.median())}% from the same entry."),
            n=n, caveat=(f"All {n} were below the 50-day mean and down over 21 sessions. Friday was above "
                         f"and up. DXY fell in {(cnh.dxy_dec < 0).sum()}/{n} windows. Recheck on 21 Dec."),
            assets=list(TITLES), wanted=[
                "Consistent 17:00 NY histories for INR, TWD, IDR and early SGD, and offshore CNH before 2011. "
                "A same-clock, dividend-reinvested Nifty and KOSPI pair would clarify the cash-index spread. "
                "Yahoo KOSPI total-return ETF checks for 328370.KS and 359210.KS returned HTTP 429."
            ])
    print(f"01 · {len(frames)} assets, {sum(map(len, frames.values()))} windows, {len(stats)} trend cells.")


if __name__ == "__main__":
    main()
