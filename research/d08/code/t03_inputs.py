"""D08 Korea. Check the investor categories and keep the four FX clocks separate.

The D07 KRX, KTB and Fed source definitions at f580dbf and D04's workbook
mapping inform the readers below. Only D08 payloads feed the calculations.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import urlsplit
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from common import price
from markets import h10
from sources import CACHE, CODE, END, NY, WORK, verify

ROOT = WORK / "t03"
CLOSE = END.tz_localize(NY) + pd.Timedelta(hours=17)
HOSTS = {"www.federalreserve.gov", "query1.finance.yahoo.com", "raw.githubusercontent.com",
         "codeload.github.com"}
HOURLY_HASH = "f9d3a640ad571c133ba73972a665ef455ee13fdc87e4e1306902fc7690031844"


def acquire():
    verify()
    ROOT.mkdir(exist_ok=True, parents=True)
    for src in pd.read_csv(CODE / "t03_sources.csv").itertuples():
        u = urlsplit(src.url)
        assert u.scheme == "https" and u.hostname in HOSTS and Path(src.file).name == src.file
        dest = ROOT / src.file
        if not dest.exists():
            response = requests.get(src.url, timeout=120, allow_redirects=False,
                                    headers={"User-Agent": "D08-public-research/1.0"})
            if response.status_code != 200:
                raise ValueError(f"{src.file} HTTP {response.status_code}. Restore the dated cache.")
            dest.write_bytes(response.content)
        if u.hostname in {"raw.githubusercontent.com", "codeload.github.com"}:
            assert sha256(dest.read_bytes()).hexdigest() == src.sha256
    # Check the documented definitions only. The files are plain text.
    method = (ROOT / "method.txt").read_text()
    assert all(s in method for s in ['"foreign": ["9000", "9001"]', '("KRX", "NXT")',
                                     'kr_investors_krx.csv', '1e8, 2', '거래대금(백만원)'])
    rates = (ROOT / "rates_method.txt").read_text()
    assert all(s in rates for s in ('010195000', '817Y002', '0030000', '802Y001'))
    assert 'noon buying rates in New York' in (ROOT / "H10.html").read_text()
    with tarfile.open(ROOT / "finance.tar.gz") as archive:
        file, = [x for x in archive if x.name.endswith('/data/archive/2026/07/2026-07-22.json')]
        row, = [x for x in json.load(archive.extractfile(file)) if x["guid"] == "9687899"]
        assert row["published_at"] == "2026-07-22T08:00:02+08:00"
        assert 'urges exporters to repatriate more dollars' in row["headline"]
    check_contracts()


def check_contracts():
    """Check the entire CFTC futures-only TFF inventory including historical backfill."""
    archives = [CACHE / "back.zip", *sorted(CACHE.glob('tff*.zip'))]
    assert len(archives) == 18
    inventory = [(CACHE / "financial_lf121626.htm").read_text(encoding="latin1")]
    for path in archives:
        with ZipFile(path) as z:
            names = pd.read_csv(BytesIO(z.read(z.namelist()[0])), usecols=[0], encoding="latin1")
        inventory.append(" ".join(names.iloc[:, 0].unique()))
    for text in inventory:
        assert "JAPANESE YEN" in text and not re.search(r"KOREA|KRW|KOSPI|KRX|\bWON\b", text, re.I)


def dates(x):
    assert x.index.is_monotonic_increasing and x.index.is_unique and x.index.max() <= END
    assert x.index.equals(x.index.normalize()) and np.isfinite(x).all()
    return x


def hourly():
    """Use only full quoted bars. The timestamp denotes the BEGINNING of the hour."""
    obj, = json.loads((ROOT / "KRW_hour.json").read_bytes())["chart"]["result"]
    meta = obj["meta"]
    assert meta["symbol"] in ("KRW=X", "USDKRW=X") and meta["currency"] == "KRW"
    assert meta["dataGranularity"] == "1h" and meta["exchangeName"] == "CCY"
    time = pd.to_datetime(obj["timestamp"], unit="s", utc=True)
    bars = pd.DataFrame(obj["indicators"]["quote"][0], index=time)
    by_clock = {}
    for name, zone, end in [("Seoul16", "Asia/Seoul", 16), ("Yahoo12", NY, 12), ("NY17", NY, 17)]:
        finish = time.tz_convert(zone) + pd.Timedelta(hours=1)
        retain = (finish.hour == end) & (finish.minute == 0) & (finish.second == 0)
        retain &= (finish <= CLOSE) & (finish.weekday < 5)
        retain &= ~finish.strftime("%m-%d").isin(["12-25", "01-01"])
        t = bars.loc[retain].dropna(subset=["close"])
        assert t.close.between(t.low, t.high).all()
        t.index = t.index.tz_convert(zone).tz_localize(None).normalize()
        by_clock[name] = dates(t.close.loc["2025-01-02":END])
    # The provider's rolling metadata may change. Pin all selected date/price pairs.
    text = pd.DataFrame(by_clock).to_csv(date_format="%Y-%m-%d", float_format="%.10g", lineterminator="\n")
    assert sha256(text.encode()).hexdigest() == HOURLY_HASH, sha256(text.encode()).hexdigest()
    assert [len(x) for x in by_clock.values()] == [507, 503, 499]
    assert all(x.index[-1] == END for x in by_clock.values())
    assert np.allclose(by_clock["NY17"].loc["2026-12":], price("USDKRW").loc["2026-12":], rtol=1e-9)
    return by_clock


def marks():
    out = {"Fed12": dates(h10("KO")), **hourly()}
    fed = out["Fed12"]
    assert fed.index[-1] == pd.Timestamp("2026-12-18")
    report = (ROOT / "H10week.html").read_text()
    assert "Release Date: December 21, 2026" in report
    won = report.split("SOUTH KOREA", 1)[1].split("</tr>")[0]
    levels = [float(v) for v in re.findall(r'>(?: +)([0-9]+[.][0-9]+)</td>', won)]
    assert levels == fed.loc["2026-12-14":].tolist() and len(levels) == 5
    return out


def stocks():
    def read(name):
        return pd.read_csv(ROOT / name, parse_dates=["date"], index_col="date").sort_index().loc[:END]

    index = price("KOSPI")
    def daily(name):
        x = read(name)
        return dates(x[x.market == "kospi"].foreign / 1e4)

    # All flows and turnover below are KRW trillion. Equity prices are local index points.
    flow = daily("flow_kr_investors_krx.csv")
    other = daily("flow_kr_investors.csv")
    volume = read("flow_trading_value.csv")
    turnover = dates(volume.kospi / 1e6)
    rates = read("rates.csv")
    ktb = dates(rates.ktb2.dropna())
    ecos = dates(rates.foreign_kospi.dropna() / 1e4)
    assert ktb.index[0] == pd.Timestamp("2021-03-10") and ktb.index[-1] == END
    assert volume.kospi_idx.equals(index.reindex(volume.index)) and turnover.gt(0).all()
    for x, n in zip([flow, other, turnover, ecos], [5420, 635, 2938, 1711], strict=True):
        assert len(x) == n and x.index.equals(index.loc[x.index[0]:].index), (x.name, len(x))
    assert (other.loc[:"2025-02"] - flow).dropna().eq(0).all()
    # A distinct source permits a longer comparison. KRX remains primary even in the overlap.
    older = pd.read_excel(ROOT / "prior.xls", usecols=["날짜", "지수", "외국인", "개인", "기관종합"])
    older.index = pd.to_datetime(older.pop("날짜"), format="%Y/%m/%d")
    older = older.sort_index()
    active = older[["외국인", "개인", "기관종합"]].ne(0).any(axis=1)
    assert active.idxmax() == pd.Timestamp("2000-05-04") and active.loc[active.idxmax():].all()
    past = dates(older.loc[active, "외국인"] / 1e6)
    assert np.array_equal(older.loc[active, "지수"], index.loc[past.index])
    diff = (past - flow).dropna().abs()
    assert len(diff) == 5139 and diff.quantile(.99) < .001
    extension = dates(pd.concat([past[past.index < flow.index[0]], flow]))
    assert extension.index.equals(index.loc[extension.index[0]:].index)
    return index, ktb, flow, other, ecos, turnover, extension
