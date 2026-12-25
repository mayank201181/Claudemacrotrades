"""US Treasury rallies and the next FOMC, frozen at 16 Dec 2026 NY.

Run python t7_rates.py to replay the meeting and signal ledgers offline.
Use python t7_rates.py --fetch [--cache DIRECTORY] to rebuild from source.
Requires pandas, requests, lxml, matplotlib. Writes the dated signal and
meeting ledgers next to this file and ../charts/t7_rates.png. All rate and
spread fields in the ledgers use bp. Blank future fields are unresolved.
"""
import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from lxml import html
import matplotlib.pyplot as plt
import pandas as pd
import requests

END = pd.Timestamp("2026-12-16")
CODE = Path(__file__).resolve().parent
FED = "https://www.federalreserve.gov/monetarypolicy/"
TREASURY = ("https://home.treasury.gov/resource-center/data-chart-center/"
            "interest-rates/daily-treasury-rates.csv/{y}/all?"
            "type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv")


def source(cache, name, url):
    path = cache / name
    if not path.exists():
        response = requests.get(url, timeout=45, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"{url} returned HTTP {response.status_code}")
        path.write_bytes(response.content)
    return path


def curves(cache):
    rows = []
    for y in range(1990, END.year + 1):
        file = source(cache, f"tsy{y}.csv", TREASURY.format(y=y))
        df = pd.read_csv(file, usecols=["Date", "2 Yr", "10 Yr"], index_col="Date",
                         parse_dates=["Date"], date_format="%m/%d/%Y")
        assert (df.index.year == y).all() and len(df) > 220, file
        rows.append(df)
    p = pd.concat(rows, verify_integrity=True).sort_index().loc[:END].dropna()
    assert p.index[-1] == END and p.index.to_series().diff().dt.days.max() <= 5
    # Quote to integer bp before the inclusive 15 bp comparison.
    p = p.mul(100).round().astype(int).rename(columns={"2 Yr": "y2", "10 Yr": "y10"})
    p["slope"] = p.y10 - p.y2
    p["start_5"] = p.index.to_series().shift(5)
    p["dy2_prior5"] = p.y2.diff(5)
    for n in (5, 20, 40):
        p[f"end_{n}"] = p.index.to_series().shift(-n)
        p[f"dy2_{n}"] = p.y2.shift(-n) - p.y2
        p[f"dslope_{n}"] = p.slope.shift(-n) - p.slope
    return p


def policy(cache):
    changes = []
    for name, page in [("fed_archive.html", "openmarket_archive.htm"),
                       ("fedrate.html", "openmarket.htm")]:
        doc = html.parse(str(source(cache, name, FED + page)))
        for table in doc.xpath("//table"):
            yr = int(table.xpath("preceding::h4[1]")[0].text_content().strip())
            if yr < 1990 or yr > END.year:
                continue
            for row in table.xpath(".//tbody/tr"):
                date, up, down, level = [c.text_content().strip() for c in row.xpath("td|th")]
                effective = pd.Timestamp(f"{date.rstrip('*')} {yr}")
                # The Fed's modern table gives implementation dates. Its
                # scheduled decisions since liftoff took effect the next day.
                decision = effective - pd.Timedelta(days=int(yr >= 2015))
                if decision > END:
                    continue
                upper = round(float(level.split("-")[-1]) * 100)
                # Dec 2008 lowered the upper bound by 75, lower bound by 100.
                change = int(up) if up.isdigit() and int(up) else -int(down.split("-")[0])
                changes.append((decision, effective, upper, change))
    columns = ["last_change", "effective", "target_upper", "change_bp"]
    r = pd.DataFrame(changes, columns=columns).set_index("last_change").sort_index()
    assert r.index.is_unique and r.change_bp.iloc[0] < 0
    assert r.target_upper.diff().iloc[1:].eq(r.change_bp.iloc[1:]).all()
    hiking = r.change_bp.gt(0)
    # Start on an announced increase after easing, continue through holds,
    # stop on the first announced cut, including any intermeeting cut.
    r["cycle_start"] = r.index.to_series().where(hiking & ~hiking.shift(fill_value=False)).ffill()
    r["last_change"] = r.index
    return r


def meeting_day(year, label):
    # Handles 'January 31-February 1', 'Jan/Feb 31-1' and single-day meetings.
    month = re.findall("[A-Za-z]+", label)[-1][:3]
    day = re.findall(r"\d+", label)[-1]
    return pd.Timestamp(f"{month} {day} {year}")


def calendar(cache, active_years):
    doc = html.parse(str(source(cache, "fed2026.html", FED + "fomccalendars.htm")))
    dates = []
    for y in sorted(active_years | {END.year + 1}):
        year_dates = []
        for el in doc.xpath('//div[contains(@class,"fomc-meeting__date")]'):
            if not el.xpath("preceding::h4[1]")[0].text_content().startswith(str(y)):
                continue
            label = el.getprevious().text_content() + " " + el.text_content()
            if "(" not in label:
                year_dates.append(meeting_day(y, label))
        if not year_dates:  # Years that have rolled off the live calendar
            path = source(cache, f"fed{y}.html", FED + f"fomchistorical{y}.htm")
            for el in html.parse(str(path)).xpath('//h5[contains(.," Meeting - ")]'):
                year_dates.append(meeting_day(y, el.text_content().split(" Meeting")[0]))
        if y > END.year:
            dates.append(min(year_dates))  # Next scheduled date only, no outcome
        else:
            assert len(set(year_dates)) == 8, (y, year_dates)
            dates.extend(year_dates)
    return pd.DatetimeIndex(sorted(dates))


def scan(cache):
    prices = curves(cache)
    rates = policy(cache)
    p = prices.join(rates.reindex(prices.index, method="ffill"))
    p = p.loc[p.change_bp.gt(0)].copy()  # Status known at signal close
    schedule = calendar(cache, set(p.index.year))
    # By the Treasury mark, a regular announcement that day is already known.
    k = schedule.searchsorted(p.index, side="right")
    p["prev_fomc"], p["next_fomc"] = schedule[k - 1], schedule[k]
    assert (p.next_fomc - p.index).dt.days.max() < 65
    p["prev_bp"] = p.prev_fomc.map(rates.change_bp).fillna(0)
    p["next_bp"] = p.next_fomc.map(rates.change_bp).fillna(0).where(p.next_fomc <= END)
    p["intermeeting"] = pd.NaT
    p["intermeeting_bp"] = pd.NA
    for date, move in rates.change_bp.loc[~rates.index.isin(schedule)].items():
        mask = (p.index < date) & (date < p.next_fomc)
        p.loc[mask, "intermeeting"] = date
        p.loc[mask, "intermeeting_bp"] = move
    p["trigger"] = p.dy2_prior5.le(-15)
    signals = p.loc[p.trigger].drop(columns="trigger").copy()
    signals["first_in_interval"] = ~signals.next_fomc.duplicated()
    signals.index.name = "signal"
    # Baseline counts every eligible scheduled decision once even when no
    # preceding session met the rally threshold. Do not score Jan 2027.
    meetings = p.groupby("next_fomc").agg(prev_fomc=("prev_fomc", "first"),
                                          prev_bp=("prev_bp", "first"),
                                          n_signals=("trigger", "sum"),
                                          next_bp=("next_bp", "first"))
    meetings["first_signal"] = signals.index.to_series().groupby(signals.next_fomc).min()
    return prices, signals, meetings


def describe(prices, signals, meetings):
    first = signals.loc[signals.first_in_interval]
    for name, group in [("Every close", signals), ("First per meeting", first),
                        ("First after hike", first.loc[first.prev_bp > 0]),
                        ("First after hold", first.loc[first.prev_bp == 0])]:
        print(name, len(group), "next hike", (group.next_bp > 0).sum(), "/", group.next_bp.count())
        for h in (5, 20, 40):
            x = group[[f"dy2_{h}", f"dslope_{h}"]].dropna()
            print(f"+{h}, n={len(x)}, median 2y / slope", *x.median())
    done = meetings.dropna(subset=["next_bp"])
    print("Prior hike, signal, next hikes / meetings")
    print(done.groupby([done.prev_bp.gt(0), done.n_signals.gt(0)]).next_bp.agg(
        hikes=lambda x: x.gt(0).sum(), n="size"))
    spanning = first.loc[first.prev_bp.gt(0) & first.next_bp.notna()
                         & (first.start_5 < first.prev_fomc)]
    print("Five-session window spans the prior hike, next scheduled vote",
          int(spanning.next_bp.gt(0).sum()), "/", len(spanning),
          "hiked. Median slope change at +20 sessions", spanning.dslope_20.median())
    if prices is not None:
        print("Latest", prices[["start_5", "dy2_prior5", "y2", "slope"]].tail(2))
    print("Intermeeting changes", signals.intermeeting.value_counts())


def chart(signals):
    data = signals.loc[signals.first_in_interval & signals.prev_bp.gt(0)
                       & signals.next_bp.notna()].copy()
    data["year"] = data.cycle_start.dt.year
    assert data.next_bp.ge(0).all() and data.dy2_20.notna().all()
    groups = list(data.groupby("year"))
    n = len(groups)
    counts = data.loc[data.next_bp.gt(0)].year.value_counts()
    navy, teal, amber, muted = "#142D48", "#007971", "#BC640F", "#456077"
    fig = plt.figure(figsize=(13.6, 7.25), dpi=120, facecolor="white")
    fig.text(.045, .928, f"US 2y rallies  |  Two cycles accounted for {counts.nlargest(2).sum()} of "
             f"{counts.sum()} repeat hikes", fontsize=21, color=navy, weight="bold")
    fig.text(.045, .872, "First 2y yield drop ≥15bp in five sessions, measured at or after a Fed hike "
             "and before the next scheduled FOMC.", fontsize=12.8, color=muted)
    fig.text(.045, .804, "Next FOMC", color=navy, fontsize=12, weight="bold")
    fig.text(.166, .804, "●  Hike", color=teal, fontsize=12, weight="bold")
    fig.text(.257, .804, "◆  Hold", color=amber, fontsize=12, weight="bold")
    fig.text(.957, .804, f"One mark per vote in each panel   ·   n = {len(data)}",
             ha="right", fontsize=11.5, color=muted)
    foot, height = .214, .48
    fig.text(.044, .718, "Cycle start", fontsize=11.5, color=navy, weight="bold")
    fig.text(.155, .718, "Hikes / n", fontsize=11.5, color=navy, weight="bold", ha="center")
    for i, (year, frame) in enumerate(groups):
        y = foot + height * (1 - (i + .5) / n)
        fig.text(.044, y, str(year), fontsize=13, color=navy, weight="bold", va="center")
        fig.text(.155, y, f"{frame.next_bp.gt(0).sum()} / {len(frame)}",
                 fontsize=13, color=navy, ha="center", va="center")
    panels = [(.227, "dy2_20", "2y yield change, bp", (-85, 85), 40),
              (.620, "dslope_20", "2s10s change, bp (10y − 2y)", (-47, 47), 20)]
    for left, field, title, limits, step in panels:
        ax = fig.add_axes([left, foot, .339, height])
        ax.set(xlim=limits, ylim=(n - .5, -.5), yticks=[], xticks=[step * i for i in range(-2, 3)])
        ax.set_title(title, fontsize=12, color=navy, weight="bold", pad=12)
        ax.tick_params(length=0, labelsize=11, colors=muted, pad=7)
        ax.spines[:].set_visible(False)
        for y in range(n):
            if not y % 2:
                ax.axhspan(y - .5, y + .5, color="#F1F5F8", zorder=0)
        ax.grid(axis="x", color="#DCE6ED", lw=.8)
        ax.axvline(0, color="#778FA2", lw=1.35)
        for i, (_, frame) in enumerate(groups):
            # Stack nearby dots vertically without altering their bp values.
            placed = []
            for x, decision in frame.sort_values(field)[[field, "next_bp"]].values:
                offset = next(d for d in [0, -.25, .25, -.40, .40] if all(
                    abs(x - old) > .032 * (limits[1] - limits[0]) or abs(d - dy) >= .23
                    for old, dy in placed))
                placed.append((x, offset))
                ax.scatter(x, i + offset, marker="o" if decision else "D", s=82 if decision else 65,
                           color=teal if decision else amber, edgecolors="white", lw=.9, zorder=4)
    fig.text(.045, .094, "Trigger close to +20 Treasury sessions (4 weeks). Positive slope change = steepening. "
             "15 Dec 2026 awaits the 27 Jan vote.", fontsize=11.8, color=navy)
    fig.text(.045, .044, "US Treasury daily par yields and Federal Reserve decisions   ·   "
             "2 Jan 1990 to 16 Dec 2026 NY   ·   Windows can overlap.", fontsize=10.9, color=muted)
    dest = CODE.parent / "charts" / "t7_rates.png"
    dest.parent.mkdir(exist_ok=True)
    fig.savefig(dest)
    plt.close(fig)


def main(cache):
    if cache:
        cache.mkdir(exist_ok=True, parents=True)
        prices, signals, meetings = scan(cache)
        signals.to_csv(CODE / "t7_signals.csv", float_format="%.0f")
        meetings.to_csv(CODE / "t7_meetings.csv", float_format="%.0f")
    else:
        prices = None
        signals = pd.read_csv(CODE / "t7_signals.csv", index_col="signal", parse_dates=[
            "signal", "start_5", "cycle_start", "prev_fomc", "next_fomc", "intermeeting"])
        meetings = pd.read_csv(CODE / "t7_meetings.csv", index_col="next_fomc",
                               parse_dates=["next_fomc", "first_signal"])
        assert signals.dy2_prior5.le(-15).all() and meetings.n_signals.sum() == len(signals)
        assert signals.first_in_interval.equals(~signals.next_fomc.duplicated())
    describe(prices, signals, meetings)
    chart(signals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Rebuild from public sources")
    parser.add_argument("--cache", type=Path, help="Optional source cache outside the repository")
    args = parser.parse_args()
    if args.fetch and not args.cache:
        with TemporaryDirectory() as scratch:
            main(Path(scratch))
    else:
        main(args.cache)
