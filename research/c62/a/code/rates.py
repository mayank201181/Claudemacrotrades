"""Assemble official daily yield fixings in percentage points. Run in scratch directory."""
import csv, datetime as dt, re, subprocess
from pathlib import Path
CACHE=Path('rcache')
CACHE.mkdir(exist_ok=True)
URL={
    'UST':'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve&field_tdr_date_value=2026&page&_format=csv',
    'JP10Y_old':'https://www.mof.go.jp/jgbs/reference/interest_rate/data/jgbcm_all.csv',
    'JP10Y':'https://www.mof.go.jp/jgbs/reference/interest_rate/jgbcm.csv',
    'UK10Y':'https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/2000&Dateto=now&SeriesCodes=IUDMNPY&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N',
    'DE10Y_curve':'https://api.statistiken.bundesbank.de/rest/download/BBSIS/D.I.ZAR.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A?format=csv&lang=en',
}
def fetch(key):
    out=CACHE/(key+'.csv')
    if not out.is_file():
        payload=subprocess.check_output(['curl','--fail','--max-time','40','--retry','1','-sSL',URL[key]])
        out.write_bytes(payload)
    return out.read_bytes().decode('cp932' if key.startswith('JP') else 'utf-8-sig',errors='replace')

def read_rates():
    # Session dates are as observed, not timestamped releases. Use next trading
    # session closes at the earliest to allow publication of UK and JP yields.
    data,meta={},{}
    def store(key,day,value):
        if not ('2000-01-01' <= day <= '2026-12-30') or value in ('','.',None,'-'):
            return
        n=float(value)
        assert -2 < n < 12 and dt.date.fromisoformat(day).weekday()<5,(key,day,value)
        rows=data.setdefault(key,{})
        assert day not in rows or rows[day]==n,(key,day)
        rows[day]=n

    def series(key,clock,source,caveat):
        meta[key]=(clock,source,caveat+" Yield in percent. OHLC duplicate the daily fixing.")
    for year in range(2000,2027):
        k=f'daily_treasury_yield_curve_{year}'
        URL[k]=URL['UST'].replace('2026',str(year))
        for row in csv.DictReader(fetch(k).splitlines()):
            day=dt.datetime.strptime(row['Date'],'%m/%d/%Y').date().isoformat()
            assert int(day[:4])==year
            for m in [2,5,10,30]:
                store(f'US{m}Y',day,row.get(f'{m} Yr'))
    for m in [2,5,10,30]:
        caveat="Indicative CMT par curve."
        if m==30:
            caveat+=" CMT suspended from 2002-02-18 until 2006-02-09. No interpolation."
        series(f'US{m}Y','~15:30 NY','US Treasury yearly 2000-26 '+URL['UST'],caveat)

    for row in csv.reader(fetch('DE10Y_curve').splitlines()):
        if row and re.fullmatch(r'\d{4}-\d\d-\d\d',row[0]):
            store('DE10Y',row[0],row[1])
    series('DE10Y','Frankfurt fixing','Bundesbank '+URL['DE10Y_curve'],
           'Fitted 10-year annual coupon yield.')

    for row in csv.DictReader(fetch('UK10Y').splitlines()):
        day=dt.datetime.strptime(row['DATE'],'%d %b %Y').date().isoformat()
        if day<='2026-12-17':
            store('UK10Y',day,row['IUDMNPY'])
    series('UK10Y','London fix T+1','BoE '+URL['UK10Y'],
           'Nominal par curve. Published target noon next business day. Holiday pause after 17 Dec per https://www.bankofengland.co.uk/statistics/yield-curves .')

    for k in ('JP10Y_old','JP10Y'):
        rows=csv.reader(fetch(k).splitlines())
        next(rows)
        assert next(rows)[10]=='10年'
        for row in rows:
            if row and re.fullmatch(r'[HR]\d+\.\d+\.\d+',row[0]):
                y,m,d=map(int,row[0][1:].split('.'))
                day=dt.date({'H':1988,'R':2018}[row[0][0]]+y,m,d).isoformat()
                if day<='2026-12-25':
                    store('JP10Y',day,row[10])
    series('JP10Y','Tokyo fix T+1','MoF '+URL['JP10Y_old']+' + '+URL['JP10Y'],
           'Constant maturity. Latest retrieved 25 Dec. Released 09:30 JST next business day per https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/qa.htm .')
    return data,meta

if __name__=='__main__':
    data,meta=read_rates()
    assert len(data)==7
    with open('rates.csv','w',newline='') as bars,open('ratesmeta.csv','w',newline='') as notes:
        writer,info=csv.writer(bars),csv.writer(notes)
        writer.writerow('market,class,date,open,high,low,close,basis,clock'.split(','))
        info.writerow(['market','source','warnings'])
        for market,rows in data.items():
            clock,src,warnings=meta[market]
            days=sorted(rows)
            assert len(days)>5500
            print(market,len(days),days[0],days[-1])
            info.writerow([market,src,warnings])
            for day in days:
                writer.writerow([market,'yields',day,*([rows[day]]*4),'close',clock])
