"""Only public input acquisition. Run from this folder in the checkout."""
import io
import subprocess
import types
from pathlib import Path

import pandas as pd

OIL = Path(__file__).resolve().parent
D13 = '5205a4d9ca2bd47aacc48511af12c3b03ad902cf'
C33 = 'b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba'
OLD = ('https://raw.githubusercontent.com/abdoulayebalde-bit/exchange-rate-forecast/'
       '63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv')
UKMTO = ('https://raw.githubusercontent.com/sjbe/hormuz-incident-log/'
         '354ae200f2aa276b3eee4b1ae08039e9e8d14624/data/incidents.json')


def source(rel, ref=D13):
    return subprocess.check_output(['git', 'show', f'{ref}:research/{rel}'], cwd=OIL)


def table(rel):
    return pd.read_csv(io.BytesIO(source('d13/' + rel)))


# Run the pinned D13 acquisition code verbatim, relocating only __file__
# to put its response cache under oil/.cache instead of research/d13.
common = types.ModuleType('common')
common.__file__ = str(OIL / 'code' / 'common.py')
exec(compile(source('d13/code/common.py'), common.__file__, 'exec'), vars(common))
get, yahoo = common.get, common.yahoo


def downloads():
    for remote, key in [(OLD, 'old.csv'), (UKMTO, 'alerts.json')]:
        print(key, len(get(remote, key)), flush=True)
    for i in (1,2):
        get(f'https://www.eia.gov/dnav/pet/hist_xls/RCLC{i}d.xls',f'RCLC{i}.xls')
    for article in ('41413','42675','67604','68485','47917'):
        get('https://www.eia.gov/todayinenergy/detail.php?id='+article,'eia'+article+'.html')
    for s in ('BZ=F','CL=F','HO=F','^OVX','BZG27.NYM','CLG27.NYM','HOF27.NYM',
              'BZH27.NYM','CLH27.NYM','HOG27.NYM','CLG09.NYM','CLH10.NYM','CLN12.NYM',
              'CLV19.NYM','CLM21.NYM','CLJ26.NYM','CLK26.NYM','CLN26.NYM','CLQ26.NYM',
              'CLU26.NYM','CLV26.NYM','CLX26.NYM','CLZ26.NYM','CLF27.NYM',
              'CLM26.NYM','CLG26.NYM','CLH26.NYM','CLF26.NYM',
              'BZJ26.NYM','BZK26.NYM','BZU26.NYM','BZF27.NYM','BZZ26.NYM',
              'BZQ26.NYM','BZN26.NYM','BZM26.NYM','BZV26.NYM','BZX26.NYM'):
        for interval in (['1d','1h'] if s in ('BZ=F','CL=F','HO=F') or s.endswith('27.NYM') or s in ('CLQ26.NYM','CLZ26.NYM') else ['1d']):
            try:
                f = yahoo(s, interval)
                print(s, interval, len(f), f.index.min(), f.index.max(), flush=True)
            except Exception as e:
                print(s, interval, str(e), flush=True)


if __name__ == '__main__':
    downloads()
