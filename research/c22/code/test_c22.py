"""Offline regression and leakage checks. Run with python code/test_c22.py."""
from hashlib import sha256
from io import StringIO
import json
import unittest

import numpy as np
import pandas as pd

import lean_engine as eng
from crosschecks import weekly
from design import CUTOFF, N, ROOT, RULES
from replay import read
from run_lean import ORDER, evaluate, load_inputs, template
from transforms import rounding_class
from vintages import verify


def update(values, changes=None):
    x=template().fillna('').astype(str).set_index('key')
    for key,v in values.items():
        x.loc[key,['value','available_utc','source']]=[str(v),CUTOFF,'synthetic check']
    for key,col,value in changes or []:
        x.loc[key,col]=value
    return StringIO(x.to_csv())


class DataChecks(unittest.TestCase):
    def test_task_and_sources(self):
        task=ROOT.parents[1]/'astra_tasks'/'C22_cpi_gdp_lean_2026-12-26.md'
        if task.is_file():
            self.assertEqual(sha256(task.read_bytes()).hexdigest(),
                             '5350e7fd738acf41d416c21a9c4cb2ea04344dfbc2950093f76dc4a3117cd161')
        verify()
        self.assertEqual(len(weekly()),892)
        self.assertEqual(len(read('gas_revisions')),2)
        q=read('release_precision').dropna(subset=['unrounded'])
        self.assertTrue((abs(q.actual-q.unrounded)<.050001).all())
        g=read('gdp_precision')
        self.assertEqual((len(g),g.track.count()),(80,50))
        self.assertTrue(((g.actual-.05<=g.hi)&(g.actual+.05>=g.lo)).all())

    def test_vintages_and_time(self):
        z=read('dated_nowcasts')
        self.assertTrue((z.time_utc<=z.cutoff_utc).all())
        self.assertTrue((z.time_utc<z.target_utc).all())
        self.assertTrue(z[z.series.str.startswith('cle_')].age_days.between(1,7).all())
        y=read('last_inputs')
        self.assertTrue((y.time_utc<y.time_utc_target).all())
        self.assertFalse((y.vintage.eq('revised')&~y.model.str.endswith('_revised')).any())
        t=read('targets')
        self.assertFalse(t.duplicated(['release','period']).any())
        self.assertTrue(((t.time_utc>CUTOFF)==t.actual.isna()).all())
        self.assertTrue((read('features').time_utc<=CUTOFF).all())
        self.assertTrue(read('calendar').sgt.str.endswith('21:30:00+08:00').all())
        self.assertTrue(read('poll_checks').poll.isna().all())

    def test_cutoff_injection(self):
        t=read('targets').query('release=="core_m"').reset_index(drop=True)
        f=read('features').query('series=="cle_core_m"')
        # A spurious signal published exactly at or after a print must be invisible.
        fake=f.merge(t[['period','time_utc']],on='period',suffixes=('_old',''))
        fake['actual']=1000000.
        fake=fake[f.columns]
        late=fake.assign(time_utc=fake.time_utc+pd.Timedelta(seconds=1))
        after=f.iloc[[-1]].assign(time_utc=pd.Timestamp(CUTOFF)+pd.Timedelta(seconds=1),actual=-999.)
        r=RULES['core_m'][0]
        a,_=eng.walk(t,f,[r],as_of=CUTOFF)
        b,_=eng.walk(t,pd.concat([f,fake,late,after]),[r],as_of=CUTOFF)
        pd.testing.assert_frame_equal(a,b)
        with self.assertRaises(ValueError):
            eng.walk(t,pd.concat([f,f.iloc[[-1]]]),[r],as_of=CUTOFF)
        with self.assertRaises(ValueError):
            eng.clock(pd.Series(['2027-01-13 08:30']))

    def test_gate_and_direction(self):
        w=read('walk')
        mask=(w.ready & (w.raw.abs()>.5*w.rule_sd))
        self.assertTrue((mask==w.lean.ne(0)).all())
        self.assertTrue(np.allclose(w.raw.where(mask,0.),w.correction))
        self.assertTrue(w.loc[w.lean.eq(0),'p'].isna().all())
        self.assertTrue(w.loc[w.lean.ne(0),'p'].between(0,1).all())
        self.assertFalse(w[w.run.ne('all')].time_utc.dt.year.isin([2020,2021]).any())
        d=read('directions')
        self.assertTrue((d.n==d.hits+d.wrong+d.exact).all())
        self.assertTrue((d.n==d.always_above+d.always_below+d.exact).all())
        self.assertTrue(all(len(rules)<=3 for rules in RULES.values()))

    def test_one_family(self):
        x=read('placebo')
        self.assertEqual(len(x),475)
        self.assertTrue(x.draws.eq(N).all())
        p=x.p_shuffle.to_numpy()
        i=np.argsort(p)
        q=np.minimum.accumulate((p[i]*len(p)/np.arange(1,len(p)+1))[::-1])[::-1]
        np.testing.assert_allclose(np.minimum(q,1.),x.q.to_numpy()[i],rtol=1e-9)
        winners=x[x.pass_10pct & x.benchmark.eq('consensus')]
        self.assertEqual(set(zip(winners.release,winners.model,winners.case)),
               {('core_y','diagnostic','month01_1'),('headline_m','gas_unadjusted','full')})
        self.assertFalse(read('grades').query('benchmark=="consensus"').grade.eq('A').any())
        y=read('thin_cases')
        ids=['release','benchmark','model','case']
        self.assertTrue((y.groupby(ids).size()==y.groupby(ids).n.first()).all())
        self.assertTrue(y.n.between(3,10).all())

    def test_survey_labels(self):
        x=read('alternate_polls')
        self.assertFalse(x.duplicated(['release','period']).any())
        g=x.query('release=="gdp" and time_utc.dt.year>=2022')
        self.assertEqual((len(g),g.different.sum(),g.changed_class.sum()),(20,4,0))
        a=read('core_pairs')
        a=a[a.period.str.endswith('-01') & a.surprise_core_y.notna()]
        self.assertEqual((len(a),(a.surprise_core_y>0).sum(),
                          ((a.surprise_core_y>0)&(a.surprise_core_m==0)).sum()),(14,10,3))
        records=json.loads((ROOT/'codex_research.json').read_text())
        fields=set('topic headline n base_rate caveat assets as_of grade why_rejected'.split())
        self.assertTrue(all(fields<=r.keys() for r in records))
        self.assertEqual(len(records),25)

    def test_price_windows(self):
        z=read('market_events')
        self.assertFalse(z.duplicated(['asset','time_utc']).any())
        for col,px in [('m30','p30'),('m60','p60'),('eod','close')]:
            val=np.where(z.asset.eq('TNX'),100*(z[px]-z.start),1e4*(z[px]/z.start-1))
            np.testing.assert_allclose(z[col],val,atol=2e-6,equal_nan=True)
        x=read('clock_checks').query('slice=="control"')
        self.assertEqual(set(x.zone),{'EST','EDT'})
        for key,g in x.groupby(['asset','reference','zone']):
            self.assertGreater(g.loc[g.shift_min==0,'value'].item(),.50,key)
            self.assertEqual(g.loc[g.value.idxmax(),'shift_min'],0,key)
        h=read('gdp_attribution').query('result=="right"').dropna(subset=['TY_m30'])
        self.assertEqual((len(h),int((h.TY_m30>0).sum()),int((h.surprise*h.deflator<0).sum())),(16,4,11))

    def test_key_findings(self):
        y=read('cleveland_winners').query('release=="pce_m" and stage=="final" and clock=="as_available" and part=="since_2022" and side==0').iloc[0]
        self.assertEqual((y.n,y.model,y.poll,y.true_poll,y.right,y.wrong,y.on_poll),(31,2,29,26,2,8,21))
        r=read('rounding_counts').query('part=="full" and release!="gdp"')
        self.assertEqual((r.off_poll.sum(),r.within_half.sum()),(641,0))
        paths=read('yield_event_paths')
        self.assertEqual(set(paths.release.unique()),set(ORDER))
        g=paths.query('release=="gdp" and bucket=="boundary"')
        self.assertEqual(set(g.asset),{'TU','TY'})
        self.assertEqual(set(g.time_utc.dt.strftime('%Y-%m-%d')),{'2017-07-28'})
        self.assertTrue(g.companion_name.eq('deflator').all())
        self.assertTrue((g.m30<0).all() and (g.eod<g.m30).all())
        for value,label in [(.25,'within_half'),(.275,'boundary'),(.276,'other_tenth')]:
            self.assertEqual(rounding_class(.3,.2,value),label)
        self.assertEqual(rounding_class(.2,.2,.21),'exact')
        self.assertEqual(rounding_class(.3,.2,.21),'conflict')


class Updater(unittest.TestCase):
    def test_as_published(self):
        z=evaluate(ROOT/'inputs.csv')
        self.assertEqual(z,json.loads((ROOT/'leans.json').read_text()))
        self.assertEqual([r['release'] for r in z],ORDER)
        for r in z:
            self.assertEqual((r['lean'],r['p'],r['consensus'],r['status']),('none',None,None,'no survey'))
            self.assertTrue(all(k['mechanical']=='none' for k in r['rules']))

    def test_illustrations(self):
        for value,side,p in [(.2,'above',16/37),(.3,'below',29/69)]:
            rows=evaluate(update({'poll_core_m':value,'poll_gdp':2.}))
            d={r['release']:r for r in rows}
            a=d['core_m']
            self.assertEqual(a['day26']['mechanical'],side)
            self.assertAlmostEqual(a['day26']['p'],p)
            self.assertEqual(a['rules'][0]['mechanical'],side)
            self.assertEqual([q['mechanical'] for q in d['gdp']['rules']],['below','above'])
            self.assertAlmostEqual(d['gdp']['day26']['p'],3/8)
            self.assertAlmostEqual(d['gdp']['rules'][0]['p'],10/15)
            self.assertTrue(all(r['lean']=='none' for r in rows))

    def test_invalid_inputs(self):
        key='poll_core_m'
        for change in [('source',''),('source','TV blank'),('value','nan'),('value','inf'),
                       ('available_utc','2026-12-26'),('available_utc','2026-12-27T00:00Z'),
                       ('period','2027-01'),('own_poll','.1')]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                load_inputs(update({key:.2},[(key,*change)]),CUTOFF)
        with self.assertRaises(ValueError):
            load_inputs(update({'ism_s':50}),CUTOFF)
        with self.assertRaises(ValueError):
            load_inputs(update({key:.2},[(key,'available_utc','2027-01-13T13:30Z')]),'2027-01-13T13:30Z')
        with self.assertRaises(ValueError):
            load_inputs(update({'cpi_news':.2},[('cpi_news','available_utc','2027-01-13T13:30Z')]),'2027-01-14T00:00Z')
        with self.assertRaises(ValueError):
            load_inputs(StringIO(pd.concat([template(),template().iloc[:1]]).to_csv(index=False)),CUTOFF)

    def test_expiry_and_upstream(self):
        f=update({'gas_week4':3.4,'poll_headline_m':.1},[('gas_week4','available_utc','2027-01-02T04:59:59Z')])
        a=evaluate(f,'2027-01-03T00:00Z')[0]
        self.assertIsNone(a['rules'][0]['nowcast'])
        self.assertEqual(a['rules'][1]['mechanical'],'below')
        f=update({'cpi_news':.3,'ppi_news':.4,'poll_pce_m':.3},[
            ('cpi_news','available_utc','2027-01-13T13:30Z'),('cpi_news','own_poll','.2'),
            ('ppi_news','available_utc','2027-01-14T13:30Z'),('ppi_news','own_poll','.2')])
        a=evaluate(f,'2027-01-14T13:31Z')
        self.assertTrue(all(r['status']=='expired' for r in a[:4]))
        self.assertEqual(a[4]['rules'][1]['components'],2)
        self.assertEqual(a[4]['rules'][1]['mechanical'],'above')
        self.assertTrue(all(r['status']=='expired' for r in evaluate(ROOT/'inputs.csv','2027-01-28T13:30Z')))


if __name__=='__main__':
    unittest.main(verbosity=2)
