"""US funding spreads, descriptive only. Raw inputs and daily levels stay private."""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import zipfile

import numpy as np
import pandas as pd
import requests

if __package__:
    from .fred_refresh import checked_file, guard_receipt
else:
    from fred_refresh import checked_file, guard_receipt

FRED = "https://fred.stlouisfed.org/"
H15 = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
EFFR_NOTE = "https://www.federalreserve.gov/releases/h15/"
SOFR_NOTE = "https://www.newyorkfed.org/markets/opolicy/operating_policy_241125"
AVERAGE_NOTE = "https://www.newyorkfed.org/markets/opolicy/operating_policy_200302"
EFFR_MEDIAN = pd.Timestamp("March 1, 2016")
SOFR_CHANGE = pd.Timestamp("November 22, 2024")
SOFR_AVG_START = pd.Timestamp("2020-03-02")
CODES = ("SOFR", "IOER", "IORB", "SOFR90DAYAVG")
RESERVES = ("IOER", "IORB")
BOARD = "Board of Governors of the Federal Reserve System (US)"
NYFED = "Federal Reserve Bank of New York"


def _clock(cutoff):
    stamp = pd.Timestamp(cutoff)
    stamp = stamp.tz_localize("UTC") if stamp.tz is None else stamp.tz_convert("UTC")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(cutoff)):
        stamp += pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    return stamp


def _input(raw, code, stamp, fetch):
    direct = H15 if code == "H15" else FRED + "graph/fredgraph.csv?id=" + code
    dest = raw / stamp.date().isoformat()
    name = code + (".zip" if code == "H15" else ".csv")
    local = dest / name
    receipt = dest / (code + ".json")
    staged = raw.parent.parent / "staged" / "history" / name
    index = raw / "index" / (code + ".txt")
    if code == "H15" and not staged.is_file() and not receipt.is_file():
        shared = raw.parent / "macro" / "additional"
        if (shared / "sources.csv").is_file():
            rows = pd.read_csv(shared / "sources.csv").set_index("path")
            if "raw/H15.zip" in rows.index:
                record = rows.loc["raw/H15.zip"]
                retrieved = pd.Timestamp(record.retrieved_utc)
                if abs(retrieved - stamp) <= pd.Timedelta(days=1):
                    blob = (shared / "raw" / "H15.zip").read_bytes()
                    if record.url != direct or record.sha256 != sha256(blob).hexdigest():
                        raise ValueError("Shared H.15 archive identity mismatch")
                    return blob, dict(code=code, source=direct, capture="C04 H.15", direct_status="",
                                      sha256=record.sha256, updated_utc="")
    if fetch and not staged.exists() and not receipt.exists():
        dest.mkdir(parents=True, exist_ok=True)
        info = dict(url=direct, status="", sha256="")
        try:
            r = requests.get(direct, timeout=50, allow_redirects=False)
            info["status"] = str(r.status_code)
            if r.status_code == 200:
                info["sha256"] = sha256(r.content).hexdigest()
                local.write_bytes(r.content)
        except requests.exceptions.RequestException as e:
            info["status"] = type(e).__name__
        info["retrieved_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
        receipt.write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    info = json.loads(receipt.read_text()) if receipt.exists() else {}
    if info and info["url"] != direct:
        raise ValueError("Capture URL mismatch " + code)
    guard_receipt(info, code, fetch=fetch,
                  indexed=code != "H15" and index.is_file() and not staged.exists())
    if info.get("status") == "200":
        path, source, kind = local, direct, "direct"
        if sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("Capture hash mismatch " + code)
    elif staged.is_file():
        if code != "H15":
            checked_file(staged, stamp)
        path, source, kind = staged, direct, "staged"
    elif not fetch and code != "H15" and index.is_file():
        path, source, kind = index, FRED + "data/" + code, "indexed"
    else:
        raise FileNotFoundError(f"Require {name} from {direct}")
    data = path.read_bytes()
    return data, dict(code=code, source=source, capture=kind, direct_status=info.get("status", ""),
                      sha256=sha256(data).hexdigest(), updated_utc="")


def _fred(data, row, stamp):
    code = row["code"]
    if row["capture"] == "indexed":
        table = data.decode("utf-8")
        source = BOARD if code in RESERVES else NYFED
        freq = "Daily, 7-Day" if code in RESERVES else "Daily"
        need = (f"URL: {row['source']}\n", f"| Series ID | {code} |",
                f"| Source | {source} |", f"| Frequency | {freq} |", "| Units | Percent |")
        if not all(x in table for x in need):
            raise ValueError("Unexpected FRED metadata " + code)
        first, last = re.search(r"\| Date Range \| ([\d-]+) to ([\d-]+) \|", table).groups()
        updated, zone = re.search(r"\| Last Updated \| (.+?) (C[SD]T) \|", table).groups()
        update = pd.to_datetime(updated, format="%Y-%m-%d %I:%M %p").tz_localize("America/Chicago")
        if update.tzname() != zone or update > stamp:
            raise ValueError("FRED snapshot clock mismatch " + code)
        row["updated_utc"] = update.tz_convert("UTC").isoformat()
        pairs = re.findall(r"(?m)^\| (\d{4}-\d{2}-\d{2}) \| ([+.\d-]+) \|$", table)
        if not pairs or (pairs[0][0], pairs[-1][0]) != (first, last):
            raise ValueError("FRED indexed range incomplete " + code)
        df = pd.DataFrame(pairs, columns=["observation_date", code])
    else:
        df = pd.read_csv(BytesIO(data), dtype=str)
        if list(df) not in (["observation_date", code], ["DATE", code]):
            raise ValueError("FRED fields mismatch " + code)
    idx = pd.DatetimeIndex(pd.to_datetime(df.iloc[:, 0], format="%Y-%m-%d"))
    expected = pd.date_range(idx.min(), idx.max(), freq="D" if code in RESERVES else "B")
    if not idx.equals(expected):
        raise ValueError("FRED calendar incomplete " + code)
    s = pd.Series(pd.to_numeric(df[code].replace(".", np.nan)).values, index=idx, name=code)
    if code in RESERVES and s.isna().any():
        raise ValueError("Missing reserve policy date " + code)
    s = s.dropna()
    row.update(first=idx[0].date(), last=idx[-1].date(), available=len(s))
    return s


def _h15(data):
    import xml.etree.ElementTree as ET
    wanted = {"RIFSPFF_N": "EFFR", "RIFSPPFAAD90_N": "CP", "RIFSGFSM03_N": "BILL"}
    series = {}
    with zipfile.ZipFile(BytesIO(data)) as archive:
        with archive.open("H15_data.xml") as src:
            for _, node in ET.iterparse(src, events=("end",)):
                if node.tag.rsplit("}", 1)[-1] != "Series":
                    continue
                symbol = node.get("SERIES_NAME", "")
                key, _, freq = symbol.partition(".")
                if freq == "B" and key in wanted:
                    if node.get("FREQ") != "9" or node.get("UNIT_MULT") != "1":
                        raise ValueError("H.15 metadata mismatch " + symbol)
                    pairs = [(x.get("TIME_PERIOD"), x.get("OBS_VALUE")) for x in node
                             if x.get("TIME_PERIOD") and x.get("OBS_VALUE")
                             and x.get("OBS_STATUS") == "A"]
                    if pairs:
                        idx, val = zip(*pairs)
                        s = pd.Series(pd.to_numeric(val), index=pd.to_datetime(idx), name=wanted[key])
                        if s.index.has_duplicates or s.name in series:
                            raise ValueError("Duplicate H.15 key " + symbol)
                        series[s.name] = s.sort_index()
                node.clear()
    if set(series) != set(wanted.values()):
        raise ValueError("Incomplete H.15 input " + str(list(series)))
    return series


def _difference(x, y):
    # Basis points. Round only to avoid floating point artifacts in tie ranks.
    return (100 * (x - y)).dropna().round(8).rename("close").rename_axis("date")


def _simple(discount):
    # Input and output in percent. Approximate both tenors as 90 days ACT/360.
    return discount / (1 - discount / 100 * 90 / 360)


def _spreads(d):
    """Keep structural changes distinct. Intersect only on shared dates."""
    bill, cp, sofr, avg = (d[x] for x in ("BILL", "CP", "SOFR", "SOFR90DAYAVG"))
    effr = d["EFFR"]  # use business-day data without weekend carries
    ioer, iorb = d["IOER"], d["IORB"]
    if (iorb.index.min() - ioer.index.max()).days != 1:
        raise ValueError("IOER / IORB boundary gap")
    before, after = (effr[effr.index < EFFR_MEDIAN], effr[effr.index >= EFFR_MEDIAN])
    old_sofr = sofr[sofr.index < SOFR_CHANGE]
    new_sofr = sofr[sofr.index >= SOFR_CHANGE]
    yield "EFFR_IOER_MEAN", "EFFR mean less IOER", _difference(before, ioer), False
    yield "EFFR_IOER", "EFFR median less IOER", _difference(after, ioer), False
    yield "EFFR_IORB", "EFFR less IORB", _difference(after, iorb), True
    yield "SOFR_IOER", "SOFR less IOER", _difference(old_sofr, ioer), False
    yield "SOFR_IORB_ORIG", "Original SOFR less IORB", _difference(old_sofr, iorb), False
    yield "SOFR_IORB", "SOFR less IORB", _difference(new_sofr, iorb), True
    yield "AA_CP_BILL_3M", "AA financial CP less bill", _difference(cp, bill), True
    # Drop the initial 90-day blending interval after the SOFR methodology break.
    avg = avg[avg.index >= SOFR_AVG_START]
    old = avg[avg.index <= SOFR_CHANGE]
    new = avg[avg.index >= SOFR_CHANGE + pd.Timedelta(days=90)]
    for code, name, leg in (("AA_CP", "AA CP", cp), ("BILL", "Bill", bill)):
        label = name + " less trailing SOFR"
        yield code + "_SOFR90_ORIG", label + " (original)", _difference(_simple(leg), old), False
        yield code + "_SOFR90", label, _difference(_simple(leg), new), True


def _percentile(s, count):
    if len(s) <= count:
        return np.nan
    x, history = s.iloc[-1], s.iloc[-count-1:-1]
    return 100 * ((history < x).sum() + 0.5 * (history == x).sum()) / count


def build(raw, target, cutoff, fetch):
    """Write date, close(bp) files and daily coverage to a private directory."""
    raw, target, stamp = Path(raw), Path(target), _clock(cutoff)
    data, records = {}, []
    for code in (*CODES, "H15"):
        blob, row = _input(raw, code, stamp, fetch)
        if code == "H15":
            rates = _h15(blob)
            data.update(rates)
            for k, s in rates.items():
                records.append({**row, "code": k, "first": s.index[0].date(),
                                "last": s.index[-1].date(), "available": len(s)})
        else:
            data[code] = _fred(blob, row, stamp)
            records.append(row)
    day = stamp.tz_convert("America/New_York").tz_localize(None)
    # No intraday nowcast. H.15 and SOFR are lagged publications.
    for k, s in data.items():
        data[k] = s[s.index < day.normalize()]
    folder = target / "daily"
    folder.mkdir(exist_ok=True, parents=True)
    rows = []
    for asset, name, s, current in _spreads(data):
        if not len(s) or not np.isfinite(s).all() or s.index.has_duplicates:
            raise ValueError("Invalid funding spread " + asset)
        s.to_csv(folder / (asset + ".csv"), float_format="%.8f")
        rows.append(dict(asset=asset, name=name, frequency="daily", unit="bp",
                         first=s.index[0].date(), last=s.index[-1].date(), n=len(s),
                         current=current, last_bp=s.iat[-1],
                         **{f"change_{n}_bp": s.diff(n).iat[-1] for n in [1, 5, 20]},
                         **{f"date_minus_{n}": s.index[-n-1].date() if len(s) > n else ""
                            for n in [1, 5, 20]},
                         **{f"p{n}": _percentile(s, n) for n in [126, 252, 1260]}))
    coverage = pd.DataFrame(rows)
    coverage.to_csv(target / "coverage_funding.csv", index=False, float_format="%.8f")
    pd.DataFrame(records).to_csv(target / "sources_funding.csv", index=False)
    return coverage


def notes(target, cutoff, output):
    cov = pd.read_csv(target / "coverage_funding.csv")
    src = pd.read_csv(target / "sources_funding.csv").set_index("code").fillna("")
    start = src.loc["IORB", "first"]
    now = _clock(cutoff)
    cp20 = cov.set_index("asset").loc["AA_CP_BILL_3M", "date_minus_20"]
    repo20 = cov.set_index("asset").loc["SOFR_IORB", "date_minus_20"]
    fred = src.loc[list(CODES)]
    if fred.capture.eq("indexed").all() and pd.to_numeric(fred.direct_status, errors="coerce").eq(503).all():
        acquisition = "The four indexed FRED tables supplied the inputs after direct CSV requests returned HTTP 503."
    else:
        counts = fred.capture.value_counts().sort_index()
        acquisition = "FRED capture used " + ", ".join(f"{v} {k}" for k, v in counts.items()) + " inputs."
    text = f"""# US money-market spreads

**{now.isoformat()} cutoff.** Positive means the first leg exceeds the second. Dates are reference dates of the latest shared observations. The C04 calculations below are derived measures, with the daily source levels kept outside the repository.

|Spread|Date|bp|Δ1|Δ5|Δ20|Rank 126|Rank 252|Rank 1,260|
|---|---|---:|---:|---:|---:|---:|---:|---:|
"""
    for r in cov.loc[cov.current].itertuples():
        ranks = [f"{v:.1f}%" if np.isfinite(v) else "—" for v in (r.p126, r.p252, r.p1260)]
        text += (f"|{r.name}|{r.last}|{r.last_bp:.1f}|{r.change_1_bp:+.1f}|"
                 f"{r.change_5_bp:+.1f}|{r.change_20_bp:+.1f}|{ranks[0]}|{ranks[1]}|{ranks[2]}|\n")
    text += f"""
Changes use the previous 1, 5 and 20 shared observations in basis points. Ranks count the share of strictly lower prior observations plus half of ties in the same series. They exclude the latest value and require the full window. Missing prints can lengthen elapsed time. For Δ20 the CP–bill comparison starts on {cp20} and SOFR–IORB starts on {repo20}. A dash marks insufficient history in the current segment.

## Interpretation and limits

- **Overnight**. SOFR measures secured funding. EFFR measures unsecured transactions. Both subtract the reserve remuneration rate in force on the transaction date. IOER and IORB remain separate at the {start} boundary. EFFR uses the brokered mean before {EFFR_MEDIAN.date()} and the transaction median from that date. SOFR uses the [revised DVP treatment]({SOFR_NOTE}) from the {SOFR_CHANGE.date()} transaction date. Ranks restart across these boundaries.
- **Commercial paper versus bills**. The long comparison subtracts the three-month secondary-market Treasury bill rate from the 90-day AA financial commercial paper rate. Both use the H.15 bank discount basis. The CP series is a fitted offer-side rate, with gaps, and can include guaranteed or facility-affected paper. Changes reflect bill scarcity as well as funding conditions.
- **Trailing overnight comparisons**. No matched forward three-month OIS was available in H.15, so bill–OIS and CP–OIS remain unavailable. The two distinct trailing comparisons use the New York Fed's compounded **past** 90-day average. Convert each discount quote d in decimal units to simple ACT/360 using d / (1 − d × 90/360), assuming 90 days for the generic bill. Subtract the historical average. The resulting differences include policy repricing and maturity effects. They cannot isolate the term credit premium.
- **Clock**. The trailing average starts with the [official rollout]({AVERAGE_NOTE}) on {SOFR_AVG_START.date()}. The earlier indicative backfill and the 90-day window spanning the SOFR methodology change are omitted. H.15 and SOFR can arrive after their transaction dates. The daily tapes represent revised history. A common reference date does not establish intraday availability. No missing quotes are filled. The [Board](https://www.federalreserve.gov/monetarypolicy/reserve-balances.htm) publishes IORB for the next business day in advance. That future effective date is excluded from all spreads. EFFR uses the H.15 business-day series, which removes weekend carries.

## Observed coverage

|Series|First|Last|Shared dates|
|---|---|---|---:|
"""
    for r in cov.itertuples():
        text += f"|{r.asset}|{r.first}|{r.last}|{r.n:,}|\n"
    text += f"""
## Sources

The Board’s [H.15 release and rate conventions]({EFFR_NOTE}), [commercial paper calculations](https://www.federalreserve.gov/releases/cp/about.htm) and [reserve balances](https://www.federalreserve.gov/monetarypolicy/reserve-balances.htm) describe the components. The private input ledger holds source hashes, retrieval status and update times. {acquisition} H.15 data use effective federal funds, 90-day AA financial paper and three-month secondary-market bills.

|Input|Capture|Latest source date|Latest update UTC if supplied|
|---|---|---|---|
"""
    for code, r in src.iterrows():
        text += f"|[{code}]({r.source})|{r.capture}|{r['last']}|{r.updated_utc or '—'}|\n"
    text += f"""
© {now.year} Federal Reserve Bank of New York. Content from the New York Fed subject to the [Terms of Use at newyorkfed.org](https://www.newyorkfed.org/privacy/termsofuse).

The SOFR, SOFR Averages and effective federal funds rate data are subject to the Terms of Use posted at newyorkfed.org. The New York Fed is not responsible for publication of the SOFR, SOFR Averages and effective federal funds rate data by Claudemacrotrades, does not endorse any particular republication, and has no liability for your use.

Claudemacrotrades is not affiliated with the New York Fed. The New York Fed does not sanction, endorse, or recommend any products or services offered by Claudemacrotrades.
"""
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("cutoff")
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--notes", type=Path)
    args = p.parse_args()
    print(build(args.raw, args.target, args.cutoff, args.fetch).to_string(index=False))
    if args.notes:
        notes(args.target, args.cutoff, args.notes)
