"""Offline editorial checks for this dated edition. No frequency is used for selection."""
from __future__ import annotations

import csv
from functools import lru_cache
from hashlib import sha256
import json
import re
import shutil
import struct

import numpy as np
import pandas as pd
import pytest

from check_inputs import check, RECEIPTS, DIRS
from page_text import render
from rules import ROOT, LAST, KINDS, ROUND, MARKETS


@lru_cache
def table(name):
    return pd.read_csv(ROOT / (name + '.csv'), low_memory=False)


def read(name):
    return json.loads((ROOT / (name + '.json')).read_text(encoding='utf-8'))


def same(value, expected):
    if pd.isna(expected):
        assert value is None
    else:
        assert value == pytest.approx(expected, abs=1.1e-6)


def test_headline_uses_paired_dates_and_correct_base_rate():
    card = read('codex_research')
    assert set(card) == {'topic','headline','n','base_rate','caveat','assets','as_of','grade','why_rejected'}
    assert card['as_of'] == LAST and card['assets'] == ['USDJPY']
    m = table('moves')
    v = m[(m.kind == 4) & (m.market == 'USDJPY') & m.h1_matched_z.notna()]
    assert card['n'] == len(v) == 55
    same(card['base_rate'], v.h1_base_hit.mean())
    assert v.h1_z.lt(0).sum() == 43
    assert (v.h1_n_controls == 3).all()
    assert card['grade'] == table('tests').set_index('id').at['04/USDJPY/h1/hit','grade']
    late = v[v.date.ge('2019')]
    assert len(late) == 21 and late.late_matched_z.notna().all()
    assert late.h1_z.lt(0).sum() == 17 and late.late_z.lt(0).sum() == 4
    assert late.d5_z.lt(0).sum() == 7 and late.close_z.lt(0).sum() == 15
    assert all(phrase in card['headline'] for phrase in ['43 of 55', '17 of 21', '4 of 21'])


def test_every_published_rank_and_median_matches_its_test():
    t = table('tests').set_index('id')
    ranks = table('rankings').set_index(['kind','rank'])
    for card in read('shock_cards').values():
        k = card['kind']
        leaders = [card['watched_market'], *card['surest_markets']]
        for i, item in enumerate(leaders):
            r = ranks.loc[k, i]
            assert r.market == item['market'] and r.window == item['window']
        for item in [*leaders, *card['late_markets']]:
            base = f"{k:02}/{item['market']}/{item['window']}/"
            hit, med = t.loc[base+'hit'], t.loc[base+'median']
            assert item['hit_grade'] == hit.grade and item['median_grade'] == med.grade
            same(item['hit_q'],hit.q)
            same(item['median_q'],med.q)
            for fields, p in [(item,''), (item['through_2018'],'early_'), (item['from_2019'],'late_')]:
                assert fields['n'] == hit[p+'n'] == med[p+'n']
                same(fields['hit_rate'],hit[p+'event'])
                same(fields['matched_hit_rate'],hit[p+'control'])
                for a, b in [('median_move_z','quoted_z'),('median_aligned_z','event'),
                             ('matched_aligned_z','control'),('round_trip_z','cost_z'),
                             ('median_aligned_net_z','net_z')]:
                    same(fields[a], med[p+b])
        for a in card['what_usually_fades']:
            v = t.loc[f"{k:02}/{a['market']}/fade/probability"]
            same(a['retraced'],v.event)
            same(a['matched'],v.control)
            same(a['later_rate'],v.late_event)
            same(a['later_control'],v.late_control)
        for label in ROUND:
            v = t.loc[f'{k:02}/NEWS/{label}/probability']
            a = card['second_round_20_sessions'][label]
            assert a['n'] == v.n
            same(a['rate'],v.event)
            same(a['matched'],v.control)


def test_sentences_link_to_their_kind_and_render_deterministically(tmp_path):
    ids = set(table('tests').id)
    for c in read('shock_cards').values():
        assert c['one_sentence'].endswith('.')
        assert c['sentence_tests']
        for key in c['sentence_tests']:
            assert key in ids and key.startswith(f"{c['kind']:02}/")
    for f in ('shock_cards.json','tests.csv'):
        shutil.copyfile(ROOT / f, tmp_path / f)
    render(tmp_path)
    assert (tmp_path / 'shock_cards.json').read_bytes() == (ROOT / 'shock_cards.json').read_bytes()


def test_dated_summary_preserves_the_public_clock():
    today = read('today')
    assert today['as_of'] == LAST and today['live'] is False
    events = table('events')
    public = events[events.precision.ne('retrospective')]
    latest = today['latest_public_case_by_kind']
    assert len(latest) == len(KINDS)
    for v in latest:
        rows = public[public.kind.eq(v['kind'])]
        assert v['date'] == rows.date.max()
        assert v['precision'] != 'retrospective'
        assert v['source'] == rows.set_index('date').at[v['date'],'source']
    assert events.date.nunique() == 676 and public.date.nunique() == 627


def test_summary_counts_and_ranking_attrition():
    t = table('tests')
    assert len(t) == 13248 and t.eligible.sum() == 9484
    assert t.passes_cut.sum() == 59 and t.grade.eq('A').sum() == 50
    assert t[t.grade.isin(['C','D'])].explanation.str.len().gt(15).all()
    x = table('retention')
    assert len(x) == 36 and x.comparable.all()
    assert x.positive_again.sum() == 25
    assert set(x.loc[x.hit_grade.eq('A'),'market']) == {'USDJPY','USDCHF'}
    assert round(x.early_lift.median()*100,1) == 24.6
    assert round(x.later_lift.median()*100,1) == 6.7
    for label, total in [('late_markets',34),('what_usually_fades',36)]:
        names = [r for c in read('shock_cards').values() for r in c[label]]
        assert len(names) == total and sum(r['later_check'] is True for r in names) == 11
    mask = t.test.isin(['late','fade','h1_fade',*ROUND])
    assert not t.loc[mask].grade.eq('A').any()


def test_blind_differences_are_retained_and_reconciled():
    a = table('independent/comparison')
    assert len(a) == 51
    assert a.residual.abs().max() < 1e-9
    first_pass = a[a.difference.abs() > 1e-9]
    assert set(first_pass.market) == {'HSI'} and set(first_pass.period) == {'early','all'}
    fx = a[(a.market == 'USDJPY') & (a.kind == 4)]
    assert len(fx) == 9 and fx.difference.abs().max() < 1e-9
    assert set(fx.n) == {55,34,21}
    np.testing.assert_allclose(a.blind - a.study, a.difference, atol=1e-9)


def test_review_documents_and_charts():
    text = (ROOT/'verdict.md').read_text()
    lines = text.splitlines()
    assert len(lines) <= 200 and all(lines[:5]) and lines[5] == ''
    figs = sorted((ROOT/'figures').glob('*.png'))
    assert len(figs) == 3
    for chart in figs:
        header = chart.read_bytes()[:24]
        assert header.startswith(b'\x89PNG\r\n\x1a\n')
        width,height = struct.unpack('>II',header[16:24])
        assert width > 1200 and height > 800
        assert str(chart.relative_to(ROOT)) in text
    for doc in [*ROOT.glob('*.md'), ROOT/'news/README.md']:
        for link in re.findall(r'\]\(([^)\s]+)\)', doc.read_text()):
            if '://' not in link and not link.startswith('#'):
                assert (doc.parent / link.split('#')[0]).exists(), (doc,link)
    prior = table('prior_research')
    assert len(prior) == 22 and not prior.isna().any().any()
    assert not prior.iloc[:,-1].str.contains('pending',case=False).any()
    ledgers = [*(ROOT/'news').glob('*/receipts.csv'), *(ROOT/'sources').glob('*sources.csv')]
    retrieved = {r['url'] for path in ledgers for r in table(str(path.relative_to(ROOT).with_suffix(''))).to_dict('records')}
    assert set(prior.link.iloc[:13]) <= retrieved


def test_integrity_checker_rejects_changed_source_and_derived_files(tmp_path):
    cache, root = tmp_path/'cache',tmp_path/'edition'
    (root/'sources').mkdir(parents=True)
    (cache/'bars').mkdir(parents=True)
    raw = cache/DIRS[0]/'raw'
    raw.parent.mkdir(parents=True)
    raw.write_bytes(b'example')
    digest = sha256(raw.read_bytes()).hexdigest()
    for name in RECEIPTS:
        (root/'sources'/(name+'.csv')).write_text(f'url,sha256\nhttps://example.org,{digest}\n')
    with (root/'markets.csv').open('w',newline='') as f:
        out = csv.writer(f)
        out.writerow(['market','tape_sha256'])
        for symbol in MARKETS:
            (cache/'bars'/(symbol+'.csv')).write_bytes(b'example')
            out.writerow([symbol,digest])
    check(cache,root)
    raw.write_bytes(b'changed')
    with pytest.raises(ValueError,match='market_receipts'):
        check(cache,root)
    raw.write_bytes(b'example')
    (cache/'bars/USDJPY.csv').write_bytes(b'changed')
    with pytest.raises(ValueError,match='USDJPY'):
        check(cache,root)
