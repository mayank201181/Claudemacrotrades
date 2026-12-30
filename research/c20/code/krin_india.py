"""Read India's contemporaneous PIB releases and keep calendar forecasts separate."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import tarfile
from io import BytesIO

import pandas as pd

PIB_REV = "62c22ee85e124c4b5b1a8e91f5fd3c54e831b9c1"
PIB_URL = f"https://codeload.github.com/apoorvsingh090/pib-notes/tar.gz/{PIB_REV}"
# Consecutive first issues by reference month, independent of the calendar's actual column.
ISSUES = {
    "in_iip": ("2023-10", """
        1985484 1995552 2005316 2013798 2017772 2020239 2024748 2032770 2044601
        2054214 2064193 2072709 2083705 2091785 2102261 2110777 2120934 2124850
        2132055 2140774 2149266 2161516 2172702 2183312 2196938 2209434 2219602
        2234512 2246871 2256241 2267531 2278961 2290419 2304222 2315957 2329475 2343772"""),
    "in_core": ("2023-11", """
        1991530 2000877 2010187 2016564 2019161 2022299 2029320 2039668 2050116
        2060311 2069570 2079051 2089066 2098037 2106953 2116207 2123185 2129910
        2138011 2146385 2158423 2169646 2181272 2192137 2207434 2216458 2230777
        2243014 2253812 2263287 2276691 2286615 2301558 2313043 2326038 2339126 2352445"""),
}


def _parse(r, series, p):
    content = " ".join(r["body"].split())
    if series == "in_core":
        if p >= pd.Period("2026-06", freq="M"):
            # Annexure II. Nine components and the total. Table 1 contains levels.
            tag = p.strftime("%b-%y")
            point = re.findall(rf"{tag} (?:\(P\) )?((?:[-\d.]+ ){{10}})", content)
            assert len(point) == 2, r["prid"]
            return float(point[-1].split()[-1])
        if "remained unchanged" in content[:150]:
            return 0.0
        m = re.search(r"(increased|declined) by ([\d.]+) per cent", content[:150])
        return float(m[2]) * (1 if m[1] == "increased" else -1)
    if r["prid"] == "2064193":
        # Statement I, YoY, last column of the starred August row.
        point = re.findall(r"Aug\* ((?:[-\d.]+ ){8})", content)
        return float(point[1].split()[-1])
    words = " ".join((r["title"], r["subtitle"], content[:450]))
    # First release with a new base leads the subtitle with manufacturing growth.
    if r["prid"] == "2267531":
        words = r["subtitle"].split("(IIP)")[-1]
    m = re.search(r"([\d.]+)\s*(?:%|per cent)", words)
    if not m:
        raise ValueError(f"No headline for PIB {r['prid']}")
    return float(m[1])


def _issues(fetch, cache=None):
    # The selected articles are much smaller than the public archive. Verify both paths.
    expected = "c764e1239494e16014826a939bf04ecaade9b5f0db2322c168194fad41e574a0"
    if cache is not None and cache.exists():
        payload = cache.read_bytes()
        if hashlib.sha256(payload).hexdigest() == expected:
            return json.loads(payload)
    # Process only the selected public releases. Never extract files to disk.
    data = fetch("pib.tar.gz", PIB_URL)
    wanted = {rid for _, ids in ISSUES.values() for rid in ids.split()}
    docs = {}
    with tarfile.open(fileobj=BytesIO(data), mode="r|gz") as f:
        for part in f:
            if "/data/pib/releases/" not in part.name or not part.name.endswith(".json.gz"):
                continue
            rid = part.name.rsplit("/", 1)[-1].split(".")[0]
            if rid in wanted:
                docs[rid] = json.loads(gzip.decompress(f.extractfile(part).read()))
                assert docs[rid]["prid"] == rid
    if set(docs) != wanted:
        raise ValueError(f"Missing PIB issues {wanted - set(docs)}")
    payload = json.dumps(docs, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("PIB release snapshot changed")
    if cache is not None:
        cache.write_bytes(payload)
    return docs


def apply_first_prints(calendar, fetch, tables):
    """Take the initial ministry release. A missing forecast remains missing."""
    documents = _issues(fetch, tables.parent / ".cache" / "krin" / "pib74.json")
    indexed = calendar.set_index(["series", "period"]).sort_index()
    audit = []
    for series, (start, ids) in ISSUES.items():
        for offset, rid in enumerate(ids.split()):
            article = documents[rid]
            p = pd.Period(start, freq="M") + offset
            key = (series, str(p))
            timestamp = pd.to_datetime(article["posted"].split(": ", 1)[1].split(" by")[0],
                                       format="%d %b %Y %I:%M%p").tz_localize("Asia/Kolkata")
            assert timestamp.strftime("%Y-%m-%d") == article["date"]
            assert 15 <= (timestamp.tz_localize(None) - p.end_time).days <= 48
            stamp = timestamp.tz_convert("UTC")
            value = _parse(article, series, p)
            prior = indexed.loc[key] if key in indexed.index else None
            old_clock = prior.time_utc if prior is not None else pd.NaT
            old_value = prior.actual if prior is not None else float("nan")
            forecast = prior.consensus if prior is not None else float("nan")
            source = prior.source.split(" • ")[0] if prior is not None else "no calendar row"
            time = stamp
            if series == "in_iip" and prior is not None:
                # Use scheduled release for market alignment. The archival repost may be later.
                assert old_clock.date() == stamp.date()
                time = old_clock
            name = "MoSPI" if series == "in_iip" else "OEA"
            label = f"PIB {rid} • {name}"
            if pd.notna(forecast):
                label += f" • {source} forecast"
            indexed.loc[key, ["time_utc", "actual", "consensus", "source"]] = [
                time, value, forecast, label]
            audit.append([series, str(p), stamp, old_clock, source, value, old_value,
                          value - old_value, pd.notna(forecast),
                          f"https://pib.gov.in/PressReleasePage.aspx?PRID={rid}"])
    columns = ["series", "period", "pib_time_utc", "calendar_time_utc", "comparison",
               "first_yoy", "calendar_actual_yoy", "first_minus_calendar_pp", "has_forecast", "url"]
    pd.DataFrame(audit, columns=columns).to_csv(
        tables / "krin_india_releases.csv", index=False, float_format="%.2f")
    return indexed.reset_index().sort_values("time_utc")[calendar.columns]
