"""Extract announcement evidence from public central-bank releases via Exa.

Raw markdown snapshots are local only. policy_calendar.csv is the small
derived decision ledger for public replays. Run --list for URLs and offsets.
Each <document>.json under ROOT/official contains the field 'text' with
the unmodified Exa web_fetch_exa response, including URL and date headers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from policy import CUTOFF, START, iso_date, levels
from policy_compare import bis_panel

LEDGER = Path(__file__).with_name("policy_calendar.csv")


def build(root):
    raw = root / "raw"
    bis = bis_panel(raw / "bis_bulk")
    sources, events, hashes = {}, [], {}
    panel = {}
    for code in ["CH", "NO", "SE", "KR", "CA", "GB", "NZ", "XM"]:
        s, _ = levels(raw, bis, code)
        panel[code] = s.loc[s.diff().ne(0) & (s.index >= START)]

    def read(key):
        doc = json.loads((root / "official" / f"{key}.json").read_text())
        txt = doc["text"]
        urls = re.findall(r"^URL: (\S+)", txt, re.MULTILINE)
        assert urls and not re.search(
            r"\b(?:rbnz\.govt\.nz|investing\.com|bankofengland\.co\.uk)\b", " ".join(urls)
        )
        sources[key] = (urls, doc.get("offset", 0))
        hashes[key] = hashlib.sha256(txt.encode()).hexdigest()
        return txt

    def published(txt):
        return pd.Timestamp(re.search(r"(?m)^Published: (\d{4}-\d\d-\d\d)", txt)[1])

    def add(code, key, day, eff, kind="official_announcement", delta=None, url=None):
        urls, offset = sources[key]
        assert day <= eff and day.date() <= CUTOFF.date()
        assert url in urls if url else len(urls) == 1
        assert eff in panel[code].index or delta is not None
        events.append(
            {
                "code": code,
                "decision_date": iso_date(day),
                "effective_date": iso_date(eff),
                "quality": kind,
                "extension_bp": delta,
                "document": key,
                "url": url or urls[0],
                "offset": offset,
                "document_sha256": hashes[key],
            }
        )

    # Norges publishes an announcement column. Some early source dates
    # coincide with the BIS day, despite the modern next-business-day rule.
    text = read("no_changes")
    assert "| Announcement | Policy rate" in text
    values = pd.Series(
        {
            pd.Timestamp(d): float(v)
            for d, v in re.findall(r"\| (\d{4}-\d\d-\d\d) \| ([.\d-]+) \|", text)
        }
    ).sort_index()
    changes = values.loc[values.diff().ne(0)]
    for eff, rate in panel["NO"].items():
        hit = changes.loc[eff - pd.Timedelta(days=4) : eff]
        if len(hit) == 1 and np.isclose(rate, hit.iloc[0]):
            add("NO", "no_changes", hit.index[0], eff)

    # Riksbank English press indexes, retaining only explicit change headlines.
    for key in ["se_first", "sve_index", "se_2004", "se_2007", "se_2010"]:
        text = read(key)
        for url, body in re.findall(r"(?ms)^URL: (\S+)\n(.*?)(?=^URL: |\Z)", text):
            for d, verb, rest in re.findall(
                r"\| (\d\d/\d\d/\d{4}) \| Repo rate (raised|lowered|cut) ([^|]+)", body
            ):
                day = pd.to_datetime(d, format="%d/%m/%Y")
                assert f"/{day.year}/" in url
                hit = panel["SE"].loc[day : day + pd.Timedelta(days=8)]
                assert len(hit) == 1
                idx = hit.index[0]
                delta = panel["SE"].diff().loc[idx]
                if np.isfinite(delta):
                    assert (delta > 0) == (verb == "raised")
                amount = re.search(r"to ([\d.]+) per cent", rest)
                if amount:
                    assert np.isclose(float(amount[1]), hit.iloc[0])
                add("SE", key, day, idx, url=url)

    # The original Swiss range announcement predates the first BIS observation
    # under that instrument. A contemporaneous press release takes precedence
    # over a conflicting retrospective calendar date in the same month.
    for key in ["ch_intro", "ch_yearend"]:
        text = " ".join(read(key).split())
        day = pd.Timestamp(re.search(r"Zurich, (\d+ \w+ \d{4})", text)[1])
        bounds = re.search(r"(?:range of|percentage points to) ([\d.]+)%?\s*[-–]\s*([\d.]+)%", text)
        mid = (float(bounds[1]) + float(bounds[2])) / 2
        hit = panel["CH"].loc[day : day + pd.Timedelta(days=31)]
        assert len(hit) == 1 and np.isclose(hit.iloc[0], mid)
        add("CH", key, day, hit.index[0])
    for key in ["ch_hist3", "ch_hist4"]:
        heading = None
        for line in read(key).splitlines():
            month = re.fullmatch(r"([A-Z][a-z]+) (\d{4})\$?", line.strip())
            if month:
                heading = month.groups()
            if (
                not heading
                or "Libor" not in line
                or not re.search(
                    r"(?:lowers?|raises?|increases?|narrows?|to increase) the target range|"
                    r"introduces negative interest rates",
                    line,
                )
            ):
                continue
            label = re.search(r"^(?:On |At its quarterly assessment of )(\d+) (\w+)", line)
            if not label or label[2] != heading[0]:
                continue
            day = pd.Timestamp(f"{label[1]} {label[2]} {heading[1]}")
            hit = panel["CH"].loc[day : day + pd.Timedelta(days=1)]
            if len(hit) == 1 and not any(
                e["code"] == "CH" and e["effective_date"] == iso_date(hit.index[0]) for e in events
            ):
                add("CH", key, day, hit.index[0])

    # The BOK schedule is checked against the effective rate series. Its
    # emergency statement dates one move a day ahead of the public chart.
    for key in ["kr_start", "kr_shock"]:
        text = read(key)
        year = re.search(r"### (\d{4})년", text)[1]
        for m, d in re.findall(r"\| (\d\d)월 (\d\d)일\(", text):
            day = pd.Timestamp(f"{year}-{m}-{d}")
            if day in panel["KR"].index:
                add("KR", key, day, day, "official_meeting")
    text = read("kr_series")
    for year, block in re.findall(r"(?ms)^### (\d{4})\n(.*?)(?=^### |\Z)", text):
        for m, d in re.findall(r"([A-Z][a-z]{2})\.(\d+) \(", block):
            day = pd.Timestamp(f"{d} {m} {year}")
            if day in panel["KR"].index:
                add("KR", "kr_series", day, day, "official_meeting")
    text = read("kr_emergency")
    day = pd.Timestamp(re.search(r"등록일\s*: (\d{4}\.\d\d\.\d\d)", text)[1])
    eff = pd.Timestamp(re.search(r"effective (\w+ \d+, \d{4})", text)[1])
    add("KR", "kr_emergency", day, eff)

    text = " ".join(read("gb_emergency").split())
    d = re.search(r"a special meeting, such as the one we held on (\d+ \w+),", text)[1]
    day = pd.Timestamp(d + " " + re.search(r"London, \d+ \w+ (\d{4})\.", text)[1])
    add("GB", "gb_emergency", day, day, "official_meeting")
    text = " ".join(read("nz_historic").split())
    d = re.search(r"at its (\d+ \w+) OCR review", text)[1]
    day = pd.Timestamp(d + " " + re.search(r"Monthly Economic Indicators - \w+ (\d{4})", text)[1])
    add("NZ", "nz_historic", day, day, "treasury_review")

    text = read("cad_shock")
    day = published(text)
    assert "lowering its target for the overnight rate" in text
    add("CA", "cad_shock", day, day)
    text = read("cad_current")
    day = published(text)
    current = re.search(
        r"today (increased|decreased) its target for the overnight rate by (\d+) basis points to ([.\d]+)%",
        text,
    )
    amount = int(current[2]) * (1 if current[1] == "increased" else -1)
    assert np.isclose(
        panel["CA"].loc[: day - pd.Timedelta(days=1)].iloc[-1] + amount / 100, float(current[3])
    )
    support = read("ca_rate")
    assert "change takes effect the day after its announcement" in support
    assert f"| {day.strftime('%B %-d, %Y')} | {current[3]} |" in support
    add("CA", "cad_current", day, day + pd.Timedelta(days=1), "official_extension", amount)

    # The ECB announced two DFR adjustments on one date. The latter governs
    # the NY close. Both are retained in the source and effective ledgers.
    for key in ["ecb_shock", "ecb_gfc", "ecb_corridor"]:
        text = read(key)
        day = published(text)
        if key == "ecb_shock":
            eff = pd.Timestamp(
                re.search(r"deposit facility .*?with effect from (\d+ \w+ \d{4})", text)[1]
            )
        elif key == "ecb_gfc":
            assert re.search(r"deposit facility .*?with immediate effect", text)
            eff = day
        else:
            change = re.search(r"As of (\d+ \w+), the ECB will reduce the corridor", text)[1]
            eff = pd.Timestamp(f"{change} {day.year}")
        level = re.search(r"deposit facility .*?to (\d+\.\d+)\s*%", text)[1]
        assert np.isclose(panel["XM"].loc[eff], float(level))
        add("XM", key, day, eff)

    out = pd.DataFrame(events).sort_values(["code", "effective_date"])
    assert not out.duplicated(["code", "effective_date"]).any()
    refs = [
        {"document": key, "url": url, "offset": offset, "document_sha256": hashes[key]}
        for key, (urls, offset) in sources.items()
        for url in urls
    ]
    pd.DataFrame(refs).to_csv(root / "calendar_sources.csv", index=False)
    print(out.groupby("code").size())
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path)
    p.add_argument("--out", type=Path, default=LEDGER)
    p.add_argument("--list", action="store_true")
    a = p.parse_args()
    if a.list:
        print(pd.read_csv(a.out.with_name("policy_calendar_sources.csv")).to_csv(index=False))
    elif a.root:
        build(a.root).to_csv(a.out, index=False, float_format="%.10g")
        a.out.with_name("policy_calendar_sources.csv").write_bytes(
            (a.root / "calendar_sources.csv").read_bytes()
        )
    else:
        p.error("--root is required for extraction")
