"""Assemble the D09 scan and quote file. Links follow the D08 report convention."""
import html
import json
from pathlib import Path
import re

from sources import CHARTS, CODE, END, WORK, verify

# Rank by relevance to the coming calendar, not by the size of a return.
LEADS = [
    (4, 'Treasuries', 'After a Fed hike since 23 Sep and a December selloff, median 2y / 10y moves from the 23 Dec close '
     '(prior close on weekends) to January session 10 were +3.5 / +1 bp (n=8 / 5) vs −7 / −1 bp '
     'for all December selloffs (n=23 / 19). The two tenors select different years.'),
    (2, 'Brent', 'Five settles after a ≥3.5% jump, incident days retained a median 91.5% of the gain '
     '(n=35) vs 96.3% for all jumps (n=457). None of the three 15 Dec–15 Jan incidents has reached +5.'),
    (5, 'Malaysia', 'From the pre-report ECB fix to the 20th fix, USDMYR vs peers reversed its first move '
     'in 71% of cases (12/17, n=17) vs 42% normally (2,030/4,840). Ten reports came in 2020–21.'),
    (3, 'US confidence', 'With the 10y above its 50-day mean, the median yield change after ≥8-point drops '
     'was −12 bp from release close to +20 (n=9) vs +0.5 bp for all same-trend releases (n=118). '
     'Revisions remove seven of the 21 drops across both trends.'),
    (10, 'Weak FX warnings', 'While hiking near two-year FX lows, median home FX vs peers rose 0.31% from the first shared mark '
     'on or after a warning to +20 (n=23) vs −0.18% across near-low dates (n=1,773). Only two RBNZ '
     'remarks have completed +20 across both policy groups.'),
    (1, 'SOX', 'At or below the prior 200-day mean, median SOX return from a ≥4% fall close to +5 was '
     '−1.28% (n=26) vs +0.35% on same-trend starts (n=2,780). The rule requires 20 clear sessions. '
     'The 22 Dec drop was a repeat.'),
    (7, 'Central-bank disputes', 'From the last pre-report ECB fix through the fifth subsequent fix, local FX '
     'lagged peers 73% of the time (8/11, n=11) vs 51% normally (21,055/41,370). None involved moving headquarters.'),
    (9, 'Indonesian export rules', 'Median USDIDR less peers over 20 fixes from the first fix on or after '
     'announcement was +0.46 pp vs −0.61 pp from implementation (n=10 each) and +0.12 pp on all dates '
     '(n=3,301). Three pairs share their first fix.'),
]

LABELS = ('Semiconductors', 'Brent', 'Confidence', 'Treasuries', 'Malaysia', 'India',
          'Central-bank disputes', 'Elections', 'Indonesian rules', 'Weak FX remarks')
ALT = (
    'SOX returns after a first drop, by prior 200-day trend, against all same-trend dates',
    'Share of Brent’s initial dollar gain left five sessions later by managed-money rank',
    'US 10y change after confidence drops by prior trend, compared with all releases',
    'US 2y, 5y and 10y changes across year-end for all years and years with a recent hike',
    'Reversal counts for MYR, KLCI and local 10y yields versus all dates after Malaysian political shocks',
    'USDINR moves after reserve rebuilding and liquidity deficits, with release-date comparisons',
    'FX relative to peers and local yields 20 marks after each challenge to central bank independence',
    'French 10y spread to Germany in the 120 days preceding elections',
    'USDIDR relative to peers 20 fixes from announcements and starts for each rule',
    'Home FX against peers after weak-currency remarks near a two-year low by policy direction',
)
FOCUS = {3: 'US10Y', 4: '10y · After a hike', 5: 'USDMYR vs peers', 9: 'USDIDR less peers, pp · start'}

INTRO = """**Cutoff** · Tuesday 22 Dec 2026, New York and Asia. All changes use completed windows only. Local fixes and market-specific cutoffs are labelled below. Dates can overlap.

Expand the table in each section for pre-event splits and the closest earlier setups for one market. The linked tables cover the other markets. A/B means above or at/below the 50- then 200-day mean. Net is in thousands of contracts, RV is relative to its prior one-year median and the 2y moves are in bp.

[Market clocks and methods](code/README.md) · [Closing marks](code/close_check.csv) · [Position dates](code/position_check.csv) · [Digest](codex_research.json) · [Rules for later testing](confirm_candidates.md) · [Sources wanted](#sources-wanted)"""

GAPS = [
    '- **Market closes** · '
    'The Cboe SPX file redirected off the permitted list. The published Yahoo daily close matches its post-auction index update. '
    'ECB NOK history returned server errors. NOK and SEK use common H.10 dates before the NY tail.',
    '- **Asian history** · The early Stooq KOSPI request returned HTTP 404 and the TWSE monthly request did '
    'not cover the requested pre-1999 month. The [coverage file](code/market_coverage.csv) records the '
    'Naver and TWSE archives used for those years.',
]


def slug(text):
    return re.sub(r'[^\w -]', '', text.lower()).replace(' ', '-')


def fold(stem, i):
    """Embed one complete table and the five matches. Keep the rest one link away."""
    content = (CODE / f'{stem}_states.md').read_text()
    names = {part.split('\n', 1)[0]: part.split('\n', 1)[1].strip()
             for part in content.split('\n## ')[1:]}
    name = FOCUS.get(i, next(iter(names)))
    block = names[name]
    block = re.sub(r'\]\((t\d\d_[^)]*)\)', r'](code/\1)', block)
    assert 'All comparable dates' in block and 'Closest prior setups' in block
    return (f'<details>\n<summary>{html.escape(name)} · pre-event splits and nearest setups</summary>\n\n'
            'Cells show medians (n) in horizon order. A shared count covers all horizons in that cell. '
            'The first row gives the all-date comparison. Each match shows its own outcome.\n\n'
            + block + '\n\n</details>')


def main():
    verify()
    topics = [json.loads((WORK / 'run' / f't{i:02d}.json').read_text()) for i in range(1, 11)]
    headings = [f"{i}. {t['digest']['topic']}" for i, t in enumerate(topics, 1)]
    assert len({r[0] for r in LEADS}) == len(LEADS) <= 8
    bullets = [f"{rank}. **[{label}](#{slug(headings[topic - 1])})** · {note}"
               for rank, (topic, label, note) in enumerate(LEADS, 1)]
    blocks = ['# What stands out · 23 Dec 2026 – 15 Jan 2027', '\n'.join(bullets), INTRO]
    digest, missing = [], []
    for i, (part, heading, alt, short) in enumerate(zip(topics, headings, ALT, LABELS, strict=True), 1):
        stem = f't{i:02d}'
        row = part['digest']
        assert row['as_of'] == str(END.date()) and part['states']
        assert (CHARTS / (stem + '.png')).is_file() and (CODE / (stem + '_states.md')).is_file()
        digest.append(row)
        body = part['body'].strip()
        links = [f'[All splits and nearest setups](code/{stem}_states.md)',
                 f'[Event ledger](code/{stem}_events.csv)']
        source = stem + '_sources.csv'
        if not (CODE / source).exists():
            source = 'market_sources.csv'
        if f'](code/{source})' not in body:
            links.append(f'[Source receipts](code/{source})')
        blocks.extend([f'## {heading}', body, fold(stem, i), ' · '.join(links), f'![{alt}](charts/{stem}.png)'])
        items = [x.strip() for x in part['wanted'] if x.strip()]
        if items:
            missing.append(f'- **[{i}. {short}](#{slug(heading)})** · ' + ' '.join(items))
    blocks.extend(['## Sources wanted', '\n'.join(missing + GAPS)])
    Path('stands_out.md').write_text('\n\n'.join(blocks) + '\n')
    Path('codex_research.json').write_text(json.dumps(digest, ensure_ascii=False, indent=2,
                                                      allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
