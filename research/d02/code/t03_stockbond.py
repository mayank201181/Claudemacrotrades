"""Common-close stock/bond returns and US inflation-week sell-offs.

Calendar histories are public research archives. The forecasts are vendor
estimates stored alongside releases, with no guarantee of their exact vintage.
"""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json

import numpy as np
import pandas as pd

from common import BLUE, END, INK, NAVY, RED, TEAL, fetch, plt, save, treasury, yahoo

RAW = "https://raw.githubusercontent.com/"
# FX calendar records, fixed to the commits used for this scan.
ARCHIVE = RAW + "MicroMediaSites/fx-tracker/5fc2102335cb483864f9fe657d88f4ec4805d250/data/calendar/"
SUMMER = RAW + "Gourav232003/cwt-macro-pipeline/81a1e79d716986d7b47cc9bd67cd13e6a1160417/data/raw/"
FALL = RAW + "traderaden-web/fx-macro-dashboard/ff4c2a4052bb937dc7cdfd7a553009a64a1d9a56/data/ff-history.json"
BLS = RAW + "IFC-Chalaco/us-economic-dashboard/5c2266869591d2254c2cffb733b416fa95edf16c/docs/data/economic_data.json"
DATES = RAW + "zhuanyi/alpha101/5b8c26f63ef10c9699c101730a784ccda82c6379/research/overnight/data/event_calendar.csv"
BIS = "https://data.bis.org/static/bulk/WS_LONG_CPI_csv_col.zip"
BEFORE = RAW + "QuarkFX/forex-economic-calendar/7b3332904f8b13250bacd0080c7b42a222f25690/output/forexfactory_21days.json"
AFTER = RAW + "oscarjwilliams1/econ-calendar/5f5a0d3d6b0e405c9e12f433aa37ba22b5ad318f/data/events.json"
PAIR = ["CPI m/m", "Core CPI m/m"]


def market():
    # Align prices first. A one-market holiday cannot manufacture a zero return.
    px = pd.concat({"spx": yahoo("^GSPC").round(2), "y": treasury(10)}, axis=1, join="inner")
    r = pd.DataFrame({"spx": px.spx.pct_change() * 100, "bp": (px.y.diff() * 100).round(4)})
    r["rho"] = r.spx.rolling(60).corr(-r.bp)
    r = r.loc["1998":END]
    assert r.index[-1] == END and not r.isna().any().any()
    np.testing.assert_allclose(r.rho.iloc[-1], -r.spx.tail(60).corr(r.bp.tail(60)))
    return r


def december():
    # Forecast snapshot at 08:09 UTC, before the 15 December 13:30 UTC PPI print.
    pre = json.loads(fetch(BEFORE))
    post = json.loads(fetch(AFTER))
    ppi = next(x for x in post["events"] if x["uid"] == "us_ppi-20261215")
    assert pre["updated_at"] < ppi["start"] < ppi["updated"]
    for field in ppi["fields"]:
        row = next(e for e in pre["events"] if e["country"] == "USD"
                   and e["title"] == field["label"] and e["datetime"] == ppi["start"])
        print(ppi["start"], field["label"], field["actual"], "vs", row["forecast"])
    cpi = next(x for x in post["events"] if x["uid"] == "us_cpi-20261210")
    return float(next(f["actual"] for f in cpi["fields"] if f["label"] == "CPI y/y").rstrip("%"))


def cpi_history():
    """Long comparator. Match the reference month to an actual release date."""
    dates = pd.read_csv(BytesIO(fetch(DATES)), parse_dates=["event_date"])
    dates = dates[(dates.event_type == "US_CPI") & (dates.scheduled == 1)].set_index("event_date")
    bis = pd.read_csv(BytesIO(fetch(BIS)), compression="zip", low_memory=False)
    us = bis[(bis.REF_AREA == "US") & (bis.FREQ == "M") & (bis.UNIT_MEASURE == 771)].iloc[0]
    yoy = pd.to_numeric(dates.reference_period.map(us)).round(1)
    # The calendar snapshot ends with the November and December release dates.
    # No October 2026 y/y due to the missing October 2025 price index.
    yoy.at[pd.Timestamp("2026-12-10")] = december()
    assert yoy.loc["1998":].loc[lambda s: s.isna()].index.tolist() == [pd.Timestamp("2026-11-10")]
    return yoy.dropna()


def archived_month(month):
    t = pd.read_csv(BytesIO(fetch(ARCHIVE + str(month) + ".csv")))
    return t.loc[(t.currency == "USD") & t.event.isin(PAIR + ["CPI y/y"])]


def surprises(yoy):
    """Jan 2022–Dec 2026, both m/m forecasts and actuals required."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        t = pd.concat(pool.map(archived_month, pd.period_range("2022-01", "2026-06", freq="M")))
    for col in ["actual", "forecast"]:
        t[col] = t[col].str.rstrip("%").astype(float)
    t["date"] = pd.to_datetime(t.date)
    t["surprise"] = t.actual - t.forecast
    # Check release dates and reported headline annual rates against the BIS/calendar join.
    check = t[t.event == "CPI y/y"].set_index("date").actual
    np.testing.assert_allclose(check, yoy.reindex(check.index))
    panel = t.pivot(index="date", columns="event", values="surprise")[PAIR].dropna()

    # Extend the same calendar with independent snapshots of its H2 forecasts.
    records = []
    for span in ["2026-07-12_2026-07-18", "2026-08-08_2026-09-06"]:
        records.extend(json.loads(fetch(SUMMER + "ff_" + span + ".json")))
    records.extend(e for e in json.loads(fetch(FALL))["events"]
                   if e["country"] == "USD" and "2026-09" <= e["date"][:7] <= "2026-12")
    fc = pd.DataFrame([(pd.Timestamp(e["date"][:10]), e["title"], float(e["forecast"].rstrip("%")))
                       for e in records if e["title"] in PAIR], columns=["date", "series", "fc"])
    fc = fc.pivot(index="date", columns="series", values="fc")[PAIR]
    # Compute from unrounded SA index levels in the Dec 15 BLS data snapshot.
    levels = {e["id"]: pd.DataFrame(e["observations"]).set_index("date").value
              for e in json.loads(fetch(BLS))["series"]}
    idx = pd.DataFrame(dict(zip(PAIR, [levels["CUSR0000SA0"], levels["CUSR0000SA0L1E"]])))
    idx.index = pd.PeriodIndex(idx.index, freq="M")
    actual = (100 * idx.pct_change(fill_method=None)).round(1).loc[fc.index.to_period("M") - 1]
    actual.index = fc.index
    out = pd.concat([panel, actual - fc]).round(1)
    assert out.index[-1] == pd.Timestamp("2026-12-10")
    assert out.loc["2026-12-10"].eq(0).all()
    assert len(out) == 58 and out.index.is_unique and not out.isna().any().any()
    return out


def episodes(r, dates):
    """One row per distinct sell-off day. Keep pre-release days separate."""
    sell = r.loc[r.spx <= -1].copy()
    weeks = dates.to_period("W-FRI")
    assert weeks.is_unique
    sell["print"] = sell.index.to_period("W-FRI").map(pd.Series(dates, index=weeks))
    sell = sell.dropna(subset=["print"])
    print("Prints", len(dates), "sell-offs incl. pre-release", len(sell), "rallies", (sell.bp < 0).sum())
    after = sell[sell.index >= sell["print"]]
    print(after.to_string(float_format=lambda v: f"{v:.3f}"))
    for t in (after, after[after.index == after["print"]], after[after.index > after["print"]]):
        print("Days", len(t), "weeks", t["print"].nunique(), "down", (t.bp < 0).sum(),
              "down 5bp+", (t.bp <= -5).sum(), "median bp", t.bp.median())


def chart(r):
    recent = r.tail(60).query("spx <= -1")
    fig, (ax, bars) = plt.subplots(2, 1, figsize=(10.6, 5.7), height_ratios=(1.65, 1),
                                   layout="constrained")
    ax.set_title("60-session correlation   •   S&P 500 return vs −Δ10y Treasury yield")
    ax.axvspan(pd.Timestamp("2021-07-01"), END, color=BLUE, alpha=.075, lw=0)
    ax.axhline(0, color=INK, lw=.85)
    ax.plot(r.index, r.rho, color=NAVY, lw=1.05)
    ax.scatter(END, r.rho.iloc[-1], color=TEAL, s=40, zorder=4)
    ax.annotate(f"{r.rho.iloc[-1]:+.2f}", (END, r.rho.iloc[-1]), xytext=(8, 0),
                textcoords="offset points", color=TEAL, weight="bold", va="center")
    ax.set(ylim=(-.9, .9), yticks=np.arange(-.8, .9, .4),
           xlim=(pd.Timestamp("1998-01-01"), pd.Timestamp("2028-11-01")))
    years = list(range(1998, 2027, 4))
    ax.set_xticks([pd.Timestamp(y, 1, 1) for y in years], years)
    ax.text(pd.Timestamp("2021-10-01"), -.72, "Since Jul 2021", color=BLUE, fontsize=9)
    bars.set_title("10y move in bp on S&P losses of 1% or more   •   last 60 sessions to 15 Dec 2026")
    bars.axhline(0, color=INK, lw=.85)
    bars.axhline(-5, color=TEAL, lw=1, ls="--")
    colors = [TEAL if y <= -5 else BLUE if y < 0 else RED for y in recent.bp]
    rects = bars.bar(np.arange(len(recent)), recent.bp, width=.59, color=colors)
    bars.bar_label(rects, labels=[f"{v:+.0f}" if v else "0" for v in recent.bp],
                   padding=3, fontsize=9.5, weight="bold",
                   bbox=dict(facecolor="white", edgecolor="none", pad=.25))
    labels = [f"{d.day} {d:%b}\n{v:.1f}%" for d, v in recent.spx.items()]
    bars.set_xticks(np.arange(len(recent)), labels, fontsize=9)
    bars.set(ylim=(-21, 5), yticks=[-20, -15, -10, -5, 0], xlim=(-.65, len(recent)-.35))
    save(fig, "03_stockbond.png")


def main():
    r = market()
    print(r.tail(5))
    print("2026 correlation low", r.loc["2026":, "rho"].idxmin().date())
    for period in (r, r.loc["2021-07":], r.loc["2026":], r.loc["2021-07":].iloc[:-60], r.tail(60)):
        sell = period.loc[period.spx <= -1]
        print(period.index[[0, -1]].date, "n", len(period), "median", period.rho.median(),
              "pctile", 100 * (period.rho <= r.rho.iloc[-1]).mean(), "sell-offs", len(sell),
              "down", (sell.bp < 0).sum(), "down 5bp+", (sell.bp <= -5).sum(), "median bp", sell.bp.median())
    yoy = cpi_history()
    data = surprises(yoy)
    print("Monthly headline and core surprises in pp", len(data))
    print(data.tail(6))
    episodes(r, data.index[data.max(axis=1) > 0])
    print("Long y/y comparator", len(yoy.loc["1998":]))
    episodes(r, yoy.index[(yoy >= 3) & (yoy.diff() > 0) & (yoy.index.year >= 1998)])
    chart(r)


if __name__ == "__main__":
    main()
