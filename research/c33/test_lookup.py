"""Headline lookup ships with only the standard library as a runtime dependency."""
import csv
import json

import pytest

from match_shock import SLUGS, classify, closest, main, match_shock
from rules import KINDS


@pytest.mark.parametrize('i',list(range(1,13)))
def test_full_catalogue(i):
    key,title = KINDS[i]
    assert SLUGS[i-1]==key
    for q in [str(i),i,key,title,f'Kind {i}',f'K{i:02}']:
        assert classify(q)==i


@pytest.mark.parametrize('text,kind',[
    ('Drones hit Saudi Aramco processing plant',1), ('Pipeline shut after explosion',1),
    ('Hormuz closes to tankers',1),('Oil terminal reopens after strike',2),
    ('Israel and Iran announce cease-fire',2),('Crude flows resume at Ceyhan',2),
    ('Core CPI hotter than forecast',3),('US core CPI 0.4% m/m vs 0.3% expected',3),
    ('U.S. nonfarm payrolls miss expectations',4),('NFP +95k vs 200k expected',4),
    ('US payrolls −10,000 versus consensus of 75,000',4),
    ('BoE holds instead of a cut',5),('Fed cuts 25bp vs 50bp expected',5),
    ('Bank of Japan shock hike',5),('ECB hikes by 25 bps instead of 50',6),
    ('Dovish FOMC surprise',6),('Fed rate cut larger than expected',6),
    ('UK mini-budget raises fiscal questions',7),('France sovereign rating downgrade',7),
    ('Nvidia cuts guidance',8),('DeepSeek publishes cheaper AI model',8),
    ('US ratchets up China chip export controls',9),('U.S. imposes tariffs on China',9),
    ('US delays new China tariffs',10),('U.S.–China trade truce',10),
    ('China chip export restrictions eased',10),('Washington suspends section 301 duties',10),
    ('Beijing announces mortgage stimulus',11),('China new loans miss consensus',11),
    ('PBOC cuts the RRR',11),('RBI sells dollars to support rupee',12),
    ('Japan intervenes in yen market',12),('Korea alters FX rules',12),
    ('PBOC changes fixing mechanism',12),('Indonesia intervenes for rupiah',12)])
def test_headlines(text,kind):
    assert classify(text)==kind


@pytest.mark.parametrize('text',['','kind 13','rain forecast','Core CPI 0.2 vs 0.4',
    'NFP 200k vs 220k', 'NVIDIA beats EPS forecast','China retaliates with tariffs on US goods',
    'US China trade talks continue','US inflation undershoots expectations'])
def test_refuses_unclear_or_opposite_direction(text):
    with pytest.raises(ValueError):
        classify(text)


def test_offline_calls_and_entity_priority(tmp_path):
    rows = [dict(kind=5,date=f'2010-0{i}-01',time_utc='09:00',entity='BoJ' if i==1 else 'Fed',
                 description='Rate decision') for i in range(1,8)]
    assert closest('Bank of Japan surprise hike',rows)[0]['entity']=='BoJ'
    assert closest('',rows)==rows[::-1][:5]
    with (tmp_path/'events.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    card = {'hawkish':{'name':'Hawkish central bank surprise','cases':7}}
    (tmp_path/'shock_cards.json').write_text(json.dumps(card))
    assert match_shock('5',tmp_path)['closest_five'][0]['date']=='2010-07-01'
    assert match_shock('BOJ hikes',tmp_path)['closest_five'][0]['date']=='2010-01-01'
    (tmp_path/'events.csv').write_text('kind,date\n')
    with pytest.raises(ValueError,match='editions'):
        match_shock('5',tmp_path)


@pytest.mark.parametrize('query,kind',[
    ('Fed unexpectedly holds rates vs a cut',5),('FOMC cut by 25bp with 50 priced',5),
    ('BoJ on hold despite 25bp hike expected',6),('ECB stands pat with a cut priced',5),
    ('Korea tightens bank forward position caps',12),('RBI sold dollars to defend INR',12),
    ('PBOC updates FX reserve ratio',12),('Bank Indonesia limits FX hedging',12),
    ('US loosens China export controls',10),('truce or easing',10)])
def test_desk_shorthand(query,kind):
    assert classify(query)==kind


def test_opposing_fx_legs_are_distinct():
    x=[dict(entity='INR',date='2019-03-12',time_utc='18:29',description='RBI selling dollars',polarity=1),
       dict(entity='INR',date='2025-12-05',time_utc='04:59',description='RBI buying dollars',polarity=-1)]
    assert closest('RBI sells USD',x)[0]['polarity']==1
    assert closest('RBI buy/sell swap',x)[0]['polarity']==-1
    with pytest.raises(ValueError):
        classify('US imposes new tariffs on Canada')


@pytest.mark.parametrize('query', [
    'UK core CPI hotter than expected', 'Canadian employment missed expectations',
    'Headline CPI higher but core in line', 'US headline CPI beats forecasts',
    'BoE cuts as expected', 'Fed hikes 25bp vs 25bp expected', 'NFP 1k vs 9k',
    'US tariff threat to China', 'OPEC warns of a potential supply cut'])
def test_explicit_scope_conflicts(query):
    with pytest.raises(ValueError):
        classify(query)


@pytest.mark.parametrize('query,kind', [
    ('US delays chip sales restrictions on China',10),
    ('US blocks advanced chip sales to China',9),
    ('Fed hikes 25bp vs 10bp priced',5),
    ('BOJ target rate -0.1% vs +0.1% expected',6),
    ('NFP 90 vs 150 consensus',4),
    ('BoE rate unchanged as expected but hawkish vote split',5),
    ('US formally proposes new China tariffs',9)])
def test_specific_news_phrases(query,kind):
    assert classify(query)==kind
