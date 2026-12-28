"""Live filings only. Preserve the 01_events, 01_cases and reaction panels unchanged.

Archives cite official pages. The archive's analyst checked them, we did not.
The stock/flow arithmetic concerns new claims. It does not convert a dollar
payout into a number of initial or continuing claims.
"""
import io
import numpy as np
import pandas as pd
from common import get,ROOT

D=ROOT/'tables'
U=('https://raw.githubusercontent.com/primeobsession/isitahack-dot-com/'
   '485596108ec02a7abe2910b55f74ec0b1b0176a9/data/incidents/'
   '2026-12-state-unemployment-systems-cyberattacks/')
# As reported on the given dates, not a representation of service today.
REGISTER = [
 ('MD','2026-12-24','058','New intake unavailable. Existing claims can certify via other site, phone or in person.'),
 ('ME','2026-12-19','065 066','Phone only for claims and weekly certifications. Delay possible, no proof of lost filings.'),
 ('CT','2026-12-24','052 072 074','Planned relaunch postponed. Continuing and reopened claims by phone. Payments to some due 28 Dec. New intake unclear.'),
 ('KS','2026-12-22','067 075','Certifications available, payments restarted 21 Dec. New phone intake proposed for 23 Dec, implementation unknown.'),
 ('NJ','2026-12-24','018 047 073','Early conflicting reports. Later agency page recorded fully restored, new and existing applications accepted.'),
 ('GA','2026-12-21','062 071','Back online with payments processing.'),
 ('MS','2026-12-14','049','Offline per earlier notice. No recent verification.'),
 ('MO','2026-12-12','047','Offline per AP, later status unknown.'),
 ('TX','2026-12-12','007 047','Emergency maintenance and reported outage. Later status unknown.'),
 ('WI','2026-12-12','007 047','Return reported by AP.'),
 ('PA','2026-12-11','025 045','Vendor problems and reported return. Timing in citations.'),
 ('LA','2026-12-10','042','Intermittent service.'),
 ('CO','2026-12-10','031','Past shutdown reported. Later status unknown.'),
 ('UT','2026-12-09','024','Possible payment delays. No inference for new filings.'),
 ('NY','2026-12-11','040','Reported available.'),
 ('MI','2026-12-10','032','Planned work described as unrelated.'),
 ('SD','2026-12-10','029','Website return reported.'),
 ('SC','2026-12-09','023','Tax system restoration, not a count of unemployment claims.'),
 ('TN','2026-12-11','039','Website problem notice. No proof of blocked new intake.')]
GROUPS={'Maryland':['MD'],'Maryland and Connecticut':['MD','CT'],
        'Four restricted systems':['MD','CT','KS','ME']}
# First affected reference Saturday, by *release*. Entire partial weeks are stressed.
START={'MD':'2026-12-17','KS':'2026-12-17','CT':'2026-12-23','ME':'2026-12-23'}


def load(k):
    return pd.read_csv(io.BytesIO(get(U+k+'.csv','current_ui_'+k+'.csv')),dtype=str).fillna('')


def main():
    claims=load('claims').set_index('claim_id')
    docs=load('sources').set_index('source_id')
    assert len(claims)==75 and len(docs)==53
    checks=load('timeline')
    assert len(checks)==32 and len(load('update_log'))==54
    assert 'takes no new claims' in claims.at['c058','summary']
    assert 'only by phone' in claims.at['c066','summary']
    assert 'fully restored' in claims.at['c073','summary']
    assert 'continuing and re-opened' in claims.at['c072','summary']
    items=[]
    s=pd.read_csv(D/'01_stress.csv').query("series=='initial_claims' and target_release=='2026-12-31'").set_index('state')
    for state,asof,ids,reading in REGISTER:
        for claim in ids.split():
            for doc in claims.at['c'+claim,'source_ids'].split(';'):
                d=docs.loc[doc]
                items.append(dict(state=state,report_context=asof,reading=reading,claim_id='c'+claim,source_id=doc,
                                  agency_or_outlet=d.source_name,document_date=d.source_date,
                                  archive_check=d.retrieved_at,original_url=d.source_url,
                                  archive_url=U+'claims.csv',direct_check=False,net_initial_effect='unknown',
                                  average_share_pct=s.at[state,'avg_share_pct'],low_k=s.at[state,'min_pressure_k'],
                                  high_k=s.at[state,'max_pressure_k']))
    pd.DataFrame(items).to_csv(D/'01_service_matrix.csv',index=False)
    p=pd.read_csv(D/'01_stress_paths.csv')
    p=p[p.series.eq('initial_claims') & p.state.isin(START)].copy()
    p=p[p.target_release>=p.state.map(START)]
    records=[]
    for key,members in GROUPS.items():
        frame=p[p.state.isin(members)]
        for season,r in frame.groupby('season'):
            for date in sorted(set(r.target_release)):
                if date<'2026-12-31':
                    continue
                current=r[r.target_release==date]
                prior=r[r.target_release<date]
                assert len(current)==len(members) and current.sa_multiplier.nunique()==1
                factor=current.sa_multiplier.iloc[0]
                amounts=prior.groupby(prior.target_release.str[:4]).held_nsa_k.sum()*factor
                records.append(dict(scenario=key,season=season,release=date,week_end=pd.Timestamp(date)-pd.Timedelta(days=5),
                                    weighted_share=current.share_pct.sum(),omitted_k=-current.gross_at_anchor_k.sum(),
                                    cleared_dec_k=amounts.get('2026',0),cleared_jan_k=amounts.get('2027',0),
                                    cleared_all_k=amounts.sum(),estimated_k=0))
    r=pd.DataFrame(records)
    assert len(r)==75 and np.allclose(r.cleared_all_k,r.cleared_jan_k+r.cleared_dec_k)
    r.to_csv(D/'01_intake_paths.csv',index=False,date_format='%Y-%m-%d',float_format='%.7g')
    stats=r.groupby(['scenario','release'],sort=False,as_index=False).agg(
        n=('season','size'),mean_share=('weighted_share','mean'),worst_omission_k=('omitted_k','min'),
        smallest_omission_k=('omitted_k','max'),max_clearance_k=('cleared_all_k','max'))
    peak=r.loc[r.groupby(['scenario','release']).cleared_all_k.idxmax(),
               ['scenario','release','season','cleared_dec_k','cleared_jan_k']]
    stats=stats.merge(peak,on=['scenario','release'],validate='1:1')
    stats.to_csv(D/'01_intake.csv',index=False,float_format='%.7g')
    print(stats.round(2).to_string(index=False))

if __name__=='__main__':
    main()
