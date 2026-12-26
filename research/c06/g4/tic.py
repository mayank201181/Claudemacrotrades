"""Reconcile the US TIC population using the public Treasury codes and release table.
Only the gap and the publication rounding allowance, in USD millions, are retained.
"""
import csv
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

from lxml import html
import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from snapshot import get

CACHE = Path(os.environ["C06_G4_CACHE"]) / "tic"
CACHE.mkdir(exist_ok=True, parents=True)
URLS = {"codes":"https://home.treasury.gov/data/treasury-international-capital-tic-system-home-page/contact-tic-using-tic/country-names-and-country-codes-reference-lists",
        "october":"https://home.treasury.gov/news/press-releases/sb0712/"}
PROOF = {}


def load(name):
    path = CACHE / (name+".html")
    if not path.exists():
        response = requests.get(URLS[name], allow_redirects=False, timeout=45)
        assert response.status_code == 200
        path.write_bytes(response.content)
    data = path.read_bytes()
    PROOF[name] = dict(url=URLS[name], sha256=sha256(data).hexdigest(),
                       fetched_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"))
    return html.fromstring(data)


def rows(doc):
    return [" ".join(row.text_content().split()) for row in doc.xpath("//table//tr")]


def verify(checkout):
    codes = rows(load("codes"))
    assert any("All Countries69995" in cell for cell in codes)
    assert any("excluding International & Regional Organizations69995" in cell for cell in codes)
    assert any("GRAND TOTAL (all foreign countries and organizations)99996" in cell for cell in codes)
    assert any("Total IROs79995" in cell for cell in codes)
    monthly = load("october")
    published = datetime.fromisoformat(monthly.xpath("//time/@datetime")[0])
    PROOF["october"]["release_utc"] = published.isoformat()
    content = rows(monthly)
    assert any("Billions of dollars, not seasonally adjusted" in t for t in content)
    assert any("Includes international and regional organizations" in t for t in content)
    data = {}
    for tr in monthly.xpath("//table//tr"):
        cells = [" ".join(c.text_content().split()) for c in tr.xpath("./th|./td") if c.text_content().strip()]
        if len(cells)==8 and cells[0].isdigit() and "-" in cells[3]:
            cover = datetime.strptime(cells[3], "%b-%y").date()
            dates = [datetime.strptime(month + " " + str(cover.year),"%b %Y").date() for month in cells[-4:]]
            assert dates[-1] == cover and sorted(dates)==dates and cover < published.date()
        if len(cells)==10 and cells[0].isdigit():
            data[int(cells[0])] = cells[1], [Decimal(n.replace(",","")) * 1000 for n in cells[-4:]]
    assert data[3][0].startswith("Domestic Securities, net U.S. sales")
    assert data[4][0].startswith("Private, net") and data[9][0].startswith("Official, net")
    for a,b,description in ((5,10,"Treasury Bonds & Notes, net"),(8,13,"Equities, net")):
        assert data[a][0]==data[b][0]==description
    # There is one rounding allowance of 0.05bn per displayed component.
    for t in range(len(dates)):
        assert abs(data[3][1][t] - data[4][1][t] - data[9][1][t]) <= 150
        assert abs(data[3][1][t] - data[1][1][t] + data[2][1][t]) <= 150
    meta = list(csv.DictReader((checkout / "countries/source_map.csv").open()))
    keys = [r for r in meta if r["indicator"].startswith("tic_net_us_")]
    us = {r["indicator"]:r for r in keys if r["country"]=="United States"}
    old = {r["i"]:r for r in get("countries","countries.json")["rows"] if r["c"]=="United States"}
    hist = get("countries","hist/united_states.json")
    definitions = (ROOT/"flows/methods.md").read_text()
    assert "Grand Total code 99996" in definitions and "Lines 8 and 13" in definitions
    end = re.search(r"Revised coverage runs from [A-Za-z]+ \d{4} through ([A-Za-z]+ \d{4})",definitions)[1]
    study = datetime.strptime(end, "%B %Y").date()
    result = []
    for suffix, field, lines in (("securities","total",[3]),("treasuries","treas",[5,10]),("equities","eqty",[8,13])):
        indicator = "tic_net_us_" + suffix
        params = json.loads(us[indicator]["params"])
        assert params["country_name"]=="All Countries" and params["field"]==f"for_lt_{field}_net"
        assert us[indicator]["unit"]=="USD millions" and us[indicator]["adjustment"]=="NSA"
        points = hist[indicator]["p"]
        assert points[-1]==[old[indicator]["d"],old[indicator]["v"]]
        for j,(period, value) in enumerate(points[-len(dates):]):
            assert date.fromisoformat(period).replace(day=1)==dates[j]
            gap = Decimal(str(value)) - sum(data[line][1][j] for line in lines)
            tolerance = 50*len(lines)
            result.append(dict(indicator=indicator,period=period,lines=lines,
                               countries_minus_broader_usd_m=int(gap),rounding_tolerance_usd_m=tolerance,
                               outside_rounding=abs(gap)>tolerance))
    return dict(sources=PROOF, mapped_rows=len(keys), original_notes_inclusive=sum(
                "all foreign counterparties" in r["notes"] for r in keys),
                study_last_month=study.strftime("%Y-%m"),
                countries_code=69995, broader_code=99996, omitted_code=79995, comparisons=result)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT),indent=2))
