"""Cross-check the PM headlines, the digest, the expanded tables and figure links."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import pandas as pd
from PIL import Image

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent
AS_OF = '2026-12-17'
BRIEF = '../../astra_tasks/D04_daily_2026-12-18.md'
SHA = 'd2c7b8519c043344d47f982743565e2a816807cf9682720b8eab3533969b64e3'


def read(i):
    return pd.read_csv(CODE / f't{i:02}_events.csv')


def leads():
    h = read(1)
    uk = h.iloc[-1]
    assert uk.date == AS_OF and uk.vote == '5–4' and round(uk.fx_5d_pct, 2) == -2.28
    held = h[h.narrow & (h.date < AS_OF)]
    local = held[held.bank.eq('BoE')]
    assert (len(held), (held.fx_0_pct < 0).sum(), (held.fx_day0_to_5_pct < 0).sum()) == (16, 13, 6)
    assert len(local) == 5 and not local.vote.eq('5–4').any()
    boj = read(2)
    hikes = boj[boj.kind.eq('decision')]
    assert len(hikes) == 9 and hikes.bought.eq(False).all() and hikes.mof_end.gt(hikes.date).all()
    assert hikes.fx_1_pct.gt(0).sum() == 7 and round(hikes.fx_1_pct.median(), 2) == .91
    assert hikes.tff_net.count() == 6 and hikes.tff_net.max() < boj.iloc[-1].tff_net
    assert boj.iloc[-1].pre_date == AS_OF and pd.isna(boj.iloc[-1].fx_0_pct)
    for panel in (h, boj):
        assert panel.pre_date.lt(panel.date).all()
        dated = panel.dropna(subset=['tff_release'])
        assert dated.tff_date.lt(dated.tff_release).all() and dated.tff_release.le(dated.pre_date).all()

    br = read(3)
    wire = br[br.tag.eq('supply')]
    assert len(br) == 127 and br.iloc[-1].day0 == AS_OF and br.iloc[-1].vs_high_pct < 0
    assert (len(wire), wire.back_by_5.sum(), wire.back_by_20.sum()) == (25, 9, 16)
    assert wire.pre_21d_pct.lt(0).sum() == 1 and wire.price_match.all()
    assert wire.wire_date.gt(wire.prior).all() and wire.wire_date.le(wire.day0).all()
    assert wire.source.str.startswith('https://github.com/').all()
    sp, so = read(4), read(5)
    assert pd.isna(sp.iloc[-1].hy_bp) and pd.isna(so.iloc[-1].hy_bp)
    s = sp.iloc[:-1]
    wide, tight = s[s.hy_bp > 0], s[s.hy_bp < 0]
    assert (wide.touch20.sum(), len(wide), tight.touch20.sum(), len(tight)) == (6, 9, 23, 55)
    assert wide.day0.str.startswith('2008').sum() == 6
    both = so.iloc[:-1].merge(s, on='day0', suffixes=('_so', '_sp'))
    assert len(both) == 16 and both.f20_so.gt(both.f20_sp).sum() == 9
    assert round(both.f20_so.median(), 2) == 6.63 and both.prior_dd_so.gt(-10).sum() == 3

    kr = read(6)
    ended = kr[(kr.clock == 'H10') & (kr.status == 'ended')]
    assert (len(ended), ended.fx5.lt(0).sum(), ended.fx1to5.lt(0).sum()) == (6, 5, 2)
    assert ((kr.clock == '17h') & (kr.status == 'ended')).sum() == 1
    assert kr.loc[kr.date.eq(AS_OF), 'status'].eq('unconfirmed').all()
    asia = read(7)
    india = asia[asia.role.eq('signal') & asia.ccy.eq('INR')]
    assert len(india) == 7 and india.change_bp.le(-35).all() and india.d5_bp.gt(0).sum() == 6
    assert india.d5_bp.median() == 30.5 and india.fx5_pct.lt(0).sum() == 6
    from t08_bridge import fit
    cpi, terms = fit()
    marker = cpi.iloc[-1]
    assert len(cpi) - 1 == 57 and (cpi.index[:-1].month == 11).sum() == 4
    assert (marker.wsj_n, marker.wsj_median) == (10, 2)
    assert (round(marker.headline_fit, 1), round(marker.core_fit, 1)) == (1.9, 1.6)
    assert round(marker.headline_fit - terms['headline']['market'] * (1 + marker.headline_carry / 100), 1) == 2
    return [len(hikes), len(held), len(ended), len(cpi)-1, len(wire), len(s), so.f20.count(), len(india)]


def tables(s):
    cols, n = 0, 0
    for row in s.splitlines():
        if row.startswith('|'):
            fields = row.rstrip().replace(r'\|', '').count('|') - 1
            assert fields > 1 and row.endswith('|'), row
            if cols:
                assert fields == cols, row
            else:
                cols = fields
                n += 1
        else:
            cols = 0
    return n


def verify():
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    if (ROOT / BRIEF).exists():
        assert sha256((ROOT / BRIEF).read_bytes()).hexdigest() == SHA
    expected = leads()
    md = (ROOT / 'stands_out.md').read_text(encoding='utf-8')
    digest = json.loads((ROOT / 'codex_research.json').read_bytes())
    assert isinstance(digest, list) and len(digest) == len({d['topic'] for d in digest}) == 8
    assert [d['n'] for d in digest] == expected
    for row in digest:
        assert set(row) == {'topic', 'headline', 'n', 'caveat', 'assets', 'as_of'}
        assert row['as_of'] == AS_OF and type(row['n']) is int and row['n'] > 0
        assert isinstance(row['assets'], list) and row['assets']
        assert all(isinstance(s, str) and s.strip() and '\n' not in s
                   for s in [row['topic'], row['headline'], row['caveat'], *row['assets']])
    parts = md.split('\n## ')
    assert len(parts) == 10 and parts[-1].startswith('Sources wanted\n')
    bullets = [s for s in parts[0].splitlines() if s.startswith('- ')]
    assert len(bullets) == 8 and all(re.search(r'\d', b) for b in bullets)
    assert 'nan%' not in md.lower() and '<NA>' not in md and 'NaT' not in md
    anchors, files = set(), set()
    for i, s in enumerate(parts[1:9], 1):
        title = s.splitlines()[0]
        assert title.startswith(f'{i}. ') and tables(s) >= 3, title
        anchors.add(re.sub('[^a-z0-9 -]', '', title.lower()).replace(' ', '-'))
        assert s.count('<details>') == s.count('</details>') == s.count('<summary>') > 0
        assert s.count('](charts/') == 1 and f'](charts/t{i:02}_' in s, title
        assert '21' in s and '50' in s and '200' in s
    anchors.add('sources-wanted')
    for link in re.findall(r'\]\(([^)\n]+)\)', md):
        if link.startswith('https://'):
            assert urlsplit(link).hostname
        elif link.startswith('#'):
            assert link[1:] in anchors, link
        elif link != BRIEF:
            path = ROOT / link.partition('#')[0]
            assert path.resolve().is_relative_to(ROOT) and path.is_file(), link
            if path.suffix == '.png':
                files.add(path)
    assert len(files) == 8 and files == set((ROOT / 'charts').glob('*.png'))
    for path in files:
        with Image.open(path) as image:
            assert image.format == 'PNG' and image.width >= 1200 and image.height >= 600, path
            image.verify()
    with (CODE / 'source_receipts.csv').open(encoding='utf-8') as f:
        receipts = list(csv.DictReader(f))
    assert len(receipts) == len({(r['panel'], r['input']) for r in receipts})
    for r in receipts:
        assert r['url'].startswith('https://') and r['fetched_utc'].endswith('Z')
        assert re.fullmatch('[a-f0-9]{64}', r['sha256'])
    print(f'OK · 8 leads, 8 digest records, {tables(md)} tables, 8 PNGs, {len(receipts)} source receipts')


if __name__ == '__main__':
    verify()
