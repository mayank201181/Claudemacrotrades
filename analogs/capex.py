"""Investment booms. Match the last 12 SPX monthly changes to seven historical
equity windows and compare with separately documented milestones. Historical
paths continue for 36 months. Annual accounts are fixed, dated comparisons.

Rebuild the closed US rail reference from the official M11005USM293NNBR.csv
by passing that file to python -m analogs.capex and capturing stdout.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from warnings import warn

import exchange_calendars as xc
import numpy as np
import pandas as pd
import requests


BOE = ("https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/129a27a53f0e26708a1ac8dec02e5ee4936073f6/history/a-millennium-of-macroeconomic-data-for-the-uk.xlsx",
       "4c23dd392a498691eac92659aec283fb43f28118bd80511dc87fc595974195eb")
DOW = ("https://raw.githubusercontent.com/fja05680/dow-sp500-100-years/52a1ddd481fc947e511f709896d4f2b3fb49fb0e/DJA-orig.csv",
       "8853e101ddc7603b6b2ff8dab4e71d53c76db103288eb4b33d4ff546d96419fa")

# Window years govern the price search. Use the month of a dated marker,
# or December to represent an annual observation. China announced the plan
# before its first full year. GM and RCA share a single Dow comparison.
# id, label, price series, first year, last year, source period, event, source
CYCLES = (
    # https://mpra.ub.uni-muenchen.de/21821/1/MPRA_paper_21821.pdf
    ("uk-rail", "Britain · rail", "UK", 1840, 1849, "1845-08-08",
     "British shares, rail price high", "BoE M13 X · Campbell, MPRA 21821 fig. 1"),
    # https://www.ltadvisors.net/Info/research/1873cycle.pdf
    ("us-rail", "US railroads", "RAIL", 1840, 1879, "1871",
     "rail shares, ICC construction peak year", "NBER m11005 · Fels, AER table I.4a"),
    # https://www.rose-hulman.edu/%7Ebremmer/EMGT/paper/white.pdf
    ("power", "US electricity, autos and radio", "DJI", 1920, 1929, "1928-03-05",
     "Dow, GM and RCA acceleration week", "Williamson, MeasuringWorth · White, 1990"),
    # https://www2.boj.or.jp/archive/en/announcements/press/koen_2010/ko1008a.htm
    ("japan", "Japan · property", "NKY", 1985, 1989, "1989-12-29",
     "Nikkei 225, price peak", "Nikkei · BoJ, Nishimura n.6"),
    # https://www.richmondfed.org/~/media/richmondfedorg/publications/research/economic_quarterly/2003/fall/pdf/wolman.pdf
    ("telecom", "US telecoms and dotcom", "NDX", 1995, 2002, "2000-03",
     "Nasdaq 100, telecom index boom end", "Yahoo Finance · Richmond Fed, Couper et al. §2"),
    # http://www.mof.gov.cn/zhengwuxinxi/caijingshidian/xinhuanet/200811/t20081110_88926.htm
    ("china", "China · infrastructure", "SHCOMP", 2009, 2013, "2008-11-09",
     "Shanghai Composite, stimulus announcement", "Yahoo Finance · China Ministry of Finance, Xinhua"),
    # https://www.opec.org/pr-detail/84-27-nov-2014.html
    ("shale", "US shale", "XOP", 2010, 2015, "2014-11-27",
     "XOP oil producers, OPEC output decision", "Yahoo Finance · OPEC, 166th meeting"),
)


def _archive(root, spec, offline):
    url, expected = spec
    path = Path(root) / "capex" / url.rsplit("/", 1)[1]
    if path.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Keep the raw capex cache outside the checkout")
    if path.exists():
        body = path.read_bytes()
    elif offline:
        raise FileNotFoundError(path.name)
    else:
        response = requests.get(url, timeout=(8, 45), allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f"{path.name} HTTP {response.status_code}")
        body = response.content
    if sha256(body).hexdigest() != expected:
        raise ValueError("Archive mismatch " + path.name)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    return path


def _uk(file):
    """Bank of England, A millennium of macroeconomic data, M13 column X (OGL)."""
    import openpyxl

    wb = openpyxl.load_workbook(file, read_only=True, data_only=True, keep_links=False)
    months = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    points = {}
    try:
        name, = [tab for tab in wb.sheetnames if tab.startswith("M13.")]
        for row in wb[name].iter_rows(min_row=5, max_col=24, values_only=True):
            year, month = row[:2]
            if isinstance(year, (float, int)) and 1839 <= year <= 1852:
                i = months.index(str(month).strip()[:3].lower()) + 1
                points[pd.Period(year=int(year), month=i, freq="M")] = float(row[23])
    finally:
        wb.close()
    return _reference(pd.Series(points).sort_index())


# NBER Macrohistory m11005, American Railroad Stock Prices for United States.
# https://fred.stlouisfed.org/series/M11005USM293NNBR describes the
# unreliable initial unweighted splice. Begin with the weighted observations.
RAIL = "M11005USM293NNBR"
RAIL_SPAN = pd.period_range("1857-01", "1882-12", freq="M")


def rail_reference(file):
    """Weighted observations. Cumulative % = 100 × (x[t]/x[first] − 1)."""
    df = pd.read_csv(file, na_values=".")
    if list(df.columns) not in (["DATE", RAIL], ["observation_date", RAIL]):
        raise ValueError("Expected official " + RAIL + " CSV")
    x = pd.Series(df[RAIL].to_numpy(float), index=pd.PeriodIndex(df.iloc[:, 0], freq="M"))
    x = x.reindex(RAIL_SPAN)
    if not (np.isfinite(x) & (x > 0)).all():
        raise ValueError("Incomplete or invalid weighted rail segment")
    y = 100 * (x / x.iloc[0] - 1)
    return (f"# NBER Macrohistory, American Railroad Stock Prices for United States · https://fred.stlouisfed.org/series/{RAIL}\n"
            + y.rename("pct_from_start").rename_axis("month").to_csv(float_format="%.11g", lineterminator="\n"))


def _reference(x):
    return pd.DataFrame({"close": x, "date": x.index.to_timestamp("M")})


def _monthly(x, last, shanghai=False):
    """Last observed close, ten observations and at most a one-week gap.
    The live month may be partial. Admit longer verified Shanghai holidays.
    """
    x = x.loc[x.index <= last].dropna().sort_index()
    if not x.index.is_unique or not (np.isfinite(x) & (x > 0)).all():
        raise ValueError("Invalid daily equity closes")
    months = x.index.to_period("M")
    prices = x.groupby(months)
    days = x.index.to_series().groupby(months).last()
    ends = days.index.to_timestamp("M")
    lag = (ends.where(ends < last, last) - days).dt.days
    ok = ((prices.size() >= 10) | (ends >= last)) & (lag <= 7)
    if shanghai:
        for m in days.index[(prices.size() >= 10) & lag.between(8, 14) & (ends < last)]:
            cal = xc.get_calendar("XSHG", start=str(m.year - 1), end=f"{m.year + 1}-01-10")
            if cal.date_to_session(m.to_timestamp("M"), direction="previous") == days.at[m]:
                ok.at[m] = True
    return pd.DataFrame({"close": prices.last(), "date": days})[ok]


def _path(monthly, match, forward, cutoff):
    """The continuation must exist but never affects scaling or distance."""
    idx = pd.period_range(match - 12, match + forward, freq="M")
    if idx[-1] > cutoff:
        return None
    w = monthly.reindex(idx)
    y = w.close.to_numpy(float)
    if not np.isfinite(y).all() or np.any(y <= 0):
        return None
    sigma = np.std(100 * np.diff(y[:13]) / y[:12], ddof=1)
    if not np.isfinite(sigma) or sigma <= 1e-10:
        return None
    return w.date, (100 * (y / y[12] - 1) / sigma)


def _line(name, dates, y, zero, step=1, note=""):
    dates = [pd.Timestamp(d).date().isoformat() for d in dates]
    return dict(label=name, start=dates[0], end=dates[zero], through=dates[-1], zero=zero, dates=dates,
                x=[(i - zero) * step for i in range(len(dates))],
                y=np.round(y, 6).tolist(), note=note)


def _history(key, series, cache, offline, first, last):
    if key == "UK":
        return _uk(_archive(cache, BOE, offline))
    if key == "RAIL":
        frame = pd.read_csv(Path(__file__).with_name("rail_reference.csv"), comment="#")
        if not pd.PeriodIndex(frame.month, freq="M").equals(RAIL_SPAN):
            raise ValueError("Unexpected US railroad calendar")
        rebased = 100 + frame.pct_from_start.to_numpy()
        if rebased[0] != 100 or not (np.isfinite(rebased) & (rebased > 0)).all():
            raise ValueError("Unexpected US railroad change")
        return _reference(pd.Series(rebased, index=RAIL_SPAN))
    if key == "DJI":
        # Use the pinned industrial series including historical Saturday sessions.
        source = pd.read_csv(_archive(cache, DOW, offline), skiprows=4,
                             parse_dates=["Date"], date_format="%m/%d/%Y").set_index("Date").DJIA
    elif key in series:
        source = series[key]
    else:
        return pd.DataFrame()
    end = pd.Timestamp(last + 3, 12, 31)
    return _monthly(source.loc[str(first - 2):end], end + pd.Timedelta(days=1), key == "SHCOMP")


def _latest_close(now):
    # Naive dates include that close. With an instant, honour early closes.
    date = now if now.tz is None else now.tz_convert("America/New_York").tz_localize(None)
    calendar = xc.get_calendar("XNYS", start=str(date.year - 1), end=f"{date.year + 1}-01-10")
    expected = calendar.date_to_session(date.normalize(), direction="previous")
    if now.tz is not None and now < calendar.session_close(expected):
        expected = calendar.previous_session(expected)
    return expected


def _market_pages(series, expected, cache, offline):
    if "SPX" not in series or series["SPX"].empty:
        return []
    tape = _monthly(series["SPX"], expected)
    if tape.empty or (expected - tape.date.iloc[-1]).days > 7:
        return []
    t = tape.index[-1]
    present = _path(tape, t, 0, t)
    if present is None:
        return []
    stale = (expected - tape.date.iloc[-1]).days
    label = "SPX" + (f" · stale by {stale} days" if stale else "")
    live = _line(label, *present, 12, note="Last observed close. Latest month may be partial.")
    pages = []
    for code, title, key, first, last, period, event, source in CYCLES:
        # Do not let a historical continuation overlap today's lead-in.
        if t.year <= first:
            continue
        try:
            history = _history(key, series, cache, offline, first, last)
        except (OSError, RuntimeError, ValueError, ImportError) as exc:
            warn(f"Skipped {code} capex comparison ({type(exc).__name__})", stacklevel=2)
            continue
        if history.empty:
            continue
        marker = pd.Period(period + "-12" if len(period) == 4 else period[:7], freq="M")
        fixed = _path(history, marker, 36, t - 13)
        if fixed is None:
            continue
        eligible = []
        for month in history.index[history.index.year >= first]:
            if month.year > last:
                break
            window = _path(history, month, 36, t - 13)
            if window is not None:
                gap = window[1][:13] - present[1]
                eligible.append((float(np.sqrt(np.mean(gap**2))), month, window))
        if not eligible:
            continue
        distance, month, closest = min(eligible, key=lambda x: (x[0], x[1]))
        marker_distance = float(np.sqrt(np.mean((fixed[1][:13] - present[1])**2)))
        marker_note = f"{period} · {event}. RMS gap {marker_distance:.2f} SD."
        if not first <= marker.year <= last:
            marker_note += " Outside the search period."
        offset = month.ordinal - marker.ordinal
        note = (f"{month} · {offset:+d} months from marker. Lowest RMS gap "
                f"{distance:.2f} SD among {len(eligible)} months in {first}–{last}.")
        if key in ("UK", "RAIL"):
            note += f" Month-end labels for monthly observations from {history.index[0]}."
            marker_note += " Month-end label."
        if month == marker:
            past = [_line("Closest and marker", *closest, 12, note=note + " " + marker_note)]
        else:
            past = [_line("Closest", *closest, 12, note=note),
                    _line("Marker", *fixed, 12, note=marker_note)]
        pages.append(dict(id="capex-" + code, title=title, unit="Monthly SD",
                          subtitle=f"{label} vs {event} ({period}). Compare 12 moves, then trace 36 months.",
                          clock="Months from match", source=source, lines=[live, *past],
                          closest=str(month), eligible=len(eligible), distance=round(distance, 6), marker=period,
                          months_from_marker=offset, marker_distance=round(marker_distance, 6)))
    return pages


# The daily feed omits Japan's early Saturdays. Keep just the completed
# comparison when the full exchange calendar is unavailable. Derived paths
# use _path and the original last traded date each month, no index levels.
# https://indexes.nikkei.co.jp/en/nkave/archives/data and Yahoo ^GSPC.
JAPAN_DATE = "2026-12-14"


def _japan_snapshot():
    rows = (
        ("SPX", "2025-12-31", "2026-12-14", "2026-12-14",
         "Frozen at the last observed SPX close for this comparison. Partial month.",
         [-0.460442, -0.1508, -0.349934, -1.509844, 0.743003, 1.971412, 1.704243, 1.67233, 2.322603,
          2.208055, 1.971444, 1.192322, 0.0]),
        ("Closest", "1986-12-27", "1987-12-28", "1990-12-28",
         "1987-12 · -24 months from marker. Lowest RMS gap 0.99 SD among 60 months in 1985–1989.",
         [-2.331452, -1.25458, -0.649373, 0.002166, 1.393341, 2.718214, 2.127601, 2.381466, 3.636583,
          3.621646, 1.437385, 0.914419, 0.0, 1.75519, 2.996111, 3.824747, 4.842191, 4.76658, 5.053827,
          5.404469, 4.725248, 5.179468, 5.227413, 6.527527, 6.999975, 8.15833, 8.487602, 9.18237,
          9.894724, 10.345425, 9.271967, 10.905033, 10.479357, 11.461196, 11.39008, 12.790358, 14.131781,
          12.725334, 10.610307, 6.854559, 6.532333, 9.420281, 8.45066, 7.713948, 3.595168, -0.472773,
          2.95644, 0.725351, 1.860724]),
        ("Marker", "1988-12-28", "1989-12-29", "1992-12-30",
         "1989-12-29 · Nikkei 225, price peak. RMS gap 5.41 SD.",
         [-7.747952, -6.489521, -6.131803, -5.37701, -4.603113, -4.113474, -5.279673, -3.50552, -3.967972,
          -2.901308, -2.978568, -1.457314, 0.0, -1.527955, -3.825708, -7.905931, -8.255995, -5.118546,
          -6.171936, -6.972296, -11.446913, -15.8663, -12.140823, -14.564665, -13.331203, -13.822764,
          -11.065702, -11.169382, -11.329342, -11.613916, -13.824692, -13.090507, -14.669744, -13.271278,
          -12.11589, -14.358759, -14.096491, -14.946521, -15.551927, -17.315181, -19.045147, -18.198373,
          -20.318336, -20.355011, -18.45198, -19.037743, -19.596643, -18.785959, -19.457247]),
    )
    lines = [dict(label=label, start=start, end=end, through=through, zero=12,
                  x=list(range(-12, len(y) - 12)), y=y, note=note)
             for label, start, end, through, note, y in rows]
    return dict(id="capex-japan", title=f"Japan · property · {JAPAN_DATE}", fixed=True,
                subtitle=f"Fixed SPX comparison at {JAPAN_DATE}. Nikkei 225 includes Saturday sessions.",
                unit="Monthly SD", clock="Months from match", source="Nikkei, Yahoo Finance · BoJ, Nishimura n.6", lines=lines,
                closest="1987-12", eligible=60, distance=0.994014, marker="1989-12-29",
                months_from_marker=-24, marker_distance=5.407006)


# Fixed statement extracts, annual observations. SEC 10-K and 10-Q sources
# under https://www.sec.gov/Archives/edgar/data/<CIK>/<accession>/.
# TTM = preceding fiscal year + fiscal YTD - prior comparable YTD. Sum the four
# companies before dividing. Amazon short-term debt includes its "other" line.
# 1018724 000101872424000161, 000101872425000123, 000101872426000004, 000101872426000040
# 1045810 000104581024000316, 000104581025000230, 000104581026000021, 000104581026000101
# 1326801 000132680124000081, 000162828025047240, 000162828026003942, 000162828026066773
# 1652044 000165204424000118, 000165204425000091, 000165204426000018, 000165204426000084
# 732713 000091205701007097, 000104746903007358
# 732717 000073271701000019, 000073271703000210
# 789019 000095017024118967, 000119312525256321, 000119312526323660, 000119312526436133
# 821189 000082118915000010, 000082118916000054, 000082118917000017
# 858877 000089161802004345, 000109581101505065
# Each tuple holds name, zero index, caveat and annual records in USD millions.
# End date, cash purchases, operating cash, sales, debt proceeds less repayments.
BUYERS = (
    ("Four buyers", 2, "Amazon, Alphabet, Meta and Microsoft. Global cash purchases include non-AI projects. Debt is company-wide.", (
        ("2024-09-30", 198937, 422696, 1370404, -33105),
        ("2025-09-30", 329758, 536728, 1560076, 7068),
        ("2026-09-30", 615355, 676816, 1856603, 269691))),
    ("SBC", 2, "Original match-year operating cash. Later accounts reflect Cingular and revised consolidation.", (
        ("1998-12-31", 8882, 12981, 46241, -565),
        ("1999-12-31", 10304, 16578, 49531, -2350),
        ("2000-12-31", 13124, 14299, 51476, 5128),
        ("2001-12-31", 11189, 14805, 45908, 274),
        ("2002-12-31", 6808, 15210, 43138, -4139))),
    ("BellSouth", 2, "Capital expenditure excludes separately purchased licences. Cingular changed consolidation.", (
        ("1998-12-31", 5212, 7741, 23123, 899),
        ("1999-12-31", 6200, 8199, 25224, 4375),
        ("2000-12-31", 6995, 8590, 26151, 2585),
        ("2001-12-31", 5997, 7998, 24130, -146),
        ("2002-12-31", 3785, 8246, 22440, -2614))),
    ("EOG", 2, "Gross additions exclude the working-capital adjustment. Sales include commodity derivatives.", (
        ("2012-12-31", 7355.116, 5236.777, 11682.636, 1234.138),
        ("2013-12-31", 7060.627, 7329.414, 14487.118, -400),
        ("2014-12-31", 8246.805, 8649.155, 18035.34, -3.78),
        ("2015-12-31", 5013.163, 3595.165, 8757.428, 749.943),
        ("2016-12-31", 2582.795, 2359.063, 7650.632, 167.55))),
)

# End date, revenue (RCA gross income), profit. China Railway in CNY millions.
# https://www.worldradiohistory.com/Archive-Station-Albums/Networks/NBC-Annual-Reports/RCA-Annual-Report-{year}.pdf (1928–1932)
# https://www1.hkexnews.hk/listedco/listconews/sehk/2012/0330/ltn201203307152.pdf §2.1.1
SUPPLIERS = (
    ("NVIDIA", 2, "US GAAP net income. Supplier sales sit outside the buyer totals.", (
        ("2024-10-27", 113269, 63074),
        ("2025-10-26", 187142, 99198),
        ("2026-10-25", 361808, 226257))),
    ("Cisco", 2, "US GAAP net income. An inventory charge contributed to the first loss shown.", (
        ("1998-07-25", 8489, 1331),
        ("1999-07-31", 12173, 2023),
        ("2000-07-29", 18928, 2668),
        ("2001-07-28", 22293, -1014),
        ("2002-07-27", 18915, 1893))),
    ("RCA", 1, "Gross income, all sources. Profit before preferred distributions. Victor changed the business in 1929.", (
        ("1927-12-31", 65.418621, 8.47832),
        ("1928-12-31", 101.851603, 19.834799),
        ("1929-12-31", 182.137739, 15.892562),
        ("1930-12-31", 137.037596, 5.526293),
        ("1931-12-31", 102.645419, 0.768903),
        ("1932-12-31", 67.361143, -1.133586))),
    ("China Railway", 1, "IFRS revenue and attributable profit from the 2011 results. Zero marks the first full stimulus year.", (
        ("2008-12-31", 225029, 1350),
        ("2009-12-31", 334045, 6875),
        ("2010-12-31", 456162, 7398),
        ("2011-12-31", 442216, 6690))),
)


def _filings(day):
    """Use only after the final filing day. Never roll the accounting clock."""
    pages = []
    for table, released, panels in [
        (BUYERS, "2026-10-30", (
            ("cash", "Capex / operating cash", "%", lambda x: 100 * x[0] / x[1]),
            ("sales", "Capex / sales", "%", lambda x: 100 * x[0] / x[2]),
            ("debt", "Net borrowing / capex", "%", lambda x: 100 * x[3] / x[0]))),
        (SUPPLIERS, "2026-12-09", (
            ("revenue", "Revenue and RCA gross income", "Match = 100", lambda x: x[0]),
            ("profit", "Supplier profit", "Match = 100", lambda x: x[1]))),
    ]:
        if day <= released:
            continue
        for key, title, unit, values in panels:
            lines = []
            for label, zero, note, records in table:
                dates, *data = zip(*records)
                y = values(np.array(data, float))
                if unit == "Match = 100":
                    y = 100 * y / y[zero]
                lines.append(_line(label, dates, y, zero, 12, note))
            stamp = lines[0]["end"]
            pages.append(dict(id="capex-" + key, title=f"{title} · {stamp}", unit=unit,
                              subtitle=f"Fixed disclosures. Trailing year to {stamp} vs historical fiscal years.",
                              source="SEC cash flow statements" if table is BUYERS else "SEC, RCA annual reports, HKEX",
                              clock="Months from period end", lines=lines, filed_through=released, fixed=True))
    return pages


def pages(series: dict[str, pd.Series], now: pd.Timestamp, cache: Path, *, offline=False) -> list[dict]:
    """Read local-currency daily levels. Output scaled paths and dated statements only."""
    now = pd.Timestamp(now)
    date = now if now.tz is None else now.tz_convert("America/New_York")
    expected = _latest_close(now)
    market = _market_pages(series, expected, cache, offline)
    if expected >= pd.Timestamp(JAPAN_DATE) and not any(p["id"] == "capex-japan" for p in market):
        market.append(_japan_snapshot())
    return market + _filings(date.date().isoformat())


if __name__ == "__main__":
    import sys
    sys.stdout.write(rail_reference(sys.argv[1]))
