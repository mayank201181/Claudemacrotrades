"""D01 Indonesia. Run from anywhere with Python, pandas and matplotlib.

Set D01_WORK to choose a download cache. All observations are cut to the
completed session, plus each original publication's actual coverage.
"""
import gzip
import json
import os
import re
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("D01_WORK", "/tmp/d01")) / "t2"
CLOSE = pd.Timestamp("2026-12-14")
START = CLOSE - pd.DateOffset(years=3)
GH = "https://raw.githubusercontent.com/"
VITALS = GH + "AsiaDecoded/Asia-vitals/5992b55b936dbd585298b914b66c0e1fdfb739f7/"
ECON = GH + "yiyousiow000814/XAUUSD-Calendar-Agent/ae0ec72cdc79430b0e806a719496c33c7fded4a3/data/Economic_Calendar/"
URL = {
    "BI.csv": "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.ID?format=csv&startPeriod=2015-12-15",
    "er.csv": "https://data-api.ecb.europa.eu/service/data/EXR/D.IDR+THB+SGD+KRW+MYR+PHP+INR+CNY+USD.EUR.SP00.A?startPeriod=2015-12-15&format=csvdata",
    "cpi_bps.csv": VITALS + "data/id/cpi_bps/id_cpi_bps.csv",
    "bps202408.txt.gz": VITALS + "raw/id/cpi_bps/brs/2024-08.txt.gz",
    "bps202611.txt.gz": VITALS + "raw/id/cpi_bps/brs/2026-11.txt.gz",
    "djppr.csv": VITALS + "data/id/djppr/id_yield_daily.csv",
    "sbn.csv": VITALS + "data/id/djppr/id_sbn_ownership.csv",
    "djppr.json": VITALS + "data/id/djppr/release.json",
    "farid.csv": GH + "Faridfarid/idx-market-data/d2f906d943bcc1bd123fb7e0ba81106eac18e988/data/JKSE.csv",
    "idx_actual.json": GH + "darylrafael/nexus/f72e3785e5b193e2dd6fc3693ba6b64298031917/runs/2026-12-14/actual_market_data.json",
    "idx1.md": GH + "fafafifi123/indo-stock-analysis/27f2f6f6e0340117ea30f14529acc45a7175e461/README.md",
    "meetings.csv": GH + "mayank201181/Claudemacrotrades/012fce46b13d0639bb20d27cdb701380eac380e1/countries/cb_meetings.csv",
    "rate_changes.csv": GH + "EthanC100/em-macro/ffa230394d991d850d6c8413324d34ac330a2282/data/events/raw/rate_decisions_tr_id.csv",
    **{f"inv{y}.csv": ECON + f"{y}/{y}_calendar.csv" for y in [2018, 2022, 2023, 2024, 2026]},
}


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def source(name):
    path = CACHE / name
    if not path.exists():
        CACHE.mkdir(exist_ok=True, parents=True)
        with build_opener(NoRedirects).open(URL[name], timeout=60) as response:
            path.write_bytes(response.read())
    return path


def dated(name, key="date", cutoff=CLOSE):
    data = pd.read_csv(source(name), parse_dates=[key]).set_index(key).sort_index()
    assert data.index.is_unique
    return data.loc[:cutoff]


def prices():
    rate = dated("BI.csv", "TIME_PERIOD", "2026-12-09").OBS_VALUE.dropna()
    fx = pd.read_csv(source("er.csv"), parse_dates=["TIME_PERIOD"])
    eur = fx.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE").loc[:CLOSE]
    usd = eur.drop(columns="USD").div(eur.USD, axis=0)
    # All eight currencies share the ECB observation date and denominator.
    assert usd.notna().all().all() and usd.index.max() == CLOSE and usd.shape[1] == 8
    bond = dated("djppr.csv")[["y5", "y10"]]
    holders = dated("sbn.csv").query("freq == 'D'")
    coverage = json.loads(source("djppr.json").read_text())
    for label, frame in [("yield", bond), ("ownership", holders)]:
        assert frame.index[-1] == pd.Timestamp(coverage[label])
    jci = dated("farid.csv").close.dropna()
    last = json.loads(source("idx_actual.json").read_text())["ihsg"]
    assert last["status"] == "ok" and pd.Timestamp(last["candle_date"]) == CLOSE
    assert last["source"] == "yahoo_direct:^JKSE" and abs(jci.iloc[-1] - last["prev"]) < .01
    assert jci.index[-1] == CLOSE - pd.offsets.BDay(1)
    jci.loc[CLOSE] = last["close"]

    raw = pd.read_csv(source("cpi_bps.csv"), parse_dates=["date"])
    cpi = raw.pivot(index="date", columns="series", values="yoy")[["all", "core"]]
    cpi.index += pd.offsets.MonthEnd(0)
    cpi = cpi.loc[START:CLOSE].copy()
    # The structured extract omits August 2024 y/y. Read the release text.
    for month, name in [("2024-08-31", "bps202408.txt.gz"), ("2026-11-30", "bps202611.txt.gz")]:
        with gzip.open(source(name), "rt", encoding="utf-8") as f:
            body = " ".join(f.read().split())
        for col, pattern in [("all", r"terjadi inflasi year-on-year \(y-on-y\) sebesar (\d+,\d+)"),
                             ("core", r"inflasi y-on-y komponen inti.{1,55}?sebesar (\d+,\d+)")]:
            value = float(re.search(pattern, body, re.I)[1].replace(",", "."))
            assert pd.isna(cpi.loc[month, col]) or value == cpi.loc[month, col]
            cpi.loc[month, col] = value
    assert len(cpi) == 36 and cpi.notna().all().all()
    return rate, usd, bond, holders, jci, cpi


def decision_data(rate):
    # Drop holidays before differencing. The 2016 policy-instrument switch
    # was a downward rebase and is not a hike.
    step = rate.diff().mul(100).loc["2016":]
    events = step[step > 0].rename("bp").to_frame()
    events["rate"] = rate
    history = pd.read_csv(source("rate_changes.csv"), parse_dates=["announce_date"])
    past = history.query("iso3 == 'IDN' and change_bp > 0").set_index("announce_date").loc["2016":]
    assert past.index.equals(events.index[:-1])
    assert (events.bp.loc[past.index] == past.change_bp).all()
    events["extra"] = events.index.isin(past.index[past.scheduled == "N"])
    assert "25bp hike to 6.00% at the Nov 17-18 RDG" in source("idx1.md").read_text()
    assert events.index[-1] == pd.Timestamp("2026-11-18") and events.rate.iloc[-1] == 6
    meetings = pd.read_csv(source("meetings.csv"))
    assert "2026-12-16" in meetings.query("country == 'Indonesia'").decision_date.values
    calendars = [pd.read_csv(source(key), parse_dates=["Date"]) for key in URL if key.startswith("inv")]
    cal = pd.concat(calendars)
    matched = cal[(cal["Cur."] == "IDR") & (cal.Event == "Interest Rate Decision")]
    matched = matched.set_index("Date").reindex(events.index)
    actual = matched.Actual.str.rstrip("%").astype(float)
    assert actual.dropna().index.equals(past.index)
    assert actual.dropna().eq(events.rate.loc[past.index]).all()
    events["vs_fc"] = (events.rate - matched.Forecast.str.rstrip("%").astype(float)) * 100
    return events


def reactions(data, dates, bp=False):
    """Day is previous mark to decision date. Week bases are the decision mark."""
    s = data.dropna()
    mark = s.reindex(dates)
    assert mark.notna().all()
    previous = s.shift().reindex(dates)
    def delta(a, b):
        return 100 * (b - a if bp else b / a - 1)
    reaction = {"day": delta(previous, mark)}
    for weeks in [1, 4]:
        target = dates + pd.Timedelta(weeks=weeks)
        # Do not convert a right-censored window to a shorter one.
        future = s.reindex(target, method="ffill", tolerance=pd.Timedelta(days=3))
        future = future.where(target <= s.index[-1]).set_axis(dates)
        reaction[f"{weeks}w"] = delta(mark, future)
    return pd.DataFrame(reaction)


def peer_board(usd):
    sample = usd.loc[CLOSE - pd.DateOffset(years=1):]
    end = sample.iloc[-1]
    board = pd.DataFrame({"low": sample.min(), "high": sample.max(), "spot": end})
    board["range"] = 100 * (end - board.low) / (board.high - board.low)
    for label, days in [("1w", 7), ("4w", 28), ("1y", 365)]:
        board[label] = 100 * (sample.loc[CLOSE - pd.Timedelta(days=days):].iloc[0] / end - 1)
    return board.sort_values("1y"), sample


def scan(events, usd, bond, jci):
    pairs = {k: reactions(1 / usd[k], events.index) for k in usd}
    peers = pd.concat([r for k, r in pairs.items() if k != "IDR"])
    excess = pairs["IDR"] - peers.groupby(level=0).median()
    moves = {"IDR": pairs["IDR"], "IDR vs peers": excess,
             "5y": reactions(bond.y5, events.index, True),
             "10y": reactions(bond.y10, events.index, True), "JCI": reactions(jci, events.index)}
    idr = pairs["IDR"]
    gains = idr.day.gt(0)
    roundtrips = gains & ((1 + idr.day / 100) * (1 + idr["1w"] / 100) <= 1)
    assert len(events) == 18 and roundtrips.loc[events.extra].sum() == 0
    assert idr["4w"].isna().sum() == 1 and moves["5y"]["4w"].isna().sum() == 2
    return moves, gains, roundtrips


def fmt(x, decimals):
    if pd.isna(x):
        return "—"
    return format(x, f"{'+' if x else ''}.{decimals}f").replace("-", "−")


def supplement(events, moves, gains, roundtrips, board, sample, holders, bond, jci):
    """The linked table carries the full event list and field-level citations."""
    def link(key, name):
        return f"[{name}]({URL[key]})"
    follow = moves["IDR"].loc[gains, "1w"]
    scheduled_up = gains & ~events.extra
    subsequent = moves["IDR"].loc[scheduled_up, "1w"]
    relative = moves["IDR vs peers"].loc[scheduled_up, "1w"]
    assert len(subsequent) == len(relative) and subsequent.notna().all() and relative.notna().all()
    start = pd.Timestamp("2018-05-17")
    horizon = start + pd.Timedelta(weeks=4)
    last = bond.loc[:horizon].index[-1]
    assert last == jci.loc[:horizon].index[-1] == pd.Timestamp("2018-06-08")
    stale_bp = 100 * (bond.loc[last] - bond.loc[start])
    stale_jci = 100 * (jci.loc[last] / jci.loc[start] - 1)
    lines = [
        "# Indonesia · all BI hikes since 2016",
        "",
        "Each triplet runs **decision day / +1 week / +4 weeks**. Positive IDR means rupiah appreciation in USD terms. "
        "The relative column subtracts the event-specific median return of the seven peers below. "
        "Yield changes are in basis points, JCI returns are local price returns.",
        "",
        "| Date | BI bp → % | vs forecast bp | IDR % | vs peers pp | 5y bp | 10y bp | JCI % |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for dt, row in events.iterrows():
        date = f"{dt:%Y-%m-%d}" + (" †" if row.extra else "")
        cells = [date, f"+{row.bp:.0f} → {row.rate:.2f}", fmt(row.vs_fc, 0)]
        for col, frame in moves.items():
            cells.append(" / ".join(fmt(x, 0 if col.endswith("y") else 2) for x in frame.loc[dt]))
        lines.append("| " + " | ".join(cells) + " |")
    for text, operation in [("Median", "median"), ("n", "count")]:
        cells = [text, "", ""]
        for col, frame in moves.items():
            values = frame.agg(operation)
            cells.append(" / ".join(str(int(x)) if text == "n" else fmt(x, 1 if col.endswith("y") else 2) for x in values))
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend([
        "",
        f"Of {gains.sum()} same-day rupiah gains, {roundtrips.sum()} were fully erased by the following week. "
        f"Across those {gains.sum()} observations the following week’s median IDR return was {fmt(follow.median(), 2)}% "
        f"(range {fmt(follow.min(), 2)}% to {fmt(follow.max(), 2)}%). Both extra meetings (†) were among the exceptions.",
        "",
        f"**Scheduled decisions.** IDR appreciated on {scheduled_up.sum()} of {(~events.extra).sum()} scheduled hike days. "
        f"By the next week, {roundtrips[scheduled_up].sum()} of those {scheduled_up.sum()} rallies had fully reversed. "
        f"The median return from the decision mark was {fmt(subsequent.median(), 2)}% over that week, "
        f"or {fmt(relative.median(), 2)}pp versus the peer median. This subset conditions on the day’s sign.",
        "",
        "In USDIDR terms those weeks delivered "
        f"{fmt((100 / (1 + subsequent / 100) - 100).median(), 2)}% at the median "
        f"(range {fmt(100 / (1 + subsequent.max() / 100) - 100, 2)}% to "
        f"{fmt(100 / (1 + subsequent.min() / 100) - 100, 2)}%). These are spot moves before carry and costs.",
        "",
        f"Of the {events.vs_fc.count()} hikes with a forecast, {events.vs_fc.gt(0).sum()} exceeded it. "
        "The calendar is retrospective, with no verified pre-release timestamp for its forecast field. A dash denotes missing data or an unfinished window.",
        "",
        "Each day compares with that market’s previous observation. Forward returns start at the decision-date mark, "
        "using the last mark on or before +7 or +28 calendar days with a three-day tolerance. "
        "For 17 May 2018 the last local quotes available by the four-week horizon were 8 June, stale by 6 days. "
        f"The 5y, 10y and JCI had moved {fmt(stale_bp.y5, 0)}bp, {fmt(stale_bp.y10, 0)}bp and "
        f"{fmt(stale_jci, 2)}%. They are excluded from the four-week medians. "
        "For 18 November 2026 that horizon extends beyond the scan. "
        "Daily marks may straddle other news, and some four-week windows overlap.",
        "",
        "## Asian FX at the 14 December 2026 ECB reference rates",
        "",
        f"Quotes show local currency per USD. Range position runs from 0% at the low to 100% at the high "
        f"over {len(sample)} common observations from {sample.index[0]:%d %b %Y}. "
        "Returns are percentage changes in the USD value of each local currency, weakest annual performance first.",
        "",
        "| Unit | USD cross | 1y low | 1y high | Range | 1w % | 4w % | 1y % |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for ccy, row in board.iterrows():
        digits = 1 if ccy in ("IDR", "KRW") else 4
        levels = [f"{row[k]:,.{digits}f}" for k in ["spot", "low", "high"]]
        returns = [fmt(row[k], 2) for k in ["1w", "4w", "1y"]]
        lines.append("| " + " | ".join([ccy, *levels, f"{row['range']:.1f}%", *returns]) + " |")
    since = events.index[-1]
    share = holders.foreign_share
    delta = (bond.iloc[-1] - bond.loc[since]) * 100
    lines.extend([
        "",
        f"Over the week to 14 Dec, the median of the seven currencies excluding IDR was "
        f"{fmt(board.drop('IDR')['1w'].median(), 2)}%. Excluding KRW instead gives "
        f"{fmt(board.drop('KRW')['1w'].median(), 2)}% for the Korea comparison.",
        "",
        f"From {since:%d %b} to {share.index[-1]:%d %b %Y}, 5y and 10y yields rose {delta.y5:.0f}bp and {delta.y10:.0f}bp "
        f"while the nonresident share of tradable rupiah government securities rose from {share.loc[since]:.2f}% to {share.iloc[-1]:.2f}%. "
        "That stock measure does not establish the direction of FX hedges.",
        "",
        "## Public sources retrieved 15 Dec 2026 SGT",
        "",
        f"- {link('BI.csv','BIS D.ID from Bank Indonesia')} to 9 Dec 2026, stale by 5 days. "
        "Positive changes between consecutive valid daily observations. The August 2016 instrument change was a downward rebase. "
        f"{link('rate_changes.csv','Public BI decision chronology')} confirms the first 17 hikes through June 2026 and flags extra meetings. "
        f"A {link('idx1.md','23 November market recap')} dates the final hike to the 17–18 Nov meeting. "
        f"The {link('meetings.csv','published meeting calendar mirror')} gives 16 Dec.",
        f"- {link('er.csv','ECB EXR daily reference rates')} to 14 Dec 2026. "
        "The ratio of IDR per EUR to USD per EUR gives USDIDR. This post-decision proxy differs from both the domestic fixing and a 17:00 New York close.",
        f"- {link('cpi_bps.csv','BPS headline and core CPI via Asia Decoded')} for Dec 2023 to Nov 2026. "
        f"Published y/y rates by reference month, with the missing {link('bps202408.txt.gz','Aug 2024')} row taken from the release text "
        f"and the {link('bps202611.txt.gz','Nov 2026')} print cross-checked there.",
        f"- DJPPR {link('djppr.csv','primary-dealer benchmark quotations')} and {link('sbn.csv','SBN ownership')} "
        f"via Asia Decoded to {link('djppr.json','11 Dec 2026')}, stale by 3 days. "
        "5y is the shortest tenor in this matched official history. Benchmark rolls and quote timing can affect daily changes.",
        f"- {link('farid.csv','JKSE closing price archive')} through 11 Dec, then "
        f"{link('idx_actual.json','14 Dec JCI close')} retrieved at 18:04 Jakarta by the public mirror. The previous close matches to 0.01 point.",
        "- Investing.com calendar snapshots via a public archive for "
        + ", ".join(link(f"inv{year}.csv", str(year)) for year in [2018, 2022, 2023, 2024, 2026])
        + ". All 17 decisions through June match on date and rate. The 2026 file stops before the November hike.",
        "",
    ])
    (ROOT / "tables" / "t2_hikes.md").write_text("\n".join(lines), encoding="utf-8")


def chart(rate, usd, bond, jci, cpi, events):
    navy, teal, red, grey, line = "#142F49", "#007F79", "#C24B3C", "#627587", "#DEE6EB"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": navy,
                         "axes.labelcolor": navy, "xtick.color": grey, "ytick.color": grey})
    fig, axes = plt.subplots(4, figsize=(11, 8.0), sharex=True)
    fig.subplots_adjust(left=.088, right=.766, top=.833, bottom=.11, hspace=.48)
    fig.text(.036, .947, "USDIDR reached a one-year high after the November hike",
             fontsize=16.1, fontweight="bold")
    fig.text(.037, .908, "Indonesia   /   14 Dec 2023 to 14 Dec 2026      •      Dotted lines mark BI hikes",
             fontsize=10.5, color=grey)
    fig.add_artist(plt.Line2D([.037, .967], [.886, .886], color=line, transform=fig.transFigure))
    for i, (ax, title) in enumerate(zip(axes, [
        "Policy rate and inflation   /   %, CPI year on year",
        "USDIDR   /   rupiah per US dollar",
        "Rupiah government bonds   /   benchmark yield, %",
        "Jakarta Composite   /   index points",
    ])):
        ax.spines[:].set_visible(False)
        ax.set_title(title, loc="left", fontsize=11.2, color=navy, weight="bold", pad=6)
        ax.tick_params(axis="both", which="both", length=0, labelsize=9.4, pad=5)
        ax.grid(axis="y", color=line, linewidth=.72)
        ax.set_axisbelow(True)
        for date in events.loc[START:].index:
            ax.axvline(date, color="#9EAEB9", linewidth=1, ls=(0, (2, 2.5)), zorder=0)
        ax.set_xlim(START, CLOSE + pd.Timedelta(days=8))
        ax.margins(y=.11)
        if i in (1, 3):
            ax.yaxis.set_major_formatter("{x:,.0f}")
        ax.yaxis.set_major_locator(plt.MaxNLocator(nbins=4, steps=[1, 1.5, 2, 2.5, 5, 10]))
        ax.axvline(CLOSE + pd.Timedelta(days=8), color=line, lw=1.1)

    def trace(i, series, col, lw=1.4, policy=False):
        s = series.loc[START:].dropna()
        ax = axes[i]
        ax.plot(s.index, s, color=col, lw=lw, drawstyle="steps-post" if policy else "default")
        ax.scatter(s.index[-1], s.iloc[-1], s=18, color=col, edgecolor="white", lw=.6,
                   zorder=5, clip_on=False)

    trace(0, rate, navy, 2, policy=True)
    trace(0, cpi["all"], red, 1.7)
    trace(0, cpi.core, teal, 1.8)
    trace(1, usd.IDR, navy, 1.45)
    trace(2, bond.y10, navy, 1.35)
    trace(2, bond.y5, teal, 1.15)
    trace(3, jci, navy, 1.4)
    axes[0].set_yticks([0, 2, 4, 6])
    axes[2].set_yticks([5.5, 6, 6.5, 7, 7.5, 8])
    axes[-1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    axes[-1].tick_params(axis="x", pad=10)

    def note(i, y, text, color=grey, size=9.5, bold=False):
        axes[i].text(1.035, y, text, va="center", ha="left", color=color, fontsize=size,
                     weight="bold" if bold else "normal", transform=axes[i].transAxes)

    note(0, .89, f"BI   {rate.iloc[-1]:.2f}%", navy, 11, True)
    note(0, .69, f"{rate.index[-1]:%-d %b}  ·  stale by {(CLOSE - rate.index[-1]).days} days", size=9)
    note(0, .44, f"Headline   {cpi['all'].iloc[-1]:.2f}%", red, 10.5, True)
    note(0, .23, f"Core   {cpi.core.iloc[-1]:.2f}%", teal, 10.5, True)
    note(0, .035, "November CPI", size=9)
    note(1, .76, f"{usd.IDR.iloc[-1]:,.1f}", navy, 14.5, True)
    note(1, .48, "14 Dec  ·  ECB cross")
    note(1, .23, "Higher = weaker IDR")
    note(2, .82, f"10y   {bond.y10.iloc[-1]:.2f}%", navy, 11, True)
    note(2, .56, f"5y     {bond.y5.iloc[-1]:.2f}%", teal, 11, True)
    note(2, .27, f"{bond.index[-1]:%-d %b}  ·  stale by {(CLOSE - bond.index[-1]).days} days", size=9)
    note(3, .69, f"{jci.iloc[-1]:,.2f}", navy, 14.5, True)
    note(3, .41, "14 Dec  ·  JCI close")
    fig.text(.037, .026, "Sources   BIS, BPS and DJPPR via Asia Decoded, ECB, JKSE archives. "
             f"CPI by reference month (n={len(cpi)}). Other series daily.", fontsize=8.9, color=grey)
    fig.savefig(ROOT / "charts" / "t2_indonesia.png", dpi=165, facecolor="white")
    plt.close(fig)


def main():
    for folder in ("charts", "tables"):
        (ROOT / folder).mkdir(exist_ok=True)
    rate, usd, bond, holders, jci, cpi = prices()
    events = decision_data(rate)
    board, sample = peer_board(usd)
    moves, gains, roundtrips = scan(events, usd, bond, jci)
    supplement(events, moves, gains, roundtrips, board, sample, holders, bond, jci)
    chart(rate, usd, bond, jci, cpi, events)
    print("Medians across BI decisions")
    print(pd.DataFrame({k: v.median() for k, v in moves.items()}).round(3))
    print("Peer medians (%)")
    print(board.drop("IDR")[["1w", "4w", "1y"]].median().round(3))


if __name__ == "__main__":
    main()
