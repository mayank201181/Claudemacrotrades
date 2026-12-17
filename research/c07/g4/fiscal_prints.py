"""Rebuild only the matched Fiscal Monitor differences. No raw documents in Git.

Inputs are Exa web_fetch_exa text for the April book and October appendix
(maxCharacters=39600, offsets below), saved outside the repository, with a final LF.
"""
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3] / 'countries'
FOLDER = Path(sys.argv[1])
# C06 challenge/imf/{april_sources,sources}.csv, tables A23/A24. Reject text layout changes.
def read(offset, digest, path):
    raw = (FOLDER / f'fm-{offset}.md').read_bytes()
    assert sha256(raw).hexdigest() == digest
    assert 'URL: https://www.imf.org/-/media/files/publications/fiscal-monitor/2026/' + path in raw.decode()
    return raw.decode()


april = read(432417, 'a66f97258e24a46146c9cfe026acb594da0ad36da103055a441beae002654d93', 'april/english/text.pdf')
october = read(187834, '934fce91d3e38c4b72cad6bcaffae74e110397442117f57780e3980b2aa04fc8', 'october/english/msa.pdf')
countries = {}
for row in csv.DictReader((ROOT / 'source_map.csv').open()):
    if row['module'] == 'fd_fm_pdf' and row['status'] == 'PASS' and row['country'] != 'India':
        p = json.loads(row['params'])
        countries.setdefault(p['country_label'].replace(' ', ''), {})[p['col']] = row

rows = []
for table in (23, 24):
    old, new = [text.split(f'Table A{table}. ')[-1].split(f'Table A{table+1}. ')[0] for text in (april, october)]
    assert all('last quarter of 2024 or latest available' in part for part in (old, new))
    chart = [[x.strip() for x in line.split('|')[1:-1]] for line in old.splitlines() if line.startswith('|')]
    # The April book extraction reverses financing and maturity in table A23.
    previous = {re.sub('[^A-Za-z]', '', cells[0]): cells for cells in chart[2:]}
    columns = {col: next(i for i, x in enumerate(chart[0]) if x.startswith(name)) for col, name in
               [(4, 'Gross Financing Need, 2026'), (5, 'Average Term to Maturity, 2026 (years)'),
                (10, 'Nonresident Holding of General Government Debt, 2025')]}
    for line in new.splitlines():
        cells = line.split('|')[1:-1]
        if len(cells) < 13:
            continue
        group = re.sub('[^A-Za-z]', '', ''.join(cells[:-12]))
        # OCR joins some rows. Check the full column count before selecting a member.
        if 'Andorra' in group and 'Australi' in group:
            count, labels = 5, {'Australia': 4}
        elif 'Canad' in group and 'German' in group:
            count, labels = 12, {'Canada': 3, 'France': 10, 'Germany': 11}
        elif 'Thailand' in group and 'Venezuela' in group:
            count, labels = 6, {'Thailand': 0}
        else:
            count, labels = 1, {group: 0}
        for country, idx in labels.items():
            if country not in countries:
                continue
            out = dict(country=next(iter(countries[country].values()))['country'], table=f'A{table}')
            for col, r in countries[country].items():
                value = previous[country][columns[col]]
                if country == 'Australia' and col == 4:
                    assert value in ('...', '…')  # ambiguous April print
                    continue
                assert Decimal(value) == Decimal(r['value'])
                candidates = re.findall(r'[–-]?\d+\.\s?\d|\.\s*\.\s*\.', cells[-12+col])
                assert len(candidates) == count
                out[r['indicator']] = Decimal(candidates[idx].replace(' ', '').replace('–', '-')) - Decimal(value)
            rows.append(out)
assert len(rows) == len({r['country'] for r in rows}) == len(countries)
writer = csv.DictWriter(sys.stdout, ['country', 'table'] + sorted({k for r in rows for k in r} - {'country', 'table'}), lineterminator='\n')
writer.writeheader()
writer.writerows(sorted(rows, key=lambda r:r['country']))
