"""Quarterly change in Spain's whole-economy EPA employment level, current seasonal/calendar adjustment."""
import calendar,re
from datetime import date
from fiscal_xlsx import rows
def parse(body,row):
    levels={}
    for entry in rows(body,'Tabla 1'):
        period=re.fullmatch(r'T([1-4])-(\d{4})',entry.get('A',''))
        if not period:continue
        quarter,year=map(int,period.groups());month=3*quarter
        levels[year*4+quarter-1]=(date(year,month,calendar.monthrange(year,month)[1]).isoformat(),round(float(entry['C'])*1000))
    return [(levels[k][0],levels[k][1]-levels[k-1][1]) for k in sorted(levels) if k-1 in levels]
