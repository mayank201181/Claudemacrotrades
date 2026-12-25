"""Ex post headline presence. Never use a media result to choose a trade.

One attributed, positively identified article is sufficient. The IDs below
are manually verified examples found by scanning the D08 release. They are
evidence of presence, not article counts or estimates of absence.
"""
from hashlib import sha256
import json
from zipfile import ZipFile
import re

from bs4 import BeautifulSoup
import pandas as pd

from inputs import OTHER, WIRE

# Substrings for reproducible look-up of attributed headlines, without text redistribution.
EXAMPLES = {
    "c90c74a6b5752ea29c480617b228ddcd0baffc24d1135931d943bf862ab5aa90": "Iraqi export volumes",
    "7656a597ed817d28a83f9f171917f873f73b23a98b95c4bae2bf4e0723794b4d": "Delay to Iraqi export expansion",
    "252e7018344b9b9e473ebec60101bb762e7d1803ecd7627f07ace2c186c04377": "Basra export halt after spill",
    "7c5996c5c9cb90403cdf0f3004c506d79b1d69b20c9a4c012f1b948a117d94cf": "Saudi bypass export constraints",
    "d9a873ba3cd14cf49b9269875fbe487499521069d4d48e2e84c3d1be5d21824d": "Hormuz oil flow rebound",
}
REGION = (r"(?i)\b(?:iran\w*|iraq\w*|saudi\w*|kuwait\w*|oman\w*|uae|emirates|abu dhabi|"
          r"qatar\w*|bahrain|dubai|tehran|hormuz|riyadh|red sea|middle east|persian gulf|"
          r"houthi\w*|yemen\w*|aramco|strait\w*|baghdad|basra|kurdistan|adnoc|syria\w*|israel\w*)\b")
OIL = r"(?i)\b(?:oil\w*|crude|opec\w*|barrels?|bpd|tankers?|ships?|shipping|pipeline|hormuz)\b"
FLOW = r"(?i)\b(?:production|output|exports?|shipments?|suppl\w*|outage\w*|halt\w*|flows?|capacity)\b"


def eia_headlines():
    records = []
    for year in [2011, 2022, 2026]:
        tree = BeautifulSoup((OTHER / f"tie{year}.htm").read_bytes(), "html.parser")
        for a in tree.select('li h2 a[href^="detail.php"]'):
            when = pd.to_datetime(a.parent.parent.select_one("span.date").get_text(strip=True))
            title = a.get_text(" ", strip=True)
            match = all(re.search(exp, title) for exp in [REGION, OIL, FLOW])
            records.append(dict(date=when, match=match, href=a["href"]))
    return pd.DataFrame(records)


def october_evidence():
    """Two independently identified items. Check archived title digests, retain no text."""
    raw = (OTHER / "2026-10-13.json").read_bytes()
    assert sha256(raw).hexdigest() == "615efc4449c3f677488e9e77cd6bb2ce646c1112bc3b8b20c59b7860f117b866"
    archive = json.loads(raw)
    assert archive["day"] == "2026-10-13"
    expected = [
        ("1l32nkk", "华尔街见闻", "17:19:37", "0abaea41378eccc2f217236b7d9d945b79eab992a278ceb9b47a2d1912f54652"),
        ("17rqrfb", "新浪财经", "16:22:23", "9c270c106ac18197d15d2c9325d929d9ca79b67d6b9586e42b1ff54feae4d35f"),
    ]
    observed = []
    for identifier, provider, clock, digest in expected:
        item, = [i for i in archive["items"] if i["id"] == identifier]
        assert item["kind"] == "news" and item["source"] == provider
        assert sha256(item["title"].encode()).hexdigest() == digest
        utc = pd.Timestamp(item["ts"], unit="s", tz="UTC")
        assert utc == pd.Timestamp(item["time"]) == pd.Timestamp(f"2026-10-13 {clock}Z")
        observed.append(utc.tz_localize(None))
    return observed


def classify(approved):
    """Use only attributed source metadata. Unknown coverage is never 'no'."""
    import news
    with ZipFile(WIRE) as z:
        years = {int(re.search(r"publication_year=(\d+)", name)[1]) for name in z.namelist()
                 if "/headlines/" in name and name.endswith(".parquet")}
    assert years == set(range(2016, 2027))
    assert WIRE.name == "wires.zip"
    news.CACHE = WIRE.parent
    wire = news.headlines(REGION, start="2022-03-29", end="2026-08-22")
    hits = wire[wire.headline.str.contains(OIL) & wire.headline.str.contains(FLOW)
                & wire.article_id.isin(EXAMPLES) &
                wire.headline_semantics.eq("exact_string_from_attributed_metadata")].copy()
    assert set(hits.article_id) == set(EXAMPLES)
    hits["publication_day"] = pd.to_datetime(hits.publication_day)
    eia = eia_headlines()
    other = october_evidence()
    refs = []
    for t in approved.itertuples():
        articles = hits[hits.publication_day.between(t.entry, t.exit)]
        row = dict(signal=t.signal, entry=t.entry, exit=t.exit, pnl=t.pnl, wire="unknown",
                   eia="unknown")
        if len(articles):
            hit, = articles.itertuples()
            assert t.entry < hit.publication_day < t.exit
            row.update(wire="yes", wire_date=hit.publication_day, provider=hit.provider,
                       article_id=hit.article_id, evidence=EXAMPLES[hit.article_id])
        else:
            assert t.exit.year < min(years) or t.entry > pd.Timestamp("2026-08-22")
        articles = eia[eia.date.between(t.entry, t.exit)]
        if len(articles):
            row["eia"] = "none detected"
            news_items = articles[articles.match]
            if len(news_items):
                only, = news_items.itertuples()
                assert only.href == "detail.php?id=67804"
                row.update(eia="yes", eia_date=only.date,
                           eia_link="https://www.eia.gov/todayinenergy/" + only.href)
        if all(t.entry < when < t.exit for when in other):
            assert t.signal == pd.Timestamp("2026-10-09")
            row.update(additional_source="Wallstreetcn", additional_id="1l32nkk",
                       additional_utc=other[0].isoformat()+"Z", additional_subject="Iranian crude exports",
                       corroborating_source="Sina Finance", corroborating_id="17rqrfb",
                       corroborating_utc=other[1].isoformat()+"Z", corroborating_subject="Gulf export risk")
        row["expanded"] = ("yes" if "additional_id" in row or row["wire"] == "yes"
                           or row["eia"] == "yes" else "unknown")
        refs.append(row)
    assert sum(r["expanded"] == "yes" for r in refs) == 6
    return pd.DataFrame(refs)
