"""U.S. Census monthly goods trade in millions of USD, Schedule C country areas only.

Schedule C country identifiers from https://www.census.gov/foreign-trade/schedules/c/country.txt
use ISO alpha-3 for entries with ISO alpha-2 codes. Group totals do not participate.
Checked against the Census country workbook on 12 Dec 2026.
"""
import calendar,collections,functools,json
from datetime import date
from pathlib import Path
from us_peers import sheet_rows
HERE=Path(__file__).parent
@functools.lru_cache(maxsize=2)
def series(body):
    country_codes=json.loads((HERE/'us35_schedule_c.json').read_text());imf_labels=json.loads((HERE/'imts_economies.json').read_text())
    it=iter(sheet_rows(body,'country'));headers=next(it)
    if headers.get('B')!='CTY_CODE' or headers.get('C')!='CTYNAME':raise ValueError('Unexpected Census workbook structure')
    fields={col:(h[0],m) for col,h in headers.items() for m in range(1,13) if h in ('E'+calendar.month_abbr[m].upper(),'I'+calendar.month_abbr[m].upper())}
    result=collections.defaultdict(dict);world={}
    for row in it:
        code=row.get('B','');year=row.get('A','')
        if not year.isdigit() or not (code in country_codes or code=='0015'):continue
        for col,(flow,m) in fields.items():
            amount=row.get(col,'')
            if not amount:continue
            d=date(int(year),m,calendar.monthrange(int(year),m)[1]).isoformat()
            if code=='0015':
                if float(amount)>0:world[flow,d]=float(amount)
            else:result[flow,d][country_codes[code]]=float(amount)
    out=collections.defaultdict(dict)
    for (flow,d),total in world.items():
        vals=result.get((flow,d),{})
        if not total or not vals:continue
        if flow=='E' and 'CHN' in vals:out['exports_to_china_share'][d]=100*vals['CHN']/total
        top=sorted(vals.items(),key=lambda item:(-item[1],item[0]))[:5]
        if len(top)!=5 or top[-1][1]<=0:continue
        obj=[dict(iso=k,partner=imf_labels.get(k,k),usd=v*1e6,share_pct=round(100*v/total,4)) for k,v in top]
        out['exports_top5_partners_monthly' if flow=='E' else 'imports_top5_partners_monthly'][d]=json.dumps(obj,separators=(',',':'),ensure_ascii=False)
    return out
def parse(body,row):
    return sorted(series(body)[row['params']['indicator']].items())
