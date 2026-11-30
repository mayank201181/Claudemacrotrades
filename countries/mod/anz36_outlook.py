"""ANZ NZ Business Outlook, all-sector general economic confidence, exact signed net %."""
import calendar
import datetime as dt
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from national_pdf import cells, streams
from anz36_history import HISTORY
import pub35_aux

class ReportLinks(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.releases = {}

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href", "")
        url = urljoin(self.base, href)
        parts = urlsplit(url)
        match = re.search(r"/ANZ-BusinessOutlook-(\d{8})(?:-\d+)?\.pdf$", parts.path, re.I)
        if parts.hostname != "www.anz.co.nz" or not match:
            return
        day = dt.datetime.strptime(match.group(1), "%Y%m%d").date()
        period = day.replace(day=calendar.monthrange(day.year, day.month)[1]).isoformat()
        self.releases[period] = url

def discover(content, row):
    links = ReportLinks(row["url"])
    links.feed(content.decode("utf-8"))
    if not links.releases:
        raise ValueError("ANZ final survey release list is missing")
    latest = max(links.releases)
    row["anz_catch_up"] = {d:u for d,u in links.releases.items() if max(HISTORY) < d < latest}
    return links.releases[latest]

def observation(content):
    for stream in streams(content):
        entries = list(cells(stream))
        heading = next(((x,y) for x,y,t in entries if t.strip()=="Survey Results"), None)
        if not heading:
            continue
        bits = [t for x,y,t in sorted(entries) if abs(y-heading[1])<1 and x>heading[0]]
        match = re.search(r"("+"|".join(calendar.month_name[1:])+r")(20\d\d)", "".join(bits).replace(" ",""),re.I)
        if not match:
            continue
        date = dt.datetime.strptime(match[1]+" "+match[2],"%B %Y").date()
        end = date.replace(day=calendar.monthrange(date.year,date.month)[1]).isoformat()
        label = next(((x,y) for x,y,t in entries if t.strip().lower()=="business confidence"), None)
        if not label or not any("Own Activity Outlook" in t for _,_,t in entries):
            continue
        cells_right = sorted((x,t) for x,y,t in entries if x > label[0] and abs(y-label[1])<1)
        if len(cells_right)<2:
            continue
        first_x=cells_right[0][0]
        # Segments of a single number sometimes occupy adjacent PDF text spans.
        value="".join(v.strip() for x,v in cells_right if x-first_x<23).replace("−","-")
        if re.fullmatch(r"[+-]?\d+(?:\.\d+)?",value):
            number=float(value)
            if -100<=number<=100:
                return end,number
    raise ValueError("ANZ all-sector Survey Results / Business Confidence cell missing")

def parse(content,row):
    current,value = observation(content)
    result=dict(HISTORY)
    for expected,url in sorted(row.get("anz_catch_up",{}).items()):
        when,num = observation(pub35_aux.request("GET",url))
        if when!=expected:
            raise ValueError("ANZ archive release month disagrees with the filename")
        result[when]=num
    result[current]=value
    return sorted(result.items())
