"""Only external, public observations. No raw series in the repository."""
from __future__ import annotations

from datetime import date, datetime, timezone
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import time
from urllib.parse import quote, urlparse

import numpy as np
import pandas as pd
import requests

from analogs import rates
from hybrid import us_inflation
from research.c13 import prices
from research.c13.model import Replay, external

ROOT = Path(__file__).resolve().parents[2]
START, END = "2000-01-01", "2026-12-25"
INPUTS = "7347b50e9ea982b251341c058608c93cbc1b2d0a"
C23 = "b4c4555ac7683de6496729f564091696234231bc"
RAW = "https://raw.githubusercontent.com/"
PULSE = "DarshitSarda/Global_Macro_Pulse/72e82880e2f2bcba8a46f4c1befe9dff2f46251a/"
BUND = "NicoWob/bund-curve/d504eb754b7e397a979a3757a0dcca940a11c5a4/data/bundesbank_curve/"
SOV = "julesvntr/sovereign-rates/620e74367c6b33fad541d4746fb05488abd1be48/docs/data/curves/"
FR = "micka2000/vigie-dette-france/384470432af5fe3c652fb78e6415d87a26214b50/data/csv/spread_oat_bund.csv"
ES = "cz-aron/Complexity-Theory-Masters-Thesis/476765f6a177cc0123eea1fe936b9ecbee382be8/Data/Spread_Data.xlsx"
JPX = "keroppa88/chart0/883df5e174d638223028e6eee5a4ff139b6558e8/collector/data/pricedata/TOPIX (東証株価指数).csv"
CN1 = "YellowPancake/quant-autoresearch/4d8b42d377609c86b3071f72d9266c00e017ef50/data/csi300/prices.csv"
CN2 = "zhangxuegel/finance-agent/fe145fa353d989175397e33622e9e402c241dc9f/data/live/000300.csv"
BANKS = "Lisabenkhaled/Cross-asset/737a46532268eb0e7a1898fe4a8b4f0f2ecba23e/data/cross_asset_stoxx600_sectors.xlsx"
OAS_OLD = ("IE7374-MachineLearningOperations/StockPricePrediction/4958892d15f66a3e020ba15cb464de12079b69f1/"
           "pipeline/airflow/dags/data/FRED_Variables/BAMLH0A0HYM2.csv")
OAS_NEW = "bpdulog/econ-dashboard/811dac292ec2249d478e6ca451839c1a955a1362/data/fred-snapshot.json"
COMEX = "tradingview-dev/idc-expchains/54cf73ce1e92fe1041d556ab96db3d8c36f2a4ce/expchains/comex_2_futures.csv"
BARS = ["open", "high", "low", "close"]
TICKERS = dict(SPX="^GSPC", NDX="^NDX", RTY="^RUT", SX5E="^STOXX50E", DAX="^GDAXI",
               FTSE="^FTSE", NKY="^N225", KOSPI="^KS11", TAIEX="^TWII", HSI="^HSI",
               HSCEI="^HSCE", NIFTY="^NSEI", STI="^STI", ASX200="^AXJO", JCI="^JKSE",
               BOVESPA="^BVSP", GOLD="GC=F", SILVER="SI=F", COPPER="HG=F", VIX="^VIX",
               SOX="^SOX", MOVE="^MOVE", SPXEW="^SPXEW", CAC="^FCHI", MIB="FTSEMIB.MI", IBEX="^IBEX",
               EXV1="EXV1.DE", US5_CBOE="^FVX", US10_CBOE="^TNX", US30_CBOE="^TYX")
FUT = {"GOLD": "GC", "SILVER": "SI", "COPPER": "HG"}


def stamp(day):
    return str(pd.Timestamp(day).date())


def sessions(frame):
    x = frame.copy()
    x.index = pd.to_datetime(x.index)
    if x.index.hasnans or not x.index.is_unique:
        raise ValueError("Duplicate or missing timestamps")
    return x.loc[x.index.weekday < 5].sort_index().loc[START:END]


class Cache:
    """Cache by public URL, digest-check on reread, never follow cross-host redirects."""
    def __init__(self, work, offline=False):
        self.base = external(work) / "macro"
        self.base.mkdir(exist_ok=True, parents=True)
        self.ctx = Replay(self.base / "inputs", self.base, END)
        self.receipts = {}
        self.checks = []
        self.offline = offline

    def get(self, url):
        if urlparse(url).hostname not in {"raw.githubusercontent.com", "www.federalreserve.gov",
                                          "home.treasury.gov", "www.bankofengland.co.uk",
                                          "www.mof.go.jp", "www.rba.gov.au"}:
            raise ValueError("Unexpected host")
        path = self.base / sha256(url.encode()).hexdigest()
        doc = path.with_suffix(".json")
        if path.exists() and doc.exists():
            raw = path.read_bytes()
            info = json.loads(doc.read_bytes())
            if info["url"] != url or info["sha256"] != sha256(raw).hexdigest():
                raise ValueError("Input digest mismatch")
        else:
            if self.offline:
                raise FileNotFoundError(url)
            for delay in [0, 1, 4]:
                time.sleep(delay)
                response = requests.get(url, timeout=100, headers={"User-Agent": "Mozilla/5.0"},
                                        allow_redirects=False)
                if response.status_code < 500:
                    break
            if response.status_code != 200:
                raise OSError(f"HTTP {response.status_code} from {urlparse(url).hostname}")
            raw = response.content
            info = dict(url=url, fetched_utc=datetime.now(timezone.utc).isoformat(),
                        sha256=sha256(raw).hexdigest(), bytes=len(raw))
            path.write_bytes(raw)
            doc.write_text(json.dumps(info))
        self.receipts[url] = info
        return raw

    def repo(self, path):
        return self.get(RAW + quote(path, safe="/"))

    def yahoo(self, name):
        """Keep completed daily OHLC from C13. Never call this on an FX pair."""
        ticker = TICKERS[name]
        path = self.base / "yahoo" / END / (quote(ticker, safe="") + "-1d.json.gz")
        if self.offline and not path.is_file():
            raise FileNotFoundError(path)
        x = prices.yahoo(self.ctx, ticker, volume=True)
        if len(x) < 200:
            raise ValueError(f"No full Yahoo series for {name} {self.ctx.missing}")
        raw = gzip.decompress(path.read_bytes())
        end = int(pd.Timestamp(END, tz="UTC").timestamp()) + 86400
        url = ("https://query1.finance.yahoo.com/v8/finance/chart/" + quote(ticker, safe="")
               + f"?interval=1d&period1=946684800&period2={end}")
        self.receipts[url] = dict(url=url, sha256=sha256(raw).hexdigest(), bytes=len(raw),
                                  fetched_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat())
        # Some regional feeds print the previous close on exchange holidays.
        flat = x.high.eq(x.low) & x.volume.fillna(0).eq(0)
        x = sessions(x[~flat & x.close.gt(0)])
        if name not in {"NKY"}:
            x = x[x.index.strftime("%m-%d") != "12-25"]
        if name.endswith("_CBOE"):
            x[BARS] *= 100
        if name == "ASX200":
            x = x.loc["2000-04-03":]
        return x[BARS]

    def compare(self, label, a, b, tol, fraction=.95, minimum=100):
        """Validate like-for-like overlaps before extending a source."""
        diff = (a - b).dropna().abs()
        ok = (diff <= tol + 1e-9).sum()
        self.checks.append(dict(series=label, overlap=len(diff), within=int(ok),
                                tolerance=tol, first=stamp(diff.index.min()), last=stamp(diff.index.max())))
        if len(diff) < minimum or ok < fraction * len(diff):
            raise ValueError(f"Check failed on {label}, {ok}/{len(diff)}")

    def export(self, out):
        pd.DataFrame(self.receipts.values()).sort_values("url").to_csv(out / "market_receipts.csv", index=False)
        pd.DataFrame(self.checks).to_csv(out / "overlap.csv", index=False)


def xls_close(raw, symbol, sheet=0):
    src = pd.read_excel(BytesIO(raw), sheet_name=sheet, header=None)
    if src.iat[0, 1] != symbol:
        raise ValueError(f"Unrecognised sheet {symbol}")
    r = src.index[src[0].eq("Date")][0]
    if src.iat[r, 1] != "PX_LAST":
        raise ValueError("No last price")
    x = src.iloc[r + 1:, :2].dropna().set_index(0)[1]
    return sessions(pd.to_numeric(x)).rename("close")


def generic(c, folder, symbol):
    raw = c.repo(PULSE + f"{folder}/{symbol}_Index.xlsx")
    return xls_close(raw, symbol + " Index")


def append_prefix(primary, prefix):
    """Never patch internal holidays with a different close."""
    added = prefix.loc[prefix.index < primary.index.min()].rename("close").to_frame()
    return pd.concat([added, primary], verify_integrity=True)


def index_panel(c):
    out = {name: c.yahoo(name) for name in TICKERS}
    for name, symbol in {"NIFTY": "NIFTY", "SX5E": "SX5E"}.items():
        early = generic(c, "equities", symbol)
        c.compare(name, early, out[name].close, .5, .9)
        out[name] = append_prefix(out[name], early)
    topix = pd.read_csv(BytesIO(c.repo(JPX)), index_col="Date")
    topix.columns = topix.columns.str.lower()
    topix = sessions(topix[BARS])
    early = generic(c, "equities", "TPX")
    c.compare("TOPIX", topix.close, early, .1)
    out["TOPIX"] = append_prefix(topix, early)
    cn1 = sessions(pd.read_csv(BytesIO(c.repo(CN1)), index_col="date"))
    cn2 = sessions(pd.read_csv(BytesIO(c.repo(CN2)), index_col="date"))
    if not cn1.index_id.eq("INDEX.SH.000300").all():
        raise ValueError("Wrong index")
    c.compare("CSI300 recent", cn1.close, cn2.close, .02)
    cn = pd.concat([cn1.loc[cn1.index < cn2.index.min(), BARS], cn2[BARS]])
    early = generic(c, "equities", "SHSZ300").loc["2005-04-08":]
    c.compare("CSI300 prefix", early, cn.close, .5)
    out["CSI300"] = append_prefix(cn, early)
    out["SX7P"] = xls_close(c.repo(BANKS), "SX7P Index", "SX7P").to_frame()
    # A ticker with a conflicting iBoxx name may extend the named series
    # only when both old and recent independent MOVE sources authenticate it.
    verified = {}
    for day in ("2026-10-09", "2026-11-06", "2026-11-13", "2026-12-07", "2026-12-14"):
        raw = c.repo("max19890121/chris-investment-brief/bd5c7e795309f22d92e4b12a04d037cea90c66a2/"
                     f"data/history/{day}.json")
        data = json.loads(raw)["move_history"]
        if data["status"] != "VERIFIED" or "ICE BofAML MOVE" not in data["source"]:
            raise ValueError("Missing authority for MOVE")
        for date_, value in zip(data["dates"], data["values"], strict=True):
            if date_ > day or verified.setdefault(date_, value) != value:
                raise ValueError("Inconsistent MOVE snapshot")
    fresh = sessions(pd.Series(verified, dtype=float))
    named = generic(c, "volatility", "MOVE").reindex(out["SPX"].index).dropna()
    y = out["MOVE"].close
    try:
        c.compare("MOVE historic identity", named, y, .05, .95, 1500)
        c.compare("MOVE recent identity", fresh, y, .05, .95, 50)
    except ValueError:
        if not c.checks[-1]["series"].startswith("MOVE"):
            raise
        result = named
    else:
        result = pd.concat([named, y.loc[(y.index > named.index.max()) & (y.index <= fresh.index.max())]])
    out["MOVE"] = result.to_frame("close")
    out["VIX"] = out["VIX"].loc[out["VIX"].index.isin(out["SPX"].index)]
    c.compare("VIX", generic(c, "volatility", "VIX"), out["VIX"].close, .02, .9)
    old = pd.read_csv(BytesIO(c.repo(OAS_OLD)), index_col="DATE", na_values=".")["BAMLH0A0HYM2"]
    recent = json.loads(c.repo(OAS_NEW))
    if "FRED" not in recent["source"]:
        raise ValueError("Unexpected OAS source")
    new = pd.DataFrame(recent["series"]["BAMLH0A0HYM2"]).set_index("d").v
    old, new = sessions(old.dropna()), sessions(new.dropna())
    c.compare("ICE US HY OAS", old, new, .01)
    hy = pd.concat([old[old.index < new.index.min()], new], verify_integrity=True)
    out["HY"] = (hy.reindex(out["SPX"].index).dropna() * 100).round(6).to_frame("close")
    return out


def metallinks(c, bars):
    """Use exchange delivery expiries and the dated C23 liquid-GC exception.

    Remove the entire intersession increment, including any market move, if the
    contract could have changed. No assumption about the unobserved spread.
    """
    rows = pd.read_csv(BytesIO(c.repo(COMEX)), header=None, names=["id", "name", "code", "root", "exp"])
    rows["exp"] = pd.to_datetime(rows.exp.astype(str), format="%Y%m%d", errors="coerce")
    # Reuse the C23 calendar as a fallback for missing delivery months, and for
    # the May 2020 GC convention change. No code execution from the draft.
    import exchange_calendars as xc
    closed = xc.get_calendar("XNYS").regular_holidays.holidays("1999-01-01", "2027-12-31")
    cal = np.busdaycalendar(holidays=closed.to_numpy(dtype="datetime64[D]"))
    for name, key in FUT.items():
        x = bars[name]
        expiry = rows[rows.root.eq(key)].dropna(subset=["exp"]).set_index("exp")
        expiries = set(expiry.index)
        rolls = {}
        for month in pd.period_range(x.index[0], x.index[-1], freq="M"):
            liquid = key == "GC" and month >= pd.Period("2020-05")
            if liquid and month.month not in (1, 3, 5, 7, 11):
                continue
            planned = pd.Timestamp(np.busday_offset(np.datetime64((month+1).start_time, "D"),
                                                   -2 if liquid else -3, roll="forward", busdaycal=cal))
            actual = [d for d in expiries if d.to_period("M") == month]
            known = not liquid and len(actual) == 1
            last = actual[0] if known else planned
            idx = x.index.searchsorted(last, side="right")
            if idx < len(x) and idx > 0:
                rolls[x.index[idx]] = "expiry" if known else "GC liquid" if liquid else "calendar"
        x["roll_rule"] = pd.Series(rolls)
        x["roll"] = x.roll_rule.notna()
        x["delta"] = x.close.diff().mask(x.roll)


def aus_long(raw):
    """Closest eligible nominal ACGB cash line within 27–33 years.
    Use bracketing interpolation when possible. Never jump across a change
    in the set of pricing lines without identifying it."""
    names = {"FCMYMAR47D": "2047-03-21", "FCMYJUN51D": "2051-06-21",
             "FCMYJUN54D": "2054-06-21", "FCMYJUN57D": "2057-06-21"}
    start = next(i for i, s in enumerate(raw.splitlines()) if s.startswith(b"Series ID,"))
    df = pd.read_csv(BytesIO(raw), skiprows=start, index_col="Series ID")[list(names)]
    df.index = pd.to_datetime(df.index, format="%d-%b-%Y")
    rows = []
    for d, row in df.dropna(how="all").iterrows():
        target = d + pd.DateOffset(years=30)
        marks = [((pd.Timestamp(names[k]) - target).days, k, v) for k, v in row.dropna().items()]
        left = [a for a in marks if a[0] <= 0]
        right = [a for a in marks if a[0] > 0]
        if left and right:
            a, b = max(left), min(right)
            w = -a[0] / (b[0] - a[0])
            if b[0] - a[0] > 366 * 8:
                continue
            rows.append((d, 100 * ((1-w) * a[2] + w * b[2]), a[1] + "/" + b[1]))
        else:
            dist, k, v = min(marks, key=lambda a: abs(a[0]))
            if abs(dist) <= 365.25 * 3:
                rows.append((d, 100 * v, k))
    x = pd.DataFrame(rows, columns=["date", "close", "contract"]).set_index("date").sort_index()
    x["roll"] = x.contract.ne(x.contract.shift()) & x.contract.shift().notna()
    x["delta"] = x.close.diff().mask(x.roll)
    return sessions(x)


def bund_csv(raw):
    # The metadata ends with "Stand vom". The date shown there is the
    # publisher's update timestamp, never a Svensson observation.
    stamp_row, = [i for i, line in enumerate(raw.splitlines()) if line.startswith(b"Stand vom;")]
    src = pd.read_csv(BytesIO(raw), sep=";", decimal=",", skiprows=stamp_row+1, header=None,
                      names=["date", "value", "flag"], na_values=".")
    src = src[~src.flag.fillna("").str.contains("Geschätzter")]
    x = src.dropna(subset=["value"]).set_index("date").value
    x.index = pd.to_datetime(x.index, format="%Y-%m-%d")
    return x


def sovereign(c):
    end = date.fromisoformat(END)
    marks = {}

    def save(key, x):
        marks[key] = sessions(x.dropna()).astype(float).round(8).to_frame("close")

    def file(url):
        return BytesIO(c.get(url))

    for country, reader in [("US", rates._us), ("UK", rates._uk), ("AU", rates._au)]:
        for n, x in reader(file, end).items():
            if n in (2, 5, 10, 30):
                save(country + str(n), x * 100)
    marks["AU30"] = aus_long(c.get(rates.RBA + "f16-data.csv"))
    real = us_inflation.treasury(c.get, True, date(2003, 1, 1), end)[10]
    save("REAL10", pd.Series(real))
    name = "jp/mof_jgb_yields.csv"
    raw = subprocess.check_output(["git", "show", f"{INPUTS}:{name}"], cwd=ROOT)
    src = "https://github.com/mayank201181/Claudemacrotrades/blob/" + INPUTS + "/" + name
    c.receipts[src] = dict(url=src, fetched_utc="2026-12-26", sha256=sha256(raw).hexdigest(), bytes=len(raw))
    jp = []
    for data in [raw, c.get(rates.MOF + "jgbcme.csv")]:
        jp.append(rates._dated(pd.read_csv(BytesIO(data), skiprows=1, na_values=["-"], encoding="cp932"),
                               "Date", "%Y/%m/%d", {f"{n}Y": n for n in (2, 5, 10, 20, 30, 40)}))
    for n, x in rates._merge(jp).items():
        # No use of the MoF CMT backfill as an input before its 2010 publication.
        # Preserve those older official reference yields as outcomes for auctions.
        save("JP" + str(n), 100 * x)
        if n in (2, 5, 10, 30):
            early = generic(c, "rates", f"GJGB{n}").mul(100).round(6)
            key = "JP" + str(n)
            old = early.loc[early.index < "2010-07-01"]
            new = marks[key].loc["2010-07-01":, "close"]
            save(key, pd.concat([old, new]))
            marks[key]["segment"] = np.where(marks[key].index < "2010-07-01", "JP cash", "MOF")
    latest = pd.read_csv(BytesIO(c.repo(SOV + "de.csv")), index_col="date", parse_dates=True)
    for n in (2, 5, 10, 30):
        slug = f"BBSIS.D.I.ZST.ZI.EUR.S1311.B.A604.R{n:02}XX.R.A.A._Z._Z.A"
        raw = c.repo(BUND + f"zero_{n:02}y.csv")
        if slug.encode() not in raw.splitlines()[0]:
            raise ValueError("Wrong Bundesbank curve")
        x = bund_csv(raw)
        y = latest[f"{n}Y"].dropna()
        c.compare(f"DE{n}", x, y, .01)
        save(f"DE{n}", pd.concat([x, y.loc[y.index > x.index.max()]]) * 100)

    # Use parallel public benchmarks as long prefixes. Source transitions break
    # both features and forward windows. No monthly BTP releases used as signals.
    fr = sessions(pd.read_csv(BytesIO(c.repo(FR)), index_col="date").taux_france_10ans_pct.dropna())
    es = pd.read_excel(BytesIO(c.repo(ES)), sheet_name="Spain_Benchmark_Yields", index_col="Date")
    es = sessions(es["SPAIN GVT BMK BID YLD 10Y"].dropna())
    es_recent = sessions(pd.read_csv(BytesIO(c.repo(SOV + "es.csv")), index_col="date")["10Y"].dropna())
    for key, early, late in [
        ("FR10", generic(c, "rates", "GFRN10"), fr),
        ("ES10", es, es_recent)
    ]:
        x = early.loc[early.index < late.index[0]]
        save(key, pd.concat([x, late]) * 100)
        marks[key]["segment"] = np.where(marks[key].index < late.index[0], "cash", "official")
    save("IT10", generic(c, "rates", "GBTPGR10") * 100)
    for key in ["JP2", "JP5", "JP10", "JP30", "FR10", "IT10", "ES10"]:
        panel = marks[key]
        # Generic sources can include weekday carry-forwards on market holidays.
        mask = panel.index.strftime("%m-%d") == "01-01"
        if key.startswith("JP"):
            mask |= panel.index.strftime("%m-%d").isin(["01-02", "01-03", "12-31"])
        else:
            mask |= panel.index.strftime("%m-%d").isin(["12-25", "12-26"])
        marks[key] = panel.loc[~mask]
    return marks


# Standalone benchmark candles. They never provide a high or low on a fitted yield.
QUOTES = {"US2":"dinggaoliu/AMSCANet/e5a2fef00d1a3f72a2867019c6bfcd5ea8d7cbe9/Data/United States 2-Year Bond Yield Historical Data.csv",
"DE2":"RobertHennings/Internship_DeutscheBoerseEUREX/1750f1b4d4a0fe39e36424054d28a71fcd9c6259/ForecastingTradingVolume/Data/GermanGovBonds/Deutschland 2-Jahre Historische Daten der Anleiherenditen.csv",
"DE10":"TRAVEL-GVM/Data/03c9962cfabd33b1599554026f72924fb75fd14a/Data/Gov Bonds/Germany 10-Year Bond Yield Historical Data.csv",
"JP10":"detsubh/tail-risk-intercon/837c4324202d56de2c185bc655ef9ac1747eeac7/Japan 10-Year Bond Yield Historical Data.csv",
"UK10":"maltamiranomontero/DSM-bocd/9d05117bc8c6e971c836ee1df0c49e2d2950862b/data/bond/United Kingdom 10-Year Bond Yield Historical Data.csv",
"AU10":"conquerv0/PortfolioAgent/bd5433a6e403572a9f457c5306a1f809c5c7bfac/data/Government Bond Yield Data/Australia 10-Year Bond Yield Historical Data.csv"}


def supplemental(c, official):
    bars = {}
    for code, path in QUOTES.items():
        ger = code == "DE2"
        df = pd.read_csv(BytesIO(c.repo(path)), decimal="," if ger else ".", usecols=range(5))
        if list(df.columns[:2]) != (["Datum", "Zuletzt"] if ger else ["Date", "Price"]):
            raise ValueError("Unexpected benchmark header")
        df.columns = ["date", "close", "open", "high", "low"]
        fmt = "%d.%m.%Y" if ger else "%b %d, %Y" if code == "UK10" else "%m/%d/%Y"
        df.index = pd.to_datetime(df.pop("date"), format=fmt)
        df = sessions(df[BARS].apply(pd.to_numeric, errors="coerce").dropna()) * 100
        valid = (df.high.gt(df.low) & df.high.ge(df[["open", "close"]].max(axis=1)) &
                 df.low.le(df[["open", "close"]].min(axis=1)))
        bars[code + "_RANGE"] = df[valid & df.index.isin(official[code].index)]
    return bars


def load(work, out, offline=False):
    from . import energy, fx
    c = Cache(work, offline=offline)
    marks = index_panel(c)
    metallinks(c, marks)
    marks.update(sovereign(c))
    marks.update(supplemental(c, marks))
    marks.update(fx.load(work))
    marks.update(energy.load(work, offline=offline))
    for k, x in marks.items():
        if (x.empty and k not in fx.PAIRS) or not x.index.is_unique or not x.index.is_monotonic_increasing or x.index.tz:
            raise ValueError(f"Unusable {k} dates")
        if not np.isfinite(x.close).all() or x.index.max() > pd.Timestamp(END):
            raise ValueError(f"Unusable {k} marks")
    c.export(out)
    return marks
