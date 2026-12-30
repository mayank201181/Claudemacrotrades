"""Pinned clock/position decoders, network receipts and public input acquisition."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, urlparse
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from hybrid import duka_guard

from .design import (
    DAYS,
    DRAFT,
    END,
    HOME,
    PEERS,
    POLICY,
    REFERENCE,
    REPO,
    SURVEY,
    frame,
)

RAW = HOME / "raw"
EXTERNAL = HOME / "pinned" / "research" / "c24" / "code"
CLOCKS = "https://data-api.ecb.europa.eu/service/data/"
START_SEC = int(pd.Timestamp("1999-01-01", tz="UTC").timestamp())
STOP_SEC = int(pd.Timestamp("2026-12-25", tz="UTC").timestamp())
FX_OWN = set("EUR SEK NOK CAD SGD THB TRY ZAR MXN".split())
EXTRA = {
    "TRY": "3b355d9a31f5715e59653fcdeaa5b6bd3fa98ddc",
    "EURHUF": "8f8c1700de9ddab1ab815d0a72a8cf7dcb27008a",
    "EURSEK": "fb1faf8e797673b05426a9c0eea2936ac92961af",
    "EURNOK": "4b943aa4af633d3c0b11f0cae6747d9ebe44b3d3",
}
HOSTS = {
    "data.bis.org",
    "www.cftc.gov",
    "data-api.ecb.europa.eu",
    "www.eia.gov",
    "fred.stlouisfed.org",
    "query1.finance.yahoo.com",
    "query2.finance.yahoo.com",
    "stooq.com",
    "raw.githubusercontent.com",
    "freeserv.dukascopy.com",
}


def draft(name, path):
    return subprocess.check_output(["git", "show", f"{DRAFT[name]}:research/{name}/{path}"], cwd=REPO)


def loaders():
    """Execute these pinned open-draft modules only. Their experiments are never run."""
    EXTERNAL.mkdir(parents=True, exist_ok=True)
    os.environ["C25_CACHE"] = os.environ["C24_WORK"] = str(HOME)
    for name, path, filename in [
        ("c25", "fx.py", "c25_fx.py"),
        ("c24", "code/design.py", "design.py"),
        ("c24", "code/options_fetch.py", "options_fetch.py"),
        ("c24", "code/options_cot.py", "options_cot.py"),
    ]:
        (EXTERNAL / filename).write_bytes(draft(name, path))
    sys.path.insert(0, str(EXTERNAL))
    try:
        import c25_fx as fx
        import options_cot as cot
    finally:
        sys.path.pop(0)
    fx.REPO = REPO
    fx.START = DAYS[0]
    fx.LATAM_AFRICA["TRY"] = EXTRA["TRY"]
    fx.SPARSE = set()  # even INR requires an active last hour
    return fx, cot


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Public:
    def __init__(self, offline=False):
        RAW.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "Mozilla/5.0"
        self.rows, self.fails, self.throttle = {}, [], {}

    def get(self, name, url, source, *, headers=None):
        host = urlparse(url).hostname
        if host not in HOSTS or not url.startswith("https://") or Path(name).name != name:
            raise ValueError(f"Invalid request {name}")
        dest = RAW / name
        meta = dest.with_suffix(dest.suffix + ".meta")
        if not (dest.exists() and meta.exists()):
            if self.offline:
                raise FileNotFoundError(name)
            for j in range(3):
                time.sleep(max(0, self.throttle.get(host, 0) - time.monotonic()))
                self.throttle[host] = time.monotonic() + (2.5 if "yahoo" in host else 0.6)
                r = self.session.get(url, timeout=100, allow_redirects=False, headers=headers)
                if r.status_code == 200:
                    break
                if j == 2 or (r.status_code < 500 and r.status_code != 429):
                    raise RuntimeError(f"{name} HTTP {r.status_code}")
                time.sleep(3 ** (j + 1))
            info = dict(
                file=name,
                url=url,
                source=source,
                sha256=digest(r.content),
                fetched_utc=pd.Timestamp.now("UTC").isoformat(),
            )
            dest.write_bytes(r.content)
            meta.write_text(json.dumps(info))
        info = json.loads(meta.read_text())
        raw = dest.read_bytes()
        if info["url"] != url or info["sha256"] != digest(raw):
            raise ValueError("Source URL or content changed " + name)
        self.rows[name] = info
        return raw

    def attempt(self, name, fn, default=None):
        try:
            return fn()
        except (
            KeyError,
            OSError,
            RuntimeError,
            ValueError,
            IndexError,
            TypeError,
            requests.RequestException,
        ) as exc:
            if "changed" in str(exc).lower() or "different url" in str(exc).lower():
                raise
            self.fails.append(dict(input=name, reason=f"{type(exc).__name__} {str(exc)[:140]}"))
            return default

    def save(self, fxrows=None):
        rows = {**(fxrows or {}), **self.rows}
        frame(
            "retrievals",
            [rows[k] for k in sorted(rows)],
            ["file", "source", "url", "fetched_utc", "sha256", "first", "last", "records"],
        )
        frame("unavailable", self.fails, ["input", "reason"])


def empty():
    return pd.Series(dtype=float, index=pd.DatetimeIndex([]))


def duka_history(fx, rx, c, side="BID", close_times=None):
    """C25's BID pages extended to the non-G10 schedules and spread checks."""
    if c in {"SEK", "NOK", "SGD"} and side == "BID":
        return fx.duka(rx, c).close
    p, rows, cursor = c if len(c) == 6 else fx.pair(c), [], STOP_SEC * 1000
    for page in range(20):
        opt = dict(
            path="chart/json3",
            instrument=p[:3] + "/" + p[3:],
            # json3 silently returns the default BID when given the word ASK.
            # A selects the ask. B and the pinned C25 BID give identical bids.
            offer_side="A" if side == "ASK" else side,
            interval="1HOUR",
            time_direction="P",
            last_update=cursor,
            limit=30000,
            splits="true",
            stocks="true",
            jsonp="a45",
        )
        name = f"{c}_{opt['offer_side'].lower()}_{page}.json"
        body = rx.get(
            c,
            "Dukascopy hourly " + side,
            name,
            fx.DUKA + urlencode(opt),
            headers={"Referer": "https://freeserv.dukascopy.com/"},
        ).strip()
        if not (body.startswith(b"a45(") and body.endswith(b");")):
            raise ValueError("Dukascopy envelope")
        batch = [r for r in json.loads(body[4:-2]) or [] if isinstance(r, list) and len(r) == 6]
        if not batch:
            break
        dates = pd.to_datetime([r[0] for r in batch], utc=True, unit="ms")
        rx.span(name, dates)
        if min(r[0] for r in batch) >= cursor:
            raise ValueError("Repeated page")
        rows.extend(batch)
        cursor = min(r[0] for r in batch) - 1000
        if cursor < START_SEC * 1000 or (page == 0 and c in FX_OWN - {"EUR", "MXN"}):
            break
    if not rows:
        return empty()
    with duka_guard.capture():
        keep = duka_guard.chart(p, rows)
    a = pd.DataFrame(keep, columns=["time", *fx.OHLC, "volume"])
    a.index = pd.to_datetime(a.time, unit="ms", utc=True)
    if close_times is not None:
        live = a.loc[~a.index.duplicated(keep="last") & fx.valid(a, active=True), "close"].sort_index()
        live.index += pd.Timedelta(hours=1)
        close_times[c[3:]] = live
    return fx.hourly(a, c).close


def spreads(pub, fx, rx):
    """Final active NY hour BID/ASK close. Never used for price selection or positioning."""
    out, rows, hours, direct_bid = {}, [], {}, {}
    for pair in ("EURNOK", "EURSEK"):
        bid = pub.attempt(
            pair + " spread BID", lambda: duka_history(fx, rx, pair, close_times=hours), empty()
        )
        ask = pub.attempt(pair + " spread ASK", lambda: duka_history(fx, rx, pair, "ASK"), empty())
        b, a = bid.reindex(DAYS), ask.reindex(DAYS)
        direct_bid[pair[3:]] = b
        crossed = a <= b
        if (a.notna() & b.notna()).any() and not (a > b).any():
            raise ValueError(f"Missing distinct ASK for {pair}")
        x = (10000 * np.log(a / b)).mask(crossed)
        out[pair[3:]] = x
        for y in sorted(set(DAYS.year)):
            val = x[x.index.year == y].dropna()
            rows.append(
                dict(
                    pair=pair,
                    year=y,
                    n=len(val),
                    crossed_or_locked=int(crossed[DAYS.year == y].sum()),
                    median_bp=val.median(),
                    p90_bp=val.quantile(0.90),
                    first=val.index.min() if len(val) else "",
                    last=val.index.max() if len(val) else "",
                )
            )
    frame("spreads", rows)
    return out, hours, direct_bid


def direct(fx, rx, name):
    parts = []
    for y in (2000, 2010, 2020):
        file = f"OANDA_{name}_{name}_D_{y}-01-01_to_{y + 9}-12-31.parquet"
        url = f"https://raw.githubusercontent.com/bunqii/OANDA_{name}_{name}/{EXTRA[name]}/D/{file}"
        blob = rx.get(name, "OANDA direct audit", file, url)
        x = fx.ny_daily(pd.read_parquet(io.BytesIO(blob)))
        rx.span(file, x.index)
        parts.append(x)
    x = fx.in_scope(pd.concat(parts))
    return x.loc[fx.valid(x, active=True) & x.volume.gt(0), "close"].loc["2005":"2026-11-30"]


def prices(pub, fx, rx, currencies, refs, direct_bid):
    """Native pair quotes for alignment only. Analysis stores log USD value, in bp."""
    components, coverage, audits = {}, [], []
    used = set(currencies) | {k for c in currencies for k in PEERS[c]} | {"EUR"}
    for c in sorted(used - {"Brent", "USD"}):
        print(f"Collecting clocks and NY sessions {c}", flush=True)
        broker = (
            pub.attempt(c + " broker", lambda: fx.oanda(rx, c).close, empty()) if c in FX_OWN else empty()
        )
        if c == "HUF":
            # EUR precedes HUF in the currency loop. USDHUF = EURHUF / EURUSD.
            local = pub.attempt("EURHUF broker", lambda: direct(fx, rx, "EURHUF"), empty())
            broker = (local / np.exp(components["EUR"] / 10000)).dropna()
        hours = pub.attempt(c + " BID", lambda: duka_history(fx, rx, c), empty())
        yh = pub.attempt(c + " Yahoo hours", lambda: fx.yahoo(rx, c).close, empty())
        daily = pub.attempt(c + " Yahoo dates", lambda: fx.yahoo(rx, c, daily=True), empty())
        if c == "EUR":
            early = pub.attempt("MT5 EUR minute history", lambda: fx.mt5(rx, c).close, empty())
        elif c in ("NOK", "SEK"):
            early = pub.attempt("MT4 " + c + " minute history", lambda: fx.mt4(rx, c).close, empty())
        else:
            early = empty()
        reference = np.exp(refs[c] * (1 if c in fx.INVERTED else -1) / 10000) if c in refs else empty()
        for src, a, ref, b in [
            ("Yahoo daily", daily, "OANDA", broker),
            ("Yahoo daily", daily, "BIS reference", reference),
            ("MT minutes", early, "BIS reference", reference),
            ("Yahoo hourly", yh, "BIS reference", reference),
            ("Dukascopy", hours, "BIS reference", reference),
            ("Yahoo daily", daily, "Dukascopy", hours),
            ("Yahoo hourly", yh, "Dukascopy", hours),
            ("Dukascopy", hours, "OANDA", broker),
        ]:
            if not a.empty and not b.empty:
                audits.append(dict(pair=fx.pair(c), examined=src, reference=ref, **fx.alignment(a, b)))
        versions = pd.DataFrame(
            {
                k: s.reindex(DAYS)
                for k, s in [
                    ("OANDA", broker),
                    ("Dukascopy", hours),
                    ("Yahoo_hourly", yh),
                    ("MT_early", early),
                ]
            }
        )
        joint = versions.bfill(axis=1).iloc[:, 0]  # same date across vendors only
        active = versions.notna().idxmax(axis=1).where(joint.notna())
        if (joint.dropna() <= 0).any():
            raise ValueError("Nonpositive FX")
        comp = 10000 * np.log(joint) * (1 if c in fx.INVERTED else -1)
        components[c] = comp
        days = joint.dropna().index
        if not len(days):
            pub.fails.append(
                dict(input=c + " clock", reason="No active NY17 observations in candidate feeds")
            )
        coverage.append(
            dict(
                ccy=c,
                n=len(days),
                first=days.min(),
                last=days.max(),
                close="17:00 America/New_York",
                **active.value_counts().to_dict(),
            )
        )
    for c in ("SEK", "NOK"):
        q = pub.attempt(c + " direct", lambda: direct(fx, rx, "EUR" + c), empty())
        cross = np.exp((components["EUR"] - components[c]) / 10000)
        for name, source in [("OANDA direct", q), ("Dukascopy direct", direct_bid[c])]:
            if not source.dropna().empty:
                audits.append(
                    dict(pair="EUR" + c, examined=name, reference="via USD", **fx.alignment(source, cross))
                )
        # Preserve the USD leg wherever present. An active same-hour direct cross can fill gaps.
        audit = next(x for x in coverage if x["ccy"] == c)
        for src, alternative in [("EUR_cross_broker", q), ("EUR_cross_BID", direct_bid[c])]:
            implied = components["EUR"] - 10000 * np.log(alternative.reindex(DAYS))
            audit[src] = int((components[c].isna() & implied.notna()).sum())
            components[c] = components[c].fillna(implied)
        valid = components[c].dropna()
        audit.update(n=len(valid), first=valid.index.min(), last=valid.index.max())
    frame("clocks", audits)
    frame("coverage", coverage)
    return pd.DataFrame(components, index=DAYS)


def bulk(raw):
    with ZipFile(io.BytesIO(raw)) as z:
        names = [s for s in z.namelist() if s.lower().endswith(".csv")]
        if len(names) != 1:
            raise ValueError("BIS archive layout")
        with z.open(names[0]) as f, io.TextIOWrapper(f, encoding="utf-8-sig") as csvtext:
            yield from csv.DictReader(csvtext)


def turnover(pub):
    snap = {}
    for r in bulk(pub.get("survey.zip", SURVEY, "BIS triennial net-net USD millions/day")):
        code, inst = r["DER_CURR_LEG1"], r["DER_INSTR"]
        if inst not in ("B", "E") or r["Series"] != f"A:U:{inst}:B:5J:A:5J:A:{code}:TO1:A:A:3:C":
            continue
        assert ("Spot" if inst == "B" else "Outright forwards").lower() in r["Instrument"].lower()
        for year, value in r.items():
            if year.isdecimal() and value and np.isfinite(float(value)):
                snap.setdefault((code, int(year)), {})[inst] = float(value)
    return {k: (v["B"], v["E"]) for k, v in snap.items() if "B" in v and "E" in v}


AREA = dict(
    SE="SEK",
    NO="NOK",
    XM="EUR",
    U2="EUR",
    US="USD",
    BR="BRL",
    MX="MXN",
    CL="CLP",
    CO="COP",
    PE="PEN",
    AR="ARS",
    IS="ISK",
    IL="ILS",
    RU="RUB",
    IN="INR",
    TR="TRY",
    CA="CAD",
    ZA="ZAR",
    TH="THB",
    SG="SGD",
    HU="HUF",
    CZ="CZK",
    UA="UAH",
    KR="KRW",
)


def bis_daily(pub, name="policy"):
    """Policy targets (percent), or supplementary reference quotes (USD per unit in log bp)."""
    policy = name == "policy"
    raw = pub.get(
        name + ".zip",
        POLICY if policy else REFERENCE,
        "BIS policy targets" if policy else "BIS reference exchange rates",
    )
    out = {}
    for r in bulk(raw):
        parts = r["Series"].split(":")
        if parts[0] != "D":
            continue
        key = r.get("REF_AREA", parts[1])
        c = AREA.get(key)
        if not c or not policy and (c == "USD" or c not in parts):
            continue
        # Currency code restriction skips obsolete currencies and euro predecessors.
        a = {
            k: float(v)
            for k, v in r.items()
            if len(k) == 10
            and k[4] == "-"
            and k[:4].isdigit()
            and "1998-09-01" <= k <= END.date().isoformat()
            and v
            and v != "NaN"
        }
        if not a:
            continue
        if c in out:
            raise ValueError("Duplicate BIS daily series " + c)
        values = pd.Series(a, dtype=float)
        values.index = pd.to_datetime(values.index)
        out[c] = values if policy else -10000 * np.log(values.where(values > 0))
    if "SEK" not in out or "EUR" not in out:
        raise ValueError("BIS key or frequency")
    return pd.DataFrame(out).sort_index()


def brent(pub):
    def fred():
        raw = pub.get(
            "brent.csv",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU",
            "FRED / EIA Europe Brent cash USD per barrel",
        )
        data = pd.read_csv(io.BytesIO(raw), index_col=0, parse_dates=True, na_values=".")
        return data.DCOILBRENTEU.dropna()

    def eia():
        raw = pub.get(
            "brent.xls",
            "https://www.eia.gov/dnav/pet/hist_xls/RBRTEd.xls",
            "EIA Europe Brent cash USD per barrel",
        )
        return (
            pd.read_excel(io.BytesIO(raw), sheet_name="Data 1", header=2, index_col=0, parse_dates=True)
            .iloc[:, 0]
            .dropna()
        )

    s = pub.attempt("Brent cash FRED", fred)
    if s is None:
        s = eia()
    if (s <= 0).any() or s.index.has_duplicates:
        raise ValueError("Bad cash Brent")
    return 10000 * np.log(s.reindex(DAYS))


def world(pub):
    """World equity context only. US-listed ETF closes before New York FX."""

    def yahoo(host):
        query = urlencode(dict(interval="1d", period1=1685577600, period2=1707264000))
        blob = pub.get(
            f"{host}-ACWI.json",
            f"https://{host}.finance.yahoo.com/v8/finance/chart/ACWI?{query}",
            "Yahoo Finance iShares MSCI ACWI adjusted close",
        )
        (d,) = json.loads(blob)["chart"]["result"]
        assert d["meta"]["symbol"] == "ACWI" and d["meta"]["instrumentType"] == "ETF"
        dates = pd.to_datetime(d["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
        return 10000 * np.log(
            pd.Series(d["indicators"]["adjclose"][0]["adjclose"], index=dates.tz_localize(None).normalize())
        )

    v = pub.attempt("ACWI query1", lambda: yahoo("query1"))
    if v is None:
        v = pub.attempt("ACWI query2", lambda: yahoo("query2"), empty())
    return v.reindex(DAYS)


def yields(pub):
    """No yield is used to select events. Compare the same term and reference dates only."""

    def stooq(symbol):
        query = urlencode(dict(s=symbol, d1="20230601", d2="20240209", i="d"))
        raw = pub.get(
            symbol + ".csv",
            "https://stooq.com/q/d/l/?" + query,
            "Stooq daily 10y government bond yield, local European close",
        )
        t = pd.read_csv(io.BytesIO(raw), parse_dates=["Date"], index_col="Date")
        if len(t) < 130 or t.index.has_duplicates:
            raise ValueError("Insufficient daily bond observations")
        return t.Close

    def ecb(c, cur):
        key = f"IRS/M.{c}.L.L40.CI.0000.{cur}.N.Z"
        raw = pub.get(
            f"irs{c}.csv",
            CLOCKS + key + "?startPeriod=2023-06&endPeriod=2024-02&format=csvdata",
            "ECB 10y convergence government yield, monthly average",
        )
        t = pd.read_csv(io.BytesIO(raw), usecols=["TIME_PERIOD", "OBS_VALUE"])
        return t.set_index("TIME_PERIOD").OBS_VALUE

    def oecd(c):
        symbol = f"IRLTLT01{c}M156N"
        raw = pub.get(
            f"{symbol}.csv",
            "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + symbol,
            "OECD long-term government yield via FRED, monthly average",
        )
        t = pd.read_csv(io.BytesIO(raw), index_col=0, na_values=".")
        t.index = t.index.str[:7]
        return t[symbol].loc["2023-06":"2024-02"]

    daily, monthly = {}, {}
    for c, cur in [("SE", "SEK"), ("DE", "EUR")]:
        daily[c] = pub.attempt("10y daily " + c, lambda: stooq("10" + c.lower() + "y.b"), empty())
        monthly[c] = pub.attempt("10y monthly ECB " + c, lambda: ecb(c, cur))
        if monthly[c] is None:
            monthly[c] = pub.attempt("10y monthly OECD " + c, lambda: oecd(c), pd.Series(dtype=float))
    return (daily["SE"] - daily["DE"]).dropna() * 100, (monthly["SE"] - monthly["DE"]).dropna() * 100


def positions(pub, cot, terms):
    """Legacy futures only. A Scandinavian signal is never borrowed from another currency."""
    _, exceptions = cot.c23_spec(draft("c23", "code/positioning.py").decode())
    clocks = {
        item["position_date"]: stamp
        for item in csv.DictReader(io.StringIO(draft("c23", "cftc_clock.csv").decode()))
        if (stamp := cot.archive_time(item["position_date"], item["last_modified_ny"]))
    }
    snapshots, rows = [], []
    years = sorted(
        {
            int(r["news"][:4]) - i
            for r in terms
            if r["news"]
            for i in ([0, 1] if r["news"][5:7] == "01" else [0])
        }
    )
    for y in years:
        url = f"https://www.cftc.gov/files/dea/history/deacot{y}.zip"

        def read():
            return cot.annual(pub.get(f"cot{y}.zip", url, "CFTC historical Legacy futures only"), y)

        raw = pub.attempt("COT " + str(y), read)
        if raw is None:
            continue
        data = raw.loc[~cot.omit_revisions(raw)].copy()
        names = data.name.str.upper()
        # Require explicit currency and avoid peso cross/mini, rate and index contracts.
        for c, pattern in [
            ("SEK", "SWEDISH KRON"),
            ("NOK", "NORWEGIAN KRON"),
            ("MXN", "MEXICAN PESO"),
            ("BRL", "BRAZILIAN REAL"),
            ("RUB", "RUSSIAN (?:RUBLE|ROUBLE)"),
            ("INR", "INDIAN RUPEE"),
            ("TRY", "TURKISH LIRA"),
            ("ILS", "ISRAELI SHEKEL"),
            ("CLP", "CHILEAN PESO"),
            ("COP", "COLOMBIAN PESO"),
            ("ISK", "ICELANDIC KRON"),
            ("PEN", "PERUVIAN SOL"),
            ("KRW", "(?:SOUTH )?KOREAN WON"),
            ("HUF", "HUNGARIAN FORINT"),
            ("CZK", "CZECH KORUNA"),
            ("ARS", "ARGENTINE PESO"),
        ]:
            full = data[names.str.match("^(?:" + pattern + ")") & ~names.str.contains("MINI|MICRO|CROSS")]
            if c in ("BRL", "MXN"):
                full = data[data.code == ("102741" if c == "BRL" else "095741")]
            snapshots.append(
                dict(
                    currency=c,
                    year=y,
                    n=len(full),
                    codes="|".join(sorted(set(full.code))),
                    contract="|".join(sorted(set(full.name))),
                )
            )
            if full.code.nunique() != 1:
                continue
            for r in full.itertuples(index=False):
                stamp, method = cot.release(r.asof, clocks, exceptions)
                if stamp:
                    rows.append(
                        dict(
                            currency=c,
                            published=pd.Timestamp(stamp),
                            asof=r.asof,
                            code=r.code,
                            net=int(r.long.replace(",", "")) - int(r.short.replace(",", "")),
                            clock=method,
                        )
                    )
    frame("position_coverage", snapshots, ["currency", "year", "n", "codes", "contract"])
    return pd.DataFrame(rows, columns=["currency", "published", "asof", "code", "net", "clock"])
