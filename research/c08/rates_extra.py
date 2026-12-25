"""Observed Asian two-year nodes from pinned public archives. No tenor synthesis."""
from __future__ import annotations

import hashlib
from io import BytesIO
import json
import re
import subprocess
from urllib.parse import quote
import warnings

import numpy as np
from openpyxl import load_workbook
import pandas as pd

BASE = "https://raw.githubusercontent.com/"
BUK = BASE + "BukSeong/pg975/d9fe1f8a60a80aed6e99a98b1fa9e947f33ca195/data/macro/"
SG_ARCHIVE = (BASE + "Terrigible/Stock-Market-Returns/c664356284c7b624b549c0f0a58929ed0cbd896d/"
              "data/SGS%20-%20Historical%20Prices%20and%20Yields%20-%20Benchmark%20Issues.csv")
SG_CHECK = BUK + "sg2y.csv"
CN_ARCHIVE = (BASE + "rainx/cn_treasury_curve/232d4e317a5472b8f8e2bebeddc9b0cad4863e23/"
              "cn_treasury_curve/xlsx/{year}.xlsx")
CN_SECONDARY = BUK + "chinabond_cn_gov_2y_daily.csv"
PHEI_REPO = "leonv1602/scraping-ibpa-data"
PHEI_REV = "73b588336ee990e874745fb8f19fbe1562f43553"
PHEI_TREE = f"https://api.github.com/repos/{PHEI_REPO}/git/trees/{PHEI_REV}?recursive=1"
PHEI_BASE = BASE + PHEI_REPO + "/" + PHEI_REV + "/"
MONTHS = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
KR_BASE = BASE + "jiwonkobiz/CMRC-IB_Daily-News-Run/5548c5eeb5cff0dedd6f0fd6d8a256ebfdffaecb/data/"
TW_SHORT = (BASE + "Jesuisgino/taiwan-bond-yields-collection/6cdb955d0a5931e30d9aa6bf8aef7681c60f5541/"
            "taiwan_bond_yields_2024.csv")


def checked(x):
    if (x.empty or x.index.hasnans or not x.index.is_unique or not x.index.is_monotonic_increasing
            or not np.isfinite(x).all() or x.index.to_series().diff().dt.days.gt(15).any()):
        raise ValueError("Invalid or discontinuous Asian sovereign nodes")
    return x


def exact(a, b):
    common = a.index.intersection(b.index)
    if len(common) < 200 or not np.array_equal(a.loc[common], b.loc[common]):
        raise ValueError("Two-year archives disagree on common dates")
    return len(common)


def mas(file):
    """MAS's CSV prints the year and month only at the start of each group."""
    table = pd.read_csv(file, skiprows=4, dtype=str)
    x = table.loc[table.iloc[:, 2].notna()]
    year, month = x.iloc[:, 0].ffill(), x.iloc[:, 1].ffill()
    dates = pd.to_datetime(year + "-" + month + "-" + x.iloc[:, 2], format="%Y-%b-%d")
    y = x["Average Buying Rates of Govt Securities Dealers 2-Year Bond Yield"].astype(float)
    y.index = pd.DatetimeIndex(dates)
    return checked(y)


def chinabond(file, year):
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Workbook contains no default style.*", category=UserWarning)
        x = pd.read_excel(file, engine="openpyxl")
    if list(x) != ["日期", "标准期限说明", "标准期限(年)", "收益率(%)"]:
        raise ValueError("ChinaBond tenor schema changed")
    x.columns = ["date", "label", "years", "pct"]
    y = x.loc[x.years.eq(2)].copy()
    y.index = pd.DatetimeIndex(pd.to_datetime(y.date))
    if not (y.index.year == year).all() or not y.label.eq("2y").all():
        raise ValueError("ChinaBond annual file or node mismatch")
    return checked(y.pct.astype(float))


def phei_date(stamp):
    day, month, year = stamp.split("-")
    return pd.Timestamp(int(year), MONTHS.index(month) + 1, int(day))


def phei(store, seed):
    """Indonesia Government Securities Yield Curve. Never use the derived spot column."""
    repo = json.load(store.read(PHEI_TREE))
    if repo["truncated"] or repo["sha"] != PHEI_REV:
        raise ValueError("Incomplete PHEI source tree")

    def read(item):
        url = PHEI_BASE + quote(item["path"])
        body = store.read(url).getvalue()
        git_blob = b"blob %d\0" % len(body) + body
        if item["size"] != len(body) or item["sha"] != hashlib.sha1(git_blob).hexdigest():
            raise ValueError("PHEI source object mismatch")
        return url, body

    observations, sources, pdfs = {}, {}, []
    archive_n = 0
    for item in repo["tree"]:
        if re.fullmatch(r"Scrape PHEI/.+/pdf/.+\.pdf", item["path"]):
            pdfs.append(item)
        name = re.fullmatch(r"Scrape PHEI/(\d{4}-\d\d)-\w+/Yield-Curve-(.+)\.xlsx", item["path"])
        if not name:
            continue
        archive_n += 1
        date = phei_date(name[2])
        url, content = read(item)
        book = load_workbook(BytesIO(content), read_only=True, data_only=True)
        try:
            if book.sheetnames != [name[2]] or date.strftime("%Y-%m") != name[1]:
                raise ValueError("PHEI worksheet date mismatch")
            rows = book.active.values
            head = next(rows)
            tenor, rate = head.index("Tenor Year"), head.index("IBPA Yield")
            node, = [r[rate] for r in rows if r[tenor] == 2]
        finally:
            book.close()
        pct = 100 * node
        if date in observations and observations[date] != pct:
            raise ValueError("Ambiguous PHEI report")
        observations[date], sources[date] = pct, url

    y = checked(pd.Series(observations).sort_index())
    sample = np.random.default_rng(seed).choice(len(pdfs), 25, replace=False)
    for i in sample:
        item = pdfs[i]
        _, content = read(item)
        text = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=content).decode()
        table = text.split("Indonesia Government Securities Yield Curve", 1)[1]
        stamp = re.search(r"per\s+(\d+-\w+-\d{4})", table)[1]
        date = phei_date(stamp)
        today = re.search(r"(?m)^\s*2,0\s+(\d+,\d+)\s+", table)[1]
        if (date != phei_date(item["path"].split("/")[-1][:-4]) or
                abs(y.loc[date] - float(today.replace(",", "."))) > 1e-9):
            raise ValueError("PHEI date, tenor or yield mismatch")
    label = (f"PHEI IGSYC two-year node, {archive_n} reports, {len(y)} dates after deduplication, "
             f"{len(sample)}/{len(sample)} dated PDF matches")
    return "ID2Y", y, pd.Series(sources).sort_index(), label, "IDN"


def korea(store):
    """Use only dated ECOS input observations. Published holiday carries are excluded."""
    data = json.load(store.read(KR_BASE + "store.json"))["points"]["국내채권"]
    snapshot = json.load(store.read(KR_BASE + "latest.json"))
    if snapshot["sources"]["국내채권/KR 2Y"] != "ECOS 817Y002 국고채(2년)":
        raise ValueError("Korean government two-year series changed")
    y = pd.Series(data["KR 2Y"], dtype=float)
    y.index = pd.DatetimeIndex(y.index)
    checked(y)
    checks = 0
    for row in snapshot["tables"]["국내채권"]["rows"]:
        if row["carried_forward"] or "KR 2Y" in row["pending_columns"]:
            continue
        if row["values"]["KR 2Y"] != y.loc[pd.Timestamp(row["date"])]:
            raise ValueError("Korean yield archive mismatch")
        checks += 1
    if not checks:
        raise ValueError("No Korean release to cross-check")
    label = f"Bank of Korea ECOS 817Y002 two-year Treasury, thin history, {checks} recent matches"
    return "KR2Y", y, KR_BASE + "store.json", label, "KOR"


def asian_nodes(store, seed):
    sgs = mas(store.read(SG_ARCHIVE))
    other = mas(store.read(SG_CHECK))
    same = exact(sgs, other)
    if same != len(other):
        raise ValueError("Incomplete SGS cross-check")
    yield "SG2Y", sgs, SG_ARCHIVE, f"MAS SGS benchmark, exact independent export overlap {same}/{same}", "SGP"

    annual = []
    for year in range(2002, 2017):
        annual.append(chinabond(store.read(CN_ARCHIVE.format(year=year)), year))
    old = checked(pd.concat(annual))
    x = pd.read_csv(store.read(CN_SECONDARY), parse_dates=["observation_date", "release_date", "available_from"])
    x = x.set_index("observation_date")
    if not (x.series_code.eq("CN_GOV_2Y_SECONDARY") & x.source.eq("Eastmoney via AKShare")
            & x.quality_flag.eq("secondary_proxy_for_chinabond_2y")
            & x.unit.eq("percent_per_annum") & x.release_date.eq(x.index)
            & x.available_from.eq(x.index + pd.offsets.BDay(1))).all():
        raise ValueError("Unexpected Eastmoney mirror or release convention")
    newer = checked(x.value)
    same = exact(old, newer)
    combined = checked(pd.concat([old, newer[newer.index > old.index.max()]]))
    sources = pd.Series(CN_SECONDARY, index=combined.index)
    sources.loc[old.index] = [CN_ARCHIVE.format(year=y) for y in old.index.year]
    label = (f"ChinaBond two-year node through {old.index.max().date()}, then Eastmoney via AKShare "
             f"secondary proxy, exact overlap {same}/{same}")
    yield "CN2Y", combined, sources, label, "CHN"
    yield phei(store, seed)
    yield korea(store)
