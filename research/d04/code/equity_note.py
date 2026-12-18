"""Offline reproduction of both US sections from the date-level evidence."""
import json

import pandas as pd

from common import appendix, fmt, table
from equity_charts import spx_chart, sox_chart
from public_us import CUT, WORK
from us_equities import replay


def output(tag, parts, topic, headline, n, caveat, assets, wanted):
    d = WORK / tag
    d.mkdir(exist_ok=True, parents=True)
    digest = dict(topic=topic, headline=headline, n=int(n), caveat=caveat,
                  assets=assets, as_of=CUT.date().isoformat())
    (d / 'digest.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2) + '\n')
    (d / 'section.md').write_text('\n\n'.join(parts) + '\n')
    (d / 'wanted.md').write_text(wanted + '\n')


def share(sample):
    return f'{int(sample.sum())}/{len(sample)} ({sample.mean():.0%})'


def spx():
    full, base = replay('t04', 'sp_')
    _, ty = replay('t04', 'ty_')
    h, t = full.iloc[:-1], full.iloc[-1]
    assert len(h) == 64 and h.jump.ge(2.5).all() and h.dy.ge(8).all()
    assert (h.hy_bp < 0).sum() == 55 and (h.hy_bp > 0).sum() == 9
    assert h.loc[h.pre != h.prior_y].index.tolist() == [pd.Timestamp('2002-10-15')]
    assert h[['end1','end5','end20','yend1','yend5','yend20']].notna().all().all()
    for k in (5, 20):
        assert (h.first_touch.le(k) == h[f'touch{k}']).all()
    assert h.touch5.sum() == 19 and h.touch20.sum() == 29
    assert (round(t.jump, 2), t.dy, t.y_high_gap) == (3.19, 9, 32)
    assert pd.isna(t.hy_bp) and t.also_sox
    assert t.sp_tff_net == -158377 and t.ty_tff_net == -2583067
    assert t.sp_tff_release == t.ty_tff_release == '2026-12-16'
    near = h.y_high_gap.le(50)
    tight, wide = h.hy_bp.lt(0), h.hy_bp.gt(0)
    rows = []
    for label, sel in [('All', h.index < CUT), ('10y ≤50bp from high', near),
                       ('10y >50bp below high', ~near), ('HY tighter', tight), ('HY wider', wide)]:
        g = h[sel]
        def med(pfx, digits):
            return ' / '.join(fmt(g[f'{pfx}{k}'].median(), digits) for k in (1, 5, 20))
        rows.append([label, len(g), med('f', 2), med('yf', 1), share(g.touch5), share(g.touch20)])
    tab = table(['Day 0', 'n', 'SPX % · +1 / +5 / +20', '10y bp · +1 / +5 / +20',
                 'Back by +5', 'Back by +20'], rows)
    labels = {f'{p}{i}': f'{k} +{i}' for p, k in [('f', 'SPX %'), ('yf', '10y bp')] for i in (1,5,20)}
    spx_chart(h)
    paired = h[h.pre.eq(h.prior_y)]
    title = 'Stocks up big, bonds down'
    parts = [
        f'## 4. {title}',
        f'**Watch credit before fading the rally.** From the jump close to +20 the SPX median was '
        f'{fmt(h.f20.median())}%, but the mean was {fmt(h.f20.mean())}%. The worst case was '
        f'{fmt(h.f20.min())}% from {h.f20.idxmin():%-d %b %Y} to {pd.Timestamp(h.loc[h.f20.idxmin(), "end20"]):%-d %b}. '
        'Six of nine widening dates fell in 2008.',
        f'**16 → 17 Dec NY** · SPX {fmt(t.jump)}% to 7,196.60. Treasury 10y {fmt(t.dy,0)}bp to 4.99%, '
        f'{t.y_high_gap:.0f}bp below its 52-week high. **17 Dec HY change unavailable.** The final OAS mark is 16 Dec, stale by one day. '
        f'SPX had fallen {abs(t.sp_fx_5d_pct):.2f}% from 9 to 16 Dec and RV was {t.sp_rv_ratio:.2f}× its median.',
        'Since 1990 · SPX ≥+2.5% and 10y ≥+8bp versus each previous print. Medians from that close to the indicated subsequent '
        'equity closes or Treasury observations. “Back” means any SPX close from +1 through the horizon at or below the pre-rally close.',
        tab,
        '![Cumulative SPX retracements and individual 20-session returns by HY spread direction](charts/t04_stocks.png)',
        f'**Positioning** · On 14 Dec, published 16 Dec, leveraged funds were short {abs(t.sp_tff_net):,.0f} E-minis net '
        f'({t.sp_tff_pctile:.1f}th percentile of signed net over three years) and short {abs(t.ty_tff_net):,.0f} classic 10y futures '
        f'(percentile {t.ty_tff_pctile:.2f}). Equity shorts were light. Bond futures can include basis trades. '
        '[Event dates and clocks](code/t04_events.csv) · [Sources](code/README.md#us-markets)',
        appendix(base, h, CUT, labels, title='SPX pre-event splits and nearest dates'),
        appendix(ty, h, CUT, labels, title='10y yield pre-event splits and nearest dates'),
        '<details>\n<summary>Calendar and credit checks</summary>\n\n'
        'Use the 10y closing high in the trailing 364 calendar days through day 0. The 50bp band contains eight earlier dates. '
        f'Of those eight, both widening cases were in November 2008. The {int((near & tight).sum())} tightening cases had median SPX '
        f'{fmt(h.loc[near & tight, "f20"].median())}% at +20 and the 10y moved a median '
        f'{fmt(h.loc[near & tight, "yf20"].median(),0)}bp. Full retracements by +5 occurred on '
        f'{share(h.loc[near & tight, "touch5"])} of these days versus {share(h.loc[near & wide, "touch5"])} '
        'when HY widened. No historic OAS change was flat. '
        'Same-day OAS means the change between the previous and current equity session dates, reported later.\n\n'
        'On 15 Oct 2002 the 10y compared with 11 Oct while equities compared with 14 Oct. '
        f'Requiring the same previous date leaves {len(paired)} cases, with {share(paired.touch20)} full retracements by +20 '
        f'and a median {fmt(paired.f20.median())}% SPX return at +20. The CFTC release available on 3 Jan 2019 was dated 18 Dec 2018 '
        'during the US government shutdown.\n\n</details>',
    ]
    output('t04', parts, title,
           'After SPX rose ≥2.5% and the 10y yield rose ≥8bp, SPX closed back at or below the pre-rally close within 20 sessions '
           'on 6/9 dates when HY widened and 23/55 when it tightened.', len(h),
           'Six of nine widening dates were in 2008. US HY OAS for 17 Dec was unavailable. Overlapping windows.',
           ['SPX', 'US 10y', 'US HY OAS', 'E-mini S&P 500', '10y note futures'],
           '- **US equity screens (4–5).** ICE BofA US HY OAS for 17 Dec. The [FRED CSV](https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2) '
           'returned HTTP 503. The dated public archive ends on 16 Dec. No same-day credit classification for the marker.')


def sox():
    full, base = replay('t05', 'so_')
    h, t = full.iloc[:-1], full.iloc[-1]
    assert len(h) == 62 and h.jump.ge(7).all() and h.hy_bp.notna().all()
    assert list(h[['f5', 'f20', 'f60']].count()) == [62, 61, 61]
    assert (h.index.year <= 2002).sum() == 44 and h.also_spx.sum() == 16
    assert (round(t.jump, 2), round(t.prior_dd, 2)) == (8.65, -6.32)
    assert pd.isna(t.hy_bp) and t.also_spx and (t.so_above_50, t.so_above_200) == (0, 0)
    joint = h[h.also_spx]
    assert (joint.prior_dd > -10).sum() == 3
    other = h[~h.also_spx]
    stocks, _ = replay('t04', 'sp_')
    both = stocks.loc[joint.index]
    assert (joint.end20 == both.end20).all() and both.also_sox.all()
    ratio = 100 * ((100 + joint.f20) / (100 + both.f20) - 1)
    assert ratio.gt(0).sum() == 9 and round(ratio.mean(), 2) == .01
    same_pre = both.pre.eq(both.prior_y)
    peers = h.loc[h.prior_dd.gt(-10) & h.so_above_50.eq(0) & h.so_above_200.eq(0) & h.so_rv_ratio.gt(1)]
    assert peers.index.strftime('%Y-%m-%d').tolist() == ['2002-10-15', '2002-10-17', '2002-10-23']
    assert peers.also_spx.tolist() == [True, False, False] and same_pre.sum() == 15
    stressed = h.loc[h.so_rv_ratio.ge(t.so_rv_ratio)]
    assert len(stressed) == 4 and stressed.prior_dd.le(-15).all()
    rows = []
    for label, sel in [('All', h.index < CUT), ('HY tighter', h.hy_bp < 0),
                       ('HY flat or wider', h.hy_bp >= 0), ('Drawdown <10%', h.prior_dd > -10),
                       ('Drawdown 10% to <20%', (h.prior_dd <= -10) & (h.prior_dd > -20)),
                       ('Drawdown ≥20%', h.prior_dd <= -20),
                       ('Also SPX and 10y screen', h.also_spx), ('SOX only', ~h.also_spx)]:
        g = h.loc[sel]
        def cell(k):
            v = g[f'f{k}'].dropna()
            return f'{fmt(v.median())} ({len(v)})'
        rows.append([label, *[cell(k) for k in (5,20,60)], f'{(g.f20>0).sum()}/{g.f20.count()}'])
    tab = table(['State', '+5 % (n)', '+20 % (n)', '+60 % (n)', 'Higher at +20'], rows)
    labels = {f'f{k}': f'SOX +{k} %' for k in (5, 20, 60)}
    sox_chart(h)
    title = 'Semis blow-off days'
    parts = [
        f'## 5. {title}',
        f'**I’d avoid fading semis on size alone.** When SPX and the 10y also met section 4’s thresholds, '
        f'median SOX from that close to +20 was {fmt(joint.f20.median())}% versus {fmt(other.f20.median())}% otherwise. '
        f'Only 3/{len(joint)} joint dates had a prior drawdown under 10% like this one. '
        f'The worst joint +20 was {fmt(joint.f20.min())}%.',
        f'**16 → 17 Dec NY** · SOX {fmt(t.jump)}% to 10,180.03. Before the jump, SOX was {abs(t.prior_dd):.2f}% below '
        f'its 3 Dec high (21 closes, 17 Nov–16 Dec) and below both moving averages, with RV at {t.so_rv_ratio:.2f}× median. '
        'HY was last available for 16 Dec, stale by one day. No SOX-specific CFTC leveraged-funds series.',
        'SOX ≥+7% since 2000 · median returns from jump close to subsequent SOX closes. HY compares day 0 with the preceding equity session. '
        'The 23 Nov 2026 jump has reached only +5. Of the 62 earlier jumps, 44 fell in 2000–02.',
        tab,
        '![SOX forward medians by credit and individual 20-session outcomes on joint and solo dates](charts/t05_semis.png)',
        f'**Little relative conviction.** On those 16 joint dates the SOX/SPX price ratio rose in {int(ratio.gt(0).sum())}/16 '
        f'from the jump close to +20 (median {fmt(ratio.median())}%, mean {fmt(ratio.mean())}%). '
        'Fourteen of the 16 also saw HY tighten. '
        '[Event dates and clocks](code/t05_events.csv) · [Sources](code/README.md#us-markets)',
        '<details>\n<summary>How many comparable rallies were there?</summary>\n\n'
        f'Only {len(stressed)}/62 had a pre-jump RV ratio at least as high as on 16 Dec. All came between '
        f'{stressed.index.min():%-d %b} and {stressed.index.max():%-d %b %Y} with 21-close drawdowns of '
        f'{abs(stressed.prior_dd.max()):.2f}% to {abs(stressed.prior_dd.min()):.2f}%.\n\n'
        'Only 15, 17 and 23 Oct 2002 combined a pre-event drawdown under 10%, '
        'a close below both means and above-median volatility. That is one overlapping episode. '
        'Only 15 Oct met both other thresholds, with the Treasury holiday mismatch in section 4. '
        f'Requiring identical prior dates across markets leaves {int(same_pre.sum())} joint cases. From jump close to +20 '
        f'their median SOX move was {fmt(joint.loc[same_pre, "f20"].median())}% and the mean SOX/SPX move '
        f'was {fmt(ratio[same_pre].mean())}%.\n\n</details>',
        appendix(base, h, CUT, labels, title='SOX pre-event splits and nearest dates'),
    ]
    output('t05', parts, title,
           f'From ≥7% SOX jumps to the 20th subsequent close, median SOX was {fmt(joint.f20.median())}% across {len(joint)} dates with '
           f'SPX ≥+2.5% and 10y ≥+8bp, versus {fmt(other.f20.median())}% on {other.f20.count()} other completed dates.',
           int(h.f20.count()), 'SOX beat SPX in only 9/16 joint cases over those 20 closes. '
           'Just three joint cases had a drawdown under 10% like 16 Dec. The 17 Dec HY mark is unavailable.',
           ['SOX', 'SPX', 'US 10y', 'US HY OAS'], '')


if __name__ == '__main__':
    spx()
    sox()
