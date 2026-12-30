"""Extend only expiry-tagged daily JGB marks. No release dates or reactions are read."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from io import BytesIO
import json
import re
import time
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from jgb_data import CACHE, INPUTS, dated, fetch

FORK = ("https://raw.githubusercontent.com/BorderCollieLover/pysystemtrade/"
        "22342a773e310abd63d8281b1b7bee4c0de3f92e/data/futures/multiple_prices_csv_spliced/JGB.csv")
DIGEST = "d5c2fb100d926fd059efb474c28113735920ae8a9c4326bf34bba1df75240181"
REPORT_URL = "https://raw.githubusercontent.com/robcarver17/reports/"
FIELDS = {"Instrument_risk_report": ("price", 3), "Roll_report": ("contract_priced", 5)}
MANIFEST = INPUTS / "jgb_report_dates.csv"
FROM = pd.Timestamp("2025-11-10")
LAST = pd.Timestamp("2026-05-01")


def public(url):
    for retry in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "C27-public-study/1.0"}), timeout=45) as r:
                assert r.url == url and r.status == 200
                return r.read()
        except OSError as e:
            if retry == 2 or getattr(e, "code", None) in (401, 403, 404, 429):
                raise
            time.sleep(2 ** (retry + 1))


def manifest(index):
    """Resolve only published by-then commits. Replay uses frozen hashes directly."""
    if not MANIFEST.exists():
        commits = []
        for key in FIELDS:
            revisions = {}
            for page in range(1, 7):
                url = ("https://api.github.com/repos/robcarver17/reports/commits?path=" + key +
                       f"&per_page=100&page={page}&until=2026-12-26T15:53:24Z&since=2025-11-10T00:00:00Z")
                records = json.loads(public(url))
                revisions.update({row["sha"]: row["commit"]["committer"]["date"] for row in records})
                if len(records) < 100:
                    break
            else:
                raise RuntimeError("Incomplete commit discovery")
            commits.append(revisions)
        available = {k: commits[0][k] for k in set(commits[0]) & set(commits[1])}
        by_day = {dt[:10]: (sha, dt) for sha, dt in sorted(available.items(), key=lambda r: r[1])}
        selected = [dict(date=d.date(), commit=by_day[day][0], commit_utc=by_day[day][1])
                    for d in index[index >= FROM] if (day := d.strftime("%Y-%m-%d")) in by_day]
        pd.DataFrame(selected).to_csv(MANIFEST, index=False)
    m = pd.read_csv(MANIFEST, parse_dates=["date"])
    assert m.date.is_unique and m.date.isin(index).all()
    assert m.commit.str.fullmatch("[0-9a-f]{40}").all()
    assert (m.commit_utc.str[:10] == m.date.dt.strftime("%Y-%m-%d")).all()
    return m


def field(raw, key):
    """Use the two named instrument fields only. No raw report saved."""
    lines = raw.decode().splitlines()
    label, column = FIELDS[key]
    stamp = re.search(r"produced on (\d{2}/\d{2}/\d{4} \d\d:\d\d)", "\n".join(lines[:10]))
    if not stamp:
        return "", None
    dt = datetime.strptime(stamp.group(1), "%d/%m/%Y %H:%M")
    valid_header = any(len(line.split()) >= column and line.split()[column-1] == label
                       for line in lines)
    if not valid_header:
        raise ValueError(f"Archive schema changed: {key} at {dt}")
    values = {line.split()[column] for line in lines if line.startswith("JGB ")}
    if len(values) != 1:
        return dt.isoformat(), None
    return dt.isoformat(), values.pop()


def observation(row):
    path = CACHE / (row.commit + ".snapshot.json")
    if path.exists():
        return json.loads(path.read_text())
    out = dict(date=row.date.strftime("%Y-%m-%d"), commit=row.commit)
    for key in FIELDS:
        raw = public(REPORT_URL + row.commit + "/" + key)
        dt, val = field(raw, key)
        name = FIELDS[key][0]
        out[name + "_header"] = dt
        out[name + "_sha256"] = sha256(raw).hexdigest()
        out[name] = val
        time.sleep(.55)
    out["fetched_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path.write_text(json.dumps(out))
    return out


def reports(m):
    with ThreadPoolExecutor(max_workers=3) as pool:
        sample = list(pool.map(observation, m.itertuples(index=False)))
    if not sample:
        raise ValueError("No daily price-expiry pairs")
    q = pd.DataFrame(sample)
    q["price"] = pd.to_numeric(q.price, errors="coerce")
    q["eligible"] = (q.price_header.str[:10].eq(q.date)
                     & q.contract_priced_header.str[:10].eq(q.date)
                     & q.contract_priced.str.fullmatch(r"20\d{2}(03|06|09|12)00", na=False)
                     & q.contract_priced.str[:6].ge(q.date.str.replace("-", "").str[:6])
                     & q.price.between(50, 250))
    q.index = pd.to_datetime(q.pop("date"))
    return q


def validate_reports(q, fork):
    # Audit levels only. Recent paired reports are optional and cannot override PST.
    a = q[q.eligible].join(fork, how="inner")
    comparable = a[a.contract_priced == a.contract]
    n, same = len(comparable), int((comparable.price - comparable.future_price).abs().le(.01000001).sum())
    ok = n >= 40 and same >= .9 * n
    return dict(paired_levels=len(a), same_expiry=n, within_tick=same, pass_check=ok)


def save_locked(frame, path):
    b = frame.to_csv(float_format="%.10g", date_format="%Y-%m-%d", lineterminator="\n").encode()
    if path.exists():
        assert gzip.decompress(path.read_bytes()) == b, path
    else:
        path.write_bytes(gzip.compress(b, mtime=0))


def acquire():
    CACHE.mkdir(parents=True, exist_ok=True)
    baseline = pd.read_csv(INPUTS / "jgb_marks.csv.gz", parse_dates=["date"],
                           index_col="date", dtype={"contract": str})
    source = CACHE / "spliced.raw"
    raw = source.read_bytes() if source.exists() else public(FORK)
    assert sha256(raw).hexdigest() == DIGEST
    if not source.exists():
        source.write_bytes(raw)
    original = fetch("dated")[0]
    full_old, full_new = [pd.read_csv(BytesIO(b), parse_dates=["DATETIME"]).set_index("DATETIME")
                          for b in [original, raw]]
    old = full_old.at_time("23:00")[["PRICE", "PRICE_CONTRACT"]]
    new = full_new.at_time("23:00")[["PRICE", "PRICE_CONTRACT"]]
    assert len(old) == 5434 and old.equals(new.loc[old.index])
    fork = dated(raw)
    assert fork.index[-1] == LAST
    marks = baseline[["future_price", "contract"]].copy()
    boundary = marks.future_price.last_valid_index()
    marks["future_source"] = "PST"
    after = (marks.index > boundary) & (marks.index <= LAST)
    marks.loc[after, ["future_price", "contract"]] = fork.reindex(marks.index[after])
    marks.loc[after, "future_source"] = "fork"
    marks.loc[marks.index > LAST, "future_source"] = ""
    m = manifest(marks.index)
    q = reports(m[m.date.le(LAST)])
    audit = validate_reports(q, fork)
    print("Public report validation", audit, flush=True)
    if audit["pass_check"]:
        ext = reports(m[m.date.gt(LAST)])
        q = pd.concat([q, ext], verify_integrity=True)
        ids = ext.index[ext.eligible]
        marks.loc[ids, "future_price"] = ext.loc[ids, "price"]
        marks.loc[ids, "contract"] = ext.loc[ids, "contract_priced"]
        marks.loc[ids, "future_source"] = "snapshot"
    marks.loc[marks.future_price.isna(), "future_source"] = ""
    assert marks.future_price.notna().equals(marks.contract.notna())
    save_locked(marks, INPUTS / "jgb_extended.csv.gz")
    receipt = INPUTS / "jgb_extension_audit.csv"
    if not receipt.exists():
        pd.DataFrame([dict(fork=FORK, sha256=DIGEST, exact_pst_rows=len(old),
                           fork_fetched_utc=datetime.fromtimestamp(source.stat().st_mtime, timezone.utc)
                           .isoformat(timespec="seconds"), **audit)]).to_csv(receipt, index=False)
    hashes = INPUTS / "jgb_report_receipts.csv"
    details = q.drop(columns=["price", "contract_priced"])
    if not hashes.exists():
        details.to_csv(hashes, date_format="%Y-%m-%d")
    else:
        expected = pd.read_csv(hashes, index_col="date", parse_dates=["date"])
        fields = ["commit", "price_sha256", "contract_priced_sha256", "eligible"]
        assert expected[fields].equals(details[fields])
    print("Included sample counts", marks.future_source.value_counts().to_dict(), flush=True)


if __name__ == "__main__":
    acquire()
