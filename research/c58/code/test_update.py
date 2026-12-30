"""Offline deterministic tests. Every number below outside the pinned packet is synthetic."""
import unittest
from tempfile import TemporaryDirectory
from update import *
from brief import render


def base():
    return pd.read_csv(ROOT/'inputs.csv').set_index('id')


def readback(x,cut):
    with TemporaryDirectory(dir=BASE) as td:
        path=Path(td)/'example.csv'
        x.to_csv(path)
        return checked(path,timestamp(cut))


def example():
    x=base()
    # Each simulated poll comes from a separate dated panel. The survey label is never inferred.
    for k,v in [('es',3.7),('fr',2.9),('de',2.9),('ea',3.7),('ec',2.4),('M',55.),('S',55.3),
                ('M_prices',69.),('initial_31',200.),('continuing_31',1650.),('initial_07',200.),
                ('continuing_07',1700.),('ADP',45),('JOLTS',7.65),('U3',4.),('AHE',.2)]:
        x.loc[k,['consensus','kind','poll_utc','poll_source']]=[v,'survey','2026-12-29T08:00Z','Test fixture']
    for k,v in dict(Chicago=39.,S_DAL=4.,S_DAL_prices=40.,S_DAL_revenue=3.,oil=-1.,gasoline=-.3,copper=-.05,
                    steel=10.,initial_31=190,continuing_31=1530,es=4.,es_core=3.,fr=3.2,de=3.4).items():
        x.at[k,'actual']=v
    for k in STATES:
        x.at[k,'actual']=3.2
    return x


class Packet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure()

    def test_reject(self):
        for k,field,value in [('AHE','unit','k'),('es','actual',0.),('NFP','poll_utc','2027-01-08T13:30Z'),
                ('Chicago','consensus',31.),('NFP','kind','survey'),('U3','time_utc','2027-01-08 13:30'),
                ('M_DAL','actual',5),('U3','consensus',np.inf),('JOLTS','poll_utc','2026-12-30T10:00Z'),
                ('M_orders','time_utc','2027-01-05T15:02Z'),('M_prices','kind','model')]:
            x=base()
            x.at[k,field]=value
            with self.assertRaises(ValueError,msg=k+'/'+field):
                readback(x,CUT)
        with self.assertRaises(ValueError):
            readback(base().drop('JOLTS'),CUT)

    def run_cut(self,x,cut):
        result=calculate(readback(x,cut),timestamp(cut),True)
        r,findings,doc=render(result)
        self.assertTrue(all(v['scenario'] for v in r+findings))
        self.assertTrue(all(v['lean']=='none' for v in r if v['status']!='pending' or not v['verified_consensus']))
        self.assertIn('Scenario',doc)
        json.dumps(clean([result,r,findings]),allow_nan=False)
        return result,{z['release']:z for z in r}

    def test_replay(self):
        baseline=json.loads((T/'update_detail.json').read_text())
        self.assertEqual(baseline,calculate(checked(ROOT/'inputs.csv',CUT),CUT))
        data,findings,doc=render(baseline)
        self.assertEqual(data,json.loads((ROOT/'leans.json').read_text()))
        self.assertEqual(findings,json.loads((ROOT/'codex_research.json').read_text()))
        self.assertEqual(doc,(ROOT/'brief.md').read_text())
        self.assertTrue(all(v['lean']=='none' for v in data))
        for item in data:
            if item['release'] in COMP and 'Missing reporters' in item['why_rejected']:
                self.assertEqual(item['mechanical'],'none')
            if item['release'] in JOBS:
                self.assertTrue(all(timestamp(x['time_utc']) < timestamp(item['time_utc']) for x in item['inputs']))
        self.assertEqual((baseline['factory']['Chicago_trigger']['last_below'],
                          baseline['factory']['Chicago_trigger']['first_above']),(40.4,79.4))
        self.assertAlmostEqual(baseline['factory']['ISM']['M']['forecast'],-.155805228,7)
        self.assertTrue(all(r['id']!='S_DAL' or r['actual'] is None for r in baseline['inputs']))

    def test_sequence(self):
        x=example()
        x.loc['NFP',['consensus','kind','poll_utc','poll_source']]=[65,'survey','2026-12-29T08:00Z','First payroll survey']
        x.loc['NFP_peer1',['consensus','kind','poll_utc','poll_source']]=[73,'survey','2026-12-29T08:00Z','Second payroll survey']
        cutoff='2027-01-05T13:10Z'
        first,rows=self.run_cut(x,cutoff)
        rendered=render(first)[2]
        self.assertNotIn('German states ×7',rendered)
        self.assertIn('Bavaria',rendered)
        self.assertIn('Estimate 67.83 against 69.',rendered)
        self.assertEqual(rows['Chicago']['status'],'printed')
        self.assertEqual(rows['M']['mechanical'],'below')
        self.assertEqual(rows['M']['lean'],'none')
        self.assertEqual(rows['M_prices']['lean'],'below')
        self.assertEqual(rows['ec']['lean'],'above')
        self.assertEqual(rows['ea']['lean'],'above')
        self.assertEqual(rows['AHE']['n'],47)
        self.assertEqual(rows['S_employment']['mechanical'],'above')
        self.assertEqual(first['macro']['unemployment'][0]['poll'],4.)
        self.assertEqual(first['macro']['spread']['selected']['bucket'],'0_100_wide')
        self.assertEqual(first['macro']['national_changes']['es_core'],.4)
        self.assertTrue(first['macro']['three_valid'] and first['macro']['three_beats'])
        self.assertEqual(first['us']['updates']['initial_31'],'NFP,ADP')
        self.assertEqual(first['us']['updates']['M_DAL'],'ADP,NFP')
        for k,v in {'M':51.,'M_employment':48.,'M_prices':61.,'M_orders':49.,'JOLTS':7.50}.items():
            x.at[k,'actual']=v
        second,after=self.run_cut(x,'2027-01-05T15:01Z')
        self.assertNotIn('component worth tracking',render(second)[2])
        self.assertIn('M prices paid 61 (error -8)',render(second)[2])
        self.assertEqual(after['M_prices']['surprise'],-8.)
        self.assertEqual(after['M_prices']['lean'],'none')
        self.assertEqual(rows['M']['raw'],after['M']['raw'])
        self.assertNotEqual(rows['S']['raw'],after['S']['raw'])
        self.assertEqual(second['us']['updates']['JOLTS'],'NFP')
        self.assertEqual(second['us']['updates']['ism_m'],'ADP,NFP')
        for k,v in {'ADP':20.,'S':54.,'S_employment':49.,'initial_07':210.,'continuing_07':1750.,
                    'cuts_yoy':10.,'ea':3.4,'ec':2.1}.items():
            x.at[k,'actual']=v
        third,last=self.run_cut(x,'2027-01-07T15:01Z')
        self.assertNotEqual(after['NFP']['raw'],last['NFP']['raw'])
        self.assertEqual(third['us']['updates']['ADP'],'NFP')
        self.assertEqual(third['us']['updates']['ism_s'],'NFP')
        self.assertEqual(third['us']['updates']['continuing_07'],'NFP,U3')
        self.assertEqual(last['ADP']['raw'],after['ADP']['raw'])
        self.assertEqual(last['ea']['status'],'printed')
        self.assertEqual(last['NFP']['status'],'pending')
        x.at['ADP','time_utc']=x.at['NFP','time_utc']
        x.at['JOLTS','time_utc']=x.at['NFP','time_utc']
        x.at['NFP','actual']=60.
        fourth,end=self.run_cut(x,'2027-01-08T13:31Z')
        self.assertEqual(fourth['us']['updates']['ADP'],'no later eligible target')
        self.assertEqual(fourth['us']['updates']['JOLTS'],'no later eligible target')
        self.assertEqual(end['NFP']['surprise'],-5.)
        self.assertTrue(all(r['lean']=='none' for r in end.values()))
        self.assertNotIn('share below is',render(fourth)[2])
        self.assertIn('Payrolls 60 (error -5)',render(fourth)[2])

    def test_final_legs(self):
        x=example()
        for key in ('copper','steel'):
            x.at[key,'actual']=np.nan
        res,rows=self.run_cut(x,'2027-01-05T13:10Z')
        self.assertEqual(rows['M_prices']['lean'],'none')
        self.assertIn('Fewer than three valid closing changes',render(res)[2])
        self.assertNotIn('— points',render(res)[2])


if __name__=='__main__':
    unittest.main(verbosity=2)
