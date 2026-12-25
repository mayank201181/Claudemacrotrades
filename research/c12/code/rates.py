"""C12 rates, using only calendar, bank and cutoff columns. No decisions or FX values.

Run from research/c12 with python code/rates.py [--offline]. See rates_sources.md.
The D03 input conventions are adapted from PR 671, t1_hikes.py at fec9c14.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from functools import cache
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
import openpyxl
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
WORK = HERE.parent / "work"
CACHE = WORK / "rates"
END = pd.Timestamp("2026-12-16")
DAY = pd.Timedelta(days=1)
BANKS = {"GB": "BoE", "JP": "BoJ", "XM": "ECB", "US": "Fed",
         "AU": "RBA", "CA": "BoC", "NZ": "RBNZ"}
COLUMNS = """id y2_date y2_5_date y2_21_date y2_5_bp y2_21_bp y2_source y2_note
             priced_bp price_date price_method price_quote_pct price_base_pct
             price_base_date price_basis_bp price_basis_n price_week_date
             priced_week_bp repricing_bp price_note""".split()


def acquire(offline):
    """Raw files stay local. Immutable archives must match. Check rolling feeds below."""
    CACHE.mkdir(exist_ok=True, parents=True)
    with (HERE / "rates_pins.csv").open() as fp:
        pins = list(csv.DictReader(fp))
    allowed = {"stats.bis.org", "www.federalreserve.gov", "home.treasury.gov",
               "www.rba.gov.au", "www.bankofengland.co.uk", "www.mof.go.jp",
               "raw.githubusercontent.com", "data-api.ecb.europa.eu",
               "query1.finance.yahoo.com"}
    for row in pins:
        url = row["url"]
        loc = urlsplit(url)
        assert loc.scheme == "https" and loc.hostname in allowed
        name = row["file"]
        assert name == Path(name).name
        path = CACHE / name
        if not path.exists():
            if offline:
                raise FileNotFoundError(path)
            res = requests.get(url, headers={"User-Agent": "C12-public-markets-research/1.0"},
                               timeout=120, allow_redirects=False)
            if res.status_code != 200 or not res.content:
                raise RuntimeError(f"{name}: HTTP {res.status_code} or empty. No redirect followed.")
            receipt = {"source": url, "fetched_utc": datetime.now(timezone.utc).isoformat(),
                       "sha256": sha256(res.content).hexdigest(), "status": res.status_code}
            (CACHE / (name + ".meta")).write_text(json.dumps(receipt))
            path.write_bytes(res.content)
        if sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            if loc.hostname == "raw.githubusercontent.com":
                raise ValueError(f"Unexpected change to pinned archive {name}")
            print(f"Rolling response changed, checking dated marks for {name}")


def cleaned(s):
    x = s.dropna().astype(float).sort_index().loc["1998-01-01":END]
    assert x.index.is_unique and x.index.equals(x.index.normalize())
    assert np.isfinite(x).all() and not x.empty and x.between(-5, 20).all()
    return x


def series_check(data):
    """Ignore revisions to files' metadata or later periods, fail on changed inputs."""
    spec = HERE / "rates_series.csv"
    limits = pd.read_csv(spec, index_col="key").to_dict("index") if spec.exists() else {}
    result = {}
    for key, x in sorted(data.items()):
        if key in limits:
            x = x.loc[:limits[key]["end"]]
            data[key] = x
        body = x.to_csv(header=False, float_format="%.10f", date_format="%Y-%m-%d")
        result[key] = {"start": str(x.index[0].date()), "end": str(x.index[-1].date()),
                       "observations": len(x), "sha256": sha256(body.encode()).hexdigest()}
    pd.DataFrame.from_dict(result, orient="index").to_csv(CACHE / "series.csv", index_label="key")
    if result != limits:
        changed = [k for k in result if limits.get(k) != result[k]]
        raise ValueError(f"Inspect changed inputs in {CACHE / 'series.csv'}: {changed}")


def uk_curve(prefix, files, cols):
    """Read only the designated short-end columns after checking their maturity in years."""
    data = {}
    for archive in files:
        with ZipFile(CACHE / archive) as outer:
            for fn in outer.namelist():
                if not fn.startswith(prefix) or not fn.endswith(".xlsx"):
                    continue
                if re.search("1979|1985|1990", fn) or (prefix == "BLC" and "2016" in fn):
                    continue
                book = openpyxl.load_workbook(BytesIO(outer.read(fn)), read_only=True, data_only=True)
                try:
                    label = "spot curve" if prefix == "GLC Nominal" else "spot"
                    sheet = book[next(k for k in book.sheetnames if label in k.lower())]
                    verified = False
                    for row in sheet.iter_rows(max_col=max(cols) + 1, values_only=True):
                        if row[0] == "years:":
                            assert all(abs(row[idx] - yrs) < 1e-6 for idx, yrs in cols.items())
                            verified = True
                        if isinstance(row[0], datetime):
                            assert verified
                            data[row[0]] = [row[i] for i in cols]
                finally:
                    book.close()
    panel = pd.DataFrame.from_dict(data, orient="index", columns=cols)
    return panel.apply(pd.to_numeric, errors="coerce")


def us_data():
    body = ZipFile(CACHE / "h15.zip").read("H15_data.xml")

    def h15(code):
        raw = body.split(f'SERIES_NAME="{code}"'.encode(), 1)[1].split(b"</kf:Series>", 1)[0]
        pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', raw.decode())
        return cleaned(pd.Series({pd.Timestamp(d): float(v) for v, d in pairs}))

    cmt = h15("RIFLGFCY02_N.B")
    recent = pd.read_csv(CACHE / "tsy2026.csv", index_col="Date", parse_dates=["Date"],
                         date_format="%m/%d/%Y")["2 Yr"].dropna()
    cross = recent.index.intersection(cmt.index)
    assert len(cross) >= 200 and np.allclose(recent[cross], cmt[cross], atol=.01)
    values = {"ust2": recent.combine_first(cmt), "ff": h15("RIFSPFF_N.B"),
              "cp": h15("RIFSPPFAAD30_N.B"), "ust1m": h15("RIFLGFCM01_N.B")}
    for key, symbol in [("ZQ", "ZQ=F"), ("ZQF27", "ZQF27.CBT"), ("ZQG27", "ZQG27.CBT")]:
        obj, = json.loads((CACHE / (key + ".json")).read_text())["chart"]["result"]
        assert obj["meta"]["symbol"] == symbol
        dates = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
        dates = dates.tz_localize(None).normalize()
        # Quotes in percentage rate units throughout.
        values[key] = 100 - pd.Series(obj["indicators"]["quote"][0]["close"], index=dates)
    return values


def australia(num):
    current = pd.read_csv(CACHE / f"f{num}.csv", skiprows=10, index_col=0)
    current.index = pd.to_datetime(current.index, format="%d-%b-%Y")
    earlier = pd.read_excel(CACHE / f"f{num}hist.xls", sheet_name="Data", header=10, index_col=0)
    earlier.index = pd.to_datetime(earlier.index, errors="coerce")
    return pd.concat([earlier[earlier.index < current.index.min()], current]).apply(
        pd.to_numeric, errors="coerce")


def new_zealand():
    tables = []
    for key in ["nzhist.xlsx", "nzlatest.xlsx"]:
        book = openpyxl.load_workbook(CACHE / key, read_only=True, data_only=True)
        try:
            sh = book["Data"]
            sh.reset_dimensions()
            rows = sh.iter_rows(max_col=12, values_only=True)
            header = next(r for r in rows if r[0] == "Series Id")
            table = pd.DataFrame([r for r in rows if isinstance(r[0], datetime)], columns=header)
            tables.append(table.set_index("Series Id"))
        finally:
            book.close()
    combined = pd.concat(tables)
    out = {"nzocr": pd.to_numeric(combined["INM.DP1.N"], errors="coerce")}
    for name, identifier, suffix in [
        ("nz30", "INM.DB01.NZZV", "BILL_30D"), ("nz90", "INM.DB03.NZZV", "BILL_90D"),
        ("nz2", "INM.DG102.NZZCF", "BOND_2Y")]:
        before = cleaned(pd.to_numeric(combined[identifier], errors="coerce"))
        tail = cleaned(pd.read_csv(CACHE / f"NZD_{suffix}.csv", index_col="Date",
                                   parse_dates=["Date"]).Value)
        overlap = before.index.intersection(tail.index)
        assert len(overlap) > 3500 and (before[overlap] - tail[overlap]).abs().max() < .0001
        out[name] = pd.concat([before, tail.loc[tail.index > before.index.max()]])
    # Doubled bill prints in B2, also present in the public extension. No interpolation.
    for key, bad in [("nz30", 6.37), ("nz90", 6.72)]:
        day = pd.Timestamp("2014-05-09")
        assert np.isclose(out[key].at[day], bad)
        out[key] = out[key].drop(day)
    return out


def jp_data():
    parts = []
    for key in ["jgb.csv", "jgbcur.csv"]:
        part = pd.read_csv(CACHE / key, skiprows=1, encoding="cp932", na_values="-", index_col="Date")
        parts.append(pd.Series(part["2Y"].to_numpy(),
                               index=pd.to_datetime(part.index, errors="coerce", format="%Y/%m/%d")))
    jgb = pd.concat(parts)
    jgb = jgb[jgb.index.notna() & ~jgb.index.duplicated(keep="last")]
    old = pd.read_csv(CACHE / "jsda_trr_wide.csv", index_col="date", parse_dates=["date"])["1m"]
    new = pd.read_csv(CACHE / "trr_1m.csv", index_col="date", parse_dates=["date"]).trr_1m
    shared = old.index.intersection(new.index)
    assert len(shared) > 850 and np.allclose(old[shared], new[shared], equal_nan=True)
    return {"jp2": jgb, "trr": new.combine_first(old),
            "tona": pd.read_csv(CACHE / "tonacurr.csv", index_col="DATE", parse_dates=["DATE"],
                                date_format="%Y%m%d").CLOSE,
            "tibor": pd.read_csv(CACHE / "tibor.csv", index_col="date", parse_dates=["date"])["1MONTH"]}


def supplements(data):
    """Dated market archives, restricted to observed domestic business days."""
    # Each old OIS 1D field is a cross-check only. Use the independent fixing in the model.
    for cur, calendar, overnight in [
        ("GBP", "gilt", "sonia"), ("CAD", "ca2", "corra"), ("EUR", "euribor", "eonia"),
        ("USD", "ust2", "ff"), ("NZD", "nzocr", "nzocr")]:
        quotes = pd.read_csv(CACHE / f"{cur}OIS.csv", parse_dates=[0], index_col=0)
        errors = (quotes["1D"] - data[overnight]).dropna().abs() * 100
        assert len(errors) >= 4000 and errors.quantile(.99) < .01
        if cur == "GBP":
            # The official 1m OIS zero series takes priority wherever available.
            spread = (quotes["1M"] - data["gb1"]).dropna().abs() * 100
            assert len(spread) >= 1800 and spread.median() < .2
        data[cur + "1m"] = quotes["1M"].reindex(data[calendar].index)
    for name, path, code, calendar in [
        ("nzgb", "NZGBBenchmarks", "GNZGB2 Index", "nzocr"),
        ("nzbill", "NZD", "NDBB1M   Curncy", "nzocr"),
        ("agb", "AGBBenchmarks", "GACGB2 Index", "au30")]:
        fmt = "%Y-%m-%d" if name == "agb" else "%m/%d/%Y"
        daily = pd.read_csv(CACHE / (path + ".csv"), index_col=0, parse_dates=[0],
                            date_format=fmt)[code]
        data[name] = daily.reindex(data[calendar].index)
    for key, official, count, cap_bp in [("nzgb", "nz2", 750, 1), ("nzbill", "nz30", 1750, 1),
                                        ("agb", "au2", 4300, 2)]:
        diff = (data[key] - data[official]).dropna().abs() * 100
        assert len(diff) >= count and diff.median() <= cap_bp
    # interest.co.nz government benchmark archive. The upstream reader already converted
    # source epochs to Auckland dates. Exclude weekend fillers and zero placeholders.
    nz = pd.read_parquet(CACHE / "interest_yields.parquet", columns=["date", "value"],
                         filters=[("ccy", "==", "NZD"), ("tenor", "==", "2Y"),
                                  ("source", "==", "interest_co_nz_b2")]).set_index("date").value
    nz = nz.loc[(nz > 0) & (nz.index.weekday < 5)].reindex(data["nzocr"].index)
    diff = (nz - data["nz2"]).dropna().abs() * 100
    assert len(diff) >= 3850 and diff.median() < 1.01 and nz.loc["2008"].count() == 252
    data["nzgov"] = nz
    old_ois = pd.read_csv(CACHE / "eurswap_daily.csv", index_col="date", parse_dates=["date"])["1m"]
    diff = (old_ois - data["EUR1m"]).dropna().abs() * 100
    assert len(diff) >= 2300 and diff.median() < .21
    transition = (data["eonia"] - data["estr"]).dropna() * 100
    assert len(transition) >= 579 and np.allclose(transition, 8.5)
    # The archived EURIBOR file contains four exact repeats.
    eur = pd.read_csv(CACHE / "euribor_1m.csv", parse_dates=["#date"])
    eur = eur.drop_duplicates().set_index("#date").rate.sort_index()
    diff = (eur - data["euribor"]).dropna().abs() * 100
    assert len(diff) >= 2900 and diff.max() <= .301
    data["euribor"] = pd.concat([data["euribor"], eur.loc[eur.index > data["euribor"].index.max()]])
    data.update(ecb_watch())
    return {k: cleaned(v) for k, v in data.items()}


def ecb_watch():
    """Use cumulative expected bp as published. Do not derive bp from rounded probabilities."""
    out = {}
    for stamp in ["Oct21", "Oct28", "Dec09", "Dec16"]:
        text = (CACHE / f"policy{stamp}.html").read_text()
        obj = json.loads(re.search(r'<script[^>]+id="ops"[^>]*>(.*?)</script>', text, re.S)[1])
        when = pd.Timestamp(obj["built"]).tz_convert("America/New_York")
        day = pd.Timestamp(obj["asOf"])
        assert not obj["warn"] and day == when.tz_localize(None).normalize() and when.hour < 17
        rows = [r for r in obj["rows"] if r["code"] == "EA"]
        assert rows[0]["d"] == ("2026-10-29" if stamp.startswith("Oct") else "2026-12-17")
        # Keep rates in percentage points, like the rest of the panel.
        out.setdefault("watch" + rows[0]["d"], {})[day] = rows[0]["bp"] / 100
        if stamp.startswith("Dec"):
            assert rows[1]["d"] == "2027-02-04"
            out.setdefault("watch2027-02-04", {})[day] = (rows[1]["bp"] - rows[0]["bp"]) / 100
    return {k: pd.Series(v) for k, v in out.items()}


def panels():
    data = us_data() | new_zealand() | jp_data()
    ois = uk_curve("OIS", ["ukois.zip", "uknew.zip"], {1: 1 / 12, 3: .25})
    f1 = australia(1)
    data.update(sonia=pd.read_csv(CACHE / "soniahist.csv", parse_dates=["DATE"],
                                  date_format="%d %b %Y", index_col="DATE").IUDSOIA,
                gb1=ois[1], gb3=ois[3],
                gilt=uk_curve("GLC Nominal", ["ukglc.zip", "uknew.zip"], {4: 2})[4],
                blc=uk_curve("BLC", ["ukliab.zip"], {1: 1 / 12})[1],
                au2=australia(2).FCMYGBAG2D, auois=f1.FIRMMOIS1D, aucash=f1.FIRMMCRID,
                au30=f1.FIRMMBAB30D, au90=f1.FIRMMBAB90D)
    for key, file in [("eu2", "eu2.csv"), ("eu3m", "ecbYC3M"), ("dfr", "ecbdfr.csv"),
                      ("estr", "estr.csv"), ("eonia", "ecbeonia.csv"), ("fv", "ecbemms_FV.csv")]:
        data[key] = pd.read_csv(CACHE / file, index_col="TIME_PERIOD",
                                parse_dates=["TIME_PERIOD"]).OBS_VALUE
    data["bund"] = pd.read_csv(CACHE / "wt3401.csv", skiprows=5, header=None, na_values=".",
                               index_col=0, parse_dates=[0])[1]
    data["euribor"] = pd.read_csv(CACHE / "euribor1m.csv", index_col="quote_date",
                                  parse_dates=["quote_date"]).euribor_1m
    for cc in ["jpy", "nzd", "cad"]:
        t = pd.read_csv(CACHE / f"{cc}1m.csv", index_col="DATE", parse_dates=["DATE"])
        data[cc + "libor"] = pd.to_numeric(t.VALUE, errors="coerce")
    for key, name, start in [("jpois", "JPY_TONAR_LCH", "2024"), ("caois", "CAD_CORRA", "2020")]:
        x = pd.read_parquet(CACHE / f"ois_{name}_1M.parquet").set_index("timestamp").value
        # Corrupt pre-sample fields in the public archive. D03 uses these precise start rules.
        x = x.sort_index().loc[start:].dropna()
        assert x.between(-1, 10).all()
        data[key] = x
    zeros = 100 * pd.read_csv(CACHE / "cad_daily.csv", index_col="Date", parse_dates=["Date"],
                               usecols=["Date", "ZC025YR", "ZC200YR"], skipinitialspace=True, na_values="na")
    data.update(cazero=zeros.ZC200YR, ca90=zeros.ZC025YR,
                ca2=pd.read_csv(CACHE / "CAD_NOM_2Y.csv", index_col="Date", parse_dates=["Date"]).Value,
                cabill=pd.read_csv(CACHE / "CAD_BILL_3M.csv", index_col="DATE", parse_dates=["DATE"],
                                   date_format="%Y%m%d").CLOSE,
                corra=pd.read_csv(CACHE / "corra.csv", index_col="date", parse_dates=["date"]).corra)
    src = pd.read_csv(CACHE / "bis98.csv", parse_dates=["TIME_PERIOD"])
    for cc, g in src.groupby("REF_AREA"):
        data[BANKS[cc]] = g.set_index("TIME_PERIOD").OBS_VALUE
    data["RBA"] = data["RBA"].round(2)
    data = {k: cleaned(v) for k, v in data.items()}
    data = supplements(data)
    series_check(data)
    # Yahoo's encoded decimal prices have binary32 noise. Restore the quoted tick precision
    # before the monthly strip magnifies it, including before each sign comparison.
    for name in ("ZQ", "ZQF27", "ZQG27"):
        quoted_rate = data[name].round(4)
        assert (quoted_rate - data[name]).abs().max() < .000004
        data[name] = quoted_rate
    return data


def last(s, cut, lag=4):
    """Return an observed date, never a projected quote or an event-day value."""
    i = s.index.searchsorted(cut, side="right") - 1
    if i >= 0 and cut - s.index[i] <= lag * DAY:
        return s.index[i]
    return None


def yield_state(data, bank, cut):
    key, label = {
        "Fed": ("ust2", "Treasury CMT"), "BoE": ("gilt", "BoE gilt zero"),
        "RBA": ("au2", "RBA F2"), "BoJ": ("jp2", "MoF JGB"),
        "RBNZ": ("nz2", "RBNZ B2"), "BoC": ("ca2", "BoC benchmark"),
        "ECB": ("eu2", "ECB AAA zero"),
    }[bank]
    # Use one curve for BOTH ends of each change. Cover the warm-up on the older series.
    if bank == "ECB" and cut < pd.Timestamp("2005-01-01"):
        key, label = "bund", "Bundesbank WT3401"
    if bank == "BoC" and cut < pd.Timestamp("2001-02-01"):
        key, label = "cazero", "BoC zero"
    result = yield_window(data[key], cut, label)
    # During holes in the domestic benchmark, require the full alternative history.
    fallback = {"RBNZ": [("nzgb", "NZGB GNZGB2"), ("nzgov", "NZGB interest.co.nz")],
                "RBA": [("agb", "ACGB GACGB2")]}
    if bank in fallback and "y2_21_bp" not in result:
        for alternate, source in fallback[bank]:
            extra = yield_window(data[alternate], cut, source)
            if "y2_21_bp" in extra:
                if alternate == "nzgov":
                    window = data[alternate].loc[extra["y2_21_date"]:extra["y2_date"]]
                    if window.diff().abs().max() >= .30:
                        extra["y2_note"] = "possible benchmark roll | daily move >=30bp"
                return extra
            if "y2_5_bp" in extra and "y2_5_bp" not in result:
                result = extra
        if cut == END and bank == "RBA":
            result["y2_note"] += " | last RBA F2 " + str(data[key].loc[:cut].index[-1].date())
    return result


def yield_window(s, cut, label):
    day = last(s, cut, lag=5)
    if day is None:
        return {"y2_source": label, "y2_note": "no 2y mark within 5 days"}
    i = s.index.get_loc(day)
    out = {"y2_source": label, "y2_date": day}
    for n, cap in [(5, 12), (21, 40)]:
        if i < n or day - s.index[i - n] > cap * DAY:
            out["y2_note"] = "insufficient contiguous history"
            continue
        out[f"y2_{n}_date"] = s.index[i - n]
        out[f"y2_{n}_bp"] = 100 * (s.iat[i] - s.iat[i - n])
    return out


def policy(data):
    """Basis anchors only. These entries never imply a delivered change."""
    p = {k: data[k] for k in BANKS.values()}
    p["DFR"] = data["dfr"]
    # BoJ operating target was sometimes quantities. See rates_sources.md for evidence.
    # Use zero as the near-zero baseline and the marginal deposit tier through QQE.
    anchors = [
        ("1999-03-01", "2000-08-10", 0.), ("2001-03-19", "2006-03-08", 0.),
        ("2013-04-04", "2016-02-15", .10), ("2016-02-16", "2016-09-20", -.10),
    ]
    jp = p["BoJ"]
    for a, b, r in anchors:
        segment = pd.Series(r, index=pd.date_range(a, b))
        assert segment.index.intersection(jp.index).empty
        jp = pd.concat([jp, segment])
    p["BoJ"] = jp.sort_index()
    return p


def basis_history(quotes, target, tenor):
    """Store a term spread by its *maturity*. It is usable only after that date."""
    daily = target.reindex(pd.date_range(target.index.min(), target.index.max()),
                           method="ffill", limit=6)
    checks = daily.rolling(tenor + 1)
    flat = checks.max().eq(checks.min())
    due = (quotes - daily).dropna()
    due.index = due.index + tenor * DAY
    return due[flat.reindex(due.index, fill_value=False)]


def quoted(day, method, quote, base_day, base, bp=None, **extra):
    return dict(price_date=day, price_method=method, price_quote_pct=quote,
                price_base_pct=base, price_base_date=base_day,
                priced_bp=100 * (quote - base) if bp is None else bp, **extra)


def fed_strip(data, cut, meeting):
    """D03 month-to-date futures strip. Exclude same-day EFFR prints."""
    w = last(data["ZQ"], cut)
    days = meeting.days_in_month
    remaining = days - meeting.day
    if w is None or remaining < 4 or (w.year, w.month) != (meeting.year, meeting.month):
        return None
    known = data["ff"].loc[:w - DAY]
    if known.empty or w - known.index[-1] > 5 * DAY:
        return None
    ref = data["Fed"].loc[:w] if meeting.year < 2008 else known
    if ref.empty:
        return None
    base = ref.iat[-1]
    path = known.reindex(pd.date_range(meeting.replace(day=1), meeting), method="ffill")
    path[path.index >= w] = base
    if path.isna().any():
        return None
    q = data["ZQ"].at[w]
    bp = 100 * ((q * days - path.sum()) / remaining - base)
    return quoted(w, "ZQ nearby strip", q, ref.index[-1], base, bp)


def future_strip(data, cut, bank, meeting):
    """Extract increments only where the fixed public schedule permits a strip."""
    if bank == "Fed" and meeting == pd.Timestamp("2027-01-27"):
        # Only the 27 Jan decision falls inside the two listed contracts.
        w = last(data["ZQF27"], cut)
        if w is None or w not in data["ZQG27"].index:
            return None
        jan, feb = data["ZQF27"].at[w], data["ZQG27"].at[w]
        return quoted(w, "ZQ Jan-Feb 2027 strip", feb, w, jan, 100 * (feb - jan) * 31 / 27)
    if bank == "BoE" and meeting == pd.Timestamp("2027-02-04"):
        # Strip the first decision from both zeros before solving for the second.
        w = last(data["gb3"], cut)
        if w is None or w not in data["gb1"].index:
            return None
        fix = last(data["sonia"], w - DAY)
        if fix is None:
            return None
        base = data["sonia"].at[fix]
        t1, t3 = 365 / 12, 365 / 4
        n1, n2 = (pd.Timestamp("2026-12-17") - w).days, (meeting - w).days
        if not (0 < n1 < t1 < n2 < t3 < (pd.Timestamp("2027-03-18") - w).days):
            return None
        dec = (data["gb1"].at[w] - base) * t1 / (t1 - n1)
        q = data["gb3"].at[w]
        bp = 100 * ((q - base) * t3 - dec * (t3 - n1)) / (t3 - n2)
        return quoted(w, "BoE OIS 1m/3m Feb strip", q, fix, base, bp)
    return None


@cache
def excluded_dates():
    # Date keys only. Some unscheduled meetings can reset pricing even at unchanged rates.
    rows = pd.concat([pd.read_csv(HERE / f"{name}_exclusions.csv", usecols=["bank", "date"],
                                  parse_dates=["date"]) for name in ("asia", "west")])
    return {bank: pd.DatetimeIndex(g.date) for bank, g in rows.groupby("bank")}


class Pricer:
    # Terms in days. Order is priority within each bank and tenor.
    TERMS = {
        "BoE": [("blc", 30, "BoE liabilities 1m")],
        "Fed": [("cp", 30, "H.15 AA financial CP 30d"), ("ust1m", 30, "Treasury CMT 1m")],
        "ECB": [("euribor", 30, "EURIBOR 1m"), ("eu3m", 90, "ECB AAA zero 3m")],
        "BoJ": [("trr", 30, "JSDA Tokyo repo 1m"), ("jpylibor", 30, "JPY LIBOR 1m"),
                ("tibor", 30, "JBA TIBOR 1m")],
        "RBA": [("au30", 30, "RBA F1 bills 30d"), ("au90", 90, "RBA F1 bills 90d")],
        "BoC": [("cadlibor", 30, "CAD LIBOR 1m"), ("ca90", 90, "BoC zero 3m"),
                ("cabill", 90, "Canada bills 3m")],
        "RBNZ": [("nz30", 30, "RBNZ B2 bills 30d"), ("nzbill", 30, "NZ bills NDBB1M"),
                 ("nzdlibor", 30, "NZD LIBOR 1m"),
                 ("nz90", 90, "RBNZ B2 bills 90d")],
    }
    OIS = {
        "BoE": [("gb1", "sonia", "BoE OIS 1m - SONIA"), ("GBP1m", "sonia", "GBP OIS 1m - SONIA")],
        "BoJ": [("jpois", "tona", "TONA OIS 1m - TONA")],
        "BoC": [("caois", "corra", "CORRA OIS 1m - CORRA"),
                ("CAD1m", "corra", "CAD OIS 1m - CORRA")],
        "RBA": [("auois", "aucash", "RBA OIS 1m - cash")],
        "ECB": [("fv", "estr", "ECB OIS 1-3m - ESTR"), ("EUR1m", "eonia", "EUR OIS 1m - EONIA")],
        "Fed": [("USD1m", "ff", "USD OIS 1m - EFFR")],
        "RBNZ": [("NZD1m", "nzocr", "NZD OIS 1m - OCR")],
    }

    def __init__(self, data, requests, bank=None):
        self.data = data
        self.policy = policy(data)
        self.history = {}
        for b, methods in self.TERMS.items():
            if bank is not None and b != bank:
                continue
            for key, tenor, _ in methods:
                for anchor in ([b, "DFR"] if b == "ECB" else [b]):
                    self.history[key, anchor] = basis_history(data[key], self.policy[anchor], tenor)
        self.dates = {b: pd.DatetimeIndex(rows.date) for b, rows in
                      requests[requests.kind == "decision"].groupby("bank")}

    def ois(self, cut, key, fixing, method):
        q = self.data[key]
        w = last(q, cut)
        if w is None:
            return None
        if key == "auois" and (last(self.data["au30"], cut) or w) > w:
            return None
        if key == "fv" and w <= pd.Timestamp("2019-10-01"):
            fixing, method = "eonia", "ECB OIS 1-3m - EONIA"
        base = self.data[fixing]
        prior = last(base, w - DAY)
        if prior is None:
            return None
        mark = quoted(w, method, q.at[w], prior, base.at[prior])
        previous = base.loc[:prior].iloc[-6:-1]
        if len(previous) == 5 and abs(base.at[prior] - previous.median()) >= .25:
            mark["fixing_jump"] = True
        return mark

    def term(self, bank, cut, meeting, key, tenor, method):
        quotes = self.data[key]
        w = last(quotes, cut)
        if w is None or w + tenor * DAY <= meeting:
            return None
        anchor = "DFR" if bank == "ECB" and meeting >= pd.Timestamp("2014-06-01") else bank
        target = self.policy[anchor]
        base_day = last(target, w, lag=6)
        if base_day is None:
            return None
        basis = self.history[key, anchor].loc[w - 365 * DAY:w - DAY]
        if len(basis) < 20:
            return None
        if bank == "BoJ" and base_day not in self.data[bank].index:
            method += " (zero anchor)" if target.at[base_day] == 0. else " (deposit anchor)"
        correction = 100 * basis.median()
        base = target.at[base_day]
        bp = 100 * (quotes.at[w] - base) - correction
        return quoted(w, method, quotes.at[w], base_day, base, bp,
                      price_basis_bp=correction, price_basis_n=len(basis))

    def quote(self, bank, cut, meeting, same=None):
        def eligible(mark):
            return mark and (same is None or mark["price_method"] == same)

        if bank == "ECB":
            # Two public snapshots one week apart, time-stamped before each prior close.
            series = self.data.get("watch" + str(meeting.date()))
            if series is not None and cut in series.index:
                return quoted(cut, "Central Bank Watch OIS model", None, None, None, 100 * series.at[cut])
        if meeting > END + 30 * DAY:
            if bank in {"BoE", "ECB", "Fed"}:
                return future_strip(self.data, cut, bank, meeting)
        else:
            if bank == "Fed":
                x = fed_strip(self.data, cut, meeting)
                if eligible(x):
                    return x
            for key, fixing, method in self.OIS[bank]:
                x = self.ois(cut, key, fixing, method)
                if eligible(x):
                    return x
        options = self.TERMS[bank]
        if bank == "BoC":
            # As in D03, a current local print can replace an older London quote.
            options = sorted(options, key=lambda v: last(self.data[v[0]], cut) or pd.Timestamp.min,
                             reverse=True)
        for key, tenor, method in options:
            x = self.term(bank, cut, meeting, key, tenor, method)
            if eligible(x):
                return x
        return None

    def price(self, bank, cut, meeting):
        x = self.quote(bank, cut, meeting)
        if x is None:
            why = ("December and February not separable" if bank == "ECB" and meeting > END
                   else "no eligible term quote or basis")
            return {"price_note": why}
        method, w = x["price_method"], x["price_date"]
        notes = []
        if "Watch" in method:
            notes.append("third-party OIS model" + (" less Dec" if meeting.year == 2027 else ""))
        elif "strip" not in method:
            notes.append("multi-meeting/dilution" if any(s in method for s in ("3m", "90d"))
                         else "fixed-tenor dilution")
        if "anchor" in method:
            notes.append("BoJ regime proxy")
        if method == "ECB OIS 1-3m - ESTR" and w <= pd.Timestamp("2021-12-31"):
            notes.append("EONIA/ESTR mix | EONIA alternative -8.5bp")
        if x.pop("fixing_jump", False):
            notes.append("overnight vs preceding 5 median >=25bp")
        lag = self.quote(bank, cut - 7 * DAY, meeting, same=method)
        if lag is not None and lag["price_method"] == method:
            old = lag["price_date"]
            prev = self.dates.get(bank, pd.DatetimeIndex([]))
            # The weekly pair cannot span an earlier decision or a change of policy baseline.
            # Effective dates can follow announcements. Include stale announcements in the check.
            anchor = "DFR" if bank == "ECB" and meeting >= pd.Timestamp("2014-06-01") else bank
            start = lag.get("price_base_date") or old
            changed = self.policy[anchor].loc[start:w].nunique() > 1
            # Count both endpoints conservatively for excluded actions. On 29 Sep 2008
            # the emergency BoJ meeting ended after that day's London JPY LIBOR fix.
            other = excluded_dates().get(bank, pd.DatetimeIndex([]))
            if ((old <= other) & (other <= w)).any():
                notes.append("unscheduled decision in weekly window")
            elif ((start < prev) & (prev <= w)).any() or changed:
                notes.append("intervening decision or reset")
            else:
                x.update(price_week_date=old, priced_week_bp=lag["priced_bp"],
                         repricing_bp=x["priced_bp"] - lag["priced_bp"])
                if lag.get("fixing_jump"):
                    notes.append("weekly comparison overnight jump >=25bp")
        else:
            notes.append("no comparable weekly quote")
        if notes:
            x["price_note"] = " | ".join(notes)
        return x


def build(data, req):
    req = req.reset_index(drop=True)
    assert req.id.is_unique and req.pre_date.le(END).all() and req.pre_date.lt(req.date).all()
    assert req.kind.isin(["release", "setup", "decision"]).all()
    pricing = Pricer(data, req)
    records = []
    for r in req.itertuples(index=False):
        out = {"id": r.id}
        if r.bank in BANKS.values():
            out.update(yield_state(data, r.bank, r.pre_date))
            if r.kind != "release":
                out.update(pricing.price(r.bank, r.pre_date, r.date))
        else:
            assert r.kind == "release"
        records.append(out)
    result = pd.DataFrame.from_records(records, columns=COLUMNS)
    result["price_basis_n"] = result["price_basis_n"].astype("Int64")
    # Leave exact zero at equality without introducing spurious surprise signs.
    for col in ("priced_bp", "priced_week_bp", "repricing_bp", "y2_5_bp", "y2_21_bp"):
        result[col] = result[col].round(8)
    for col in ("price_date", "price_base_date", "price_week_date", "y2_date", "y2_5_date", "y2_21_date"):
        valid = result[col].notna()
        assert result.loc[valid, col].le(req.loc[valid, "pre_date"]).all()
    for c, max_days in [("price_date", 4), ("y2_date", 5)]:
        assert (req["pre_date"] - result[c]).dropna().le(max_days * DAY).all()
    m = result.repricing_bp.notna()
    elapsed = req.loc[m, "pre_date"] - result.loc[m, "price_week_date"]
    assert elapsed.between(7 * DAY, 11 * DAY).all()
    for n, bound in ((5, 12), (21, 40)):
        length = result["y2_date"] - result[f"y2_{n}_date"]
        assert length.dropna().between(n * DAY, bound * DAY).all()
        assert result[f"y2_{n}_bp"].notna().equals(length.notna())
    for pattern in (" - ", "OIS 1m/3m"):
        ois = result.price_method.str.contains(pattern, na=False)
        lag = result.loc[ois, "price_date"] - result.loc[ois, "price_base_date"]
        assert lag.between(DAY, 5 * DAY).all()
    assert result.loc[req.kind == "release", "priced_bp"].isna().all()
    assert np.allclose(result.loc[m, "repricing_bp"], result.loc[m, "priced_bp"] -
                       result.loc[m, "priced_week_bp"], atol=2e-8)
    return result


def verify_prefixes(data, req, result):
    """Rerun each pricing snapshot with all later observations and calendar dates removed."""
    history = req.loc[req.kind == "decision", ["bank", "kind", "date"]]

    def restricted(bank, end):
        panel = {k: s.loc[:end] for k, s in data.items()}
        return Pricer(panel, history.loc[history.date <= end], bank)

    out = []
    for r in req[req.kind != "release"].itertuples():
        reader = restricted(r.bank, r.pre_date)
        record = {"id": r.id, **yield_state(reader.data, r.bank, r.pre_date),
                  **reader.price(r.bank, r.pre_date, r.date)}
        if "repricing_bp" in record:
            old_cut = r.pre_date - 7 * DAY
            old = restricted(r.bank, old_cut).quote(r.bank, old_cut, r.date, record["price_method"])
            assert old["price_date"] == record["price_week_date"]
            assert old["price_method"] == record["price_method"]
            assert np.isclose(old["priced_bp"], record["priced_week_bp"], atol=1e-9, rtol=0)
        out.append(record)
    rebuilt = pd.DataFrame.from_records(out, columns=COLUMNS)
    rebuilt["price_basis_n"] = rebuilt["price_basis_n"].astype("Int64")
    expected = result.loc[req.kind != "release"].reset_index(drop=True)
    pd.testing.assert_frame_equal(rebuilt, expected, check_dtype=False, check_exact=False,
                                  rtol=0, atol=1e-8)
    print(f"Verified {len(rebuilt)} prior states and {rebuilt.repricing_bp.count()} weekly quotes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--verify", action="store_true", help="Also replay truncated histories")
    args = parser.parse_args()
    acquire(args.offline)
    data = panels()
    req = pd.read_csv(WORK / "requests.csv", parse_dates=["date", "pre_date"],
                      usecols=["id", "bank", "kind", "date", "pre_date"])
    result = build(data, req)
    if args.verify:
        verify_prefixes(data, req, result)
    result.to_csv(WORK / "rates.csv", index=False, float_format="%.8f", date_format="%Y-%m-%d")
    x = result.join(req[["bank", "kind"]])
    print(x.groupby(["kind", "bank"])[["id", "priced_bp", "repricing_bp", "y2_5_bp", "y2_21_bp"]].count())


if __name__ == "__main__":
    main()
