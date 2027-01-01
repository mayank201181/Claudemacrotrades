"""Final acceptance checks. Run from workspace root after the full replay."""
from pathlib import Path
import re,hashlib,zipfile,csv,gzip,math,collections
O=Path('out')
def read(name):
    op=gzip.open if name.endswith('.gz') else open
    with op(O/name,'rt') as f:return list(csv.DictReader(f))
def same(a,b,atol=1e-8):return abs(float(a)-float(b))<=atol
with zipfile.ZipFile('in/out_c62b.zip') as z:
    for i in z.infolist():
        if i.is_dir():continue
        name=i.filename
        if name.startswith('code/'):target=O/'b_code'/name[5:]
        elif name.endswith('.py'):continue
        elif i.file_size<1_000_000:target=O/'b_small'/name
        else:target=Path('pack/b_large')/name
        assert target.stat().st_size==i.file_size,target
        assert target.read_bytes()==z.read(i),target
assert hashlib.sha256(Path('pack/a_out/panel/bars.csv.gz').read_bytes()).hexdigest()=='dd5c8fbb45113409627e409f439040aad6e3a24db53d48ceec65bbb7dab8bff5'
for f in [*O.glob('*.md'),O/'code/README.md']:
    for url in re.findall(r'\]\(([^)]+)\)',f.read_text()):
        if '://' not in url:assert (f.parent/url).exists(),(f,url)
assert not read('snapshot_diff.csv') and len(read('states_C.csv'))==53
votes=read('vote_C.csv');assert len(votes)==63
assert all(r['first_with']==r['second_with'] and r['first_against']==r['second_against'] and same(r['first_gap'],r['second_gap']) for r in votes)
assert len(read('tests_C.csv'))==36
assert {r['test'] for r in read('tests_C.csv') if r['pass10']=='True'}=={'P2','P3','P4','P5','P6','P11','P12'}
for r in read('recount.csv'):
    if r['metric'] in ['gap','weeks','left_n','right_n','left','right','shift_p','zero_shift','q12','left_win_net','right_win_net','pass10']:
        assert same(r['first'],r['second']),(r['test'],r['period'],r['metric'])
for r in read('clock_C.csv'):assert r['nonrelease_changes']==r['friday_diff']=='0'
assert all(int(r['missing'])==int(r['differences'])==0 for r in read('feature_audit.csv'))
assert all(same(r['rate'],r['first']) for r in read('timing.csv'))
assert all(float(r['max_abs_difference'])<1e-8 for r in read('paths_C.csv'))
assert all(abs(float(r['delta_net']))<1e-8 for r in read('hourly.csv') if r['delta_net'])
assert all(n==50 for n in collections.Counter(r['market'] for r in read('prices.csv')).values()) and len(read('prices.csv'))==450
a=read('attacks.csv')
assert len(set(tuple(r[k] for k in ['test','period','group','attack']) for r in a))==len(a)
for era,years in [('all',range(2000,2027)),('through_2018',range(2000,2019)),('2019_2026',range(2019,2027))]:
    assert sum(int(r['multiplicity']) for r in read('shifts_C.csv.gz') if r['period']==era)==2000
    for k in range(1,15):
        tag='P'+str(k) if k<13 else 'Fresh'+str(k-2)
        pool={r['attack'] for r in a if r['period']==era and r['group']=='all' and r['test']==tag}
        required={'base','slow','now','monthly'}|{'omit_'+str(y) for y in years}|{'omit_'+c for c in 'indices energy metals yields dollar_pairs crosses asian_fx'.split()}
        # Weekly vote cannot exist before the 200th Friday week in 2003.
        if k in (7,8,9):required-={"omit_2000","omit_2001","omit_2002"}
        if k!=10:required|={'open','close_common','open_common'}
        if k<=9:required.add('double')
        if k<=10 or k>12:required|={'q2','q5'}
        assert required<=pool,(tag,era,required-pool)
size=sum(f.stat().st_size for f in O.rglob('*') if f.is_file())
assert size<9_000_000,size
print('PASS',len(a),'attack rows,',len(read('recount.csv')),'comparisons,',size,'bytes')
