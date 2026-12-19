"""Verify QL table years and reconstruct the Bangkok banking days used by month_end only.

Run python -m research.c07.g2.verify_calendars FOLDER from the repo root. Provide
the listed English notifications' public text as BOT-<number>.txt, starting with
the 'URL: ' line. The review used Exa extracts for the six original PDFs. Optional
QuantLib 1.44 .cpp files in FOLDER avoid re-downloading public source code.
"""
from datetime import datetime
from pathlib import Path
import json
import re
import sys
from urllib.request import urlopen

BULLETINS = {2025: (25670152,17), 2026: (25680162,19), 2027: (25690175,18)}
EXTRA = (25670209, 25690116, 25690238)
QL = dict(CNY='china', HKD='hongkong', IDR='indonesia', INR='india', KRW='southkorea',
          MYR='malaysia', PHP='philippines', SGD='singapore', THB='thailand', TWD='taiwan')
URL = 'https://www.bot.or.th/content/dam/bot/fipcs/documents/FPG/{}/EngPDF/{}.pdf'


def notice(folder, n):
    data = (folder/f'BOT-{n}.txt').read_text()
    assert data.startswith('URL: '+URL.format(n//10000, n))
    return ' '.join(data.replace('|',' ').split())


def holidays(folder):
    def read(day, number, month, year):
        stamp = datetime.strptime(f'{number} {month} {year}', '%d %B %Y')
        assert stamp.strftime('%A') == day and stamp.weekday() < 5
        return stamp.strftime('%m%d')
    result = {}
    when = r'([A-Z][a-z]+day) (?:[a-z]{2} )?(\d+)(?: ?[a-z]{2})? ([A-Z][a-z]+)'
    for year,(n,total) in BULLETINS.items():
        text = notice(folder,n)
        assert f'({year})' in text
        rows = re.findall(r'(\d+)\. '+when, text)
        assert [int(item[0]) for item in rows] == list(range(1,total+1))
        result[year] = {read(*parts,year) for _,*parts in rows}
        assert len(result[year]) == total
    for n in EXTRA:
        text = notice(folder,n)
        dates = re.findall((r'\([123]\) ' if n == EXTRA[0] else 'announces ') + when + r' (20\d\d)',text)
        assert len(dates) == (3 if n == EXTRA[0] else 1)
        for *parts,year in dates:
            result[int(year)].add(read(*parts,year))
    return {year: ' '.join(sorted(days)) for year,days in result.items()}


def verify(folder):
    import QuantLib
    from seasonality import alignment
    assert QuantLib.__version__ == '1.44'
    for key,file in QL.items():
        path = folder/(file+'.cpp')
        url = 'https://raw.githubusercontent.com/lballabio/QuantLib/v1.44/ql/time/calendars/'+file+'.cpp'
        text = path.read_text() if path.exists() else urlopen(url,timeout=20).read().decode()
        pattern = r'// (20\d\d)\s+Date\(' if key in ('MYR','PHP') else r'\by\s*==\s*(20\d\d)'
        years = {int(x) for x in re.findall(pattern,text)}
        assert years
        for y in range(2005,2029):
            if y == 2027 and key in alignment.sessions_2027.CLOSED:
                assert alignment.supported(key, y)
                continue
            if key == 'THB' and y in BULLETINS:
                continue
            assert alignment.supported(key,y) == (y in years), (file,y)
    assert alignment.supported('CNH',2026) and alignment.supported('CNH',2027)
    assert not alignment.supported('CNH',2028)


if __name__ == '__main__':
    if len(sys.argv) < 2:
        for n in [n for n,_ in BULLETINS.values()] + list(EXTRA):
            print(URL.format(n//10000,n))
    else:
        folder = Path(sys.argv[1])
        print(json.dumps(holidays(folder),indent=2))
        verify(folder)
