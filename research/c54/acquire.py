"""Replay the pinned public readers. Only derived QA and receipts leave C54_CACHE."""

from __future__ import annotations

import argparse
import ast
import csv
import io
import json
import os
import time
import types
from datetime import datetime
from urllib.parse import quote, urlencode
from zipfile import ZipFile

import numpy as np
import openpyxl
import pandas as pd
import requests

from hybrid import duka_guard

from .design import (
    CUT,
    DAYS,
    DXY,
    END,
    HOME,
    IV_FILE,
    PEERS,
    POLICY,
    REPO,
    TARGETS,
    git,
    sha,
    verify_freeze,
    write_csv,
)

PINS = {
    "c25": (
        "67229f64175e53949064ba67393f031543ee02de",
        "fx.py",
        "a4fe8136766b8ea136b84ff95518b591fbaaa0a851f47a4290885098b0362552",
    ),
    "c18": (
        "5ebdd803ee0c5f39d6aea6764f5180e471320acc",
        "tables/sources.csv",
        "1a2947726174c77d746374dd06c07d97be6d72c8933a75ace547a131e8f5cd65",
    ),
    "c24": (
        "9565b1ed99593c02856414964d0bfcf63778697b",
        "code/options_iv.py",
        "ed3f5bfe0b31ddd0113ef3c0e61600d99c20107d040ac63d59b53ecfe28b4927",
    ),
    "c51": (
        "d51358f35195559a120a2e04569c22de6389a960",
        "acquire.py",
        "816005d1d405159839ca684fb1098e9ff9cf1b6fb259a994b4e385234bad2391",
    ),
}
BROKER = {"THB", "CNH", "SGD", *DXY}
CROSS = ["CNY", "INR", "IDR", "MYR", "PHP", "KRW", "TWD"]
AREA = {
    "SE": "SEK",
    "XM": "EUR",
    "U2": "EUR",
    "CN": "CNH",
    "IN": "INR",
    "ID": "IDR",
    "KR": "KRW",
    "MY": "MYR",
    "TH": "THB",
    "TW": "TWD",
    "PH": "PHP",
}
FX_OWN = BROKER
START_SEC = int(DAYS[0].tz_localize("UTC").timestamp())
STOP_SEC = int(pd.Timestamp("2026-12-25", tz="UTC").timestamp())


def pinned(key):
    rev, path, digest = PINS[key]
    blob = git("show", f"{rev}:research/{key}/{path}")
    if sha(blob) != digest:
        raise ValueError(f"Unexpected {key} revision")
    return blob


def readers():
    # Extract only the named pure reader functions from the larger draft studies.
    pinned("c18")
    src = pinned("c25")
    fx = types.ModuleType("c25_fx")
    fx.__file__ = str(HOME / "pinned" / "research" / "c25" / "fx.py")
    os.environ["C25_CACHE"] = str(HOME)
    exec(compile(src, fx.__file__, "exec"), fx.__dict__)  # noqa: S102 - SHA-256 pinned public reader
    fx.REPO = REPO
    fx.START = DAYS[0]
    fx.PAIRS = [*PEERS, "CNY", *sorted(set(DXY) - set(PEERS))]
    fx.SPARSE = set()  # primary quotes require a live terminal bar in every currency
    fx.ECB = fx.ECB.replace(fx.ECB_KEYS, "USD+IDR+MYR+KRW+INR+PHP+THB+SGD+JPY+CNY")
    namespace = {
        **globals(),
        "csv": csv,
        "ZipFile": ZipFile,
        "datetime": datetime,
        "urlencode": urlencode,
        "duka_guard": duka_guard,
    }
    for k, names in [
        ("c24", ["bis_series"]),
        ("c51", ["duka_history", "empty", "bulk", "bis_daily"]),
    ]:
        tree = ast.parse(pinned(k))
        tree.body = [
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names
        ]
        if len(tree.body) != len(names):
            raise ValueError("Missing public reader")
        exec(compile(tree, "pinned_" + k, "exec"), namespace)  # noqa: S102 - named pinned functions only
    return fx, types.SimpleNamespace(
        **{
            k: namespace[k]
            for k in ["duka_history", "bis_series", "bis_daily", "empty"]
        }
    )


class Public:
    """BIS inputs, plus diagnostics for optional feeds. No credentialed requests."""

    def __init__(self, offline):
        self.offline = offline
        self.rows = {}
        self.failures = []
        self.raw = HOME / "bis"
        self.raw.mkdir(parents=True, exist_ok=True)
        skipped = HOME / "skipped.json"
        self.skip = (
            json.loads(skipped.read_text()) if offline and skipped.exists() else {}
        )

    def get(self, filename, url, source):
        if (filename, url) not in [("policy.zip", POLICY), ("cnh.xlsx", IV_FILE)]:
            raise ValueError("Unexpected BIS address")
        p = self.raw / filename
        q = self.raw / (filename + ".meta")
        if not (p.exists() and q.exists()):
            if self.offline:
                raise FileNotFoundError(filename)
            for attempt in range(3):
                try:
                    req = requests.get(url, timeout=150, allow_redirects=False)
                    req.raise_for_status()
                    if req.status_code != 200 or not req.content.startswith(b"PK"):
                        raise ValueError("Expected zipped BIS file")
                except requests.RequestException:
                    if attempt == 2:
                        raise
                    time.sleep(3 ** (attempt + 1))
                else:
                    break
            p.write_bytes(req.content)
            q.write_text(
                json.dumps(
                    {
                        "url": url,
                        "sha256": sha(req.content),
                        "fetched_utc": pd.Timestamp.now("UTC").isoformat(),
                    }
                )
            )
        raw = p.read_bytes()
        entry = json.loads(q.read_text())
        if url != entry["url"] or sha(raw) != entry["sha256"]:
            raise ValueError("BIS input changed")
        self.rows[filename] = dict(
            market="multi" if filename == "policy.zip" else "CNH",
            file=filename,
            source=source,
            **entry,
        )
        return raw

    def attempt(self, name, func, otherwise):
        if name in self.skip:
            self.failures.append((name, self.skip[name]))
            return otherwise
        try:
            return func()
        except (
            requests.RequestException,
            RuntimeError,
            FileNotFoundError,
            KeyError,
            TypeError,
            IndexError,
            ValueError,
            AttributeError,
        ) as err:
            if self.offline or any(
                s in str(err) for s in ("Different URL or body", "input changed")
            ):
                raise
            msg = f"{type(err).__name__} {str(err)[:155]}"
            self.failures.append((name, msg))
            print(name, msg, flush=True)
            return otherwise


def active_hours(fx, rx, symbol):
    """C24 simultaneous links use C25's integrity checks and NY wall clock."""
    url = fx.YAHOO + quote(symbol + "=X", safe="") + "?interval=1h&range=729d"
    path = symbol + "_route.json"
    raw = rx.get(symbol, "Yahoo hourly cross", path, url)
    (doc,) = json.loads(raw)["chart"]["result"]
    meta = doc["meta"]
    if (
        meta["instrumentType"] != "CURRENCY"
        or meta["shortName"].replace("/", "") != symbol
        or meta["dataGranularity"] not in ("60m", "1h")
    ):
        raise ValueError("Wrong cross identity")
    t = pd.to_datetime(doc["timestamp"], unit="s", utc=True)
    rx.span(path, t)
    return fx.hourly(pd.DataFrame(doc["indicators"]["quote"][0], index=t), symbol).close


def consensus_close(c, hour):
    """C24 three-link quorum. Vendor crosses need not be independent quotes."""
    legs = {a: hour(a + c) / hour(a + "USD") for a in ("EUR", "GBP", "AUD")}
    legs.update(
        JPY=hour("USDJPY") / hour(c + "JPY"), SGD=hour("USDSGD") * hour("SGD" + c)
    )
    quotes = pd.DataFrame(legs, index=DAYS)
    middle = quotes.median(axis=1)
    gap = quotes.div(middle, axis=0).sub(1).abs()
    good = gap.le(0.0015).sum(axis=1) >= 3
    if not good.any():
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    near = gap.loc[good].idxmin(axis=1)
    return pd.Series({d: quotes.at[d, v] for d, v in near.items()})


def iv_series(pub, aux):
    wb = openpyxl.load_workbook(
        io.BytesIO(pub.get("cnh.xlsx", IV_FILE, "BIS Sep 2024 graph 7")),
        read_only=True,
        data_only=True,
    )
    s = aux.bis_series(wb, "Overview_Graph\xa07", 14, 15, "USD/CNH", start=11)
    wb.close()
    s.index = pd.to_datetime(s.index)
    return s.loc[(s > 0) & (s.index <= END)]


def dates_check(fx, rows, c, source, s, reference, r):
    for era, choose in [
        ("through_2018", lambda d: d < CUT),
        ("2019_on", lambda d: d >= CUT),
    ]:
        a = s.loc[choose(s.index)]
        b = r.loc[choose(r.index)]
        result = (
            fx.alignment(a, b)
            if len(a) and len(b)
            else {"n": 0, "first": "", "last": "", "closest": "insufficient"}
        )
        rows.append(
            dict(
                pair=fx.pair(c),
                series=source,
                reference=reference,
                period=era,
                **result,
            )
        )


def log_frame(df):
    if df.le(0).any().any() or df.index.has_duplicates:
        raise ValueError("Check FX levels")
    return 10000 * np.log(df.reindex(DAYS))


def audit_span(file, rows, x):
    idx = x.dropna(how="all").index if isinstance(x, pd.DataFrame) else x.dropna().index
    if not len(idx):
        raise ValueError(file + " empty")
    rows[file].update(first=idx.min().date(), last=idx.max().date(), records=len(idx))


def collect(offline=False):
    verify_freeze()
    pub = Public(offline)
    fx, aux = readers()
    rx = fx.Receipts(offline=offline)
    h, e = fx.official(rx)
    rates = aux.bis_daily(pub)
    iv = iv_series(pub, aux)
    audit_span("policy.zip", pub.rows, rates)
    audit_span("cnh.xlsx", pub.rows, iv)
    spans, dating = {}, []
    primary, labels, asof, ages = {}, {}, {}, {}
    hr = {}

    def hour(symbol):
        if symbol not in hr:
            hr[symbol] = pub.attempt(
                symbol + " route", lambda: active_hours(fx, rx, symbol), aux.empty()
            )
        return hr[symbol]

    for c in sorted(set(PEERS + TARGETS) | set(DXY)):
        print("Checking " + c, flush=True)
        broker = fx.oanda(rx, c).close if c in BROKER else aux.empty()
        duka = pub.attempt(
            c + " Dukascopy", lambda c=c: aux.duka_history(fx, rx, c), aux.empty()
        )
        daily = pub.attempt(
            c + " Yahoo daily", lambda c=c: fx.yahoo(rx, c, True), aux.empty()
        )
        direct = pub.attempt(
            c + " Yahoo terminal", lambda c=c: fx.yahoo(rx, c).close, aux.empty()
        )
        hr[fx.pair(c)] = direct
        if c in CROSS:
            fx.SPARSE = {c}
            try:
                sparse = pub.attempt(
                    c + " Yahoo as of", lambda c=c: fx.yahoo(rx, c), pd.DataFrame()
                )
            finally:
                fx.SPARSE = set()
            if not sparse.empty:
                usable = sparse.loc[sparse.age_hours.le(16)]
                asof[c] = usable.close
                ages[c] = usable.age_hours
        else:
            asof[c] = direct
            ages[c] = pd.Series(0.0, index=direct.index)
        # A date-only comparison is a check. It can never shift an input.
        ref = next(
            (
                (k, v)
                for k, v in [
                    ("OANDA", broker),
                    ("Fed noon", h.get(c, aux.empty()).dropna()),
                    ("ECB ratio", e.get(c, aux.empty()).dropna()),
                    ("Dukascopy", duka),
                ]
                if len(v)
            ),
            ("unavailable", aux.empty()),
        )
        for title, x in [("Yahoo daily", daily), ("Yahoo terminal", direct)]:
            dates_check(fx, dating, c, title, x, *ref)
        if c in CROSS and c in asof:
            dates_check(fx, dating, c, "Yahoo as of", asof[c], *ref)
        if len(duka) and ref[0] != "Dukascopy":
            dates_check(fx, dating, c, "Dukascopy", duka, *ref)
        versions = pd.DataFrame(
            {"OANDA": broker, "Dukascopy": duka, "Yahoo": direct}, index=DAYS
        )
        primary[c] = versions.bfill(axis=1).iloc[:, 0]
        labels[c] = versions.notna().idxmax(axis=1).where(primary[c].notna(), "")
    for c in CROSS:
        print("Checking simultaneous routes for " + c, flush=True)
        syn = consensus_close(c, hour)
        dates_check(fx, dating, c, "direct", primary[c].dropna(), "cross quorum", syn)
        both = pd.concat([primary[c], syn], axis=1).dropna()
        disagreement = (10000 * np.log(both.iloc[:, 0] / both.iloc[:, 1])).abs()
        spans[c] = {
            "cross_overlap": len(both),
            "cross_gap_median_bp": disagreement.median(),
            "cross_gap_p95_bp": disagreement.quantile(0.95),
        }
        fill = primary[c].isna() & syn.reindex(DAYS).notna()
        primary[c] = primary[c].fillna(syn)
        labels[c] = labels[c].mask(fill, "quorum")
    px = pd.DataFrame(primary, index=DAYS)
    ny = log_frame(px)
    # EUR and GBP in native orientation for DXY. No FX level enters the reports.
    ny["DXY"] = (
        ny[list(DXY)].mul(pd.Series(DXY), axis=1).sum(axis=1, min_count=len(DXY))
    )
    ny = ny.drop(columns=[c for c in DXY if c != "JPY"])
    columns = sorted(set(TARGETS + PEERS) - {"CNH"})
    fed = log_frame(h.reindex(columns=columns))
    ecb = log_frame(e.reindex(columns=columns))
    for df in (fed, ecb):
        df.loc[df.index < "2005-07-22", "MYR"] = np.nan
    tape = {
        "ny17": ny,
        "labels": pd.DataFrame(labels, index=DAYS),
        "fed": fed,
        "ecb": ecb,
        "asof": log_frame(pd.DataFrame(asof, index=DAYS)),
        "age": pd.DataFrame(ages, index=DAYS),
        "iv": iv.rename("CNH").to_frame(),
        "rates": rates,
    }
    for name, table in tape.items():
        table.to_parquet(HOME / (name + ".parquet"))
    coverage = []
    for c, s in px.items():
        x = s.dropna()
        if c in BROKER and len(x) < 250:
            raise ValueError("Lost NY archive for " + c)
        a = tape["age"].get(c, aux.empty()).dropna()
        coverage.append(
            dict(
                pair=fx.pair(c),
                first_ny=x.index.min().date() if len(x) else "",
                last_ny=x.index.max().date() if len(x) else "",
                ny_n=len(x),
                oanda=(labels[c] == "OANDA").sum(),
                duka=(labels[c] == "Dukascopy").sum(),
                yahoo=(labels[c] == "Yahoo").sum(),
                cross=(labels[c] == "quorum").sum(),
                ecb_n=ecb[c].count() if c in ecb else 0,
                noon_n=fed[c].count() if c in fed else 0,
                supplemental_n=len(a),
                median_hours_early=a.median(),
                **spans.get(c, {}),
            )
        )
    write_csv(coverage, "coverage.csv")
    write_csv(dating, "dating.csv")
    # Replay only the inputs of successful calls. Includes timestamps and no quotes.
    receipts = pd.DataFrame(list(rx.rows.values()) + list(pub.rows.values()))
    receipts = receipts.sort_values("file")
    path = HOME / "receipts.csv"
    if offline and path.exists():
        old = pd.read_csv(path)
        expected = dict(zip(old.file, old.sha256))
        if any(expected.get(r.file) != r.sha256 for r in receipts.itertuples()):
            raise ValueError("Receipt mismatch")
        # Keep the original raw provenance and exact serialisation on replay.
        receipts = pd.read_csv(path, dtype=str, keep_default_na=False)
    write_csv(receipts, "sources.csv")
    if not offline:
        receipts.to_csv(path, index=False, float_format="%.6f")
        (HOME / "skipped.json").write_text(json.dumps(dict(pub.failures), indent=2))
    print(
        f"Received {len(receipts)} files, {len(pub.failures)} unavailable paths.",
        flush=True,
    )
    return tape


def read_cache():
    return {
        k: pd.read_parquet(HOME / (k + ".parquet"))
        for k in ("ny17", "labels", "fed", "ecb", "asof", "age", "iv", "rates")
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    collect(ap.parse_args().offline)
