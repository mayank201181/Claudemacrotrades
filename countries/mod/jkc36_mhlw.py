"""Read the ministry’s separate cumulative cash-earnings amount and annual-change files."""
import calendar,csv,datetime,io

def parse(content,row):
    table=csv.DictReader(io.StringIO(content.decode('cp932')))
    measure='実数' if row['params'].get('measure')=='actual' else '伸び率、日数差、ポイント差'
    for z in table:
        if (z['種別']!=measure or z['産業分類'].strip()!='TL'
            or z['規模']!='T' or z['就業形態']!='0' or not z['月'].isdigit()):
            continue
        try:
            value=float(z['現金給与総額'])
        except (TypeError,ValueError):
            continue
        y,m=int(z['年']),int(z['月'])
        yield datetime.date(y,m,calendar.monthrange(y,m)[1]).isoformat(),value
