"""Generate the fixed December/January schedule and fillable packet."""
from study import *
from reference import STATES

C45=['es','fr','de','ea','ec',*STATES]
MAP={'ism_m':'M_employment','ism_s':'S_employment'}
LEGS=['oil','gasoline','copper','steel']


def zulu(t):
    return pd.Timestamp(t).tz_convert('UTC').isoformat().replace('+00:00','Z')


def template():
    updates={}
    def add(k,t,u,src,ref=None,poll=None,stamp=None,actual=None,source=None):
        updates[k]=dict(id=k,time_utc=zulu(t),unit=u,actual=actual,print_source=src,
                         consensus=poll,kind='calendar' if pd.notna(poll) else 'absent',
                         poll_utc=zulu(stamp) if pd.notna(poll) else None,poll_source=source)
    for r in read('c21/inputs',True).itertuples():
        code=MAP.get(r.id,r.id)
        add(code,r.time_utc,r.unit,'Dallas Fed' if 'DAL' in code else 'ISM' if 'employment' in code
                else 'BLS' if code in ['AHE','U3','JOLTS','NFP'] else 'ADP' if code=='ADP'
                else 'Challenger' if code=='cuts_yoy' else 'DOL',
                poll=r.consensus,stamp=r.poll_utc,source=r.source if pd.notna(r.consensus) else None,
                actual=8 if code=='M_DAL' else None)
    for r in read('c45/inputs/update',True).query('series in @C45').itertuples():
        agency={'es':'INE','fr':'INSEE','de':'Destatis','ea':'Eurostat','ec':'Eurostat'}.get(r.series,'Land office')
        add(r.series,r.time_utc,r.units,agency,poll=r.consensus,stamp=r.poll_utc,
            source='TV26' if pd.notna(r.consensus) else None)
    x=read('events').query("period=='2026-12'").set_index('release')
    add('Dallas',x.at['Dallas','time_utc'],'index','Dallas Fed',actual=-1.9)
    for k in ['S_DAL_revenue','S_DAL_prices']:
        add(k,updates['S_DAL']['time_utc'],'index','Dallas Fed')
    for k in ['Chicago','M','S',*COMP]:
        add(k,x.at[k,'time_utc'],'index','MNI' if k=='Chicago' else 'ISM',poll=x.at[k,'consensus'],
            stamp='2026-12-26T03:45Z',source='TV26' if pd.notna(x.at[k,'consensus']) else None)
    for k in ['Chicago','es']:
        f=read('A_current').query("release==@k and source=='FF'").iloc[0]
        updates[k].update(consensus=f.quote,poll_utc=zulu(f.stamp),poll_source='FF28')
    for k in ['es','fr','de']:
        for kind in ['core','services']:
            add(k+'_'+kind,updates[k]['time_utc'],'% y/y',updates[k]['print_source'])
    add('e_services',updates['ec']['time_utc'],'% y/y','Eurostat')
    for k in ['NFP_peer1','NFP_peer2']:
        add(k,updates['NFP']['time_utc'],'k','Forecast only')
    for k in LEGS:
        add(k,'2027-01-01T04:59Z','price delta','Dec last liquid close minus Nov last liquid close')
    return pd.DataFrame(updates.values()).sort_values(['time_utc','id']).reset_index(drop=True)


def calendar(form):
    cal=json.load(open(M/'cal28.json'))['events']
    found={r['kind']:r for r in cal if '2027-01-04'<=r['start']<'2027-01-09'}
    bls='https://www.bls.gov/schedule/2027/01_sched_list.htm'
    evidence={
        'NFP':('issuer excerpt','C45 schedule_audit.csv nfp + cal28','Friday, January 08, 2027 | 08:30 AM | Employment Situation for December 2026',bls),
        'JOLTS':('issuer via index','405vzfe_candidate_events_2027.csv','2027-01-05,jolts,10:00,official, BLS JOLTS schedule via search index','https://www.bls.gov/schedule/news_release/jolts.htm'),
        'ea':('issuer day only','supp/paluigi_eurostat_calendar.ics + C45 schedule_audit.csv','DTSTART;VALUE=DATE:20270106 / Flash estimate inflation euro area. FF and TV supply minute.','https://ec.europa.eu/eurostat/news/release-calendar'),
        'es':('calendar only','C45 schedule_audit.csv + FF28','CPI and harmonised entries distinguished. FF 3.7 on national CPI.','https://www.ine.es/'),
        'fr':('calendar only','C45 schedule_audit.csv + TV26','National y/y, separate harmonised release','https://www.insee.fr/'),
        'de':('calendar only','C45 schedule_audit.csv + TV26','National y/y. State clocks separately provisional.','https://www.destatis.de/'),
        'state':('calendar only','C45 inputs/update.csv + TV26','Seven provisional clocks, enter actual sequence when known',''),
        'Dallas':('issue dated','ALFRED Dallas_2026-12 + TV26','Official day, calendar minute','https://www.dallasfed.org/research/surveys/tmos'),
        'Chicago':('calendar only','TV26 + FF28 + FXS','Identical clock with three different estimates',''),
        'ADP':('calendar only','TV26 + FF28 + MFB28','No dated publisher notice recovered','https://adpemploymentreport.com/'),
    }
    for k,kind in [('M','ism_manufacturing'),('S','ism_services')]:
        r=found[kind]
        assert pd.Timestamp(r['start'])==pd.Timestamp(form.set_index('id').at[k,'time_utc'])
        evidence[k]=('issuer notice via dated copy','cal28.json + C19 evidence.md',r['start']+' ISM press release via PR Newswire',r['source_url'])
    assert 'DTSTART;VALUE=DATE:20270106' in (M/'supp/paluigi_eurostat_calendar.ics').read_text()
    out=[]
    for r in form.itertuples():
        parent='state' if r.id in STATES else r.id[0] if r.id in COMP else 'NFP' if r.id in ('AHE','U3') else (
              'ea' if r.id in ('ec','e_services') else r.id)
        if parent not in evidence:
            continue
        status,via,quote,url=evidence[parent]
        t=pd.Timestamp(r.time_utc)
        zone='Europe/Berlin' if parent in ('ea','es','fr','de','state') else NY
        out.append(dict(release=r.id,time_utc=t,local=t.tz_convert(zone),time_sgt=t.tz_convert('Asia/Singapore'),
             status=status,via=via,detail=quote,issuer_reference=url))
    save('calendar',out)


if __name__=='__main__':
    form=template()
    calendar(form)
    if not (ROOT/'inputs.csv').exists():
        form.to_csv(ROOT/'inputs.csv',index=False,float_format='%.9g')
