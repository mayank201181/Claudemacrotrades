"""Replay oil-specific public inputs after inputs_d07.py. Downloads stay outside Git."""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from inputs_d07 import REPO, ROOT, d07, verify

OUT = ROOT / "i05"
WORK = Path(os.environ["D07_WORK"]).resolve()
DATA = WORK / "i05"
HOSTS = {"www.eia.gov", "raw.githubusercontent.com"}


def fetch():
    """Keep exact pinned files. Validate moving EIA pages against dated content."""
    verify()
    if DATA.is_relative_to(REPO):
        raise ValueError("Choose an external D07_WORK")
    DATA.mkdir(parents=True, exist_ok=True)
    paths = {}
    for row in pd.read_csv(OUT / "sources.csv").itertuples():
        url = urlsplit(row.url)
        assert row.status == 200 and url.scheme == "https" and url.hostname in HOSTS
        assert Path(row.file).name == row.file
        path = DATA / row.file
        if not path.exists():
            response = requests.get(row.url, timeout=60, allow_redirects=False,
                                    headers={"User-Agent": "D07b-public-research/1.0"})
            if response.status_code != 200:
                raise ValueError(f"{row.file} HTTP {response.status_code}")
            path.write_bytes(response.content)
            time.sleep(.3)
        if sha256(path.read_bytes()).hexdigest() != row.sha256:
            if url.hostname == "raw.githubusercontent.com" or row.file.startswith("T4_"):
                raise ValueError(f"Changed pinned input {row.file}")
            print(f"{row.file} changed. Checking published dates and series.")
        paths[row.file] = path

    # t05_inputs reads the D07 manifest on import. Point it at an unedited Git
    # blob in scratch without copying any observations into the working tree.
    import sources

    for name in ("common.py", "t05_inputs.py"):
        assert (WORK / "d07code" / name).read_bytes() == d07(name)
    old_code = sources.CODE
    (DATA / "t05_sources.csv").write_bytes(d07("t05_sources.csv"))
    sources.CODE = DATA
    try:
        import t05_inputs as scan
    finally:
        sources.CODE = old_code
    return paths, scan


def futures(paths, scan, n):
    """D07 series() for all dates. Check the original December panel and EIA XLS."""
    file = f"RCLC{n}d"
    html = paths[file + ".htm"]
    rows = {}
    for block in re.findall(r"<tr.*?>(.*?)</tr>", html.read_text(encoding="latin1"), re.S):
        m = re.search(r"class='B6'>&nbsp;&nbsp;(\d{4} \w{3}- ?\d+) to ", block)
        if not m:
            continue
        monday = pd.Timestamp(datetime.strptime(m[1].replace("- ", "-"), "%Y %b-%d"))
        cols = re.findall("<td class='B3'>(.*?)</td>", block, re.S)
        assert monday.weekday() == 0 and len(cols) == 5
        for i, value in enumerate(cols):
            if re.fullmatch(r"-?[0-9.]+", value.strip()):
                day = monday + pd.Timedelta(days=i)
                assert day not in rows
                rows[day] = float(value)
    quotes = pd.Series(rows).sort_index()
    check = scan.series(html)
    pd.testing.assert_series_equal(quotes.loc[check.index], check)
    xls = pd.read_excel(paths[file + ".xls"], sheet_name="Data 1", skiprows=2,
                        index_col=0).iloc[:, 0].dropna().astype(float)
    pd.testing.assert_series_equal(quotes, xls, check_names=False)
    assert quotes.index[-1] == pd.Timestamp("2024-04-05")
    return quotes


def calendars(paths, scan):
    """Use issue dates. Two delayed weeks share the same WPSR issue day."""
    dec, issues = scan.releases(paths)
    other = pd.read_csv(paths["aa_release_calendar.csv"], parse_dates=["release_date"])
    dates = pd.DatetimeIndex(other.release_date[other.release_date.dt.year <= 2025])
    missing = issues.difference(dates)
    assert issues.is_unique and dates.difference(issues).empty
    assert list(missing) == list(pd.to_datetime(["2016-11-30", "2017-11-29"]))
    for day in missing:
        page = paths[f"special{day:%Y_%m_%d}.html"].read_text(encoding="latin1")
        assert day.strftime("%B %d, %Y") in page and "csv/table4.csv" in page
    assert dates[dates.duplicated()].tolist() == list(pd.to_datetime(["2022-06-29", "2023-11-15"]))
    assert len(issues) == 751 and issues.min() == pd.Timestamp("2011-08-03")
    scan_log = pd.read_csv(BytesIO(d07("t05_calendar.csv")), parse_dates=["event", "WTI_pre",
                                                                        "WTI_next_day"])
    scan_log = scan_log.set_index("event", verify_integrity=True)
    assert dec.index.equals(scan_log.index) and dec.early.equals(scan_log.early)
    np.testing.assert_allclose(dec.commercial_mmbbl, scan_log.commercial_mmbbl)
    assert list(dec.index[dec.early].year) == list(range(2011, 2025))
    assert list(dec.groupby("early").commercial_mmbbl.apply(lambda x: (x < 0).sum())) == [11, 11]
    assert list(scan_log.index[scan_log.late_clock]) == [pd.Timestamp("2025-12-29")]
    assert scan_log.loc["2025-12-29", "calendar_NY_inferred"] == "17:00"

    # A bulletin is a proxy for WPSR, even when the date is separately corroborated.
    pattern = r'href="(/petroleum/weekly/archive/(?:20\d\d/)?(\d{6})/[^"]+)"'
    bulletins = {pd.Timestamp(datetime.strptime(tok, "%y%m%d")): ref
                 for ref, tok in re.findall(pattern, paths["twip3.html"].read_text())}
    bull = pd.DatetimeIndex(sorted(bulletins))
    bull = bull[bull <= "2025-10-29"]
    shared = bull[bull >= issues.min()]
    exact = issues[issues <= bull.max()]
    assert (len(shared), len(exact), len(shared.intersection(exact))) == (743, 742, 733)
    assert exact[(exact.month == 12) & (exact.day >= 18) & (exact.day <= 24)].equals(
        shared[(shared.month == 12) & (shared.day >= 18) & (shared.day <= 24)])
    proxy = bull[bull.year < 2011]
    assert proxy.min() == pd.Timestamp("2002-01-16") and len(proxy) == 468
    for day in proxy[(proxy.month == 12) & (proxy.day >= 18) & (proxy.day <= 24)]:
        page = paths[f"twip{day.year}.html"].read_text(encoding="latin1")
        assert re.search(f"<b>(?:Released on )?{day:%B %d, %Y}<br>", page)
        txt = page.split("U.S. Crude Oil Stocks Graph.")[1][:2300]
        assert (day - pd.Timedelta(days=5)).strftime("%m/%d/%y") in txt
    # D07 inferred a 13-hour offset in December. In this calendar, 00:00
    # observations belong to the preceding NY date. A 12-hour DST offset
    # gives exactly the same dates for every available row.
    econ = pd.concat(pd.read_csv(paths[f"xau{year}.csv"]) for year in range(2008, 2011))
    subset = econ[(econ.Event == "Crude Oil Inventories") & (econ["Cur."] == "USD")]
    clock = pd.DatetimeIndex(pd.to_datetime(subset.Date + " " + subset.Time))
    corroborated = (clock - pd.Timedelta(hours=13)).normalize()
    assert corroborated.equals((clock - pd.Timedelta(hours=12)).normalize())
    assert corroborated.is_unique and len(corroborated) == 146
    assert (corroborated.weekday != 2).sum() == 19
    overlap = proxy[proxy.year >= 2008]
    assert len(overlap) == 157 and corroborated.difference(overlap).empty
    missing = overlap.difference(corroborated)
    assert not ((missing.month == 12) & (missing.day >= 18) & (missing.day <= 24)).any()
    assert (proxy.weekday != 2).sum() == 64
    assert "published on December 20" in paths["press280.html"].read_text(encoding="latin1")
    assert "from 5:00 pm on Wednesdays to 9:00 am on Wednesdays" in paths[
        "eia2002schedule.html"].read_text(encoding="latin1")
    return issues, proxy, scan_log


def live(paths, scan, nearby):
    """Current clock, dated D07 contracts, current calendar and published positions."""
    data = scan.inventory_snapshot(paths, {"WTI": nearby})
    econ = json.loads(paths["calendar_public.json"].read_bytes())
    stamp = pd.Timestamp(econ["updated"], tz=econ["timezone"]).tz_convert("UTC")
    assert stamp < pd.Timestamp("2026-12-21 03:00:08Z")
    nxt, = [r for r in econ["items"] if "當週EIA原油庫存(萬桶)" in r["title"]
            and r["date"] == "2026-12-23"]
    assert (nxt["time"], nxt["forecast"]) == ("23:30", "--")
    tape = pd.read_csv(WORK / "prices/positions.csv", parse_dates=["report", "released"])
    front = tape.loc[(tape.asset == "WTI") & (tape.released <= scan.END)].iloc[-1]
    assert front.released == scan.END and front.report == pd.Timestamp("2026-12-16")
    # Public D07 receipts, not a new download of the three rate-limited legs.
    audit = d07("t05_audit.md").decode()
    jan, jan5, feb, feb5 = map(float, re.search(
        r"\| WTI \| CLF27.NYM \| ([.\d]+) \| ([.+\d]+)% \| CLG27.NYM \| ([.\d]+) "
        r"\| ([.+\d]+)%", audit).groups())
    mar = float(re.search(r"March leg was \*\*([.\d]+)", audit)[1])
    assert np.isclose(nearby.loc[scan.END], jan) and round(100 * nearby.pct_change(5).iloc[-1], 2) == jan5
    assert f"+{feb-mar:.2f}** by 18 December" in audit
    return dict(close=scan.END, january=jan, february=feb, march=mar, feb_change_5_pct=feb5,
                jan_change_5_pct=jan5, feb_mar=feb - mar, report=front.report,
                released=front.released, managed_money=front.net, percentile=front.pctile,
                percentile_n=front.rank_n, change_1w=front.change, forecast_check_utc=str(stamp),
                dec23_forecast="unavailable", dec16_change_mmbbl=data["change"],
                dec16_expected_mmbbl=data["forecast"], us_stock_mmbbl=data["stock"])


def inputs():
    paths, scan = fetch()
    from common import price, states
    from sources import CACHE, OUTPUT

    receipts = pd.read_csv(BytesIO(d07("market_coverage.csv"))).set_index("asset")
    assert sha256((OUTPUT / "WTI.csv").read_bytes()).hexdigest() == receipts.at["WTI", "sha256"]
    assert sha256((OUTPUT / "positions.csv").read_bytes()).hexdigest() == d07(
        "positions.sha256").decode().split()[0]
    spreads = pd.read_csv(paths["spreads.dat"]).set_index("Instrument")
    cost = float(2 * spreads.at["CRUDE_W", "SpreadCost"])
    assert cost == .024
    one, two = [futures(paths, scan, n) for n in (1, 2)]
    issues, proxy, scan_log = calendars(paths, scan)
    current = price("WTI")
    volume = scan.quote(CACHE / "WTI.json", "CL=F", "volume").reindex(current.index)
    volume = volume.where(volume > 0)
    ratio = volume / volume.shift().rolling(20).median()
    np.testing.assert_allclose(ratio.reindex(scan_log.index), scan_log.WTI_vol_ratio, rtol=1e-7)
    live_data = live(paths, scan, current)

    # D07 C12 state is calculated at the prior observed close, before the release.
    hist = pd.concat([one.loc[:"2010"], current.loc["2011":]])
    prestate = pd.concat([states("WTI", px=one.loc[:"2010"]),
                          states("WTI", px=current).loc["2011":]])
    assert prestate.index.equals(hist.index)
    exp = pd.read_csv(paths["aa_expiries_CL.csv"], parse_dates=["expiry"])
    return hist, one, two, issues, proxy, prestate, ratio, cost, exp, scan_log, live_data
