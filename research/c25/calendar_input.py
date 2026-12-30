"""C25 public calendar and lagged carry states. No market returns are read here.

Rebuild from hashed public files with python research/c25/calendar_input.py --export.
For ordinary reproductions decorate() reads the two derived tables offline.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from html import unescape
from io import StringIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
sys.path.insert(0, str(REPO))

from countries.bis_bulk import extract
from research.c13.model import external
from research.c14.calendar_markets import BANK, CCY, banks_for
from research.c14.meetings_sources import BANK as DECISIONS, _investing

WORK = Path(os.environ.get("C25_CACHE", "/workspace/scratch/c25")).resolve() / "calendar"
DAY = pd.Timedelta(days=1)
START = pd.Timestamp("2000-01-01", tz="UTC")
STOP = pd.Timestamp("2026-12-26", tz="UTC")  # exclusive
FX = "EUR JPY GBP CHF AUD NZD CAD SEK NOK CNH KRW INR IDR THB SGD TWD MYR PHP BRL MXN ZAR".split()
DIRECT = {"EUR", "GBP", "AUD", "NZD"}
FILES = ("calendar_events.csv", "carry_states.csv")
# Coverage of *negative* flags. A positive observation always requires an actual time
# or confirmation by the end of the dated release window.
COVER = {
    2007: "US AU CA CH EA GB JP NZ CN",
    2012: "KR ID IN TH PH NO SE",
    2015: "TW SG MY MX BR ZA",
}
FROM = {k: pd.Timestamp(f"{year}-01-01", tz="UTC") for year, v in COVER.items() for k in v.split()}
OVERRIDE = {"JCI": "ID", "NG": "US", "KOSDAQ": "KR", "TOPIX": "JP"}
REGION = {
    "US": "America/New_York", "AU": "Australia/Sydney", "CA": "America/Toronto",
    "CH": "Europe/Zurich", "EA": "Europe/Berlin", "GB": "Europe/London",
    "JP": "Asia/Tokyo", "NZ": "Pacific/Auckland", "CN": "Asia/Shanghai",
    "KR": "Asia/Seoul", "ID": "Asia/Jakarta", "IN": "Asia/Kolkata",
    "TH": "Asia/Bangkok", "PH": "Asia/Manila", "NO": "Europe/Oslo",
    "SE": "Europe/Stockholm", "TW": "Asia/Taipei", "SG": "Asia/Singapore",
    "MY": "Asia/Kuala_Lumpur", "MX": "America/Mexico_City", "BR": "America/Sao_Paulo",
    "ZA": "Africa/Johannesburg",
}


def fetch(work=WORK, offline=False):
    """C14/C20 transport pattern. Use codex-inputs at its frozen commit where available."""
    work = external(work)
    work.mkdir(parents=True, exist_ok=True)

    def one(r):
        dest = work / r["name"]
        if dest.exists():
            raw = dest.read_bytes()
        elif offline:
            raise FileNotFoundError(dest)
        else:
            raw = None
            if r["name"] in {"us.csv", "nonus.csv"}:
                revision, name = r["url"].split("/Claudemacrotrades/")[1].split("/", 1)
                stored = subprocess.run(["git", "show", f"{revision}:{name}"], cwd=REPO, capture_output=True)
                if stored.returncode == 0:
                    raw = stored.stdout
            if raw is None:
                for trial in range(3):
                    try:
                        with urlopen(r["url"], timeout=90) as stream:
                            raw = stream.read()
                        break
                    except OSError:
                        if trial == 2:
                            raise
                        time.sleep(1 + trial)
        if sha256(raw).hexdigest() != r["sha256"]:
            if r["name"] == "rates.zip":
                # The BIS overwrites its bulk file. Require exact equality of
                # the derived states before allowing any newer BIS snapshot.
                print("BIS bulk changed. Comparing derived states to publication.")
            else:
                raise ValueError(f"Source changed: {dest.name}")
        if not dest.exists():
            dest.write_bytes(raw)

    with (OUT / "calendar_sources.csv").open() as f, ThreadPoolExecutor(3) as pool:
        list(pool.map(one, csv.DictReader(f)))


def issuers(market):
    region = {OVERRIDE[market]} if market in OVERRIDE else banks_for({"instrument": market})
    if len(region) != 1 or not region <= FROM.keys():
        raise KeyError(f"C25 issuer missing for {market}")
    return region | {"US"}


def _step(value):
    if pd.isna(value):
        return "unknown"
    return "hike" if value > 0 else "cut" if value < 0 else "hold"


def _rate(x):
    return float(str(x).strip().lstrip("<>").rstrip("%")) if pd.notna(x) and x != "" else np.nan


class Archive:
    """First source wins on the same issuer, local date and series. No average clocks."""
    def __init__(self):
        self.rows = {}
        self.taiwan = {}

    def add(self, country, stamp, series, source, *, off=False, action="", bounded=False):
        t = pd.Timestamp(stamp)
        if t.tzinfo is None:
            raise ValueError("Missing event UTC offset")
        t = t.tz_convert("UTC")
        if not START <= t < STOP:
            return
        local = t.tz_convert(REGION[country])
        key = country, str(local.date()), series
        if key in self.rows:
            return
        earliest = local.normalize().tz_convert("UTC") if bounded else t
        label = f"{country} {series}"
        status = "off-cycle " + action if off else action
        is_action = bool(off or action not in {"", "hold", "unknown"})
        self.rows[key] = {
            "earliest_utc": earliest.isoformat(), "public_by_utc": t.isoformat(),
            "issuer": country, "event": label, "scheduled": int(not off),
            "action": int(is_action) if is_action or action != "unknown" else "",
            "action_name": f"{label} {status.strip()}" if is_action else "", "source": source,
        }

    def frame(self):
        return pd.DataFrame(self.rows.values()).sort_values(["public_by_utc", "issuer", "event"])


C03_SERIES = {
    "AU_CPI_M": "CPI", "AU_CPI_Q": "CPI", "AU_EMP": "employment",
    "CA_CPI": "CPI", "CA_EMP": "employment", "CN_CPI": "CPI", "CN_PMI": "PMI",
    "EA_HICP": "CPI", "GB_CPI": "CPI", "GB_UNEMP": "employment", "ID_CPI": "CPI",
    "IN_CPI": "CPI", "JP_CPI": "CPI", "JP_TOKYO_CPI": "Tokyo CPI", "KR_CPI": "CPI",
    "KR_EXPORTS": "exports", "NZ_CPI": "CPI", "NZ_UNEMP": "employment", "PH_CPI": "CPI",
    "TH_CPI": "CPI", "TW_EXPORTS": "exports", "US_CORE_PCE": "core PCE", "US_CPI": "CPI",
    "US_ISM": "ISM manufacturing", "US_NFP": "payrolls", "US_RETAIL": "retail",
}
IRD = dict(fed="US", rba="AU", ecb="EA", boe="GB", boj="JP", boc="CA", rbnz="NZ",
           snb="CH", norges="NO", riksbank="SE")


def issued(work, out):
    """C14 meeting sources. Never select the date by looking at subsequent effective rates."""
    c03 = pd.read_csv(work / "c03.csv", usecols=[
        "event", "release_utc", "release_local_date", "unscheduled", "actual", "clock_basis"])
    c12 = pd.read_csv(work / "c12.csv", usecols=[
        "event", "date", "kind", "release_utc", "clock_note"])
    ird = pd.read_csv(work / "irdnew.csv")
    announced = {}
    for i, row in ird.iterrows():
        c, t = IRD[row.bank], pd.Timestamp(row.time_utc)
        date = str(t.tz_convert(REGION[c]).date())
        # IRD has gaps in the early Nordic history. C14's replication fills these below.
        if c in {"SE", "NO"} and date < "2012":
            continue
        announced[c, date] = (_step(row.change_bp), f"irdnew.csv#{i+2}")
    # The contemporaneously announced level, relative to the previous announcement in
    # the same series. Exclude known changes of the policy instrument.
    previous = {}
    for row in c03.sort_values("release_utc").itertuples():
        event = row.event
        c, date = event[:2], row.release_local_date
        source = f"c03.csv#{row.Index+2}"
        bounds = "proxy" in row.clock_basis or "upper_bound" in row.clock_basis
        if event in C03_SERIES:
            out.add(c, row.release_utc, C03_SERIES[event], source, bounded=bounds)
        if event not in DECISIONS:
            continue
        now = pd.Timestamp(row.release_utc)
        old_t, old_value = previous.get(c, (now, np.nan))
        step = _step(row.actual - old_value) if now - old_t <= 120 * DAY else "unknown"
        previous[c] = now, row.actual
        if (c, date) in announced:
            step, ref = announced[c, date]
            source += "+" + ref
        if (event, date) in {("PH_BSP", "2016-06-23"), ("ID_BI", "2016-08-19")}:
            step = "unknown"
        out.add(c, now, BANK[c], source, off=bool(row.unscheduled), action=step, bounded=bounds)

    # C12 before C03 provides the announcement calendar only. Ignore all prices,
    # reaction columns and decisions reconstructed using later effective rates.
    for row in c12[c12.kind.eq("decision")].itertuples():
        c = row.event[:2]
        step, ref = announced.get((c, row.date), ("unknown", ""))
        source = f"c12.csv#{row.Index+2}" + ("+" + ref if ref else "")
        if "proxy" in row.clock_note or "assumption" in row.clock_note:
            # Without a reliable publication clock, require a whole local day.
            end = pd.Timestamp(row.date, tz=REGION[c]) + DAY - pd.Timedelta(seconds=1)
            out.add(c, end, BANK[c], source, action=step, bounded=True)
        else:
            out.add(c, row.release_utc, BANK[c], source, action=step)

    for c, bank in [("NO", "norges"), ("SE", "riks")]:
        source = f"fx1-policy-meetings-{bank}.csv"
        for row in pd.read_csv(work / source).itertuples():
            if pd.isna(row.date_announcement):
                continue
            out.add(c, row.date_announcement, BANK[c], f"{source}#{row.Index+2}",
                    off=not bool(row.is_scheduled), action=_step(row.rate_change))
    # IRD fills current G10 decisions beyond the C03/C12 archive cut.
    for row in ird[ird.date.ge("2026-12-16")].itertuples():
        c = IRD[row.bank]
        out.add(c, row.time_utc, BANK[c], f"irdnew.csv#{row.Index+2}", action=_step(row.change_bp))


# The inclusion list is fixed by series, not the vendor's changing 'impact' scores.
FF = {
    "CPI m/m": "CPI", "CPI y/y": "CPI", "CPI q/q": "CPI", "CPI Flash Estimate y/y": "CPI",
    "National Core CPI y/y": "CPI", "Tokyo Core CPI y/y": "Tokyo CPI",
    "Non-Farm Employment Change": "payrolls", "Employment Change": "employment",
    "Employment Change q/q": "employment", "Unemployment Rate": "employment",
    "GDP q/q": "GDP", "Prelim GDP q/q": "GDP", "GDP m/m": "GDP", "Advance GDP q/q": "GDP",
    "Prelim Flash GDP q/q": "GDP", "GDP q/y": "GDP",
    "Retail Sales m/m": "retail", "Retail Sales y/y": "retail", "Retail Sales q/q": "retail",
    "Core PCE Price Index m/m": "core PCE", "ISM Manufacturing PMI": "ISM manufacturing",
    "ISM Services PMI": "ISM services", "Manufacturing PMI": "PMI",
    "Crude Oil Inventories": "EIA crude", "Natural Gas Storage": "EIA gas",
}
FF_POLICY = {"Federal Funds Rate", "Official Cash Rate", "Main Refinancing Rate", "Cash Rate",
             "Libor Rate", "SNB Policy Rate", "Official Bank Rate", "Overnight Rate",
             "Overnight Call Rate", "BOJ Policy Rate", "1-y Loan Prime Rate"}


def ff_releases(work, out):
    names = ["utc", "fx", "impact", "title", "actual", "consensus", "prior"]
    base = pd.read_csv(work / "ff.csv", names=names, header=None, dtype=str)
    base["source"] = "ff.csv#" + (1 + base.index).astype(str)
    parts = [base]
    for name in ("ff_16dec.json", "forexfactory_21days.json"):
        more = pd.DataFrame(json.loads((work / name).read_text())["events"])
        more["source"] = name + "#" + more.id
        parts.append(more.rename(columns={"country": "fx", "datetime": "utc", "previous": "prior"}))
    ff = pd.concat(parts, ignore_index=True)
    ff = ff[ff.title.isin(set(FF) | FF_POLICY) & ff.actual.fillna("").ne("")]
    for row in ff.itertuples():
        c = CCY[row.fx]
        if row.title in FF_POLICY:
            # The C03 archive flags unscheduled announcements independently. Older
            # joint cuts are rate decisions with no published poll in the FF tape.
            off = (pd.isna(row.consensus) or row.consensus == "") and c != "CN"
            kind = "LPR" if c == "CN" else BANK[c]
            out.add(c, row.utc, kind, row.source, off=off, action=_step(_rate(row.actual) - _rate(row.prior)))
        elif row.title == "Manufacturing PMI" and c != "CN":
            continue
        elif c == "US" and row.title in {"Prelim GDP q/q", "Unemployment Rate"}:
            continue
        else:
            out.add(c, row.utc, FF[row.title], row.source)


def tv_releases(work, out):
    """C19/C20 pins on codex-inputs. Require a timed record with a realized print."""
    titles = {
        "Core PCE Price Index MoM": "core PCE", "Retail Sales MoM": "retail",
        "Retail Sales YoY": "retail", "EIA Crude Oil Stocks Change": "EIA crude",
        "EIA Natural Gas Stocks Change": "EIA gas", "Inflation Rate YoY": "CPI",
        "Inflation Rate YoY Flash": "CPI", "Non Farm Payrolls": "payrolls",
        "ISM Manufacturing PMI": "ISM manufacturing", "ISM Services PMI": "ISM services",
        "Tokyo Core CPI YoY": "Tokyo CPI", "Unemployment Rate": "employment",
        "Monthly GDP MoM": "GDP", "GDP MoM": "GDP", "GDP Growth Rate QoQ": "GDP",
    }
    for source in ("us.csv", "nonus.csv"):
        frame = pd.read_csv(work / source, dtype={"id": str})
        if source == "us.csv":
            frame["country"] = "US"
        for row in frame[frame.actual.notna() & frame.date.ge("2026-12")].itertuples():
            c = "EA" if row.country == "EU" else row.country
            if row.title not in titles or c not in FROM:
                continue
            if c in {"IN", "KR", "TH"} and titles[row.title] != "CPI":
                continue
            out.add(c, row.date, titles[row.title], f"{source}#{row.id}")


def regional(work, out):
    """Historical UTC+8 Investing files, then dated FXStreet captures for H2 2026."""
    # C14 rejects first-of-month imputed records in the MYR/TWD archive.
    decisions = _investing(work)
    for y in range(2014, 2027):
        name = f"calendar-{y}.csv"
        with (work / name).open(encoding="utf-8-sig") as f:
            for n, row in enumerate(csv.DictReader(f), 2):
                if (not row["Actual"] or row["Date"] >= "2026-07" or
                        row["Cur."] not in {"MXN", "BRL", "ZAR", "TWD", "MYR", "SGD", "SEK", "NOK"}):
                    continue
                if row["Date"].endswith("-01") and row["Time"] == "17:00":
                    continue  # untimed month-only backfills
                c = CCY[row["Cur."]]
                event, source = row["Event"], f"{name}#{n}"
                if event.startswith("CPI (YoY)"):
                    out.add(c, row["Date"] + "T" + row["Time"] + "+08:00", "CPI", source)
                elif event.startswith("Interest Rate") and c in {"TW", "MY", "MX", "BR", "ZA"}:
                    if c in {"TW", "MY"}:
                        pick = decisions.get((f"{c}_{BANK[c]}", row["Date"]))
                        if not pick:
                            continue
                        change, _, stamp = pick
                        if c == "TW":
                            out.taiwan[row["Date"]] = _rate(row["Actual"])
                    else:
                        stamp = row["Date"] + "T" + row["Time"] + "+08:00"
                        change = _rate(row["Actual"]) - _rate(row["Previous"])
                    off = c == "MX" and not row["Forecast"]
                    out.add(c, stamp, BANK[c], source, off=off, action=_step(change))
    with (OUT / "calendar_sources.csv").open() as f:
        snapshots = sorted(work / x["name"] for x in csv.DictReader(f) if x["name"].startswith("fxs-"))
    for path in snapshots:
        for r in json.loads(path.read_text()):
            c, t, event = r["country"], r["date_utc"], r["name"]
            if (not r["actual"] or t < "2026-07" or c not in {
                    "MX", "BR", "ZA", "TW", "MY", "SG", "SE", "NO", "TH", "PH", "ID", "KR", "IN"}):
                continue
            source = path.name + "#" + r["id"]
            if event in {"Consumer Price Index (YoY)", "12-Month Inflation", "IPCA Inflation"}:
                out.add(c, t, "CPI", source)
            elif "interest rate decision" in event.lower() or event == "Bank Indonesia Rate":
                if c == "TW":
                    out.taiwan.setdefault(t[:10], _rate(r["actual"]))
                out.add(c, t, BANK[c], source, action=_step(_rate(r["actual"]) - _rate(r["previous"])))


def mas(work, out):
    """MAS public table. The local day is known, the minute is not."""
    html = (work / "mas.html").read_text()
    for i, row in enumerate(re.findall(r"<tr\b.*?</tr>", html, re.S | re.I), 1):
        cells = [" ".join(unescape(re.sub("<[^>]*>", " ", v)).split())
                 for v in re.findall(r"<td\b.*?</td>", row, re.S | re.I)]
        if len(cells) != 4 or not re.match(r"\d+ [A-Za-z]+ 20\d\d", cells[0]):
            continue
        found = re.match(r"\d+ [A-Za-z]+ 20\d\d", cells[0])[0]
        changes = "/".join(k for k, val in zip(["slope", "width", "centre"], cells[1:]) if val != "-")
        stamp = pd.to_datetime(found, format="%d %b %Y").tz_localize(REGION["SG"])
        out.add("SG", stamp + DAY - pd.Timedelta(seconds=1), "MAS", f"mas.html#tr{i}",
                action=changes or "hold", off="*" in cells[0], bounded=True)


def _asof(rates, days, max_age):
    """The day's fixing must already be public on a strictly earlier UTC date."""
    panel = rates.dropna().sort_index()
    if panel.index.has_duplicates or not panel.index.is_monotonic_increasing:
        raise ValueError("Unordered rate series")
    return panel.reindex(days - DAY, method="ffill",
                         tolerance=(max_age - 1) * DAY).to_numpy(float)


def carry_states(work, taiwan):
    """Compress directions, never publish a rate or an FX level."""
    areas = {c: ("XM" if c == "EUR" else CCY[c]) for c in FX if c not in {"SGD", "TWD"}}
    key = ("D.US+" + "+".join(sorted(areas.values())), "1999")
    raw = extract((work / "rates.zip").read_bytes(), [key])[key]
    panel = pd.read_csv(StringIO(raw.decode()), parse_dates=["TIME_PERIOD"])
    if not panel.UNIT_MULT.astype(str).eq("0").all():
        raise ValueError("Unexpected policy-rate units")
    panel = panel.pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE")
    panel = panel.loc[:"2026-12-21"]  # final BIS observation available on the study date
    days = pd.date_range(START.tz_localize(None), STOP.tz_localize(None), inclusive="left")
    usd = _asof(panel.US, days, 14)
    rates = {c: _asof(panel[area], days, 14) for c, area in areas.items()}
    # MAS does not target a policy rate. Use publication date, not transaction date.
    sg = pd.read_csv(work / "sora.csv", parse_dates=["publication_date", "value_date"])
    if not (sg.publication_date > sg.value_date).all():
        raise ValueError("Unexpected SORA publication lag")
    rates["SGD"] = _asof(sg.set_index("publication_date").sora_pct, days, 14)
    # Quarterly snapshots become usable after the quarter, never at its start.
    tw = pd.read_csv(work / "taiwan.csv", usecols=[0, 1])
    tw.columns = ["q", "discount"]
    qend = tw.set_index(pd.PeriodIndex(tw.q, freq="Q").to_timestamp("Q")).discount
    dated = pd.Series(taiwan).rename(index=pd.Timestamp).sort_index()
    overlap = dated.loc["2014":"2026-06"].copy()
    overlap.index = overlap.index.to_period("Q").to_timestamp("Q")
    if not overlap.index.is_unique or not np.allclose(overlap, qend.reindex(overlap.index)):
        raise ValueError("CBC decisions disagree with quarterly cross-check")
    rates["TWD"] = _asof(pd.concat([qend.loc[:"2013"], dated]), days, 125)
    frames = []
    for c in FX:
        direction = np.sign(rates[c] - usd) * (1 if c in DIRECT else -1)
        # Store every transition including expiry into unknown, so a stale
        # direction cannot survive a publication gap.
        s = pd.Series(direction, index=days, dtype="Int8")
        change = s.fillna(9).ne(s.fillna(9).shift(fill_value=10))
        frames.append(pd.DataFrame({"market": c, "asof_utc": days[change], "carry": s[change].array}))
    return pd.concat(frames, ignore_index=True)


def build(work=WORK, export=False):
    work = external(work)
    data = Archive()
    issued(work, data)
    ff_releases(work, data)
    tv_releases(work, data)
    regional(work, data)
    mas(work, data)
    events, states = data.frame(), carry_states(work, data.taiwan)
    events.to_csv(work / FILES[0], index=False)
    states.to_csv(work / FILES[1], index=False)
    for file in FILES:
        if (OUT / file).exists() and (OUT / file).read_bytes() != (work / file).read_bytes():
            raise ValueError(f"Calendar reconstruction differs from publication: {file}")
    if export:
        for file in FILES:
            shutil.copyfile(work / file, OUT / file)


def _calendar_frames(folder):
    events = pd.read_csv(folder / FILES[0], keep_default_na=False)
    for field in ["earliest_utc", "public_by_utc"]:
        events[field] = pd.to_datetime(events[field], utc=True, format="mixed")
    if (events.public_by_utc < events.earliest_utc).any() or (events.public_by_utc >= STOP).any():
        raise ValueError("Invalid public-event time interval")
    events["action"] = pd.to_numeric(events.action, errors="coerce")
    state = pd.read_csv(folder / FILES[1])
    state["asof_utc"] = pd.to_datetime(state.asof_utc, utc=True)
    return events, state


def _attach(market, timestamps, events, state):
    regions = issuers(market)
    t = pd.DatetimeIndex(timestamps)
    if len(t) == 0 or t.hasnans or t.has_duplicates or not t.is_monotonic_increasing:
        raise ValueError(f"Invalid closing times for {market}")
    previous = t.to_series().shift().array
    gap_ok = (t < STOP) & ((t - previous) <= 7 * DAY)
    coverage = max(FROM[r] for r in regions)
    scheduled = np.where(gap_ok & (previous >= coverage), 0.0, np.nan)
    action_ok = gap_ok & (previous >= max(coverage, pd.Timestamp("2008-01-01", tz="UTC")))
    if "CN" in regions:
        action_ok &= previous >= pd.Timestamp("2019-09-20", tz="UTC")
    if "SG" in regions:
        action_ok &= t < pd.Timestamp("2026-01-01", tz="UTC")
    action = np.where(action_ok, 0.0, np.nan)
    labels, acts = {}, {}
    panel = events.loc[events.issuer.isin(regions)]
    if market not in {"BRENT", "WTI"}:
        panel = panel[panel.event.ne("US EIA crude")]
    if market != "NG":
        panel = panel[panel.event.ne("US EIA gas")]
    # side=left assigns an announcement at the close to that session only.
    # A date-only release can count for the UTC day only after its upper
    # bound. Do not carry it onto tomorrow's local cash session by default.
    positions = t.searchsorted(panel.public_by_utc, side="left")
    valid = (positions > 0) & (positions < len(t))
    for i, e in zip(positions[valid], panel.loc[valid].itertuples()):
        if not gap_ok[i]:
            continue
        uncertain = (e.earliest_utc <= t[i-1] and t[i-1].date() >= e.public_by_utc.date())
        if uncertain:
            if e.scheduled:
                scheduled[i] = np.nan
            if e.action != 0:
                action[i] = np.nan
            continue
        if e.scheduled:
            labels.setdefault(i, []).append(e.event)
        if pd.isna(e.action):
            action[i] = np.nan
        elif e.action:
            acts.setdefault(i, []).append(e.action_name)
    # A proved positive overrides an unknown flag for any concurrent issuer.
    scheduled[list(labels)] = 1.0
    action[list(acts)] = 1.0
    carry = np.full(len(t), np.nan)
    if market in FX:
        s = state[state.market.eq(market)].set_index("asof_utc").carry
        carry = s.reindex(previous, method="ffill").to_numpy(float)
        carry[~gap_ok] = np.nan
    return pd.DataFrame({
        "scheduled": scheduled,
        "event_name": [" | ".join(labels.get(j, [])) for j in range(len(t))],
        "action": action,
        "action_name": [" | ".join(acts.get(j, [])) for j in range(len(t))],
        "carry": carry,
    })


def decorate(bars, folder=None):
    """Return calendar flags aligned by position, including duplicate index labels."""
    if folder is None:
        folder = OUT if all((OUT / p).is_file() for p in FILES) else WORK
    events, state = _calendar_frames(Path(folder))
    clock = pd.to_datetime(bars["close_utc"], utc=True, format="mixed")
    chunks = []
    for market, indices in bars.groupby("market", sort=False).indices.items():
        order = indices[clock.iloc[indices].argsort()]
        block = _attach(market, clock.iloc[order], events, state)
        block.index = order
        chunks.append(block)
    result = pd.concat(chunks).sort_index()
    if not result.index.equals(pd.RangeIndex(len(bars))):
        raise ValueError("Calendar lost bars")
    result.index = bars.index
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-only", action="store_true", help="Retrieve and hash inputs without computing labels")
    parser.add_argument("--offline", action="store_true", help="Require cached raw files")
    parser.add_argument("--export", action="store_true", help="Write labels and directions to research/c25")
    args = parser.parse_args()
    fetch(offline=args.offline)
    if not args.fetch_only:
        build(export=args.export)
