"""Read only the prior-month column of first-week H.15 releases.

Before the change to HTML tables, use the printed width of the last column.
A blank or n.a. must never select the next most recent weekly observation.
Use the published date in the title even if the folder date is earlier.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import html
import re

COLUMNS = {"GS3M": "3-month", "GS2": "2-year", "GS10": "10-year", "BAA": "Baa"}
BOARD = "https://www.federalreserve.gov/releases/h15/"


def numeric(token):
    if token.strip().lower().replace(".", "") in ("", "na"):
        return None
    value = Decimal(token)
    assert value.is_finite()
    return value


def fixed(core):
    text = html.unescape(re.sub("<[^>]+>", "", core)).splitlines()
    i = next(j for j, line in enumerate(text) if "week ending" in line.lower())
    year = text[i].split()[-1]
    month = text[i+1].split()[-1][:3]
    ref = datetime.strptime(month+" "+year, "%b %Y").date()
    margin = len(text[i].rstrip())-6
    rows = text[next(j for j, line in enumerate(text) if "treasury constant maturities" in line.lower())+1:]
    values = {}
    for code, label in COLUMNS.items():
        line = next(x for x in rows if re.match(r"\s*"+label+r"\s+", x, re.I))
        # The weekly column may extend slightly into this margin. Require the
        # final token itself to end in the heading's printed monthly column.
        raw = line.strip().split()[-1] if len(line.rstrip()) >= margin+3 else ""
        values[code] = numeric(raw)
    return ref, values


def clean(text):
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", text)).split())


def tabular(core):
    label = re.search(r'<th[^>]*id="col8"[^>]*>(.*?)</th>', core, re.I|re.S)
    ref = datetime.strptime(clean(label[1]), "%Y %b").date()
    # Take the first occurrence of each maturity under constant maturities
    # to select nominal Treasury, before real rates and swaps.
    sub = core[core.lower().index("treasury constant maturities"):]
    rows = [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.I|re.S)
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", sub, re.I|re.S)]
    values = {}
    for code, name in COLUMNS.items():
        row = next(x for x in rows if x and clean(x[0]).lower() == name.lower())
        assert len(row) == 9
        values[code] = numeric(clean(row[-1]))
    return ref, values


def read_edition(data):
    page = data.decode("latin-1")
    title = re.search(r"<title>.*?Selected Interest Rates.*?([A-Z][a-z]+ +\d+, *\d{4})\s*</title>", page, re.I)
    stamp = datetime.strptime(title[1], "%B %d, %Y").date()
    pre = re.search("<pre[^>]*>(.*?)</pre>", page, re.I|re.S)
    if pre:
        core = pre[1]
        ref, values = fixed(core)
    else:
        core = re.search('<table[^>]*class="statistics".*?</table>', page, re.I|re.S)[0]
        ref, values = tabular(core)
    assert ref == (stamp.replace(day=1)-timedelta(days=1)).replace(day=1)
    fragment = core.replace("\r", "").strip()+"\n"
    return stamp, ref, values, sha256(fragment.encode("latin-1")).hexdigest()


def editions(root):
    records, checks = {}, []
    # First Monday, or the next release when closed. Skip the second
    # Monday when a monthly figure had already appeared during week one.
    for k in range(1996*12+11, 2016*12+9):
        start = date(k//12, k%12+1, 1)
        monday = start+timedelta(days=-start.weekday() % 7)
        pub = start.replace(day=7)
        path = next(root/("h15-"+(monday+timedelta(days=i)).strftime("%Y%m%d")+".html")
                    for i in range(3)
                    if (root/("h15-"+(monday+timedelta(days=i)).strftime("%Y%m%d")+".html")).is_file())
        folder = path.stem[4:]
        data = path.read_bytes()
        issue, ref, values, checksum = read_edition(data)
        assert date.fromisoformat(folder) <= issue <= start.replace(day=8)
        assert all(values[k] is not None for k in ("GS3M", "GS2", "GS10"))
        records[pub] = issue, ref, values
        checks.append(dict(scheduled=pub, published=issue, reference=ref, by_day_7=int(issue <= pub),
                           baa_printed=int(values["BAA"] is not None), file=path.name, url=BOARD+folder+"/",
                           raw_sha256=sha256(data).hexdigest(), table_sha256=checksum))
    return records, checks
