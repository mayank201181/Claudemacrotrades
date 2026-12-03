"""Weekly RBA balance sheet. The retired A1 extract and current A1 have identical overlapping totals."""
import json
import re
from datetime import date,timedelta
from pathlib import Path
import fiscal_xlsx


def parse(body,row):
    rows=fiscal_xlsx.rows(body,'Data')
    header=next(line for line in rows if line.get('A')=='Series ID')
    col=next(k for k,v in header.items() if v=='ARBAATAW')
    current={}
    for obs in rows:
        stamp=obs.get('A','')
        if re.fullmatch(r'\d{4,5}(\.0)?',stamp) and obs.get(col):
            d=date(1899,12,30)+timedelta(days=int(float(stamp)))
            current[d.isoformat()]=float(obs[col])
    archive=json.loads(Path(__file__).with_name('a46_au_a1_archive.json').read_text())
    overlap=archive.keys() & current.keys()
    if not overlap or any(archive[d]!=current[d] for d in overlap):
        raise ValueError('Historical/current RBA A1 overlap changed; new source verification required')
    all_points={**archive,**current}
    if row['params'].get('mode')=='growth_52w':
        result=[]
        for d,v in sorted(all_points.items()):
            prior=(date.fromisoformat(d)-timedelta(weeks=52)).isoformat()
            if all_points.get(prior):
                result.append((d,100*(v/all_points[prior]-1)))
        return result
    return sorted(all_points.items())
