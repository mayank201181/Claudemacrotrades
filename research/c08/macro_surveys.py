"""Extract monthly official PMI observations, announcement calendars and receipts."""

from __future__ import annotations

from hashlib import sha256
import html
import json
import re
import subprocess

import pandas as pd
import requests

from macro_fetch import BELL, CACHE, CUT, EABCN, NBER, NBER_HISTORY, ROOT

DOCS = ROOT / "macro_documents.csv"


def index_docs():
    """Build the URL register from public pages returned as text by Exa."""
    rows = []
    files = [*CACHE.glob("nbs????-??.txt"), *CACHE.glob("us??????.md"),
             CACHE / "nber.md", CACHE / "eabcn.md", CACHE / "nc.md", CACHE / "tw.csv",
             CACHE / "alfred.txt", *CACHE.glob("hk????Q?.txt"), *CACHE.glob("th??????.txt"),
             CACHE / "cn2012c.md", *(CACHE / f"cn{year}.md"
                                       for year in range(2013, CUT.year+1))]
    files.extend(CACHE / name for name in (
        "malay21960.txt", "malay44799.txt", "malay139179.txt"))
    for f in CACHE.glob("dosm*txt"):
        if dosm_value(" ".join(f.read_text().replace("|", " ").split())):
            files.append(f)
    from macro_pmi import additional_sources
    files.extend(additional_sources(CACHE))
    for f in sorted(files):
        raw = f.read_text()
        url = re.search(r"(?m)^URL: (\S+)", raw)[1]
        stamp = re.search(r"(?m)^Published: (\d{4}-\d{2}-\d{2})", raw)
        rows.append(dict(file=f.name, published=stamp[1] if stamp else "",
                         source=url, sha256=sha256(f.read_bytes()).hexdigest()))
    pd.DataFrame(rows).to_csv(DOCS, index=False)


def capture(row):
    """Read the archived excerpt or the cited public document on a fresh host."""
    path = CACHE / row.file
    if path.exists():
        if sha256(path.read_bytes()).hexdigest() != row.sha256:
            raise ValueError("Capture hash changed for " + row.file)
        text = path.read_text()
        assert row.source in text
    else:
        r = requests.get(row.source, timeout=45)
        r.raise_for_status()
        if r.content.startswith(b"%PDF"):
            text = subprocess.check_output(["pdftotext", "-layout", "-", "-"],
                                           input=r.content).decode("utf-8")
        else:
            text = r.content.decode("utf-8-sig")
            text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return " ".join(text.replace("|", " ").split())


def nbs(docs, panel):
    """Manufacturing headline and new orders, same source, same dated issue."""
    rows = []
    for row in docs[docs.file.str.startswith("nbs")].itertuples():
        ref = pd.Period(row.file[3:10], freq="M")
        t = capture(row)
        date = pd.Timestamp(row.published)
        if "/english/" in row.source:
            # The posting path sometimes postdates the printed dateline.
            stamp = pd.to_datetime(re.search(r"/t(\d{8})(?:_|%5F)", row.source)[1], format="%Y%m%d")
            date = max(date, stamp)
            head = re.search(
                r"(?:PMI\)?|index) [^.!?]{0,80}?\b(\d{2}(?:\.\d+)?)\s*(?:%|percent)",
                t[:1150], re.I)
            orders = re.search(
                r"new orders? index (?:was|stood at|came in at|registered|recorded|is|went up to) "
                r"(\d{2}(?:\.\d+)?)(?:%| percent)", t, re.I)
        else:
            head = re.search(r"采购经理指数（\s?PMI）为\s?([0-9.]+)%", t)
            orders = re.search(r"新订单指数为?\s?([0-9.]+)%", t)
        date = max(date, ref.end_time.normalize())
        if not head or not orders:
            raise ValueError("Check PMI table " + row.source)
        rows.append((ref, float(head[1]), float(orders[1]), date, row.source, "NBS issue"))
        # A missing original article need not be reconstructed. A later
        # *observed* publication may quote the earlier figure. Its date binds.
        if ref == pd.Period("2012-03"):
            m = re.search(r"2012年 2月 PMI \S+ (\d+\.\d+) 生产 \S+ \S+ 新订单 \S+ (\d+\.\d+)", t)
            rows.append((ref-1, float(m[1]), float(m[2]), date, row.source, "NBS recap"))
        if ref in (pd.Period("2012-06"), pd.Period("2012-08")):
            m = re.search(rf"2012\s?年 {ref.month-1}月 (\d+\.\d+) \S+ (\d+\.\d+)", t)
            rows.append((ref-1, float(m[1]), float(m[2]), date, row.source, "NBS recap"))
    x = pd.DataFrame(rows, columns=["ref", "pmi", "orders", "av", "url", "clock"])
    x = x.sort_values("ref").set_index("ref")
    assert x.index.equals(pd.period_range(x.index[0], x.index[-1], freq="M"))
    assert (x.av <= (x.index+3).start_time).all() and x.av.is_monotonic_increasing
    for col, kind in [("orders", "ORDERS"), ("pmi", "PMI")]:
        out = panel(kind, "CHN", x[col], x.av, x.url, x.clock, "first")
        if kind == "ORDERS":
            out.to_csv(CACHE.parent / "china_orders.csv", index=False)
        else:
            return out


def ism(docs, panel):
    """A historical ISM mirror, then original release archives only."""
    def get(key):
        z = json.loads((CACHE / f"pmi-{key}.json").read_text())
        assert z["provenance"] in {"hand-curated", "third-party-mirror", "wayback-archive"}
        x = pd.DataFrame(z["observations"])
        return x.set_index(pd.PeriodIndex(x.date, freq="M")).sort_index()

    archive = get("wayback")
    hand = get("curated")
    old = get("historical")
    sub = get("subindices-wayback")
    assert archive.value.equals(sub.composite)
    ix = archive.index.intersection(hand.index)
    assert archive.value[ix].equals(hand.value[ix])
    source = archive.combine_first(hand)
    source = source.loc[source.index > old.index[-1]]
    stamps = pd.to_datetime(source.sourceUrl.str.extract(r"/web/(\d{8})")[0], format="%Y%m%d")
    for row in docs.loc[docs.file.str.match(r"us\d{6}\.md")].itertuples():
        p = pd.Period(row.file[2:8], freq="M")
        t = capture(row)
        value = float(re.search(r"PMI® at (\d+(?:\.\d+)?)%", t)[1])
        if p in source.index:
            assert source.at[p, "value"] == value and source.at[p, "sourceUrl"] == row.source
        source.loc[p, ["value", "sourceUrl"]] = [value, row.source]
        stamps.loc[p] = pd.Timestamp(row.published)
    assert source.index.equals(pd.period_range(old.index[-1]+1, source.index[-1], freq="M"))
    assert stamps.notna().all() and (stamps > source.index.end_time).all()
    # A later archived copy of a previous release cannot be used early.
    av = stamps.cummax()
    return pd.concat([
        panel("PMI", "USA", old.value, (old.index+2).start_time,
              BELL + "pmi-historical.json", "ISM historical mirror +1m", "revised"),
        panel("PMI", "USA", source.value, av, source.sourceUrl,
              "ISM release or capture", "first")
    ], ignore_index=True)



def hongkong(docs, panel):
    """Provisional manufacturing YoY. A recap enters on its own publication date."""
    d = {}
    for row in docs[docs.file.str.startswith("hk")].sort_values("file").itertuples():
        stamp = pd.to_datetime(
            "".join(re.search(r"general/(\d{6})/(\d{2})/", row.source).groups()),
            format="%Y%m%d")
        ref = stamp.to_period("Q") - 1
        assert ref == pd.Period(row.file[2:8])
        t = capture(row).lower()
        m = re.search(
            r"index of industrial production for (?:the manufacturing sector|manufacturing "
            r"industries) as a whole (decreased|increased)(?: slightly)? by ([0-9.]+)% "
            r"in the (\w+) quarter of (\d{4})", t)
        assert m and m[3] == ["first", "second", "third", "fourth"][ref.quarter-1]
        assert int(m[4]) == ref.year
        d[ref] = ((1 if m[1] == "increased" else -1)*float(m[2]), stamp,
                  row.source, "C&SD release")
        if ref-1 in d:
            continue
        tail = t[m.end():m.end()+170]
        prev = re.search(r"(?:(\d+\.\d+)% year-on-year (increase|decrease)|year-on-year "
                         r"(increase|decrease) of (\d+\.\d+)%) in the (\w+) quarter of (\d{4})",
                         tail)
        if prev:
            assert prev[5] == ["first", "second", "third", "fourth"][(ref-1).quarter-1]
            assert int(prev[6]) == (ref-1).year
            sign = 1 if (prev[2] or prev[3]) == "increase" else -1
            d[ref-1] = (sign * float(prev[1] or prev[4]), stamp, row.source, "C&SD recap")
    a = pd.DataFrame.from_dict(d, orient="index").sort_index()
    return panel("IP", "HKG", a[0], a[1], a[2], a[3], "first", "Q")


def thailand(docs, panel):
    """OIE tables. No inferred day of publication can pass a real-time check."""
    d = {}
    for row in docs[docs.file.str.match(r"th\d{6}\.txt")].sort_values("file").itertuples():
        p = pd.Period(row.file[2:8], freq="M")
        t = capture(row)
        if p.year == 2016:
            m = re.search(r"Production Index \(MPI\) in (\w+ 2016) ([^\d]+)([\d.]+)%", t, re.I)
            assert m and p == pd.Period(m[1], freq="M")
            sign = -1 if re.search(r"contracted|decreased", m[2]) else 1
            assert sign < 0 or re.search(r"expan|positive|increasing|grew", m[2])
            d[p] = (sign * float(m[3]), p, row.source)
            continue
        if "/news_oiepr/" in row.source:
            m = re.search(r"2569 อยู่ที่ระดับ [0-9.]+ (ขยาย|หด)ตัวร้อยละ ([0-9.]+)", t)
            assert m and p.strftime("%B%Y") in row.source
            d[p] = (float(m[2]) * (1 if m[1] == "ขยาย" else -1), p, row.source)
            continue
        m = re.search(r"YoY (.*?) MPI\*? ([-. 0-9]+)", t)
        assert m, row.source
        names, numbers = m[1].split(), m[2].split()
        assert len(names) == len(numbers)
        # Year columns may be interleaved, trailing, or forecasts.
        pairs = [(key, float(value)) for key, value in zip(names, numbers)
                 if not key.startswith("Year")]
        for i, (abbr, value) in enumerate(pairs):
            ref = p - (len(pairs) - i - 1)
            assert ref.strftime("%b") == abbr[:3], row.source
            d.setdefault(ref, (value, p, row.source))
    z = pd.DataFrame.from_dict(d, orient="index").sort_index()
    return panel("IP", "THA", z[0], (z[1]+3).dt.start_time, z[2],
                 "OIE report +2m", "lagged")


def dosm_value(t):
    """Index of Industrial Production. Several mid-pandemic leads were MoM."""
    if "Overview" not in t:
        return
    head = t.split("Overview")[-1].lstrip(" #")
    stamp = pd.Timestamp(re.search(r"Latest Release\s*:\s*(\d{1,2} \w+ \d{4})", t)[1])
    ref = stamp.to_period("M") - 2
    if ref.strftime("%B %Y") not in t or ref < pd.Period("2014-11"):
        return
    table = re.search(r"Year.?on.?Year IPI (?:-?[0-9.]+ ){3}(-?[0-9.]+)", head, re.I)
    if table:
        return ref, float(table[1]), stamp
    if ref in (pd.Period("2020-05"), pd.Period("2020-06")):
        head = head.split("year-on-year basis,")[1]
    if head.startswith("Manufacturing Sector production"):
        head = head.split("The Industrial Production Index (IPI) recorded", 1)[1]
    m = re.search(r"(-?[0-9.]+) *(?:per\s*cent|%)", head, re.I)
    if m is None or m.start() > 145:
        return
    verb = head[:m.start()]
    decline = re.search(r"decreased|slumped|contracted|deteriorated|shrank|fell|dipped|slipped|tumbled|declined", verb)
    assert decline or re.search(r"positive|grew|increased|rebounded|improved|growth|rose|expanded|moderated|soared|surged|strengthen|expansion| up |climbed|rises|resilient", verb), (ref, verb)
    return ref, (-1 if decline else 1) * float(m[1]), stamp


def malaysia(docs, panel):
    data = {}
    for row in docs[docs.file.str.startswith("dosm")].itertuples():
        t = capture(row)
        result = dosm_value(t)
        if result:
            ref, value, stamp = result
            assert ref not in data
            data[ref] = value, stamp, row.source, "DOSM release"
            if ref == pd.Period("2024-01"):
                prior = re.search(r"slight drop of ([0-9.]+) per cent in December 2023", t)
                data[ref-1] = -float(prior[1]), stamp, row.source, "DOSM recap"
            if ref == pd.Period("2024-08"):
                prior = re.search(r"increase of ([0-9.]+) per cent in the preceding month", t)
                data[ref-1] = float(prior[1]), stamp, row.source, "DOSM recap"
    for row in docs[docs.file.str.startswith("malay")].itertuples():
        stamp = pd.Timestamp(row.published)
        ref = stamp.to_period("M") - 2
        t = capture(row)
        m = re.search(r"Industrial Production Index \(IPI\) (?:increased|grew by|accelerated) "
                      r"([0-9.]+) per cent", t, re.I)
        assert ref.strftime("%B %Y") in t and ref not in data
        data[ref] = float(m[1]), stamp, row.source, "DOSM via Malay Mail"
    z = pd.DataFrame.from_dict(data, orient="index").sort_index()
    assert z.index.equals(pd.period_range(z.index.min(), z.index.max(), freq="M"))
    return panel("IP", "MYS", z[0], z[1], z[2], z[3], "first")


def surveys(panel):
    docs = pd.read_csv(DOCS, keep_default_na=False)
    [row] = docs.loc[docs.file.eq("tw.csv")].itertuples()
    pairs = re.findall(r"(\d{6}),(\d{2}(?:\.\d+)?),", capture(row))
    data = pd.Series({pd.Period(k, freq="M"): float(v) for k, v in pairs}).sort_index()
    assert data.index.equals(pd.period_range(data.index[0], data.index[-1], freq="M"))
    tw = panel("PMI", "TWN", data, data.index.end_time.normalize() + pd.Timedelta(days=14),
               "https://data.gov.tw/en/datasets/6100", "NDC revised +14d", "revised")
    from macro_pmi import international, taiwan
    tw = taiwan(docs, panel, tw, capture)
    return pd.concat([international(docs, panel, capture), nbs(docs, panel), ism(docs, panel), tw,
                      hongkong(docs, panel), thailand(docs, panel),
                      malaysia(docs, panel)], ignore_index=True)


def committees():
    """Original announcement dates, not retrospective economic reference dates."""
    docs = {r.file: r for r in pd.read_csv(DOCS, keep_default_na=False).itertuples()}
    nber = capture(docs["nber.md"])
    hist = capture(docs["nc.md"])
    euro = capture(docs["eabcn.md"])
    found = []
    for announced, ref, event in re.findall(
        r"(\w+ \d{1,2}, \d{4}) (?:Determination of the|Announcement of) "
        r"(\w+ \d{4}) (?:business cycle )?(peak|trough)", nber, flags=re.I,
    ):
        date = pd.Period(ref, freq="M").end_time.normalize()
        found.append(("USA", "NBER", event.lower(), date, pd.Timestamp(announced), NBER, "M"))
    announced_turns = {r[3]: r[2] for r in found}
    reference = re.findall(r"(\w+ \d{4}) \(\d{4}Q[1-4]\)", hist)
    assert len(reference) > len(found) and len(reference) % 2 == 1
    dates = pd.PeriodIndex(reference, freq="M").end_time.normalize()
    assert dates.is_monotonic_increasing and dates.is_unique
    calendar = {date: ("trough", "peak")[i % 2] for i, date in enumerate(dates)}
    assert announced_turns == {date: event for date, event in calendar.items()
                                if date >= min(announced_turns)}
    archive = [(date, event, NBER_HISTORY, "No dated announcement in NBER calendar")
               for date, event in calendar.items() if date not in announced_turns]
    pd.DataFrame(archive, columns=["date", "event", "source", "exclusion"]).to_csv(
        ROOT / "nber_history_only.csv", index=False)
    for y, q, event, announced in re.findall(
        r"(\d{4}) Q([1-4]) (Peak|Trough) (\d{1,2} \w+ \d{4})", euro,
    ):
        date = pd.Period(y + "Q" + q, freq="Q").end_time.normalize()
        found.append(("EMU", "EABCN", event.lower(), date, pd.Timestamp(announced), EABCN, "Q"))
    df = pd.DataFrame(found, columns=["economy", "instrument", "event", "date", "known",
                                      "source", "freq"])
    assert set(df.instrument) == {"EABCN", "NBER"}
    df["eligible"] = (~df.duplicated(["economy", "known"], keep=False)).astype(int)
    df["clock"] = df.eligible.map({0: "committee back-dating", 1: "announcement"})
    df["family"] = "macro"
    df["segment"] = 0
    return df[df.known <= CUT]
