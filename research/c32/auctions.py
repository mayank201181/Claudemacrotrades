"""C32 nominal auction inputs. Never import or execute code from data archives.

Run from repository root with python -m research.c32.auctions --work /external/path.
The default action only downloads source files. Pass --parse to rebuild input QA.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np
import openpyxl
import pandas as pd
import requests
import xlrd

# Same issuer-table reader used in research.c17.countries_replay.
from countries.mod.fd_auction import rows

REPO = Path(__file__).resolve().parents[2]
START = pd.Timestamp("2000-01-01")
STOP = pd.Timestamp("2026-12-25")
MARKETS = ("US10", "US30", "DE10", "DE30", "UK10", "UK30", "JP10", "JP20", "JP30", "JP40")
FIELDS = ["date", "market", "cover", "tail", "source"]
RAW = "https://raw.githubusercontent.com/"
MESA = RAW + "sanderdayan1982/mesa-macro-fx/0226f784ff4a1f5522657039e4cc2472c3cce04e/"
DMO = RAW + "tbysmll/gilt-auction-monitor/ade30f008a1b7af051c1a079767edada343c42fe/sample_data/"
MOF = "https://www.mof.go.jp/english/policy/jgbs/auction/"
INPUTS = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
TV = "us_surveys/us_calendar_tradingview_20261226.csv"

# C20 inputs.fetch calendar pins, including the same FF capture as C19 evidence.read.
# The staged file has the same checksum on this later codex-inputs revision.
SOURCES = {
    "tv.csv": (RAW + f"mayank201181/Claudemacrotrades/{INPUTS}/{TV}",
               "249c1efb56c8977facff466f8400d220a6915cca166df4f42aa0b90d3104d6a8"),
    "ff.csv": (RAW + "amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/"
               "forex_factory_history.csv",
               "bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5"),
    "usbids.csv": (RAW + "H1rshM/rm1-treasury-auctions/6ff98955d8affc0f3791134b217555fea369c440/"
                   "data/raw/treasury_auctions_2026-11-24.csv",
                   "6e47db4d187ea181de02fbd057f05dc2895172e1b11fbec963aa9791aa576de0"),
    "dehist.xlsx": (MESA + "logs/eur/raw/de_emissionshistorie.xlsx",
                    "89790f619d8c61a4bebc3e4db34516545c6a2b4c8e07f494699c7496f945f58d"),
    "ukbids.xls": (DMO + "20261103%20-%20Outright%20Gilt%20Auctions.xls",
                   "dc24f47c645fcde3069bc55be61845632cd45e3aa41ff4c447aaf10e600ea651"),
    "outstanding.xls": (DMO + "maturities/20261103%20-%20Gilts%20in%20Issue.xls",
                        "3b90fdf5dd8e0e8bee026b6e96c04259600c74b1a71bb81d889b4f31ca4c5c8a"),
    "matured.xls": (DMO + "maturities/20261103%20-%20Redemption%20Details%20of%20Redeemed%20Gilts.xls",
                    "69d7ef9ddd95eb46ff27885bfb4b82d676dbb72d9ee3600a6629e07d92f6a90d"),
    "ukd21A.csv": (MESA + "history/gbp/dmo_gilt_auctions_D21A.csv",
                   "ed3914f8a178a78f0d05e927d8595b11fe943e9164342c9fde912685f4f606e0"),
    "jgb.xls": (MOF + "past_auction_results/Auction_Results_for_JGBs.xls",
                "3f0c0c6e4b9c555649461bb1938a62292466a9a09a362328fcd2330981bf6d4d"),
}
# Published daily results after the last complete month in the MOF workbook.
JP_NOTICES = {
    "20261105": (10, "26987415f0813b8e402a67f4049ae8b7b668d891549acce462086b1a22f772d8"),
    "20261110": (30, "39d1e5e394aa9422ee99feb36b1cb6dcc0aabba1b6694fedd271c0ae8221ed51"),
    "20261118": (20, "01769d9cbf967973e189b33a3ee3d291317dc3ea01a5f33b15567984bc7d94ab"),
    "20261125": (40, "19446cc195b793de8b29542b9e7193de41b737f1f7c254f998f877c9ad09b84e"),
    "20261203": (10, "260bbf97273f00aaba99c17ac5db48befbe2e2d5de3fb70dd75b6eaefe086bc1"),
    "20261208": (30, "5bedb222def9daf3f6ad3ff57ae36c3ea8e7caf263574c932f5797db56fbf08f"),
    "20261217": (20, "617b2f2c66c91c15e800dcc2ef0d87a9299fe6cef8fc78f79a43413d76208744"),
}
SOURCES.update({f"{d}.html": (MOF + f"calendar/eresul/eresul{d}.htm", digest)
                for d, (_, digest) in JP_NOTICES.items()})


# Navigation on MOF pages may change. Permit only an identical full result
# table (all headings and values) and record the new document hash if so.
TABLE_PINS = {
    "20261105": "5ef323080f0e544e2739c39016be91dd1ccedc08e79d2defdd82614cfffb0567",
    "20261110": "e7124cb1ddc9f9b1b11ec15df7c1baa7d54328f15cd343c65cd43e8aaaed982c",
    "20261118": "49ef7fac12917659e734b1ce4d9ea0f4dea78206cf596a5cbf4f1f303ad311eb",
    "20261125": "a43977585afc48611d5226cc01859517f21d60d6c0c4a889b6b792ef70f45541",
    "20261203": "a1aabd9713a98927bdec0defd3e7e2e9cad7a2f0269adee8a2006e12936df8fe",
    "20261208": "3b5302f1c8853cbf855b636ae2f0d4276e911675b44c8ddda39bfe75702c51a2",
    "20261217": "1d96ef32ce81da57e483287200ad3dd50c5e4ed35e68d32eae7009e616ac1016",
}


def _matches(name: str, data: bytes, pin: str) -> bool:
    if sha256(data).hexdigest() == pin:
        return True
    day = name.removesuffix(".html")
    if day not in TABLE_PINS:
        return False
    table = json.dumps(list(rows(data)), ensure_ascii=False, separators=(",", ":")).encode()
    return sha256(table).hexdigest() == TABLE_PINS[day]


def _root(work: Path) -> Path:
    root = (Path(work) / "auctions").resolve()
    if root == REPO or REPO in root.parents:
        raise ValueError("Keep all auction data outside the repository")
    return root


def _fetch(name: str, url: str, pin: str) -> tuple[bytes, str]:
    if name == "tv.csv":
        data = subprocess.check_output(["git", "show", f"{INPUTS}:{TV}"], cwd=REPO)
    else:
        urls = [url]
        # The online workbook rolls forward. Its dated mirror is byte-identical.
        if name == "jgb.xls":
            urls.append(MESA + "logs/jpy/raw/Auction_Results_for_JGBs.xls")
        for target in urls:
            try:
                r = requests.get(target, timeout=60, allow_redirects=False)
                if r.status_code == 200 and _matches(name, r.content, pin):
                    return r.content, target
            except requests.RequestException:
                if target == urls[-1]:
                    raise
        raise ValueError(f"Unavailable or changed auction source: {name}")
    if sha256(data).hexdigest() != pin:
        raise ValueError(f"Changed input: {name}")
    return data, url


def fetch(work: Path) -> pd.DataFrame:
    """Cache exact archived sources and preserve original retrieval time."""
    root = _root(work)
    root.mkdir(exist_ok=True, parents=True)
    records = []
    for name, (url, pin) in SOURCES.items():
        p, meta = root / name, root / (name + ".json")
        if not p.exists():
            data, actual = _fetch(name, url, pin)
            stamp = datetime.now(timezone.utc).isoformat()
            meta.write_text(json.dumps(dict(url=actual, sha256=sha256(data).hexdigest(), fetched=stamp)))
            p.write_bytes(data)
        item = json.loads(meta.read_bytes())
        data = p.read_bytes()
        if not _matches(name, data, pin) or sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Changed auction file: {name}")
        records.append(dict(file=name, url=item["url"], fetched_utc=item["fetched"], sha256=item["sha256"]))
    return pd.DataFrame(records)


def _us(frame: pd.DataFrame) -> pd.DataFrame:
    """Pre-announced nominal issues and reopenings. Original tenor alone can mislead."""
    date = pd.to_datetime(frame["Auction Date"])
    announced = pd.to_datetime(frame["Announcement Date"])
    residual = (pd.to_datetime(frame["Maturity Date"]) - date).dt.days / 365.2425
    eligible = (date.between(START, STOP) & (announced < date)
                & frame["Inflation Index Security"].eq("No") & frame["Floating Rate"].eq("No"))
    out = []
    for years, kind in [(10, "Note"), (30, "Bond")]:
        mask = eligible & frame["Security Type"].eq(kind) & (residual - years).abs().le(1)
        out.append(pd.DataFrame(dict(date=date[mask], market=f"US{years}",
                                     cover=frame.loc[mask, "Bid To Cover Ratio"].astype(float),
                                     tail=np.nan, source="usbids.csv")))
    return pd.concat(out, ignore_index=True)


def _calendar(frame: pd.DataFrame) -> pd.DataFrame:
    terms = {"10-Year Note Auction Bid-to-Cover": "US10",
             "30-Year Bond Auction Bid-to-Cover": "US30"}
    ut = pd.to_datetime(frame.date, utc=True)
    date = ut.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    mask = (frame.title.isin(terms) & frame.source.eq("Department of the Treasury")
            & frame.actual.notna() & date.between(START, STOP))
    return pd.DataFrame(dict(date=date[mask], market=frame.title[mask].map(terms),
                             cover=frame.actual[mask].astype(float), tail=np.nan, source="tv.csv"))


def _extend(base: pd.DataFrame, new: pd.DataFrame, fields: list[str], since: str) -> pd.DataFrame:
    """Prove overlap by market. Append later observations only, never backfill."""
    keys = ["date", "market"]
    if set(base.market) != set(new.market):
        raise ValueError("Unmatched maturity in auction extension")
    old = base[base.date >= since]
    last = base.groupby("market").date.max()
    common = new[new.date <= new.market.map(last)]
    merged = old.merge(common, how="outer", on=keys, validate="one_to_one", indicator=True)
    if not merged._merge.eq("both").all() or set(merged.market) != set(base.market):
        raise ValueError("Date mismatch between two auction archives")
    for field in fields:
        if not np.allclose(merged[field + "_x"], merged[field + "_y"],
                           atol=1e-7, rtol=0, equal_nan=True):
            raise ValueError(f"Auction archive mismatch in {field}")
    return pd.concat([base, new[new.date > new.market.map(last)]], ignore_index=True)


def _germany(records, individual=None) -> pd.DataFrame:
    """One observation per date/tenor, including multi-ISIN tenders."""
    eligible = []
    for r in records:
        if r[3] != "Bund" or r[6] not in ("10 Y", "30 Y") or r[9] not in ("Auc", "M-A"):
            continue
        years = int(r[6].split()[0])
        date = pd.Timestamp(r[1])
        residual = (pd.Timestamp(r[5]) - date).days / 365.2425
        if not START <= date <= STOP or abs(residual - years) > years * .15:
            continue
        # Issuer note 5 defines cover as all bids divided by allotted amount.
        # The published ratio itself is rounded to one decimal place.
        bids, awarded = float(r[10]), float(r[13])
        if awarded <= 0 or abs(bids / awarded - float(r[18])) > .0501:
            raise ValueError("Unexpected Bund auction columns")
        eligible.append([date, f"DE{years}", r[2], bids, awarded])
        if individual is not None:
            individual.setdefault((f"DE{years}", date), []).append(float(r[18]))
    items = pd.DataFrame(eligible, columns=["date", "market", "isin", "bids", "awarded"])
    if items.duplicated(["date", "isin"]).any():
        raise ValueError("Duplicate German issue")
    tranches = items.groupby(["date", "market"], as_index=False)[["bids", "awarded"]].sum()
    return tranches.assign(cover=tranches.bids / tranches.awarded, tail=np.nan,
                           source="dehist.xlsx")[FIELDS]


def _maturities(root: Path) -> dict:
    dates = {}
    for name, col, key in (("matured.xls", 0, 1), ("outstanding.xls", 2, 0)):
        book = xlrd.open_workbook(root / name)
        for row in book.sheet_by_index(0):
            if row[col].ctype != xlrd.XL_CELL_DATE:
                continue
            label = row[key].value
            if label in dates:
                raise ValueError("Duplicate DMO redemption date")
            dates[label] = xlrd.xldate_as_datetime(row[col].value, book.datemode)
    return dates


def _gilts(records, dates: dict, source: str) -> pd.DataFrame:
    result = []
    for date, name, cover, tail in records:
        d = pd.Timestamp(date)
        if not START <= d <= STOP or "index" in name.lower():
            continue
        residual = (pd.Timestamp(dates[name]) - d).days / 365.2425
        for years in [10, 30]:
            if abs(residual - years) <= years * .15:
                result.append([d, f"UK{years}", float(cover), float(tail), source])
    return pd.DataFrame(result, columns=FIELDS)


def _uk(root: Path) -> pd.DataFrame:
    dates = _maturities(root)
    book = xlrd.open_workbook(root / "ukbids.xls")
    table = book.sheet_by_index(0)
    if table.cell_value(4, 0) != "Auction Date" or "Tail" not in table.cell_value(4, 9):
        raise ValueError("Unexpected UK auction header")
    raw = ((xlrd.xldate_as_datetime(r[0].value, book.datemode), r[1].value, r[6].value, r[9].value)
           for r in table if r[0].ctype == xlrd.XL_CELL_DATE)
    base = _gilts(raw, dates, "ukbids.xls")
    recent = pd.read_csv(root / "ukd21A.csv")
    supplement = _gilts(recent[["date", "gilt", "bid_to_cover", "tail_bp"]].values,
                        dates, "ukd21A.csv")
    return _extend(base, supplement, ["cover", "tail"], "2000-01-01")


def _jgb(date, years, bids, accepted, highest, average, source) -> list:
    """Use only the main competitive tender. No later non-price auction."""
    if not 0 < float(accepted) <= float(bids):
        raise ValueError("Invalid competitive allotment")
    tail = np.nan
    if years != 40 and average not in ("―", "-", ""):
        # Workbook prints percent units. Subtraction is high yield less average-price yield.
        tail = round(100 * (float(highest) - float(average)), 8)
        if tail < 0:
            raise ValueError("Negative auction tail")
    return [pd.Timestamp(date), f"JP{years}", float(bids) / float(accepted), tail, source]


def _notice(blob: bytes, day: str, years: int) -> list:
    header, values = list(rows(blob))
    if (header[2] != "Auction Date" or not header[6].startswith("Amounts of Competitive Bids")
            or not header[7].startswith("Amounts of Bids Accepted")
            or values[0] != f"{years}-Year" or header[12] != "Yield at the Average Price"):
        raise ValueError("Changed MOF table")
    if years != 40 and header[9] != "Yield at the Lowest Accepted Price":
        raise ValueError("Unexpected MOF high yield")
    date = datetime.strptime(values[2], "%m/%d/%Y")
    if date.strftime("%Y%m%d") != day:
        raise ValueError("Unexpected MOF date")
    return _jgb(date, years, values[6].replace(",", ""), values[7].replace(",", ""),
                values[9].removesuffix("%"), values[12].removesuffix("%"), day + ".html")


def _japan(root: Path) -> pd.DataFrame:
    book = xlrd.open_workbook(root / "jgb.xls")
    result = []
    for years in (10, 20, 30, 40):
        s = book.sheet_by_name(f"{years}年債")
        header = [x.strip() for x in s.row_values(3)]
        if (header[1] != "Auction Date" or header[6:8] !=
                ["Amounts of Competitive Bids", "Amounts of Bids Accepted"]):
            raise ValueError("Changed MOF workbook")
        if years != 40 and (header[11] != "Yield at the Lowest Accepted Price" or
                            header[9] != "Yield at the Average Price"):
            raise ValueError("Changed MOF tail definition")
        for i in range(5, s.nrows):
            r = s.row_values(i)
            date = xlrd.xldate_as_datetime(r[1], book.datemode)
            if START <= date <= STOP:
                result.append(_jgb(date, years, r[6], r[7], r[11] if years != 40 else None,
                                   r[9] if years != 40 else None, "jgb.xls"))
    for day, (years, _) in JP_NOTICES.items():
        result.append(_notice((root / (day + ".html")).read_bytes(), day, years))
    return pd.DataFrame(result, columns=FIELDS)


def _ff_check(root: Path, primary: pd.DataFrame, individual: dict) -> pd.DataFrame:
    """Compare date and rounded cover. Never replace issuer observations with FF."""
    names = "time_utc currency impact event actual forecast previous".split()
    ff = pd.read_csv(root / "ff.csv", names=names)
    rows_out = []
    for ccy, country, zone in (("USD", "US", "America/New_York"), ("GBP", "UK", "Europe/London"),
                               ("EUR", "DE", "Europe/Berlin"), ("JPY", "JP", "Asia/Tokyo")):
        for tenor in (10, 30):
            market = f"{country}{tenor}"
            title = ("German " if ccy == "EUR" else "") + f"{tenor}-y Bond Auction"
            events = ff[(ff.currency == ccy) & (ff.event == title) & ff.actual.notna()].copy()
            local = pd.to_datetime(events.time_utc, utc=True).dt.tz_convert(zone)
            events["date"] = local.dt.tz_localize(None).dt.normalize()
            events["clock"] = local.dt.strftime("%H:%M")
            events["ff_cover"] = events.actual.str.split("|", regex=False).str[1].astype(float)
            ok = primary[primary.market == market].merge(events, on="date", validate="one_to_one")
            if ok.empty:
                raise ValueError(f"Missing calendar cross-check for {market}")
            mismatch = ok[abs(ok.cover - ok.ff_cover) > .050001]
            one_leg = sum(len(individual.get((market, t.date), [])) > 1 and
                          t.ff_cover in individual[(market, t.date)] for t in mismatch.itertuples())
            rows_out.append(dict(market=market, timezone=zone, clock_mode=ok.clock.mode().iloc[0],
                                 ff_n=len(events), first=events.date.min(), last=events.date.max(),
                                 same_date=len(ok),
                                 within_rounding=len(ok) - len(mismatch), one_tranche=one_leg))
    report = pd.DataFrame(rows_out)
    report.to_csv(root / "auction_crosscheck.csv", index=False)
    return report


def load(work: Path) -> pd.DataFrame:
    """Return local calendar dates, market, bid/cover, tail in bp and source file."""
    receipts = fetch(work)
    root = _root(work)
    fiscal = _us(pd.read_csv(root / "usbids.csv", dtype=str))
    tv = _calendar(pd.read_csv(root / "tv.csv"))
    us = _extend(fiscal, tv, ["cover"], "2026-06-01")
    individual = {}
    debook = openpyxl.load_workbook(root / "dehist.xlsx", data_only=True, read_only=True)
    try:
        germany = _germany(debook["Seite1"].iter_rows(min_row=12, values_only=True), individual)
    finally:
        debook.close()
    result = pd.concat([us, germany, _uk(root), _japan(root)], ignore_index=True)[FIELDS]
    if (set(result.market) != set(MARKETS) or result.duplicated(["date", "market"]).any()
            or not result.date.between(START, STOP).all() or (result.date.dt.weekday >= 5).any()
            or not np.isfinite(result.cover).all() or not (result.cover > 0).all()
            or not np.isfinite(result["tail"].dropna()).all()):
        raise ValueError("Invalid auction panel")
    result = result.sort_values(["date", "market"], ignore_index=True)
    coverage = result.groupby("market").agg(
        first=("date", "min"), last=("date", "max"), cover_n=("cover", "count"),
        tail_n=("tail", "count"))
    coverage["first_tail"] = result.dropna(subset=["tail"]).groupby("market").date.min()
    coverage.to_csv(root / "auction_coverage.csv")
    check = _ff_check(root, result, individual)
    by_source = result.groupby("source").agg(first=("date", "min"), last=("date", "max"),
                                             n=("date", "size"))
    by_source["used"] = by_source.n
    by_source.loc["ff.csv"] = [check["first"].min(), check["last"].max(), check["ff_n"].sum(), 0]
    by_source.loc["tv.csv", ["first", "last", "n"]] = [tv.date.min(), tv.date.max(), len(tv)]
    gb = result[result.market.str.startswith("UK")]
    by_source.loc["ukd21A.csv", ["first", "last", "n"]] = [gb.date.min(), gb.date.max(), len(gb)]
    # Redemption tables have no auction dates. Keep their source digests only.
    meta = receipts.join(by_source, on="file").astype({"n": "Int64", "used": "Int64"})
    meta.to_csv(root / "auction_receipts.csv", index=False)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--parse", action="store_true")
    args = p.parse_args()
    if args.parse:
        data = load(args.work)
        print(data.groupby("market")["date"].agg(["min", "max", "size"]))
    else:
        print(fetch(args.work).to_string(index=False))
