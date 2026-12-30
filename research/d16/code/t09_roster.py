"""Freeze all dated observations and gaps before returning any event changes."""
from io import BytesIO
import re
from zipfile import ZipFile
import numpy as np
from t09_plans import INDO,japan,korea
from t09_inputs import *

# Year of original speech, file, date, net and gross INR tn, numbered PDF page, scope.
IN=[
(2010,'201011','02-26',3.45010,None,12,'net market borrowing'),
(2011,'201112','02-28',3.43,None,24,'excluding separate T-bill line'),
(2012,'201213','03-16',4.79,None,23,'dated securities'),
(2013,'201314','02-28',None,None,1,'speech only'),
(2014,'201415','07-10',None,None,1,'full budget only, first interim absent'),
(2015,'201516','02-28',None,None,1,'speech only'),
(2016,'201617','02-29',None,None,1,'speech only'),
(2017,'201718','02-01',3.48,None,26,'after buybacks'),
(2018,'201819','02-01',None,None,1,'speech only'),
(2019,'201920(I)','02-01',None,None,1,'interim, wire ccbf04340a is indicative only'),
(2020,'202021','02-01',5.36,None,33,'net against 4.99 revised for prior FY'),
(2021,'202122','02-01',None,12.,29,'approx market borrowing'),
(2022,'202223','02-01',None,14.5,1,'round gross from 805e24f665'),
(2023,'2023_24','02-01',11.8,15.4,30,'dated securities, rounded as in speech'),
(2024,'2024_25(I)','02-01',11.75,14.13,28,'interim, before July revision'),
(2025,'2025_26','02-01',11.54,14.82,23,'dated securities'),
(2026,'2026_27','02-01',11.7,17.2,23,'dated securities')]


def india(q):
    rows=[]
    for year,key,mm,net,gross,page,terms in IN:
        dt=pd.Timestamp(str(year)+'-'+mm)
        fn='in_bs'+key+'.json'
        doc=json.loads((C/fn).read_text())
        parts={p['page_number']:' '.join(p['text'].split()) for p in doc['pages']}
        assert dt.strftime('%B %-d, %Y') in ' '.join(parts.values())[:2000],dt
        if net:
            assert ('3,45,010' if year==2010 else str(net)) in parts[page]
        if gross:
            if year==2022: assert '14.5' in q[q.article_id.str.startswith('805e24f665')].headline.item()
            else: assert str(gross).removesuffix('.0') in parts[page]
        rows.append(dict(country='IN',unit='INR tn',fy=year,date=str(dt.date()),net=net,gross=gross,
                         quality='plan' if net or gross else 'budget',source=fn,source2='PDF p'+str(page),
                         net_basis='net market borrowing' if net else '',terms=terms))
    i=pd.DataFrame(rows)
    for c in ['net','gross']:
        i['prior_'+c]=i[c].shift()
        i['change_'+c]=i[c].diff().round(7)
    i.to_csv(O/'t09_india.csv',index=False,float_format='%.8g')
    return i


def reports(q):
    archived=pd.read_csv(C/'reuters.csv')
    recent=pd.read_csv(C/'chinese.csv')
    old=pd.read_csv(BytesIO(blob(D08,'research/d08/code/t09_calendar.csv')))
    rows=[]
    def add(iso,dt,code,role,note,gross=None,net=None):
        if isinstance(code,int):
            r=archived[archived.file.eq(int(dt.replace('-',''))) & archived.line.eq(code)].iloc[0]
            ref='Reuters archive line '+str(code)
            identifier=r.id.split('/')[-1]
        elif code.startswith('zh'):
            r=recent[recent.id.eq(code[2:])].iloc[0]
            assert r.day==dt
            ref=r.source
            identifier=r.id
        else:
            r=q[q.article_id.str.startswith(code)].iloc[0]
            assert dt==r.publication_day
            ref='v7 '+r.provider
            identifier=r.article_id
            if iso=='DE':assert identifier in old.article_id.to_list()
        fiscal=int(dt[:4])+int(iso!='UK')
        unit={'DE':'EUR bn','UK':'GBP bn','IT':'EUR bn','ID':'IDR tn','KR':'KRW tn'}[iso]
        if iso=='ID' and dt=='2018-12-03':unit='USD bn'
        rows.append(dict(country=iso,date=dt,fy=fiscal,gross=gross,net=net,unit=unit,terms=note,
                         source=ref,source2=identifier,quality=role))
    add('DE','2010-12-16',39883,'report','December programme',302)
    add('DE','2015-12-17',26063,'component','report file 17th, identifier 16th. Excluded from annual comparison')
    add('DE','2017-12-19','3deb273dbe','report','capital market borrowing raised')
    add('DE','2019-12-19','12de107452','component','2020 green issue only')
    add('DE','2020-12-17','310646ec34','report','ceiling',471)
    add('DE','2021-12-16','17f4291a36','report','approximate',410)
    add('DE','2022-12-14','2ac6f02b5d','report','record gross')
    add('DE','2023-12-19','2eef4aae7c','report','gross reduced')
    add('DE','2025-12-18','edc5c7a6d5','report','record gross')
    add('DE','2026-12-17','zh1pouo0b','report','approximate, ECB decision on same day',596)
    add('UK','2010-03-24',21593,'report','gilt issuance',187.3)
    add('UK','2011-03-23',23303,'report','gilt issuance',169)
    add('UK','2014-03-19',17233,'report','gilt issuance',128.4)
    add('UK','2020-03-11','612e6c74','report','first financing remit, agency sees upside risk')
    add('UK','2021-03-03','686b50c2','budget','forecast update only')
    add('UK','2022-03-23','1e13ac96','report','gilt programme reduced, index-linked cut')
    add('UK','2023-03-15','3611f673','budget','budget only. Prior dealer headlines differ')
    add('UK','2024-03-06','5a76b6c7','component','DMO long issuance comment on budget day')
    add('UK','2025-03-26','9d429dc7','budget','budget update only')
    add('UK','2026-03-03','5ce30a98','report','long-dated issuance down to 21-year low, share unverified')
    add('IT','2014-12-24',14743,'component','USD option only. Report file 24th, identifier 23rd')
    add('IT','2019-12-05','3f3609e2','component','planned green debut only')
    add('ID','2010-08-16',33043,'report','proposed bond sales, gross line 31413',209.5,125.5)
    add('ID','2018-12-03','da0698ea','component','foreign-currency programme only',8.4)
    for dt,code in [('2016-08-16','6067d499'),('2017-08-16','cc4fa3f9'),('2021-08-16','7674ea6f'),
                    ('2022-08-16','2aec759f'),('2023-08-16','6474bc28'),('2024-08-16','aba40f53'),('2025-08-15','659bdb93')]:
        add('ID',dt,code,'budget','proposed budget, annual SBN date unverified')
    add('KR','2020-09-01','zh204','component','proposed budget ceiling, final annual plan unverified',172.9)
    g=pd.DataFrame(rows).sort_values(['country','fy'])
    for iso,b in g.groupby('country'):
        b=b[b.quality.eq('report')].set_index('fy')
        for year,r in b.iterrows():
            if year-1 in b.index:
                ix=(g.country==iso) & g.fy.eq(year)
                g.loc[ix,'prior_gross']=b.loc[year-1,'gross']
                g.loc[ix,'change_gross']=r.gross-b.loc[year-1,'gross']
    return g


def leads():
    src=get('indo.zip','https://codeload.github.com/soonhokwonjb-del/indo-briefings/zip/'+INDO)
    with ZipFile(src) as z:
        body=z.read('indo-briefings-'+INDO+'/2026-12-24.md').decode()
        assert '국채 순발행 목표 Rp 833.69조 (2026년 Rp 799.5조)' in body
    txt=pd.read_csv(C/'english.csv')
    assert all(txt.article_id.str.startswith(i).sum()==1 for i in ['88b41ca4','88791f5c','9bb5bdce','ccbf04340','805e24f66','3aaa7a5b'])
    assert '11.63' in (C/'in_bs2024_25.json').read_text()
    assert '4.25' in (C/'in_bs201718.json').read_text()


def freeze():
    leads()
    q=pd.read_csv(C/'english.csv')
    a=pd.concat([korea(),japan(),india(q),reports(q)],ignore_index=True)
    a=a.sort_values(['country','date']).reset_index(drop=True)
    assert not a.duplicated(['country','fy']).any()
    a['annual']=a.quality.isin(['plan','report'])
    a['share_cut']=np.select([a.change_long_pct.lt(0),a.change_long_pct.gt(0),a.change_long_pct.eq(0)],['cut','raise','flat'],default='unknown')
    a['survey']='no authenticated survey median'
    dst=O/'t09_roster.csv'
    a.to_csv(dst,index=False,float_format='%.9g')
    grid=pd.MultiIndex.from_product([sorted(a.country.unique()),range(2010,2027)],names=['country','announcement_year'])
    g=a.assign(announcement_year=a.date.str[:4].astype(int)).groupby(['country','announcement_year']).apply(
            lambda x:' | '.join(f'{r.date} {r.quality} FY{r.fy}' for r in x.itertuples()),include_groups=False)
    g.reindex(grid,fill_value='no dated observation').to_csv(O/'t09_grid.csv',header=['observation'])
    print(a.groupby(['country','quality']).size())
    print(sha256(dst.read_bytes()).hexdigest())


if __name__=='__main__':freeze()
