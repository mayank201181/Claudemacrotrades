"""Audit the BoJ-specific public extracts. Default replay in boj.py needs no download.

Run python code/boj_inputs.py to compare public sources to the frozen extracts.
Use --write only to rebuild these extracts from receipts with matching hashes.
No outside code is executed. Read Bondwire's public documentation for its clock.
"""
import argparse
import csv
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlparse

import pandas as pd
import requests

WORK = Path("work/boj")
C12 = Path("work/research/c12")
LATEST = pd.Timestamp("2026-12-18")
PUBLIC = {"raw.githubusercontent.com", "www.bis.org", "stats.bis.org", "www.mof.go.jp"}


def sources(write):
    WORK.mkdir(parents=True, exist_ok=True)
    data = {}
    for r in pd.read_csv("code/boj_sources.csv").itertuples():
        if r.file.startswith("c12-"):
            path = C12 / r.url.split("/research/c12/")[1]
        else:
            path = WORK / r.file
            if not path.is_file():
                url = urlparse(r.url)
                assert url.scheme == "https" and url.hostname in PUBLIC
                res = requests.get(r.url, timeout=45, allow_redirects=False)
                if res.status_code != 200:
                    raise ValueError(f"{r.file} HTTP {res.status_code}")
                path.write_bytes(res.content)
        raw = path.read_bytes()
        # The MoF tables roll forward, HTML scripts change, and BIS refreshes.
        # On a later audit check those by the dated values captured below.
        if write or urlparse(r.url).hostname == "raw.githubusercontent.com":
            assert hashlib.sha256(raw).hexdigest() == r.sha256, r.file
        data[r.file] = raw
    return data


def interventions(raw):
    """Quarter totals establish coverage. Use the dated yen-buy side only."""
    text = unicodedata.normalize("NFKC", raw.decode("cp932"))
    rows = list(csv.reader(text.splitlines()))
    coverage = {re.sub(r"\s", "", row[3]) for row in rows if len(row) >= 9}
    for q in pd.period_range("2000Q1", "2026Q3", freq="Q"):
        assert f"{q.start_time:%B}-{q.end_time:%B%Y}" in coverage
    for r in rows:
        if len(r) < 9 or not r[5].isdigit():
            continue
        if r[3]:
            year = int(r[3])
        if r[4]:
            month = r[4]
        if year < 2000:
            continue
        day = pd.Timestamp(f"{year} {month} {r[5]}")
        if day > pd.Timestamp("2026-09-30"):
            continue
        assert "yen (bought)" in r[8] or "yen (sold)" in r[8], day
        if "yen (bought)" in r[8]:
            yield day, int(r[6].replace(",", ""))


def extract(data):
    h = pd.read_csv(BytesIO(data["c12-events.csv"]))
    h = h[(h.bank == "BoJ") & (h.action == "hike")]
    excluded = pd.read_csv(BytesIO(data["c12-asia_exclusions.csv"]))
    assert not excluded.loc[excluded.bank == "BoJ", "delivered_bp"].gt(0).any()
    bis = pd.read_csv(BytesIO(data["BIS.csv"]), index_col="TIME_PERIOD", parse_dates=True)
    hikes = bis.loc["1998-09-09":"2026-12-15", "OBS_VALUE"].diff()
    # The 2000 exit follows a period without a numerical target. Elsewhere
    # a higher BIS rate can become effective several days after announcement.
    changed = hikes[hikes.gt(0)].index
    dec = pd.to_datetime(h.date).to_list()
    assert dec[0] == pd.Timestamp("2000-08-11") and len(dec) == len(changed)+1
    assert all(0 <= (eff-d).days <= 7 for d, eff in zip(dec[1:], changed))
    old = pd.read_csv(BytesIO(data["bis_early.csv"]), index_col="TIME_PERIOD", parse_dates=True)
    y = old.OBS_VALUE
    assert y.index.equals(pd.date_range("1946-01-01", "1998-09-08"))
    prior = pd.DataFrame({"from_pct": y.shift(), "to_pct": y, "increase_bp": y.diff()*100})
    prior = prior.loc[y.diff().gt(0)].rename_axis("effective_date").reset_index()
    prior["excluded"] = "Official discount rate. Effective date only. Predates NY FX and MoF history."
    assert prior.effective_date.max() < pd.Timestamp("1991-04-01")

    obs = []

    def add(key, day, value, source):
        obs.append((key, day, value, source))

    poll = {r["guid"]: r for r in json.loads(data["poll.raw"])}["9887532"]
    assert "to 1.5%" in poll["headline"] and "all 70 economists" in poll["headline"]
    add("economists_at_1.5_pct", poll["published_at"], 70, "poll.raw")
    wire = {r["guid"]: r for r in json.loads(data["wire.raw"])}
    assert "1.50% from 1.25%" in wire["9900011"]["headline"]
    assert "7-2 split" in wire["9900015"]["headline"]
    event, = [v for v in json.loads(data["myfx.raw"])["events"] if v["id"] == "mfb_318960"]
    assert event["actual"] == event["consensus"] == "1.5%" and event["previous"] == "1.25%"
    for name in ["previous", "actual"]:
        add(name+"_pct", wire["9900011"]["published_at"], float(event[name][:-1]), "wire.raw + myfx.raw")
    add("votes_for", wire["9900015"]["published_at"], 7, "wire.raw")
    add("votes_against", wire["9900015"]["published_at"], 2, "wire.raw")
    trr = pd.read_csv(BytesIO(data["trr.raw"]), index_col="date")
    add("tokyo_repo_1m_pct", "2026-12-17", trr.at["2026-12-17", "trr_1m"], "trr.raw")
    for d in ("2026-12-17", "2026-12-18"):
        name = f"bondwire{d}.raw"
        j = json.loads(data[name])
        assert j["sent_at_utc"][:10] == d and j["sent_at_utc"][11:16] < "22:00"
        add("bondwire_jgb2_pct", j["sent_at_utc"], j["yields"]["JP|2Y"], name)

    # Save the 22 JGB observations underlying each 5- and 21-print move,
    # plus one for the next-business-day publication sensitivity.
    # MoF's current file rolls to the historical file when the month changes.
    parts = []
    for name in ["jgb.csv", "jgbcur.csv"]:
        a = pd.read_csv(BytesIO(data[name]), skiprows=1, encoding="cp932", na_values="-")
        a.index = pd.to_datetime(a.Date, format="%Y/%m/%d", errors="coerce")
        parts.append(pd.to_numeric(a["2Y"], errors="coerce").dropna())
    rates = pd.concat(parts)
    rates = rates[rates.index.notna() & ~rates.index.duplicated(keep="last")].sort_index()
    for day in [*pd.to_datetime(h.pre_date), LATEST - pd.Timedelta(days=1)]:
        window = rates.loc[:day].tail(23)
        assert len(window) == 23 and (day - window.index[-1]).days <= 5
        for t, rate in window.items():
            add("mof_jgb2_pct", str(t.date()), rate, "jgbcur.csv" if t.month == 12 and t.year == 2026 else "jgb.csv")
    for d, amount in interventions(data["history.csv"]):
        add("bought_yen_100m", str(d.date()), amount, "history.csv")
    oct_doc = data["monthly_Oct.html"].decode()
    assert "September 29, 2026 through October 28, 2026" in oct_doc
    assert re.search(r"&yen;\s*0\s*</p>", oct_doc)
    add("zero_all_intervention_from_2026-09-29_through", "2026-10-28", 0, "monthly_Oct.html")
    return {"boj_marks": pd.DataFrame(obs, columns=["item", "at", "value", "source"]).drop_duplicates(),
            "boj_excluded": prior}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for key, frame in extract(sources(args.write)).items():
        dest = Path("code", key + ".csv")
        result = frame.to_csv(index=False, float_format="%.10g", date_format="%Y-%m-%d")
        if args.write:
            dest.write_text(result)
        else:
            assert dest.read_text() == result, key
        print(key, len(frame))
