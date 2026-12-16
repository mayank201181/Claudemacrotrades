"""Check public calendar tables, shape-match windows and mature forwards without production code."""
from bisect import bisect_right
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
import json
from statistics import correlation, pstdev
from check import HERE, get, inputs


def main():
    m, cal, matches = (get("seasonality", f+".json") for f in ("meta","calendar_rates","analogs"))
    last = date.fromisoformat(m["asof"])
    records, _ = inputs(last)
    tally = Counter()
    for tenor in (1,2,3,5,7,10,20,30):
        key = f"{tenor} Yr"
        sid = f"CRV_US_GOV_{tenor}Y"
        obs = {d:int(Decimal(r[key])*1000) for d,r in sorted(records.items())
               if r.get(key,"").strip() not in ("","N/A")}
        days = list(obs)
        for kind, grp in cal[sid].items():
            for year, row in grp.items():
                for pos, value in enumerate(row, start=1):
                    if value is None:
                        continue
                    if kind == 'm':
                        begin = date(int(year),pos,1)
                        end = (begin+timedelta(days=32)).replace(day=1)
                    else:
                        begin = date.fromisocalendar(int(year),pos,1)
                        end = begin + timedelta(days=7)
                    a = days[bisect_right(days, begin - timedelta(days=1))-1]
                    b = days[bisect_right(days, end - timedelta(days=1))-1]
                    tally["months" if kind=="m" else "weeks"] += 1
                    tally["calendar_diff"] += (value != obs[b]-obs[a])
        for h, block in matches[sid].items():
            cur = [obs[d] for d in days[-int(h)-1:]]
            for i, r in enumerate(block):
                a,b = (date.fromisoformat(r[x]) for x in ('start','end'))
                tally['selected_windows']+=1
                for other in block[i+1:]:
                    tally['overlaps'] += not (other['end']<r['start'] or r['end']<other['start'])
                if a < days[0]:
                    tally['before_treasury_sample'] += 1
                    continue
                j = days.index(b)
                path = [obs[d] for d in days[days.index(a):j+1]]
                tally['windows_checked'] += 1
                tally['length_diff'] += len(path)!=len(cur)
                tally['cutoff_breach'] += j+max(m['analog_fwd'])>len(days)-1-252
                tally['distance_diff'] += round(1-correlation(cur,path),3)!=r['dist']
                tally['amplitude_diff'] += round(pstdev(path)/pstdev(cur),2)!=r['amp']
                for n, move in zip(m['analog_fwd'],r['fwd'],strict=True):
                    tally['forwards_checked'] += 1
                    tally['forwards_diff'] += move != obs[days[j+n]]-obs[b]
    print(json.dumps(tally, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
