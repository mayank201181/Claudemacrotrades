"""Recheck D08's published positions, consensus and Jan strip without loading trade outcomes.

Run python code/context.py /path/to/external/cache from research/d08b.
Uses the D08 clock, contract set, window and C12 percentile convention. No private feeds.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import requests

HERE = Path(__file__).resolve().parent
D08 = "590753c4ef3c796014085b8ae2d3c936c4069d47"
REPORT = "2026-12-16"
RELEASE = "2026-12-18"
BAR = "2026-12-21T21:00:00+00:00"
SLOTS = {"Brent": "06765T", "WTI": "067651", "USDBRL": "102741", "USDZAR": "122741",
         "USDMXN": "095741", "USDJPY": "097741", "US10Y": "043602", "ES": "13874A"}
ALLOWED = {"www.cftc.gov", "query1.finance.yahoo.com", "raw.githubusercontent.com"}


def scan(name):
    """Only read a CSV from the upstream D08 commit, never its later branch tip."""
    raw = subprocess.check_output(["git", "show", f"{D08}:research/d08/code/{name}.csv"], cwd=HERE)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def write(name, records):
    with (HERE / name).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def materialize(folder):
    folder = folder.resolve()
    if folder.is_relative_to(HERE.parents[2]):
        raise ValueError("The cache must be outside the repository")
    folder.mkdir(parents=True, exist_ok=True)
    filenames = {prefix + str(y) + ".zip" for prefix in ("mm", "tff") for y in range(2023, 2027)}
    filenames.update(["financial_lf121626.htm", "ZQF27.CBT_1h.json", "ZQG27.CBT_1h.json",
                      "VIX.json", "iv_yahoo_VIX9D.json",
                      "te_until.json", "live_forexfactory_21days.json", "live_myfxbook_21days.json",
                      "global.json"])
    sources = [row for row in scan("market_sources") + scan("t01_sources") + scan("t14_sources") if row["file"] in filenames]
    assert sorted(r["file"] for r in sources) == sorted(filenames)
    out = []
    for row in sorted(sources, key=lambda r: r["file"]):
        name, url = row["file"], row["url"]
        parsed = urlsplit(url)
        assert parsed.scheme == "https" and parsed.hostname in ALLOWED
        path, meta = folder / name, folder / (name + ".meta")
        if not path.exists():
            resp = requests.get(url, allow_redirects=False, timeout=90,
                                headers={"User-Agent": "D08b-public-research/1.0"})
            if resp.status_code != 200:
                raise ValueError(f"{name} HTTP {resp.status_code}")
            data = dict(file=name, url=url, sha256=hashlib.sha256(resp.content).hexdigest(),
                        fetched_utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
            path.write_bytes(resp.content)
            meta.write_text(json.dumps(data))
        rec = json.loads(meta.read_text())
        assert (rec["file"], rec["url"]) == (name, url)
        assert rec["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        # A fresh Yahoo response can have different current-session metadata. Check only the closed bar below.
        if parsed.hostname != "query1.finance.yahoo.com":
            assert rec["sha256"] == row["sha256"], name
        out.append({k: rec[k] for k in ("file", "url", "fetched_utc", "sha256")})
    return out


def positions(folder):
    """Rebuild three years from the CFTC annual futures-only files and reconcile to the scan."""
    rows = {key: {} for key in SLOTS.values()}
    for prefix, field in [("tff", "Lev_Money"), ("mm", "M_Money")]:
        for year in range(2023, 2027):
            with zipfile.ZipFile(folder / f"{prefix}{year}.zip") as z:
                member, = z.namelist()
                with io.TextIOWrapper(z.open(member), encoding="latin-1") as stream:
                    for r in csv.DictReader(stream):
                        code = r["CFTC_Contract_Market_Code"].strip()
                        if code not in rows:
                            continue
                        date = dt.datetime.strptime(r["As_of_Date_In_Form_YYMMDD"].strip(), "%y%m%d").date().isoformat()
                        # D08 uses one observation per week, replacing Monday with Wednesday in release week.
                        if not ("2023-12-16" < date <= REPORT) or date == "2026-12-14":
                            continue
                        assert date not in rows[code] and r["FutOnly_or_Combined"].strip() == "FutOnly"
                        long, short, oi = (int(r[c]) for c in [f"{field}_Positions_Long_All",
                                                               f"{field}_Positions_Short_All", "Open_Interest_All"])
                        assert 0 <= min(long, short) <= max(long, short) <= oi
                        rows[code][date] = (long, short, oi)
    weekly = " ".join((folder / "financial_lf121626.htm").read_text(encoding="latin-1").split())
    assert "December 16, 2026" in weekly and "Updated December 18, 2026" in weekly
    pinned = {r["asset"]: r for r in scan("position_check")}
    output = []
    for key, code in SLOTS.items():
        hist = rows[code]
        dates = sorted(hist)
        assert dates[-1] == REPORT and (dt.date.fromisoformat(REPORT) - dt.date.fromisoformat(dates[-2])).days in range(4, 11)
        nets = [hist[d][0] - hist[d][1] for d in dates]
        long, short, oi = hist[REPORT]
        rank = 100 * (sum(x < nets[-1] for x in nets) + 0.5 * nets.count(nets[-1])) / len(nets)
        info = dict(asset=key, contract=code, category="managed money" if key in {"Brent", "WTI"} else "leveraged funds",
                    report=REPORT, released=RELEASE, long=long, short=short, oi=oi, net=nets[-1],
                    previous=dates[-2], change=nets[-1]-nets[-2], pctile=round(rank, 6), rank_n=len(nets))
        for field in ("long", "short", "oi", "net", "change", "pctile", "rank_n"):
            assert info[field] == float(pinned[key][field]), (key, field)
        assert code == pinned[key]["contract"] and RELEASE == pinned[key]["released"]
        output.append(info)
    return output


def pricing(folder):
    def read(name):
        return json.loads((folder / name).read_bytes())
    instant = dt.datetime.fromisoformat(BAR)
    close = instant + dt.timedelta(hours=1)
    marks, volumes = [], []
    for ticker in ["ZQF27.CBT", "ZQG27.CBT"]:
        r, = read(ticker + "_1h.json")["chart"]["result"]
        assert r["meta"]["symbol"] == ticker
        i = r["timestamp"].index(int(instant.timestamp()))
        q, = r["indicators"]["quote"]
        # In the refetch February reports zero final-hour volume. Use the last
        # jointly traded hour and check that the following marks are unchanged.
        assert r["timestamp"][i-1] == int(instant.timestamp()) - 3600
        assert q["volume"][i-1] > 0 and q["low"][i-1] <= q["close"][i-1] <= q["high"][i-1]
        assert round(q["close"][i-1], 4) == round(q["close"][i], 4)
        marks.append(round(q["close"][i-1], 4))
        volumes.append(q["volume"][i])
    jan, feb = marks
    step = (jan - feb) * 100 * 31 / 27
    live, = scan("t17_live")
    assert jan == float(live["jan_close"]) and feb == float(live["feb_close"])
    assert abs(step - float(live["priced_bp"])) < 1e-6 and live["meeting"] == "2027-01-27"
    # D08 t01_pricing.forecast. Separate the survey from vendor forecasts and use the scheduled time only.
    due = dt.datetime.fromisoformat("2026-12-23T13:30:00+00:00")
    te = read("te_until.json")
    assert dt.datetime.fromisoformat(te["generatedAt"]) <= close
    item, = [a for a in te["sheets"]["This Week"] if a["CountryCode"] == "US"
             and a["Event"] == "Core PCE Price Index MoM" and not a["Actual"]]
    assert dt.datetime.strptime(item["Date"] + " " + item["Time"], "%Y-%m-%d %I:%M %p").replace(tzinfo=dt.timezone.utc) == due
    for source, ident in [("forexfactory", "ff_148238"), ("myfxbook", "mfb_319261")]:
        data = read(f"live_{source}_21days.json")
        assert dt.datetime.fromisoformat(data["updated_at"]) <= close
        event, = [e for e in data["events"] if e["id"] == ident]
        assert dt.datetime.fromisoformat(event["datetime"]) == due and not event["actual"]
        assert event["consensus"] == item["Consensus"]
    tv = read("global.json")
    assert tv["fetched"] <= close.timestamp()
    event, = [e for e in tv["events"] if e["id"] == "1001653914807"]
    assert dt.datetime.fromisoformat(event["date"]) == due and event["actual"] is None
    assert float(item["Consensus"].rstrip("%")) == event["forecast"]
    es, = [a for a in scan("t14_targets") if a["sample"] == "ES · holiday"]
    assert es["pre"] == "2026-12-21"
    spotvol = {}
    for name, field in [("VIX", "iv_now"), ("VIX9D", "short_now")]:
        panel, = read("VIX.json" if name == "VIX" else "iv_yahoo_VIX9D.json")["chart"]["result"]
        assert panel["meta"]["symbol"] == "^"+name
        q, = panel["indicators"]["quote"]
        value, = [x for t, x in zip(panel["timestamp"], q["close"], strict=True)
                  if dt.datetime.fromtimestamp(t, tz=dt.timezone.utc).date().isoformat() == es["pre"]]
        spotvol[name] = round(value, 2)
        assert spotvol[name] == float(es[field])
    return [dict(joint_bar_end_utc=instant.isoformat(), ZQF27=jan, ZQG27=feb, meeting=live["meeting"],
                 last_hour_check_utc=close.isoformat(), final_hour_vol_jan=volumes[0], final_hour_vol_feb=volumes[1],
                 jan_step_bp=round(step, 6), core_pce_due_utc=due.isoformat(), core_pce_mom_consensus=item["Consensus"],
                 vol_date=es["pre"], **spotvol)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    cache = parser.parse_args().cache
    receipts = materialize(cache)
    holdings = positions(cache)
    strip = pricing(cache)
    write("context_sources.csv", receipts)
    write("positioning.csv", holdings)
    write("pricing.csv", strip)
    print(f"Reconciled {len(holdings)} CFTC positions, January Fed pricing and four calendar readings.")
