"""Reconstruct the two fixed event inventories from the cited public text.
The text captured by the search service is private working material. Rebuild
using the marked table / section for each link in political_dates.csv.
"""
import argparse
from pathlib import Path
import hashlib
import re
import pandas as pd

HERE = Path(__file__).resolve().parent.parent


def build(textdir):
    usa = (textdir / "inaugural.txt").read_text()
    pii = (textdir / "duties.txt").read_text()
    url = re.search(r'URL: (\S+)', usa)[1]
    entries = []
    names = set()
    for line in usa.splitlines():
        row = [x.strip() for x in line.strip('|').split('|')]
        if len(row) != 3 or not re.fullmatch(r'\w+ \d{1,2}, \d{4}', row[1]):
            continue
        if row[0]:
            name = re.sub(r' - II?$', '', row[0])
        entries.append(('inauguration', row[1], 'return' if name in names else 'first',
                        name, url))
        names.add(name)
    # First effective US tariff increases on Chinese imports, by implementation
    # tranche in the selected PIIE timeline sections. No news-time claims.
    url2, url1 = re.findall(r'URL: (\S+)', pii)[:2]
    headings = ['US and China Impose First Phase of June 15 Tariff Lists',
                'US and China Impose Second Phase of $50 Billion Tariffs',
                'Next Phase of Tariffs Goes into Effect',
                'US Raises Tariff Rate on Previous List']
    for key in headings:
        s = pii.split(key + '\n', 1)[1].splitlines()[0]
        entries.append(('tariff', s, 'increase', key, url1))
    key = "US Announces Tariffs on Almost All Remaining Imports from China"
    date = re.search(r'going into effect (\w+ \d+, \d{4})', pii.split(key)[1])[1]
    entries.append(('tariff', date, 'increase', 'US tranche on remaining imports', url1))
    section = re.search(r'In (\d{4}), changes began (.*?)However', pii, flags=re.S)
    para = section[2]
    for part in (para.split('covering all imports')[0], para.split('On ')[-1].split('the United States')[0]):
        for date in re.findall(r'[A-Z][a-z]+ \d{1,2}', part):
            entries.append(('tariff', date + ', ' + section[1], 'increase', 'US duty on China', url2))
    f = pd.DataFrame(entries, columns=['event','date','group','description','url'])
    f['date'] = pd.to_datetime(f.date, format='%B %d, %Y')
    assert not f.duplicated(['event', 'date']).any()
    f['available_utc'] = ((f.date + pd.Timedelta(days=1))
                           .dt.tz_localize('America/New_York').dt.tz_convert('UTC'))
    f.to_csv(HERE / 'political_dates.csv', index=False)
    for path in ('inaugural.txt', 'duties.txt'):
        print(path, hashlib.sha256((textdir / path).read_bytes()).hexdigest())
    print(f.groupby('event').date.agg(['min', 'max', 'count']))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('textdir', type=Path)
    build(p.parse_args().textdir)
