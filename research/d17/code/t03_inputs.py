"""D17 leverage inputs. Use H.6 archives to test dependence on revisions."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import re
import subprocess
from urllib.error import HTTPError
from zipfile import ZipFile

import numpy as np
import pandas as pd

from common import CACHE, D, END, fetch

PIN = '55fe61521967e75be12c27cf8aa4107548578d0a'
BASE = 'https://www.federalreserve.gov/'
H6 = BASE + 'releases/h6/'
XML = BASE + 'datadownload/Output.aspx?rel=H6&filetype=zip'
SUPPLEMENT = BASE + 'pubs/supplement/2008/12/table1_36.htm'
C = D / 'cases'
C.mkdir(exist_ok=True)
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()


def source(path):
    return subprocess.check_output(['git', 'show', PIN + ':' + path], cwd=D)


def public_data():
    raw = source('finra/margin_statistics.csv')
    assert sha256(raw).hexdigest() == '25028e1da8e7e0e87cf3a53f17b207def18f6becf5576cfdcc682b7ec15eebf2'
    debit = pd.read_csv(BytesIO(raw), index_col=0).debit_balances_usd_mn.sort_index()
    debit.index = pd.PeriodIndex(debit.index, freq='M')
    assert debit.index.equals(pd.period_range('1997-01', '2026-11', freq='M'))
    assert debit.gt(0).all()
    m2zip = fetch('t03_H6.zip', XML)
    with ZipFile(m2zip) as z:
        data = z.read('H6_data.xml').decode()
    tag = 'ADJUSTED="SA" CURRENCY="USD" FREQ="129" SERIES_NAME="M2.M" UNIT="Currency" UNIT_MULT="1e+09"'
    body = data.split(tag)[1].split('</kf:Series>')[0]
    obs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', body)
    series = pd.Series({pd.Period(k, 'M'): float(v) for v, k in obs})
    df = pd.DataFrame({'debit_usd_mn': debit, 'm2_revised_usd_bn': series.reindex(debit.index)})
    assert df.m2_revised_usd_bn.gt(0).all()
    # Keep a separate evidence table. A similarly named series cannot be
    # appended to FINRA without documented scope and an overlap match.
    sup = fetch('t03_136.htm', SUPPLEMENT).read_text(encoding='latin-1')
    assert 'Margin credit at broker-dealers' in sup
    credit = re.search(r'headers="a5 b9 d1 a1 r10">([\d,]+)<', sup).group(1)
    assert int(credit.replace(',', '')) != df.at['2008-10', 'debit_usd_mn']
    print('FINRA SHA256', sha256(raw).hexdigest(), 'vs 1.36 at Oct 2008', credit)
    old = []
    for month in (11, 12):
        url = BASE + f'pubs/bulletin/1996/{month}96p2.pdf'
        fp = fetch(f't03_{month}96p2.pdf', url)
        page = subprocess.check_output(['pdftotext', '-layout', '-f', '24', '-l', '24', str(fp), '-'],
                                       encoding='utf-8')
        line = next(q for q in page.splitlines() if 'Margin credit at broker' in q)
        assert '1.36' in page and '1996' in page and 'end-of-period balances' in page
        figures = [int(v.replace(',', '')) for v in re.findall(r'\d{2},\d{3}',line)]
        months = ['1993-12','1994-12','1995-12'] + list(pd.period_range(
            '1995-12' if month==11 else '1996-01', periods=9, freq='M').astype(str))
        assert len(figures)==len(months)==12
        for date,amount in dict(zip(months, figures)).items():
            old.append(dict(month=date, bulletin=f'1996-{month}', table='1.36 row 10',
                            source=url, broker_credit_usd_mn=amount,
                            m2_revised_usd_bn=series.loc[date]))
    # The same Fed table's nine monthly observations all have a FINRA overlap.
    values = re.findall(r'headers="a5 b[1-9] d1 a1 r10">\s*([\d,]+)<', sup)
    assert len(values) == 9
    for date,v in zip(pd.period_range('2008-02','2008-10',freq='M').astype(str),values):
        old.append(dict(month=date, bulletin='2008-12', table='1.36 row 10',
                        source=SUPPLEMENT, broker_credit_usd_mn=int(v.replace(',', '')),
                        finra_debit_usd_mn=debit.loc[date], m2_revised_usd_bn=series.loc[date]))
    old = pd.DataFrame(old)
    assert old.groupby('month').broker_credit_usd_mn.nunique().max()==1
    old['credit_over_m2_pct'] = old.broker_credit_usd_mn/(10*old.m2_revised_usd_bn)
    old['gap_vs_finra_usd_mn'] = old.broker_credit_usd_mn - old.finra_debit_usd_mn
    assert (old.gap_vs_finra_usd_mn.dropna()!=0).all()
    old.to_csv(C/'t03_legacy.csv', index=False, float_format='%.9g')
    return df


def dates():
    cal = json.loads(fetch('t03_H6_dates.json', H6+'releaseDates.json').read_bytes())
    out = {}
    for y in cal:
        for m in y['Months']:
            days = sorted(pd.Timestamp(d[:8]) for d in m['Dates'])
            if not days or days[0] > END:
                continue
            # Last weekly observation published before the assumed day 21
            # (old regime 4:30pm). From Feb 2021, use the single monthly release.
            chosen = max([d for d in days if d.day < 21], default=days[0])
            out[chosen.to_period('M') - 1] = chosen
    return out


def parse_vintage(html, period):
    """Second column of the first (SA) table is M2, in billions of dollars."""
    month, year = MONTHS[period.month-1], str(period.year)
    # Modern HTML. Verify date label and SA M2 column identity.
    html = re.sub(r"</?strong>", "", html, flags=re.I)
    blocks = re.findall(r'<th[^>]+id="t1tg1r\d+"[^>]*>([^<]+)</th>(.*?)</tr>', html, re.S | re.I)
    for label, row in blocks:
        if label.strip().lower().startswith(month) and label.strip().endswith(year):
            match = re.search(r't1tg1b2 t1tg1r\d+"[^>]*>\s*([0-9,]+\.\d+)', row, re.I)
            if match:
                return float(match[1].replace(',', ''))
    # Text archives prior to the HTML tables, years printed only on first row.
    observed_year = None
    for line in html.splitlines():
        fields = re.match(r'^\s*(?:(\d{4})-)?([A-Za-z]{3,5})\.?\s+(?:p\s+)?([\d,]+\.\d+)\s+([\d,]+\.\d+)', line)
        if fields:
            observed_year = fields[1] or observed_year
            if observed_year == year and fields[2][:3].lower() == month:
                return float(fields[4].replace(',', ''))
    return np.nan


def one_vintage(item):
    period, date = item
    key = date.strftime('%Y%m%d')
    url = H6 + key + '/'
    try:
        fp = fetch('t03_h6_'+key+'.htm', url)
        html = fp.read_text(encoding='latin-1')
        history = {f'm2_lag{i}_usd_bn':parse_vintage(html, period-i) for i in range(1,12)}
        value = parse_vintage(html, period)
        status = 'verified' if pd.notna(value) else 'no matching monthly table row'
        digest = sha256(fp.read_bytes()).hexdigest()
    except HTTPError as e:
        history = {}
        value, status, digest = np.nan, 'HTTP ' + str(e.code), ''
    return {'month':period, 'h6_release':date,'m2_archived_usd_bn':value,
            'h6_status':status, 'h6_url':url,'sha256':digest, **history}


def build():
    panel = public_data()
    cal = dates()
    with ThreadPoolExecutor(3) as pool:
        hist = pd.DataFrame(pool.map(one_vintage, [(p, cal[p]) for p in panel.index if p in cal]))
    panel = panel.join(hist.set_index('month'))
    panel.h6_status = panel.h6_status.fillna('outside published calendar')
    # Warm-up only. None of these back observations can create a signal before
    # the dated 18 Feb 1999 publication that contains them.
    early = fetch('t03_h6_19990218.htm', H6+'19990218/').read_text(encoding='latin-1')
    panel['seed_19990218_usd_bn'] = np.nan
    for p in pd.period_range('1997-02', '1998-12', freq='M'):
        panel.at[p,'seed_19990218_usd_bn'] = parse_vintage(early, p)
    assert panel.seed_19990218_usd_bn.notna().sum() == 23
    assert panel.loc['1999-01':,'m2_archived_usd_bn'].notna().all()
    assert panel.at['2026-11','m2_archived_usd_bn'] == panel.at['2026-11','m2_revised_usd_bn']
    delta = panel.m2_archived_usd_bn / panel.m2_revised_usd_bn - 1
    print(panel.h6_status.value_counts())
    print('vintage discrepancies', delta.dropna().describe())
    print(panel.loc[delta.abs() > .04, ['h6_release','m2_archived_usd_bn','m2_revised_usd_bn']])
    assert delta.dropna().abs().max() < .04
    for i in range(1,12):
        lag = panel[f'm2_lag{i}_usd_bn']
        assert lag.loc['1999-01':].notna().all()
        assert (lag/panel.m2_revised_usd_bn.shift(i)-1).abs().max() < .04
    records = [dict(file='finra/margin_statistics.csv',
                    fetched='2026-12-31T00:16:55+00:00',
                    sha256=sha256(source('finra/margin_statistics.csv')).hexdigest(),
                    url='https://github.com/mayank201181/Claudemacrotrades/blob/'+PIN+
                        '/finra/margin_statistics.csv', clock='staged UTC')]
    names = ['t03_H6.zip','t03_H6_dates.json','t03_136.htm','t03_1196p2.pdf','t03_1296p2.pdf']
    names += ['t03_h6_'+d.strftime('%Y%m%d')+'.htm' for d in panel.loc['1999-01':,'h6_release']]
    for name in names:
        records.append(dict(json.loads((CACHE/(name+'.meta')).read_text()),clock='fetched UTC'))
    pd.DataFrame(records).to_csv(C / 't03_sources.csv',index=False)
    panel.to_csv(C / 't03_inputs.csv', index_label='month')
    return panel


if __name__ == '__main__':
    build()
