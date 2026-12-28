"""C10 external context only. CFTC TFF full-size CME yen futures, leverage funds.

This script is independent of all intervention models. The release schedule
changed in December 2026. Use the latest Wednesday publication as of the fixed
cutoff, verify the as-of date and the change columns against the archived
report, and compute an empirical CDF of net contracts over three calendar years.
"""
import csv
import datetime as dt
import html
import io
import re
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "us_positioning.csv"
CUTOFF = dt.datetime.fromisoformat("2026-12-17T09:54:02+00:00")
SCHEDULE = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm"
MARKET = "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE"
ET = ZoneInfo("America/New_York")


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 research"})
    with urllib.request.urlopen(request, timeout=35) as r:
        return r.read()


def archive_url(year):
    return f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{year}.zip"


def schedule():
    cutoff = CUTOFF.astimezone(ET)
    try:
        body = html.unescape(re.sub("<[^>]+>", " ", get(SCHEDULE).decode()))
        body = " ".join(body.split())
        rule = re.search(r"reports are released at (\d+):(\d+) p\.m\. Eastern time\."
                         r".*?Wednesday report will include data from the previous Monday", body)
        days = re.search(fr"{cutoff.year} Release Schedule Month Dates {cutoff:%B} ((?:\d{{2}} )+)", body)
        if rule and days:
            hour, minute = map(int, rule.groups())
            return hour + 12, minute, days[1].strip()
    except OSError:
        if not OUTPUT.exists():
            raise
    # The rolling CFTC page drops historical dates. Reuse only the archived
    # schedule fields of a previous run, never positioning or percentile values.
    with OUTPUT.open() as f:
        snapshot, = csv.DictReader(f)
    assert snapshot["release_schedule_url"] == SCHEDULE
    hh, mm = map(int, snapshot["release_time_et"].split(":"))
    return hh, mm, snapshot["december_release_days"]


def main():
    hour, minute, days = schedule()
    cutoff = CUTOFF.astimezone(ET)
    calendar = [dt.datetime(cutoff.year, cutoff.month, int(day), hour, minute, tzinfo=ET)
                for day in days.split()]
    release = max(d for d in calendar if d <= cutoff)
    assert release.weekday() == 2, "This snapshot uses the Wednesday release of Monday positions."
    asof = release.date() - dt.timedelta(days=2)
    start = asof.replace(year=asof.year - 3)
    levels, urls = {}, []
    for year in range(start.year, asof.year + 1):
        urls.append(archive_url(year))
        with ZipFile(io.BytesIO(get(urls[-1]))) as z:
            table = z.read("FinFutYY.txt").decode("latin1")
        for row in csv.DictReader(io.StringIO(table)):
            if row["Market_and_Exchange_Names"].strip() != MARKET:
                continue
            d = dt.date.fromisoformat(row["Report_Date_as_YYYY-MM-DD"])
            if start < d <= asof:
                assert row["FutOnly_or_Combined"].strip() == "FutOnly"
                assert d not in levels
                levels[d] = row
    dates = sorted(levels)
    assert dates[-1] == asof and (dates[0] - start).days <= 7
    assert max((b-a).days for a, b in zip(dates, dates[1:])) <= 10
    last = levels[asof]
    code = last["CFTC_Contract_Market_Code"].strip()
    assert {r["CFTC_Contract_Market_Code"].strip() for r in levels.values()} == {code}

    def position(row):
        return tuple(int(row[f"Lev_Money_Positions_{side}_All"]) for side in ("Long", "Short"))

    def net(row):
        long, short = position(row)
        return long - short

    long, short = position(last)
    delta = tuple(int(last[f"Change_in_Lev_Money_{side}_All"]) for side in ("Long", "Short"))
    previous = levels[dates[-2]]
    assert tuple(a - b for a, b in zip(position(last), position(previous))) == delta
    url = f"https://www.cftc.gov/files/dea/cotarchives/{asof:%Y}/futures/financial_lf{asof:%m%d%y}.htm"
    archive = get(url).decode("latin1")
    block = archive[archive.index(MARKET):].replace("\r", "")
    assert f"CFTC Code #{code}" in block[:300]
    assert dt.datetime.strptime(re.search(r"Positions as of (\w+ \d+, \d{4})", archive)[1],
                                "%B %d, %Y").date() == asof
    match = re.search(r"Positions\n([\d, ]+)\n\s*Changes from:\s*(\w+ \d+, \d{4}).*?\n([\d, -]+)", block)
    assert dt.datetime.strptime(match[2], "%B %d, %Y").date() == dates[-2]
    for source, expected in [(match[1], position(last)), (match[3], delta)]:
        assert tuple(map(int, source.replace(",", "").split()[6:8])) == expected
    rank = sum(net(row) <= net(last) for row in levels.values())
    out = dict(market_code=code, report="CFTC TFF futures only, leveraged funds", as_of=asof,
               scheduled_et=release.isoformat(), scheduled_sgt=release.astimezone(ZoneInfo("Asia/Singapore")).isoformat(),
               cutoff_utc=CUTOFF.isoformat(), long_contracts=long, short_contracts=short,
               net_jpy_contracts=net(last), previous_as_of=dates[-2], previous_net=net(previous),
               delta_long=delta[0], delta_short=delta[1], delta_net=delta[0]-delta[1],
               rank_3y_le=rank, reports_3y=len(dates), first_report_3y=dates[0],
               pctile_net_3y=round(rank / len(dates) * 100, 4),
               archive_url=url, annual_files=" | ".join(urls), release_schedule_url=SCHEDULE,
               december_release_days=days, release_time_et=f"{hour:02}:{minute:02}")
    with OUTPUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out), lineterminator="\n")
        w.writeheader()
        w.writerow(out)
    print(OUTPUT.read_text())


if __name__ == "__main__":
    main()
