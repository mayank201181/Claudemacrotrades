"""Indonesia's administered fuel hikes. Print source observations and render D02 §8."""
from io import BytesIO
import json
import re

import numpy as np
import pandas as pd

from common import BLUE, NAVY, RED, TEAL, fetch, plt, save

RAW = "https://raw.githubusercontent.com/"
FUEL = RAW + ("joechrisnaldy/data-stories/52dc5d43e93064de125fbe3d289f68aa78bffebb/"
              "msci-fear-chain/docs/fuel-manifest.csv")
MAY08 = RAW + ("CogComp/ns-annotation/d0226acc94e5a7059b8d587b3c974ca2235829ae/"
               "data/ind/train/NS/session4/doc151_IND_WL_003303_20080524_H0023PG63")
PUMP = RAW + ("zakiego/dataset-daftar-harga-bbm-pertamina/"
              "3ec2410935abd59c00e34b48abd800f4cb0826a1/data-time-series/")
ASIA = RAW + "AsiaDecoded/Asia-vitals/e34c24ad0820238bb2f5980ad75d33d451ca54e6/data/id/"
SUN = RAW + ("Syafri1/BSVAR-Monetary-Spillover-Indonesia/"
             "de14bb41e8b1c55f21067ef0081215e7c6b2aed1/data/data_final_fix.csv")
BI_SPEECH = ("https://www.bis.org/speeches/"
             "20150521-strengthening-stability-accelerating-structural-reform-reinforce-economic-fundamentals")
BIS = "https://stats.bis.org/api/v1/data/"
OECD = ("https://sdmx.oecd.org/public/rest/data/OECD.ECO.MAD,DSD_EO@DF_EO,1.6/"
        "IDN.CPI_YTYPCT.A?startPeriod=2027&endPeriod=2027&format=csvfilewithlabels")


def csv(url):
    return pd.read_csv(BytesIO(fetch(url)))


def pump_prices():
    """Rupiah/litre. Read pre/post quotes, not annual highs or subsidy budget changes."""
    doc = csv(FUEL).set_index(["date", "product"], verify_integrity=True)
    report = json.loads(fetch(MAY08))["text"]
    assert "Harga BBM 24 Mei 2008" in report and "harga premium sebesar Rp.1500" in report
    prices = {}
    # The 23 May 2008 instrument was signed on Friday. Use the Saturday pump report.
    for (date, grade), row in doc.query("direction == 'rise' and status == 'verified'").iterrows():
        def amounts(text):
            return [int(m.replace(".", "")) for m in re.findall(r"\d[.]\d{3}", text)]

        if date in ("2014-11-18", "2015-03-28"):
            old, new = amounts(row.quote2)
        else:
            old = (int(row.old_quote.split()[int(row.old_column)]) if pd.notna(row.old_column)
                   else amounts(row.old_quote)[0])
            new, = amounts(row.quote)
        print(date, grade, row.instrument, old, new)
        anchor = "2008-05-24" if date == "2008-05-23" else date
        prices.setdefault(anchor, {})[grade] = (old, new)
    assert np.diff(prices["2008-05-24"]["Premium"]).item() == 1500

    def posted(day, grade):
        snapshot = json.loads(fetch(f"{PUMP}{day}-9-2022.json"))
        assert snapshot["date"] == f"{day}-9-2022"
        quotes = next(r["prices"] for r in snapshot["data"] if r["fuelType"] == grade)
        only, = {int(p["price"].removeprefix("Rp ").replace(".", "")) for p in quotes}
        return only

    # The September 1 snapshot lacks Solar. Use its last verified administered tariff.
    solar = doc.loc[("2016-04-01", "Solar")]
    assert solar.status == "verified" and solar.quote2.endswith("5.650 5.150")
    prices["2022-09-03"] = dict(Premium=(posted(1, "Pertalite"), posted(3, "Pertalite")),
                                Solar=(5150, posted(3, "Bio Solar")))
    print("2022-09-03 Pertalite and Bio Solar", prices["2022-09-03"])
    return {pd.Timestamp(day): {fuel: 100 * (b / a - 1) for fuel, (a, b) in pair.items()}
            for day, pair in prices.items()}


def inputs():
    # BPS-as-published y/y survives CPI basket rebases. Do not divide unlinked indices.
    cpi = csv(ASIA + "cpi/id_cpi.csv").query("series == 'all'").set_index("date").yoy
    cpi.index = pd.to_datetime(cpi.index).to_period("M")
    fx = csv(BIS + "WS_XRU/D.ID?format=csv").set_index("TIME_PERIOD").OBS_VALUE.dropna()
    bonds = csv(ASIA + "djppr/id_yield_daily.csv").set_index("date").y10.dropna()
    for series in (fx, bonds):
        series.index = pd.to_datetime(series.index)
        series.sort_index(inplace=True)
        assert series.index.is_unique
    sun = csv(SUN)
    sun.index = pd.PeriodIndex.from_fields(year=sun.Tahun, month=sun.Bulan, freq="M")
    bi = csv(BIS + "WS_CBPOL/M.ID?format=csv").set_index("TIME_PERIOD").OBS_VALUE
    bi.index = pd.PeriodIndex(bi.index, freq="M")
    # The BIS monthly file reports 7.50 in Nov 2014. Use the BI governor's slide 10
    # and a second monthly observation for that meeting. Keep other observations intact.
    assert b"25 bps to 7.75% in November 2014" in fetch(BI_SPEECH)
    assert sun.loc["2014-11", "BIRate"] == 7.75
    print("Nov 2014, BIS and BI respectively", bi.loc["2014-11"], sun.loc["2014-11", "BIRate"])
    bi.loc["2014-11"] = sun.loc["2014-11", "BIRate"]
    outlook = csv(OECD)
    assert len(outlook) == 1 and outlook.STRUCTURE_NAME.item() == "Economic Outlook No 120"
    print("OECD Dec 2026, annual 2027 headline CPI %", outlook.OBS_VALUE.item())
    return cpi, bi, fx, bonds, sun["1ybond"]


def changes(series, day, is_fx):
    """Last observation before the hike, then on or before each calendar anniversary."""
    targets = [day - pd.Timedelta(days=1)] + [day + pd.DateOffset(months=h) for h in (1, 3)]
    dates = [series.index.asof(t) for t in targets]
    assert all((t - d).days <= 4 for t, d in zip(targets, dates))
    values = series.loc[dates]
    print("  USDIDR" if is_fx else "  10y", {str(k.date()): v for k, v in values.items()})
    v = values.to_numpy()
    return 100 * ((v[1:] / v[0] - 1) if is_fx else v[1:] - v[0])


def scan():
    events = pump_prices()
    cpi, bi, fx, bonds, one_year = inputs()
    scenarios, yields = {}, {}
    for day, sizes in sorted(events.items()):
        t = day.to_period("M")
        yoy = cpi.loc[t - 1:t + 11]
        assert yoy.index.equals(pd.period_range(t - 1, t + 11)) and yoy.notna().all()
        rates = bi.reindex(pd.period_range(t - 1, t + 6))
        print(day.date(), "Petrol / diesel %", sizes, "CPI -1/0/1/3/6", yoy.iloc[[0, 1, 2, 4, 7]].tolist(),
              "BI -1 through +6", rates.tolist())
        print("  USDIDR %", changes(fx, day, True).round(3))
        if day > bonds.index.min():
            moves = changes(bonds, day, False)
            if "Premium" in sizes:
                yields[t.year] = moves
            print("  INDOGB 10y bp", moves.round(2))
        elif t - 1 >= one_year.index.min():
            levels = one_year.loc[[t - 1, t + 1, t + 3]].to_numpy()
            print("  Monthly SUN 1y, levels and bp", levels, 100 * (levels[1:] - levels[0]))
        if "Premium" in sizes:  # Mar 2015 had a regional petrol reset and a smaller Solar rise.
            scenarios[t] = (yoy.to_numpy()[1:] - yoy.iloc[0]) * (30 / sizes["Premium"])
    assert len(scenarios) == 6 and len(yields) == 4
    alt = pd.Timestamp("2008-05-23")
    print("Using 23 May decree", changes(fx, alt, True), changes(bonds, alt, False))
    paths = pd.DataFrame.from_dict(scenarios, orient="index")
    print("30% scaled headline change vs pre-hike month, pp\n", paths.round(3).to_string())
    print("Feb/Apr/Jul", paths[[1, 3, 6]].median().round(3).tolist())
    # Exclude March 2005 from the twelve-month average as October's much larger hike recurs.
    annual = paths.drop(pd.Period('2005-03', freq='M')).mean(axis=1)
    print("Means over 0..11, then median", annual.round(3).to_dict(), annual.median())
    return paths, pd.DataFrame.from_dict(yields, orient="index")


def chart(paths, yields):
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4), layout="constrained", width_ratios=[1.15, 1])
    a.set_title("January petrol +30%  ·  6 episodes")
    x = np.arange(7)
    curves = paths[x]
    for values in (curves.min(), curves.max()):
        a.plot(x, values, color="#BCD4DB", lw=0.8)
    a.fill_between(x, curves.min(), curves.max(), color="#E3F0F2", label="Range")
    a.plot(x, curves.median(), color=TEAL, marker="o", ms=4, lw=2.3, label="Median")
    a.plot(x, curves.iloc[-1], color=BLUE, ls="--", lw=1.8, label="Sep 2022")
    for i in (1, 3, 6):
        y = curves[i].median()
        a.annotate(f"+{y:.1f}", (i, y), xytext=(0, 8), textcoords="offset points",
                   ha="center", color=TEAL, fontsize=10, weight="bold")
    a.set(xticks=x, xticklabels="Jan Feb Mar Apr May Jun Jul".split(), ylim=(0, 4.25),
          xlim=(-0.23, 6.35), ylabel="CPI y/y vs pre-hike month (pp)")
    a.set_xlabel("Illustrative 2027 path scaled from past hikes")
    a.legend(loc="upper center", ncol=3, handlelength=1.5, columnspacing=1)
    b.set_title("10y yield change  ·  4 episodes")
    b.axvline(0, color=NAVY, lw=1)
    y = np.arange(len(yields))
    b.hlines(y, yields[0], yields[1], color="#A8BBC4", lw=2.3)
    for j, color, label in [(0, RED, "1 month"), (1, NAVY, "3 months")]:
        b.scatter(yields[j], y, s=46, color=color, label=label, zorder=3)
        for i, v in enumerate(yields[j]):
            side = 1 if v > yields.iloc[i, 1 - j] else -1
            b.annotate(f"{v:+.0f}", (v, i), xytext=(side * 7, 0), textcoords="offset points",
                       va="center", ha="left" if side > 0 else "right", color=color, fontsize=10)
    b.set(yticks=y, yticklabels=yields.index.astype(str), ylim=(3.43, -1.05),
          xlim=(-135, 144), xticks=[-100, -50, 0, 50, 100])
    b.set_xlabel("INDOGB 10y versus pre-hike quote (bp)")
    b.legend(loc="upper center", ncol=2)
    save(fig, "08_indonesia.png")


def main():
    chart(*scan())


if __name__ == "__main__":
    main()
