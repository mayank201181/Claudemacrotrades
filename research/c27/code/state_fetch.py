"""Collect only public market inputs as at the Christmas 2026 cutoff, without scores.

Offline replay uses state.py and committed extracts. A refreshed source differing
from the original digest is reported separately and never silently substituted.
"""
import hashlib
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
from zipfile import ZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "state"
INPUTS = ROOT / "inputs"
END = pd.Timestamp("2026-12-24")
NY = "America/New_York"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
CFTC = "https://www.cftc.gov/"
SYMBOLS = {"SPX": "^GSPC", "DXY": "DX-Y.NYB", "VIX": "^VIX"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def sources():
    yield [
        ("h15.zip", "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"),
        ("tsy2026.csv", "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
         "daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value="
         "2026&page&_format=csv")
    ]
    yield [(k + ".json", YAHOO + s.replace("^", "%5E") +
            "?period1=441763200&period2=1798149600&interval=1d")
           for k, s in SYMBOLS.items()] + [
               ("DXY_minute.json", YAHOO + "DX-Y.NYB?period1=1798131600&period2=1798149600&interval=1m")]
    yield [("CFTC_calendar.html", CFTC + "MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm")] + [
        (f"COT_{y}.zip", CFTC + f"files/dea/history/fut_fin_txt_{y}.zip") for y in range(2010, 2027)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def acquire(group):
    receipts = []
    opener = build_opener(NoRedirect)
    for name, url in group:
        path, meta = CACHE / name, CACHE / (name + ".meta")
        if not (path.exists() and meta.exists()):
            req = Request(url, headers={"User-Agent": "C27-public-research/1.0"})
            for i in range(3):
                try:
                    with opener.open(req, timeout=90) as r:
                        assert r.status == 200 and r.geturl() == url
                        path.write_bytes(r.read())
                    break
                except HTTPError as e:
                    if i == 2 or e.code not in [502, 503, 504]:
                        raise
                    time.sleep(3 * (i + 1))
            row = dict(file=name, url=url, fetched_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       status=200, bytes=path.stat().st_size, sha256=digest(path))
            meta.write_text(json.dumps(row))
            print(name, row["status"], row["bytes"], flush=True)
            time.sleep(3 if url.startswith(YAHOO) else .5)
        row = json.loads(meta.read_text())
        assert row["sha256"] == digest(path) and row["url"] == url and row["status"] == 200
        receipts.append(row)
    return receipts


def index_series(name, minute=False):
    tag = name + ("_minute" if minute else "")
    obj, = json.loads((CACHE / f"{tag}.json").read_text())["chart"]["result"]
    assert obj["meta"]["symbol"] == SYMBOLS[name]
    t = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert(NY).tz_localize(None)
    s = pd.Series(obj["indicators"]["quote"][0]["close"], index=t).dropna().sort_index()
    s = s[(s.index < END + pd.Timedelta(hours=17)) & (s.index.weekday < 5)]
    assert (s > 0).all()
    if minute:
        assert s.index[-1].normalize() == END
        return s
    s.index = s.index.normalize()
    return s[~s.index.duplicated(keep="last")]


def yields():
    with ZipFile(CACHE / "h15.zip") as z:
        xml = z.read("H15_data.xml").decode()
    treasury = pd.read_csv(CACHE / "tsy2026.csv", index_col="Date", parse_dates=["Date"],
                           date_format="%m/%d/%Y").sort_index().loc[:END]
    out = {}
    for n in (2, 10):
        chunk = xml.split(f'SERIES_NAME="RIFLGFCY{n:02d}_N.B"', 1)[1].split("</kf:Series>", 1)[0]
        pairs = re.findall('OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', chunk)
        fed = pd.Series({pd.Timestamp(d): float(v) for v, d in pairs}).sort_index().loc["1984":END]
        new = treasury[f"{n} Yr"].dropna()
        both = fed.index.intersection(new.index)
        assert len(both) >= 200 and np.allclose(fed[both], new[both], atol=.01)
        out[f"US{n}"] = new.combine_first(fed)
    return out


def tff(year):
    path = CACHE / f"COT_{year}.zip"
    with ZipFile(path) as z:
        member, = z.namelist()
        with z.open(member) as stream:
            raw = pd.read_csv(stream, dtype=str, encoding="latin1", low_memory=False)
    raw.columns = raw.columns.str.lower().str.strip()
    c = raw["cftc_contract_market_code"].str.strip().str.zfill(6)
    raw = raw[c.isin(["099741", "232741"])].copy()
    # The early MM_DD_YYYY header still contains ISO dates. Verify against YYMMDD.
    date_field, = [k for k in raw if k.startswith("report_date_as_")]
    dates = pd.to_datetime(raw[date_field].str.strip(), format="%Y-%m-%d")
    assert dates.dt.strftime("%y%m%d").eq(raw["as_of_date_in_form_yymmdd"].str.strip()).all()
    assert raw["futonly_or_combined"].str.strip().eq("FutOnly").all()
    t = pd.DataFrame({"position_date": dates,
                      "currency": c.loc[raw.index].map({"099741": "EUR", "232741": "AUD"}),
                      "open_interest": raw["open_interest_all"].astype(int)})
    assert t["position_date"].dt.year.eq(year).all()
    assert set(t.currency) == {"EUR", "AUD"} and len(t) >= (48 if year == 2010 else 96)
    assert raw["market_and_exchange_names"].str.match("(?i)(EURO FX|AUSTRALIAN DOLLAR)").all()
    for label, source in [("lev", "lev_money"), ("am", "asset_mgr")]:
        for side in ["long", "short"]:
            t[f"{label}_{side}"] = raw[f"{source}_positions_{side}_all"].astype(int)
            assert t[f"{label}_{side}"].between(0, t["open_interest"]).all()
    return t[t.position_date <= pd.Timestamp("2026-12-21")]


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    INPUTS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        receipts = pd.DataFrame([x for group in pool.map(acquire, sources()) for x in group]).sort_values("file")
    receipt = INPUTS / "state_sources.csv"
    if receipt.exists():
        before = pd.read_csv(receipt).set_index("file").sort_index()
        after = receipts.set_index("file").sort_index()
        if not before[["url", "sha256"]].equals(after[["url", "sha256"]]):
            receipts.to_csv(CACHE / "replay_sources.csv", index=False)
            raise ValueError("Upstream vintage changed. Compare .cache/state/replay_sources.csv.")
    raw = {k: index_series(k) for k in SYMBOLS}
    minute = index_series("DXY", minute=True)
    panel = pd.DataFrame({**raw, **yields()}).sort_index().loc["1984":END]
    # Use the 24 Dec DXY early-close last recorded minute in case the daily bar is stale.
    panel.loc[END, "DXY"] = minute.iloc[-1]
    assert panel.index.is_unique and panel.loc[END].notna().all()
    t = pd.concat([tff(y) for y in range(2010, 2027)]).sort_values(["position_date", "currency"])
    assert not t.duplicated(["position_date", "currency"]).any()
    assert t.position_date.max() == pd.Timestamp("2026-12-21")
    assert t.groupby("position_date").currency.nunique().eq(2).all()
    calendar = (CACHE / "CFTC_calendar.html").read_text()
    assert "3:30 p.m. Eastern" in calendar and "previous Monday" in calendar
    assert re.search(r"December</td>.*?16</td><td>18</td><td>23</td><td>30</td>", calendar)
    # Only commit normalized extracts needed for historical state reconstruction.
    # 252 VIX, 64 paired yield, 50 index observations plus ten spare sessions.
    chosen = {}
    for field, n in {"VIX": 262, "US2": 74, "US10": 74, "SPX": 60, "DXY": 60}.items():
        full = panel[field].dropna()
        windows = [full.loc[:f"{y}-12-24"].tail(n) for y in range(1985, 2027)]
        subset = pd.concat(windows)
        chosen[field] = subset[~subset.index.duplicated()]
    data = pd.DataFrame(chosen).sort_index().dropna(how="all")
    data.index.name = "date"
    gz = {"method": "gzip", "mtime": 0}
    data.to_csv(INPUTS / "state_daily.csv.gz", float_format="%.14g", compression=gz)
    t.to_csv(INPUTS / "state_tff.csv.gz", index=False, compression=gz)
    pd.DataFrame([dict(last_dxy_bar_start_ny=minute.index[-1], daily_dxy_close=raw["DXY"].get(END),
                       used_dxy_close=minute.iloc[-1])]).to_csv(INPUTS / "state_dxy_cut.csv", index=False)
    if not receipt.exists():
        receipts.to_csv(receipt, index=False)
    print("Inputs ready.", len(data), len(t), minute.index[-1])


if __name__ == "__main__":
    main()
