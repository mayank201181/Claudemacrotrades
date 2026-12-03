"""A49 Stooq spot checks. Save publisher-page Markdown in raw/stooq/pages before --replay.
US and foreign ETFs use identical share classes where listed; continuous futures rolls may differ.
"""

from pathlib import Path
from hashlib import sha256
from datetime import datetime
import argparse
import concurrent.futures
import gzip
import io
import numpy as np
import pandas as pd
import requests

# Third field converts documented Stooq quotation units to the primary source units.
SOURCES = {
    "SPX": ("^spx", "S&P 500", 1),
    "NDX": ("^ndx", "Nasdaq 100", 1),
    "N225": ("^nkx", "Nikkei", 1),
    "RTY": ("^rut", "Russell 2000", 1),
    "DAX": ("^dax", "DAX", 1),
    "HSI": ("^hsi", "Hang Seng", 1),
    "HSCEI": ("^hscei", "Hang Seng China", 1),
    "KOSPI": ("^kospi", "KOSPI", 1),
    "NIFTY": ("^nifty", "Nifty", 1),
    "TAIEX": ("^twse", "Taiwan", 1),
    "ASX200": ("^axjo", "ASX 200", 1),
    "SX5E": ("^stx50e", "STOXX 50", 1),
    "FTSE": ("^ukx", "FTSE", 1),
    "CSI300": ("^csi300", "CSI 300", 1),
    "SET": ("^set", "SET", 1),
    "STI": ("^sti", "Straits Times", 1),
    "HSTECH": ("^hstech", "Hang Seng Tech", 1),
    "FTXIN9": ("^ftxin9", "China A50", 1),
    "BOVESPA": ("^bvp", "Bovespa", 1),
    "VIX": ("vi.c", "VIX", 1),
    "VXN": ("vxn.c", "VXN", 1),
    "OVX": ("ovx.c", "OVX", 1),
    "DXY": ("dx.c", "Dollar Index", 1),
    "MOVE": ("move.c", "MOVE", 1),
    "EWZ": ("ewz.us", "Brazil", 1),
    "CPER": ("cper.us", "Copper", 1),
    "TLT": ("tlt.us", "Treasury", 1),
    "GLD": ("gld.us", "Gold", 1),
    "USO": ("uso.us", "Oil", 1),
    "XAUUSD": ("xauusd", "Gold", 1),
    "XAGUSD": ("xagusd", "Silver", 1),
    "GOLD_FUT": ("gc.f", "Gold", 1),
    "SILVER_FUT": ("si.f", "Silver", 0.01),
    "COPPER": ("hg.f", "Copper", 0.01),
    "NATGAS": ("ng.f", "Natural Gas", 1),
    "WTI": ("cl.f", "Crude Oil", 1),
    "BRENT": ("cb.f", "Crude Oil Brent", 1),
}


def frame(day_data):
    x = pd.read_csv(day_data, parse_dates=["date"]).set_index("date").sort_index()
    return x


def select(bars, root, out):
    frozen = root / "sample.csv"
    if frozen.is_file():
        # The additional Asia session retrieved later in the backfill must not
        # replace a date already selected for an independent-source check.
        saved = pd.read_csv(frozen)
        result = saved.to_dict("records")
    else:
        result = []
    covered = {x["asset"] for x in result}
    for s, (sym, identity, factor) in SOURCES.items():
        if s in covered or not (bars / (s + ".csv")).exists():
            continue
        tape = frame(bars / (s + ".csv"))
        sample = tape[tape.index >= pd.Timestamp("2026-12-03") - pd.Timedelta(days=700)]
        if not len(sample):
            continue
        seed = int.from_bytes(
            sha256(("20261204:stooq:" + s).encode()).digest()[:8], "big"
        )
        day = sample.index[np.random.default_rng(seed).integers(len(sample))]
        d = day.strftime("%Y%m%d")
        url = f"https://stooq.com/q/d/?s={sym}&i=d&d1={d}&d2={d}"
        result.append(
            {
                "asset": s,
                "date": day.date(),
                "symbol": sym,
                "identity_contains": identity,
                "factor": factor,
                "url": url,
            }
        )
    sample = pd.DataFrame(result)
    sample.to_csv(out / "stooq_sample.csv", index=False)
    sample.to_csv(frozen, index=False)
    return sample


def parse_md(text, day, symbol, identity):
    head = text[:230].casefold()
    if (
        symbol.lower() not in head
        or identity.lower() not in head
        or "nie istnieje" in head
    ):
        return None, "Publisher identity unconfirmed"
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6 or not cells[0].isdigit():
            continue
        try:
            parsed = datetime.strptime(cells[1], "%d %b %Y").date()
        except ValueError:
            continue
        if str(parsed) == str(day):
            try:
                return np.asarray([float(c.replace(",", "")) for c in cells[2:6]]), ""
            except ValueError:
                return None, "Invalid OHLC fields"
    return None, "Publisher page has no target-date OHLC"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bars", type=Path, required=True)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--replay", action="store_true")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    a.raw.mkdir(parents=True, exist_ok=True)
    q = select(a.bars, a.raw, a.out)
    if not a.replay:

        def fetch(row):
            if (a.raw / (row.asset + "_csv.gz")).exists():
                return
            url = row.url.replace("/q/d/?", "/q/d/l/?")
            try:
                response = requests.get(
                    url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15
                )
                response.raise_for_status()
                data = response.content
            except requests.RequestException as e:
                data = ("HTTP failure " + str(e)).encode()
            (a.raw / (row.asset + "_csv.gz")).write_bytes(gzip.compress(data, mtime=0))

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(fetch, q.itertuples()))
    results = []
    for row in q.itertuples():
        x = (
            frame(a.bars / (row.asset + ".csv"))
            .reindex([pd.Timestamp(row.date)])[["open", "high", "low", "close"]]
            .iloc[0]
            .to_numpy(float)
        )
        direct = a.raw / (row.asset + "_csv.gz")
        why = "CSV not acquired"
        target = None
        source = ""
        body = ""
        if direct.exists():
            body = gzip.decompress(direct.read_bytes()).decode(errors="replace")
            if body.strip().startswith("Date,Open,High,Low,Close"):
                d = pd.read_csv(io.StringIO(body))
                d = d.loc[d.Date.eq(str(row.date))]
                if len(d) == 1:
                    target = (
                        d.iloc[0][["Open", "High", "Low", "Close"]]
                        .astype(float)
                        .to_numpy()
                    )
                    source = "publisher CSV"
            elif "verify your browser" in body:
                why = "Stooq CSV returned JavaScript challenge"
            elif "apikey" in body.lower():
                why = "Stooq CSV requires an API key"
            else:
                why = "Stooq CSV contained no numeric series"
        page = a.raw / "pages" / (row.asset + ".md")
        if target is None and page.exists():
            target, reason = parse_md(
                page.read_text(), row.date, row.symbol, row.identity_contains
            )
            if reason:
                why += "; " + reason
            else:
                source = "publisher history page"
                why = ""
        if not np.isfinite(x).all():
            why += "; sampled session absent from final cleaned primary tape"
            target = None
            source = ""
        if target is None:
            status = "UNVERIFIED"
            delta = np.full(4, np.nan)
        else:
            target = target * row.factor
            delta = 100 * np.abs(x - target) / np.abs(target)
            status = "PASS" if np.all(delta <= 0.25) else "MISS"
        results.append(
            dict(
                asset=row.asset,
                date=row.date,
                stooq_symbol=row.symbol,
                source=source,
                unit_multiplier=row.factor,
                status=status,
                reason=(
                    why
                    if not source
                    else (
                        "Above 0.25% tolerance in "
                        + ", ".join(
                            name
                            for name, gap in zip(
                                ("open", "high", "low", "close"), delta
                            )
                            if gap > 0.25
                        )
                        if status == "MISS"
                        else ""
                    )
                ),
                **dict(
                    zip(
                        (
                            "open_diff_pct",
                            "high_diff_pct",
                            "low_diff_pct",
                            "close_diff_pct",
                        ),
                        delta,
                    )
                ),
                url=row.url,
            )
        )
    out = pd.DataFrame(results)
    out.to_csv(a.out / "stooq_crosschecks.csv", index=False)
    print(out.status.value_counts().to_dict())


if __name__ == "__main__":
    main()
