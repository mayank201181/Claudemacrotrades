"""Direct central-bank respondents. Preserve the target horizon of each vintage."""
from functools import lru_cache
from hashlib import sha256
from html import unescape
import io
import re
import numpy as np
import pandas as pd
from event_stats import thin_context

from t06_sources import fetch
from states import THRESH

UK = 'https://www.bankofengland.co.uk'
PATH = UK + '/markets/market-intelligence/survey-results/'
RBA = 'https://www.rba.gov.au/statistics/tables/xls/j01hist.xlsx'
FIELD = {2022:('11-30','12-02','Q5a'),2023:('11-29','12-01','Q4a'),
         2024:('12-04','12-06','Q4a'),2025:('12-03','12-05','Q4a'),
         2026:('12-02','12-04','Q3b')}


@lru_cache(None)
def boe(y):
    part = f'{y}/' if y>2022 else ''
    page = PATH+part+f'market-participants-survey-results-december-{y}'
    raw = fetch(page, f'boe_d{y%100}.html')
    html = raw.decode()
    text = ' '.join(unescape(re.sub('<[^>]*>', ' ',html)).split())
    opening, closing, sheet = FIELD[y]
    pub = pd.Timestamp(re.search(r'Published on (\d+ December \d{4})',text).group(1))
    begin, end = pd.Timestamp(f'{y}-{opening}'), pd.Timestamp(f'{y}-{closing}')
    assert f'{end.day} December {y}' in text
    link, = re.findall(r'href="([^"]+?xlsx)"',html)
    file = UK + link
    xlsx = fetch(file,f'bank{y}.xlsx')
    q = pd.read_excel(io.BytesIO(xlsx),sheet_name=sheet)
    p25, med, p75, n = q.iloc[-1,-4:].astype(float)
    chunk = text[text.index('GBPUSD'):][:360]
    assert (f'{p25:.4f} {med:.4f} {p75:.4f} {int(n)}' in chunk and
            ('End-December 2023' if y==2022 else 'one year ahead') in chunk)
    return dict(pair='GBPUSD',year=y,source='BoE Market Participants Survey',
                issue=pub.strftime('%Y-%m-%d'), start_field=begin, end_field=end,
                question=sheet, horizon='YE' if y==2022 else 'one year ahead',
                median=med,p25=p25,p75=p75,respondents=int(n),
                url=page,url_sha256=sha256(raw).hexdigest(),download=file,
                file_sha256=sha256(xlsx).hexdigest())


def rba():
    raw = fetch(RBA,'rba_forecasts.xlsx')
    q = pd.read_excel(io.BytesIO(raw), sheet_name='Exchange Rate',skiprows=11,header=None)
    sub = q[(q[0].dt.month==11)&(q[1].dt.month==12)&(q[1].dt.year==q[0].dt.year+1)]
    sub = sub[sub[0].dt.year.between(2005,2026)]
    assert sorted(sub[0].dt.year)==[y for y in range(2005,2027) if y!=2009]
    for _,row in sub.iterrows():
        yield dict(pair='AUDUSD',year=row[0].year,issue=row[0].strftime('%Y-%m'),
                   source='RBA J1, Market Economists',question='Exchange Rate JEXRFMED',
                   horizon='next December quarter',median=row[2],low=row[4],high=row[5],
                   respondents=int(row[6]),url=RBA,file_sha256=sha256(raw).hexdigest())


def survey_panels(fx, turns, dump):
    rows = []
    # The calendar outcomes are common to all sources. Two additional measures
    # accommodate the survey-specific questions without changing the calendar score.
    for item in [boe(y) for y in FIELD] + list(rba()):
        y, pair = item['year'], item['pair']
        v = fx[pair]
        kind = item['horizon']
        old = (pd.Timestamp(y,11,30) if pair=='AUDUSD'
               else pd.Timestamp(item['issue'])-pd.Timedelta(days=1))
        day = v.loc[:old].index[-1]
        t = v.loc[f'{y}-12'].index[-1]
        a = v[t]
        record = dict(**item,pre_date=day,pre_spot=v[day],
                      first_leg_pct=100*(a/v[day]-1),
                      sign_at_pre=np.sign(item['median']-v[day]),
                      call_side=np.sign(item['median']-a),gap_pct=100*(item['median']/a-1))
        cut = v.loc[:f'{y}-12-24'].index[-1]
        record.update(asof_dec24=cut,spot_dec24=v[cut])
        if pair=='AUDUSD':
            record['all_above_dec24'] = item['low']>v[cut]
            record['all_below_dec24'] = item['high']<v[cut]
            record['all_on_one_side'] = bool(a<item['low'] or a>item['high'])
            if y<=2024:
                avg = v.loc[f'{y+1}-10':f'{y+1}-12'].mean()
                record['q4_mean'] = avg
                record['q4_mean_pct'] = 100*(avg/a-1)
        if kind=='one year ahead' and y<=2025:
            end = item['end_field']+pd.DateOffset(years=1)
            d = v.loc[:end].index[-1]
            record.update(anniversary=d,anniversary_spot=v.at[d],anniversary_pct=100*(v.at[d]/a-1))
        rows.append(record)
    s = pd.DataFrame(rows).merge(turns, on=['pair','year'],how='left',validate='1:1')
    for h in ['jan','q1','fy']:
        s[h+'_miss'] = (s[h]*s.call_side<0).astype('Int64').where(s[h].notna())
    dump(s,'surveys')
    stats=[]
    for sample,panel in [('BoE Dec, all',s[s.pair=='GBPUSD']),
                         ('BoE Dec, one year ahead',s[s.horizon=='one year ahead']),
                         ('RBA Nov comparator',s[s.pair=='AUDUSD'])]:
        for matched in [False,True]:
            for h in ['jan','q1','fy']:
                g = panel[panel[h].notna() & (panel.fy.notna() if matched else True)]
                ref = turns[(turns.pair==g.pair.iloc[0]) & turns[h].notna()]
                if matched:
                    ref=ref[ref.fy.notna()]
                extra=[]
                if sample=='RBA Nov comparator':
                    extra = [('all above by Dec 24',g[g.all_above_dec24.eq(True)]),
                             ('all below by Dec 24',g[g.all_below_dec24.eq(True)])]
                for key,sel in [('all',g)] + extra + [
                    (f'{k} {direction} {cut}',g[g[k]>cut] if direction=='>' else g[g[k]<=cut])
                    for k,cut in THRESH.items() for direction in ('>','<=')]:
                    if not len(sel):
                        continue
                    signed = sel.call_side*sel[h]
                    base = np.outer(sel.call_side,ref[h])
                    small=thin_context((signed<0).sum(),len(sel),(base<0).sum(),base.size,
                                       (str(v)[:10] for v in sel.anchor_date))
                    stats.append(dict(sample=sample,matched_fy=matched,horizon=h,split=key,n=len(sel),**small,
                                      misses=(signed<0).sum(),median_signed=signed.median(),
                                      all_n=len(g),all_misses=(g[h]*g.call_side<0).sum(),
                                      all_median_signed=(g[h]*g.call_side).median(),
                                      base_n=base.size,base_misses=(base<0).sum(),
                                      base_median_signed=np.median(base),base_unique=len(ref),
                                      years=' '.join(sel.year.astype(str))))
    dump(pd.DataFrame(stats),'survey_grades')
