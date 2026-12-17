# US payrolls and release schedule evidence

Each `USNFP-YYYYMMDD` key points to the Employment Situation release dated
YYYY-MM-DD in the public [employment NLP study](https://github.com/Shuaijun-LIU/Employment_Analysis_and_Recommendation_System/tree/6585b2c1400fad576b2871262b4a45d32ffbcbae).
The [press release text](https://raw.githubusercontent.com/Shuaijun-LIU/Employment_Analysis_and_Recommendation_System/6585b2c1400fad576b2871262b4a45d32ffbcbae/data/Text_Contents.json)
is indexed by reference month. The
[URL manifest](https://raw.githubusercontent.com/Shuaijun-LIU/Employment_Analysis_and_Recommendation_System/6585b2c1400fad576b2871262b4a45d32ffbcbae/data/News_Releases_URL.json)
independently checks each release header's date against its dated filename.

There are 195 prior notices, published from 1 February 2008 to 5 April 2024.
Each header supplies the embargo date. The sentence beginning “The Employment
Situation for … is scheduled to be released on …” supplies the upcoming event.
When the event year is implicit, the notice specifies the reference year and
the release month lies in that same year. The known date is the following day.
The monitoring window ends the day before that event. During periods covered
only by payrolls, a negative means no payrolls on this schedule in the next
ten sessions. CPI, GDP and PCE coverage comes from other sources where available.

The 6 September 2013 release announced 4 October. The next notice, dated
22 October, announced 8 November after the shutdown and mentioned 1 November
as superseded. This source leaves 4–22 October unmonitored. Looking up the
eventual release would have incorrectly moved the original signal to 22 October.

## Independent check

Save the two linked JSON files in a local directory, set `NFP` to its path
and run this from the research repository root with an English month locale.
The checked-in pairs keep the normal backtest offline.

```python
from datetime import datetime
from hashlib import sha256
import json, os, re
from pathlib import Path
from research.c14.calendar_data import PAYROLLS

def read(name, digest):
    raw = (Path(os.environ["NFP"]) / (name + ".json")).read_bytes()
    assert sha256(raw).hexdigest() == digest
    return json.loads(raw)

text = read("Text_Contents", "866ab8ef15939ff0b88706199c7e9ad5d40bf2bf994926f7e6c4d89daa832e42")
urls = read("News_Releases_URL", "b38a367f2805150db5868f6a30cd6ef64ed93736e2161b5988b2863b399d8b59")
pairs = {}
for key, report in text.items():
    body = " ".join(report.split()).replace("Feb- ruary", "February")
    header = re.search(r"\w+ \d+, 20\d\d", body[:350])[0]
    issued = datetime.strptime(header, "%B %d, %Y")
    title = datetime.strptime(key, "%Y-%m").strftime("%B %Y Employment Situation")
    assert urls[title].endswith(issued.strftime("empsit_%m%d%Y.htm"))
    (period, period_year, weekday, day, year), = re.findall(
        r"Employment Situation for (\w+)(?: (20\d\d))? is scheduled to be released on "
        r"(\w+), (\w+ \d+),(?: (20\d\d),)?", body)
    assert period == issued.strftime("%B")
    target = datetime.strptime(f"{day} {year or period_year}", "%B %d %Y")
    assert weekday == target.strftime("%A")
    pairs[issued.strftime("%Y%m%d")] = target.strftime("%Y%m%d")
assert len(pairs) == len(text) == len(urls) == 195 and pairs == PAYROLLS
```

## Dated release calendar sections

`USCAL-YYYYMMDD` identifies the publisher's **Last Modified Date** for the
section containing the scheduled event. The source is the public C03 research
archive indexed by `c03/code/agency_pins.csv` on `codex-inputs`. Each pin lists
the exact bytes, SHA-256, original agency URL and retrieval date. The
[annual schedules](https://github.com/liangzixuan/investing/tree/f045dc15c39ded42404a8293fb6de2a5798fe66b/tests/fixtures/bls-schedule-history)
and [2025 schedule](https://github.com/liangzixuan/investing/tree/f045dc15c39ded42404a8293fb6de2a5798fe66b/tests/fixtures/bls-schedule-archive)
are historical captures of calendar publications. For example, the 2012 footer
says 14 November, so only events scheduled for 16 November or later are
eligible. From 2018 onward each monthly table has a separate footer.
A preceding month's date cannot validate the following month's entries.
Undated sections and events already due by the next day are excluded.

These calendars contribute 52 CPI, 46 JOLTS and 41 payrolls listings before
deduplication, including 40, 36 and 31 respectively before 2023. There are
36 payrolls dates also in the prior notices above. Use the earliest eligible
notice for a duplicate day and label. Schedule fragments provide positives
only. Declared modification dates predate the relevant events, but the bytes
were archived later. The reconstruction depends on the publisher accurately
dating each revision.

To check all 139 pairs, set `C03_CODE` to the public C03 code directory and
`C03_BLS` to a directory of the pinned calendar files named `YYYY.html`.
This uses C03's published file hashes and its table structure.

```python
import csv, html, os, re
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
from research.c14.calendar_data import RELEASES

names = {"Consumer Price Index": "CPI", "Job Openings and Labor Turnover Survey": "JOLTS",
         "Employment Situation": "payrolls"}
pins = (Path(os.environ["C03_CODE"]) / "agency_pins.csv").read_bytes()
assert sha256(pins).hexdigest() == "4f95ae75d9db269cfdef2c6edddb1d6758df9688f6769509ce01467282f60447"
rows = []
for pin in csv.DictReader(pins.decode().splitlines()):
    if not pin["file"].startswith("bls-schedule-"):
        continue
    raw = (Path(os.environ["C03_BLS"]) / Path(pin["file"]).name).read_bytes()
    assert sha256(raw).hexdigest() == pin["sha256"]
    sections = re.split(r"Last Modified Date: </strong>(\w+ \d+, \d{4})",
                        raw.decode("utf-8-sig", errors="replace"))
    for section, footer in zip(sections[::2], sections[1::2]):
        stamp = datetime.strptime(footer, "%B %d, %Y").date()
        for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", section, re.I | re.S):
            cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I | re.S)
            if len(cells) != 3:
                continue
            fields = [" ".join(html.unescape(re.sub(r"<.*?>", " ", c)).split()) for c in cells]
            name = names.get(fields[2].split(" for ")[0])
            if name:
                event = datetime.strptime(" ".join(fields[:2]), "%A, %B %d, %Y %I:%M %p").date()
                assert event.strftime("%A") == fields[0].split(",")[0]
                if stamp + timedelta(days=1) < event:
                    rows.append((stamp.strftime("%Y%m%d"), event.strftime("%Y%m%d"), name))
recorded = [(stamp, day, name) for stamp, columns in RELEASES.items()
            for name, values in zip(names.values(), columns) for day in values.split()]
assert len(rows) == 139 and sorted(rows) == sorted(recorded)
```

## Sources wanted

The original publisher archive was inaccessible. The study preserves the
dated statements, but its later collection cannot prove that every intervening
correction was captured. Separate dated schedule changes and older notices
would improve coverage.
