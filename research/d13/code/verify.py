"""Offline consistency checks for the checked-in D13 scan. No data downloads."""
from pathlib import Path
import csv
import hashlib
import json
import re
import subprocess
import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
D, P = ROOT/'data', ROOT/'detail'
MAIN = '9c165acd67e6403f3b6f64e9d5028fac84828e91'
TASK = 'astra_tasks/D13_daily_2026-12-27.md'
DIGEST = '3ab2470360c8c742a2f7df9e6a19d24202a4a900eeb9ab7deaac963fd530584d'


def read(name):
    return pd.read_csv((D/name if (D/name).is_file() else P/name))


def close(x, y, tol=3e-5):
    np.testing.assert_allclose(x, y, rtol=1e-6, atol=tol, equal_nan=True)


def files():
    if (ROOT.parents[1]/'.git').exists():
        blob = subprocess.check_output(['git', 'show', MAIN+':'+TASK], cwd=ROOT)
        assert hashlib.sha256(blob).hexdigest()==DIGEST
    paths=[p for d in (ROOT, ROOT/'code', P) for p in d.glob('*.md')]
    links, tables = 0, 0
    for p in paths:
        doc=p.read_text()
        for link in re.findall(r'\]\(([^)\n]+)\)',doc):
            if link.startswith(('https://','http://','#','mailto:')):
                continue
            assert (p.parent/link.split('#')[0]).is_file(), (p.name,link)
            links+=1
        width=None
        for i,s in enumerate(doc.splitlines(),1):
            if not s.startswith('|'):
                width=None
                continue
            cols=len(re.findall(r'(?<!\\)\|',s))
            if width is None:
                width=cols
                tables+=1
            assert cols==width and s.endswith('|'),(p.name,i,s)
    for p in (ROOT/'code').glob('*.py'):
        compile(p.read_text(), str(p),'exec')
    for folder in (D, P):
        for f in sorted(folder.glob('*.csv')):
            with f.open(newline='') as stream:
                rows = csv.reader(stream)
                head = next(rows)
                assert len(set(head))==len(head),f.name
                for i,r in enumerate(rows,1):
                    assert len(r)==len(head),(f,i,len(r),len(head))
    note=(ROOT/'stands_out.md').read_text()
    ledger=(ROOT/'completeness.md').read_text()
    q=json.loads((ROOT/'codex_research.json').read_text())
    assert len(q)==10 and len(re.findall('^## [0-9]+[.] ',note,re.M))==10
    assert note.split('## 1.')[0].count('\n- ')==8 and note.count('![')==10
    assert len(re.findall(r'^## [1-3][.] ',(ROOT/'confirm_candidates.md').read_text(),re.M))<=3
    for i, item in enumerate(q,1):
        fn=f't{i:02d}'
        assert item==json.loads((P/f'{fn}.json').read_text()) and item['topic']==i
        assert item['n']>0 and item['assets'] and item['headline'] and item['base_rate'] and item['caveat']
        assert isinstance(item['why_rejected'],str)
        assert len(re.findall(r'^\| '+str(i)+r' \|',ledger,re.M))>=6
        for suffix,master in [('',note),('_audit',ledger)]:
            section=(P/f'{fn}{suffix}.md').read_text().strip().replace('](../','](')
            assert section in master,fn
        with Image.open(ROOT/'charts'/f'{fn}.png') as img:
            assert img.format=='PNG' and img.width>=900 and img.height>=400,(fn,img.size)
            img.verify()
        assert note.count(f'](charts/{fn}.png)')==1
    checks=read('market_dates.csv')
    assert checks.key.is_unique
    assert checks[[f'2026-12-{i}' for i in range(22,26)]].notna().all().all()
    print(f'{links} internal links, {tables} Markdown tables, all CSV widths, 10 charts and all digest/section pairs verified.')


def outcomes():
    total=0
    for f in ['t01_splits','t01_quote_splits','t02_stats','t02_expanded_stats','t02_fades',
              't03_stats','t03_matched','t07_splits','t08_splits','t09_splits','t10_splits']:
        q=read(f+'.csv')
        for k in ('','base_','ordinary_','matched_'):
            if k+'n' in q and k+'above' in q:
                z=q[q[k+'n'].notna()]
                assert z[k+'above'].between(0,z[k+'n']).all(),(f,k)
        small=q.n.between(1,10)
        assert q.loc[small,'thin'].eq('THIN').all(),f
        assert q.loc[small,'dates'].notna().all(),f
        assert q.loc[small & (q.base_n>0),'iid_chance_same_or_more_extreme'].between(0,1.000001).all(),f
        total+=len(q)
    print(f'{total:,} split rows checked for valid numerators, thin labels, dates and chance bounds.')


def seasonal_checks():
    """Check thin flags, row locators and one-sided probabilities against raw counts."""
    from scipy.stats import binom
    checked=0
    for fn,tag,num,den,bnum,bden in [
        ('t05_layers','','positive','n','same_season_positive','same_season_n'),
        ('t05_pre','','positive','n','same_season_positive','same_season_n'),
        ('t06_grades','','wrong','n','base_wrong','base_combinations'),
        ('t06_survey_grades','','misses','n','base_misses','base_n'),
        ('t06_pre','turn_','up','turns','all_up','all_n'),
        ('t06_pre','numeric_','numeric_wrong','numeric_n','numeric_all_wrong','numeric_all_n'),
        ('t06_pre','mixed_','mixed_wrong','mixed_calls_n','mixed_all_wrong','mixed_all_n')]:
        x=read(fn+'.csv')
        assert x[num].between(0,x[den]).all() and x[bnum].between(0,x[bden]).all()
        keep=x[den].between(1,10)
        assert x[tag+'thin'].eq('THIN').equals(keep)
        g=x.loc[keep]
        assert (g[tag+'dates'].str.split().str.len()==g[den]).all(),(fn,tag)
        k,n,prob=g[num],g[den],g[bnum]/g[bden]
        expected=np.where(k>=n*prob,binom.sf(k-1,n,prob),binom.cdf(k,n,prob))
        close(g[tag+'iid_chance'],expected,tol=1e-6)
        checked+=len(g)
    print(f'{checked:,} small ranking and forecast cells checked against their dated reference counts.')


def prices():
    n, turns=0,0
    for fn in ['t02_paths','t02_timing_paths','t02_expanded_paths','t02_expanded_delayed_paths',
               't03_paths','t03_timing_paths','t07_marks','t10_paths']:
        table=read(fn+'.csv')
        for key in ('d0','d1','d2','d60'):
            if key not in table:
                continue
            r=table[table[key].notna()]
            assert (r.pre<r[key+'_date']).all() and (r[key+'_date']<='2026-12-25').all(),fn
            bp=r.asset.eq('MGS 10y')
            x,y=r.pre_px,r[key+'_px']
            close(r[key],np.where(bp,100*(y-x),100*(y/x-1)))
            m=r.pre.str[:4]!=r[key+'_date'].str[:4]
            a,b=r[key+'_dec'],r[key+'_jan']
            assert (a.notna()==m).all() and (b.notna()==m).all(),(fn,key)
            close(r.loc[m,key],(a+b+(a*b/100).where(~bp,0))[m])
            n+=len(r)
            turns+=m.sum()
    legs=read('pre_event_turns.csv')
    a,b=legs.iloc[::2].reset_index(drop=True),legs.iloc[1::2].reset_index(drop=True)
    for col in ['file','data_row','field','asset','lookback','unit']:
        assert (a[col]==b[col]).all()
    assert (a.end==b.start).all() and (a.end_mark==b.start_mark).all()
    assert (a.sessions+b.sessions==a.lookback).all() and (a.start.str[:4]<b.end.str[:4]).all()
    close(legs.move, np.where(legs.unit=='bp',100*(legs.end_mark-legs.start_mark),
                              100*(legs.end_mark/legs.start_mark-1)))
    vals=a.move+b.move+(a.move*b.move/100).where(a.unit!='bp',0)
    for (f,field), rows in a.groupby(['file','field']):
        source=read(f)
        close(vals.loc[rows.index],source[field].iloc[rows.data_row-1])
    print(f'{n:,} dated returns reconciled, including {turns:,} year crossings and {len(a):,} additional split run-ups.')


def count(q, expected, **filters):
    for k,v in filters.items():
        q=q[q[k]==v]
    assert len(q)==1,(filters,len(q))
    got=q.iloc[0][['above','n','base_above','base_n']].tolist()
    assert got==list(expected),(filters,got,expected)


def findings():
    delivery=read('t01_delivery.csv')
    late=delivery[delivery.start_ny.eq('2026-12-22')].set_index(['asset','interval'])
    brent=late.loc[('Brent','1h')]
    assert brent.march_equal==brent.common==51 and brent.february_equal==0
    assert late.loc[('Brent','1d'),'february_equal']==3
    assert late.loc[('WTI','1h'),'february_equal']==51
    assert round(100*(brent.march_last/brent.february_last-1),2)==-2.84
    oil=read('t01_oil.csv')
    large=oil[oil.asset.eq('Brent') & oil.gap.ge(1) & oil.half_tue.notna()]
    assert len(large)==10 and (large.tue>=large.gap*.5).sum()==9
    count(read('t01_splits.csv'),(9,10,26,55),asset='Brent',split='gap ≥ 1% vs same condition',metric='half_tue')
    for asset,values in [('Brent',(0,6,1,17)),('WTI',(1,8,2,16))]:
        count(read('t01_splits.csv'), values, asset=asset,
              split='hourly gap ≥ 1% vs same hourly condition',metric='wait_cost')
    count(read('t01_splits.csv'),(1,6,4,17),asset='Brent',
          split='hourly gap ≥ 1% vs same hourly condition',metric='extend')
    for timing,hits,den in [('primary',22,31),('alternate',13,26),('expanded',24,38)]:
        count(read('t02_clock_check.csv'),(hits,den,577,1491),split='all',timing=timing)
    s=read('t03_paths.csv')
    formal=s[(s.asset=='CSI 300')&(s.group=='formal')].dropna(subset=['d2'])
    assert len(formal)==18 and (formal.d2>0).sum()==6
    count(read('t03_stats.csv'),(6,18,1504,2910),asset='CSI 300',split='group formal',metric='d2')
    x=read('t04_optical.csv')
    x=x[(x.leg=='10y')&(x.since==1990)&(x.h==12)&(x.part=='same')].set_index('group')
    assert tuple(x.loc['episodes',['optical_count','optical_n']])==(1,59)
    assert tuple(x.loc['all wide dates',['optical_count','optical_n']])==(29,1276)
    r=read('t05_current.csv')
    assert len(r)==59 and (~r.stale).sum()==57
    x=read('t05_layers.csv')
    row=x[(x.group=='Equities')&(x.entry=='January')&(x.horizon.astype(str)=='20')&(x.rule=='dxy50>0')]
    assert len(row)==1
    row=row.iloc[0]
    assert (row.n-row.positive,row.n,row.same_season_n-row.same_season_positive,row.same_season_n)==(9,10,13,25)
    y=read('t06_grades.csv')
    cols=['wrong','n','base_wrong','base_combinations']
    matched=y[y.matched_fy & y['sample'].eq('YE numeric')].set_index('horizon')
    assert matched.loc[['jan','q1','fy'],cols].values.tolist()==[[3,5,48,100],[4,5,51,100],[3,5,34,100]]
    cal=read('t07_calendar.csv')
    close(cal.surprise, cal.actual-cal.forecast)
    for _,z in cal.groupby('survey'):
        prior=z.surprise.shift().expanding(12)
        close(z.z,(z.surprise-prior.mean())/prior.std())
        assert len(z[z.date.between('2012-01-01','2026-12-25')])==180
    copper=read('t07_copper.csv')
    beats=copper[(copper.actual<50)&(copper.surprise>0)]
    assert (len(copper),len(beats))==(142,12)
    assert tuple((beats[['SHFE','COMEX']]>0).sum())==(9,3)
    assert tuple((copper[['SHFE','COMEX']]>0).sum())==(74,68)
    count(read('t08_splits.csv'),(2,13,2606,5361),group='advance',asset='M1_pct',split='all',metric='D1')
    count(read('t09_splits.csv'),(1,22,2181,4646),asset='IndiaVIX',split='all',metric='d0')
    assert len(read('t09_budgets.csv'))==26
    count(read('t10_splits.csv'),(2,6,1573,3033),asset='MYR vs region',split='core',metric='d2',timing='primary')
    z=read('t10_decomposition.csv')
    for a,b in [('broad','ex_broad'),('regional','ex_region'),('beta_USD','ex_beta')]:
        keep=z[b].notna()
        close(z.USDMYR[keep],(z[a]+z[b])[keep])
    print('All ten main comparisons, PMI consensus standardisation and MYR log decompositions verified.')


if __name__=='__main__':
    files()
    outcomes()
    seasonal_checks()
    prices()
    findings()
