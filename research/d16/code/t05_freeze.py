"""Freeze calendars, lagged and closing states before creating outcomes. C12 + D15."""
from bs4 import BeautifulSoup
from hashlib import sha256
import json
import struct
import re
import zstandard as zstd
import pandas_market_calendars as pmc
from t05_inputs import ROOT,OUT
from common import (pd,np,BytesIO,blob,C12,END,AUDIT,NY,state,tff,long_usdjpy,y2,y10,CACHE)

NYX = pmc.get_calendar('NYSE').valid_days('1996-12-31', END).tz_localize(None)
CODES={'HY':None,'VIX':'1170E1','RUT':'239742','BKX':None,'USDJPY':'097741',
       'AUDJPY':'232741','Y10':'043602','VVIX':None,'SPX':'13874A','DXY':'098662'}
YEARS=NYX.year
SPAN=pd.Timedelta(days=1)
FILE=ROOT/'panel.pkl'


def yahoo(name):
    raw,=json.loads((ROOT/(name+'.json')).read_text())['chart']['result']
    stamp=pd.to_datetime(raw['timestamp'],utc=True,unit='s').tz_convert(NY)
    x=pd.Series(raw['indicators']['quote'][0]['close'],index=stamp)
    if name in ('AUDUSD','AUDJPY'):
        x=x[(stamp.hour==16)&(stamp.minute==0)&(stamp.second==0)]
        x.index=x.index.tz_localize(None).normalize()
        return x.loc[:END]
    x.index=stamp.tz_localize(None).normalize()
    assert x.index.is_unique
    return x.reindex(NYX).round(2)


def credit():
    old=pd.read_csv(ROOT/'BAMLH0A0HYM2.csv',na_values='.',index_col='DATE').iloc[:,0]
    new=pd.DataFrame(json.loads((ROOT/'fred29.json').read_text())['series']['BAMLH0A0HYM2']).set_index('d').v
    assert 'BAMLH0A0HYM2' in (ROOT/'stress_README.md').read_text()
    last=pd.Series(dict(json.loads((ROOT/'stress.json').read_text())['series']['hy'])).loc[:str(END.date())]
    for a,b,n in [(old,new,213),(new,last,261)]:
        obs=(a-b).dropna()
        assert len(obs)==n and obs.abs().max()==0
    x=last.combine_first(new).combine_first(old)
    x.index=pd.to_datetime(x.index)
    return x.reindex(NYX).round(2)


def early_aud():
    """C12 early_fx.mt4 with NY 16:00-16:59 minute closes only."""
    data=(ROOT/'qhs_AUDUSD.qhs4').read_bytes()
    head=(ROOT/'qhs_xquotes_dictionary_candles.hpp').read_text()
    dictionary=bytes(int(c,16) for c in re.findall(r'0x([0-9A-Fa-f]{2})',head))
    decompressor=zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    offset,=struct.unpack_from('<I',data)
    n,=struct.unpack_from('<I',data,offset)
    assert offset+8+n*10==len(data)
    values={}
    for day,size,start in struct.iter_unpack('<HII',data[offset+4:-4]):
        d=pd.Timestamp(day,unit='D')
        if d.year<1999 or d.year>2005 or d.weekday()>=5:
            continue
        b=np.frombuffer(decompressor.decompress(data[start:start+size]),dtype='<u4').reshape(1440,4)
        t=(d+pd.Timedelta(hours=17)).tz_localize(NY).tz_convert('UTC').hour*60
        block=b[t-60:t,3]
        if block.any():
            values[d]=block[block>0][-1]/100000
    return pd.Series(values)


def cross(jpy):
    src=pd.concat([pd.read_parquet(p) for p in sorted(ROOT.glob('OANDA*parquet'))])
    stamp=pd.to_datetime(src.time,unit='s',utc=True).dt.tz_convert(NY)
    assert stamp.dt.hour.eq(17).all()
    good=src.volume.gt(0)&src.close.between(src.low,src.high)&src.high.gt(src.low)
    aud=pd.Series(src.close.values,index=(stamp.dt.tz_localize(None).dt.normalize()+SPAN).values).where(good.values)
    early=early_aud()
    recent=yahoo('AUDUSD')
    for v in (early,recent):
        overlap=(aud/v-1).dropna().abs()
        assert len(overlap)>240 and overlap.quantile(.95)<.002,(len(overlap),overlap.describe())
    # Source 2 on dated early blanks. Use direct cross at the H1 transition.
    aud=aud.combine_first(early)
    aud=pd.concat([aud.loc[:'2026-09-30'],recent.loc['2026-10-01':END]]).reindex(jpy.index)
    calc=aud*jpy
    direct=yahoo('AUDJPY')
    errors=(calc/direct-1).dropna().abs()
    assert len(errors)>350 and errors.quantile(.95)<.002
    out=calc.copy()
    out.loc['2026-10-01':]=direct.reindex(out.loc['2026-10-01':].index)
    return out,aud


def get_levels():
    table={a:yahoo(a) for a in ('VIX','VVIX','SPX','DXY','RUT','BKX')}
    table.update(HY=credit(),USDJPY=long_usdjpy(),Y10=y10(),Y2=y2())
    table['AUDJPY'],table['AUDUSD']=cross(table['USDJPY'])
    return table


def intermeeting(fed):
    """Add Fed changes absent from scheduled C12 calendar. Effective dates on Fed page."""
    extra={}
    for file in ('openmarket.htm','openmarket_archive.htm'):
        doc=BeautifulSoup((ROOT/file).read_text(),'html.parser')
        for tab in doc.select('table'):
            yr=int(tab.find_previous(['h2','h3','h4','strong','h5']).get_text(strip=True))
            if yr<2000:
                continue
            for row in tab.select('tr'):
                cells=[v.get_text(strip=True) for v in row.select('td')]
                if not cells:
                    continue
                date=pd.Timestamp(re.sub('[^a-zA-Z0-9 ]','',cells[0])+' '+str(yr))
                delta=int(cells[1]) if cells[1] not in ('0','...') else -int(cells[2].split('-')[0])
                overlap=fed.loc[date-SPAN:date]
                if not len(overlap):
                    extra[date]=delta
                else:
                    assert (np.sign(overlap)==np.sign(delta)).any(),(date,delta,overlap)
    print('Fed additions',extra,flush=True)
    return pd.concat([fed,pd.Series(extra)]).sort_index()


def audit(table):
    summary=[]
    for k,x in table.items():
        z=x.reindex(NYX)
        for t in AUDIT:
            status=('closed' if t not in NYX else 'blank' if pd.isna(z.get(t)) else 'mark')
            summary.append((k,x.first_valid_index(),x.last_valid_index(),t,z.get(t),status,None))
    for c in [x for x in CODES.values() if x]+['23977A']:
        tft=tff(c)
        for t in AUDIT:
            z=tft.loc[:t].iloc[-1]
            if c=='23977A':
                summary.append(('TFF '+c,tft.index.min(),tft.index.max(),t,None,'retired',None))
                continue
            summary.append(('TFF '+c,tft.index.min(),tft.index.max(),t,z.pos,
                           'release' if t in tft.index else 'last released',z.obs))
    fed=pd.read_csv(BytesIO(blob(C12,'research/c12/events.csv')),parse_dates=['date'])
    fed=fed[fed.event.eq('US_FED')].set_index('date').sort_index().delivered_bp
    assert fed.index.is_unique and fed.index[-1]==pd.Timestamp('2026-12-09')
    fed=intermeeting(fed)
    fed.to_csv(OUT/'t05_policy.csv',index_label='date',header=['decision_bp'])
    for t in AUDIT:
        summary.append(('Fed decision',fed.index.min(),fed.index.max(),t,fed.asof(t),'last decision',fed.loc[:t].index.max()))
    pd.DataFrame(summary,columns=['series','first','last','date','value','status','observation_date']).to_csv(
        OUT/'t05_audit.csv',index=False,float_format='%.7f')
    return fed


def price_states(table):
    out={}
    for name,c in CODES.items():
        x=table[name]
        v=state(x,c,yield_asset=name in ('HY','Y10'))
        if name=='RUT':
            switch=pd.Timestamp('2017-12-01')
            old=tff('23977A')
            z=old[['pos','pctile']].reindex(x.index,method='ffill',tolerance=pd.Timedelta('60d'))
            v.loc[v.index<switch,['pos','pctile']]=z.loc[z.index<switch]
        # Last native close strictly before NYSE trigger, including FX-only dates.
        z=v.reindex(NYX-SPAN,method='ffill',tolerance=pd.Timedelta('5d'))
        z.index=NYX
        z.insert(0,'pre_date',pd.Series(x.index,index=x.index).reindex(NYX-SPAN,method='ffill',
                tolerance=pd.Timedelta('5d')).values)
        z['date']=NYX
        out[name]=z
    return out


def freeze():
    levels=get_levels()
    shared=[]
    for z in sorted(CACHE.glob('*.meta')):
        if re.match('back.zip|JPYH1.json|h10.zip|fed.csv|tff|par-yield|OANDA_USDJPY|USDJPY_PS|dec16.html|dec21.html',z.name):
            shared.append(json.loads(z.read_text()))
    pd.DataFrame(shared).to_csv(OUT/'t05_common.csv',index=False)
    fed=audit(levels)
    pre=price_states(levels)
    p=pd.DataFrame(levels,index=NYX)
    r=p.HY.rolling(756)
    # Known ranks with full grid, and deterministic worst-case bounds otherwise.
    # A missing past value can contribute zero or one. No compression of the grid.
    missing=756-r.count()
    lower=p.HY.fillna(1e6).rolling(756).rank(method='average').where(p.HY.notna())/756
    upper=lower+missing/756
    assert p.HY.max()<1e6 and ((upper-lower).dropna()>=0).all()
    p['rank_exact']=r.rank(pct=True)
    p['rank_lo']=lower
    p['rank_hi']=upper
    p['VIX_med']=p.VIX.rolling(252).median()
    p['VVIX_low']=p.VVIX.rolling(252).min()
    wide=lower.ge(.85).where(lower.ge(.85)|upper.lt(.85)).astype('boolean')
    wide_strict=p.rank_exact.ge(.85).where(p.rank_exact.notna()).astype('boolean')
    quiet=p.VIX.lt(p.VIX_med).where(p.VIX_med.notna()).astype('boolean')
    low=p.VVIX.eq(p.VVIX_low).where(p.VVIX_low.notna()).astype('boolean')
    # Eligibility requires every component, even if one false would suffice.
    def both(a,b):
        return (a&b).where(a.notna()&b.notna())
    joint=both(wide,quiet)
    raw={'wide':wide,'quiet':quiet,'joint':joint,'strict':both(wide_strict,quiet),
         'lowVVIX':low,'jointLow':both(joint,low)}
    yearly=pd.DataFrame({'sessions':p.groupby(YEARS).size()})
    gaps=[]
    for k in levels:
        blanks=p[k].isna()
        yearly[k+'_blank']=blanks.groupby(YEARS).sum()
        for dt in p.index[blanks&(p.index>=p[k].first_valid_index())]:
            gaps.append((k,dt,'bond market closure' if k in ('Y2','Y10') and dt not in levels[k].index else 'unknown'))
    pd.DataFrame(gaps,columns=['series','date','status']).to_csv(OUT/'t05_missing.csv',index=False)
    for k,x in raw.items():
        hist=x.astype(float).shift().rolling(20).sum()
        p[k+'_ok']=x.notna()&hist.notna()
        p[k+'_flag']=x
        p[k+'_start']=(x.fillna(False)&hist.eq(0)).astype(bool)
        for suffix in ('ok','flag','start'):
            col=k+'_'+suffix
            yearly[col]=p[col].groupby(YEARS).sum()
        assert p[k+'_start'].rolling(21).sum().max()==1
    for k in ('SPX','DXY','Y10'):
        x=levels[k]
        p[k+'_ma50']=x.rolling(50).mean().reindex(NYX)
    p['curve_bp']=100*(p.Y10-p.Y2)
    p['decision_bp']=fed.reindex(NYX,method='ffill')
    p['change_bp']=fed[fed.ne(0)].reindex(NYX,method='ffill')
    p['fed_date']=pd.Series(fed.index,index=fed.index).reindex(NYX,method='ffill')
    keep=list(raw)
    yearly.loc[1997:].to_csv(OUT/'t05_years.csv',index_label='year')
    starts=p.filter(regex='_start$').any(axis=1)
    select=['HY','VIX','VVIX','rank_lo','rank_hi','VIX_med','VVIX_low','SPX','SPX_ma50','DXY','DXY_ma50',
            'Y10','Y10_ma50','curve_bp','decision_bp','change_bp','fed_date']
    p.loc[starts,[k+'_start' for k in keep]+select].to_csv(OUT/'t05_cases.csv',index_label='date',float_format='%.6f')
    p.loc['2026-12-01':,select+list(p.filter(regex='_flag$|_start$'))].to_csv(
        OUT/'t05_recent.csv',index_label='date',float_format='%.6f')
    (OUT/'t05_cases.sha256').write_text(sha256((OUT/'t05_cases.csv').read_bytes()).hexdigest()+'  t05_cases.csv\n')
    pd.to_pickle((p,pre,levels),FILE)
    print(yearly.loc[1997:,['sessions','HY_blank','VIX_blank','VVIX_blank','joint_ok','joint_flag',
                            'joint_start','strict_start','jointLow_start']].to_string())
    for k in keep:
        dates=p.index[p[k+'_start']].strftime('%Y-%m-%d')
        print(k,len(dates),list(dates) if k in ('joint','jointLow') else list(dates[-4:]))
    print(p.loc['2026-12-22':,select].to_string())
    print((OUT/'t05_cases.sha256').read_text())


if __name__=='__main__':
    freeze()
