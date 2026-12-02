"""Extract only aggregate ATM medians needed for same-session/coterminal USD triangles from A2."""
import argparse
from collections import defaultdict
import csv
import gzip
from itertools import combinations
from pathlib import Path

from .dtcc_weekly import atm_mark, read_marks, save_marks
from .implied import TENORS, index_marks, pick, uniform_symbol


def seed(path,output,as_of,live=None):
    cells=defaultdict(list)
    with gzip.open(path,'rt') as f:
        for r in csv.DictReader(f):
            if .35<=abs(float(r['delta']))<=.65 and any(lo<=int(r['days'])<=hi for lo,hi,_ in TENORS.values()):
                cells[r['date_utc'],r['expiry'],r['pair']].append(dict(iv=float(r['iv']),fwd_flag=r['fwd_flag']))
    group=defaultdict(dict)
    for k,prints in cells.items():
        if (r:=atm_mark(k,prints)):
            r['timing']='a2_containing_hour'
            group[k[:2]][uniform_symbol(k[2])]=r
    out={}
    for (d,e),marks in group.items():
        dollar=[s for s in marks if 'USD' in s]
        for a,b in combinations(dollar,2):
            cross=(a|b)-{'USD'}
            if cross in marks:
                for s in (a,b,cross):
                    rec=marks[s];out[d,e,rec['pair']]=rec
    if live:out.update(read_marks(live))
    by=index_marks(out,as_of)
    dollar=sorted({r['pair'] for r in out.values() if 'USD' in uniform_symbol(r['pair'])})
    retained={}
    for a,b in combinations(dollar,2):
        for tenor in TENORS:
            chosen,_=pick(a,b,tenor,by,as_of)
            if chosen:
                for s in (a,b,chosen['cross']):
                    row=by[uniform_symbol(s)][chosen['quote_date'],chosen['expiry']]
                    retained[(row['date'],row['expiry'],row['pair'])]=row
    save_marks(output,retained)
    print(f'{len(retained)} dated aggregate option marks retained; source contains {len(cells)} A2 ATM cells')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prints',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--as-of',required=True)
    p.add_argument('--live-marks',type=Path);args=p.parse_args();seed(args.prints,args.output,args.as_of,args.live_marks)
