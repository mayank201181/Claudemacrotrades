"""Publish the eight short sections, ranked leads and matching machine digest.

Editorial choices here are frozen to the 18 December close. The numerical
scripts assert their source cells. Run check.py against the result.
"""
import json
from pathlib import Path
import re

import pandas as pd

from companion import TITLES

WORK = Path('work')
# Key, short label, headline, population for the headline, principal caveat.
LEADS = [
    ('holiday', 'Short USDKRW into 30 Dec',
     'Below its 200-day mean, USDKRW fell in 12/13 years from the last pre-22 Dec fix to the last on or before 30 Dec (median −0.99%).',
     13, 'NY noon marks omit NDF carry and intraday risk. Recheck trend on 21 Dec.'),
    ('exports', 'Korea’s workday hurdle',
     'A +72.3% y/y print for 1–20 Dec would match the +83.4% daily pace of 1–10 Dec. The workday adjustment cut full-month MAE from 6.04 to 3.64 pp.',
     119, 'Jan 2017–Nov 2026 revised data. The flash is pending.'),
    ('boj', 'Wait on yen',
     'After USDJPY rose on a BoJ hike day, it fell only 2/6 times from the first NY close to close +5 (median +0.15%).',
     6, 'Only one prior rise was below 0.50%.'),
    ('bot', 'Fade a SET rally only on a surprise cut',
     'From the first post-BoT close to close +5, SET fell after 9/10 surprise cuts versus 2/8 in-line cuts.',
     18, 'Only 3/18 cuts have a verified poll median. No 23 Dec meeting price verified.'),
    ('pce', 'Skip the pre-PCE 2y short',
     'November CPI and PPI imply +0.193% m/m core PCE versus +0.2% on three calendars.',
     147, 'Jan 2014–Oct 2026 aggregate fit. In-sample MAE is 0.067 pp. GDP and durables coincide.'),
    ('funding', 'Wait for GC confirmation',
     'SOFR was 2 bp over IORB on 17 Dec while both GC rates were 1 bp under. Both cleared the reserve rate in the two prior years with positive SOFR spreads.',
     8, 'Latest fixing by each 18 Dec NY close, 2018–25. One-week FX points unverified.'),
    ('gaps', 'Avoid chasing Brent',
     'Brent continued in 11/21 winters from the first ≥1% move on 21 Dec–2 Jan to five closes later (median signed +0.07%).',
     21, 'Dec 2005–25 seasons. Contract changes distort some closes.'),
    ('cpi', 'Look through a food-led Korea CPI print',
     'The 1–18 Dec inputs imply 2.72% y/y headline and 2.96% ex food and energy on existing weights.',
     46, 'Feb 2023–Nov 2026 includes three Decembers. The 31 Dec release may reweight the basket.'),
]

INTRO = """**21–31 Dec 2026 · Information through Friday 18 Dec, 17:00 New York / Saturday 19 Dec, 06:00 Singapore.**
Pre-event inputs stop at the last mark before each event. Future setups use Friday provisionally. Recheck them at the actual entry. The [pre-event tables](code/pre_event.md) show counts, size and direction over 5 and 21 observations, 50/200-day trend, 2y moves, realized vol and released CFTC positioning, with ranked outcomes. [Sources, clocks and reproduction](code/README.md) · [Digest](codex_research.json)."""


def section(key):
    body = (WORK / key / 'section.md').read_text().strip()
    if key in {'exports', 'holiday'}:
        clock = (WORK / key / 'krw.md').read_text()
        marker = '- **Dollar exposure.**' if key == 'holiday' else 'All 11 Jan–Nov 2026 prints beat'
        assert body.count(marker) == 1
        prefix = '- **Other clocks.** ' + clock + '\n' if key == 'holiday' else clock + ' '
        body = body.replace(marker, prefix + marker)
    if key == 'gaps':
        w = pd.read_csv('code/wires.csv')
        drivers = w.status.str.startswith('reported driver').sum()
        secondary = w.status.str.contains('metadata only').sum()
        context = w.status.str.startswith('context').sum()
        assert (drivers, context, secondary) == (66, 19, 11)
        summary = (f"- **Attribution.** [Dated wires](code/wires.csv) cover {drivers+context}/{len(w)} hits. "
                   f"{drivers} name a reported driver, {context} give context only. Of those titles, {secondary} "
                   "have lower-confidence archive metadata. Four early Brent moves have newspaper and EIA context only.\n"
                   "- **Reported settlements.** Of six final-December Brent hits in 2018–25, two fell below 1% on "
                   "the [reported daily change](code/gaps_settlements.csv). On 29 Dec 2023 the press reported −0.14% "
                   "versus −1.72% continuous, and on 31 Dec 2025 −0.78% versus −1.73%.\n")
        body = body.replace('- **Contract check.**', summary + '- **Contract check.**')
    # Use the typographic minus for negative values, without changing dates or links.
    body = re.sub(r'(?<![\w/])-(?=\d+\.)', '−', body)
    body = re.sub(r'(?<= / )-(?=\d)', '−', body)
    target = TITLES[key][0].lower()
    lines = body.splitlines()
    # Provide the readable ranking alongside, or immediately above, the original ledgers.
    link = f'[Pre-event comparisons and nearest setups](code/pre_event.md#{target})'
    ledger = [i for i, line in enumerate(lines) if line.startswith('[') and ' · ' in line]
    if key == 'cpi':
        i = next(i for i, line in enumerate(lines) if line.startswith('[Pre-event split]'))
        lines[i] = lines[i].replace('[Pre-event split](code/cpi_splits.csv)', link)
    elif key == 'pce':
        i = next(i for i, line in enumerate(lines) if '[Full splits' in line)
        lines[i] = lines[i].replace('[Full splits', link + ' · [Full splits')
    else:
        i = ledger[-1]
        lines[i] = link + ' · ' + lines[i]
    return '\n'.join(lines)


def build():
    digest, leads, wanted = [], [], []
    for rank, (key, label, headline, n, caveat) in enumerate(LEADS, 1):
        source = json.loads((WORK / key / 'digest.json').read_text())
        assert source['as_of'] == '2026-12-18' and source['n'] == n
        asset = source['assets']
        if key == 'funding':
            asset += ['USDJPY', 'EURUSD']
        digest.append(dict(topic=source['topic'], headline=headline, n=n, caveat=caveat,
                           assets=asset, as_of=source['as_of']))
        leads.append(f"{rank}. **{label} (n={n}).** {headline} {caveat}")
    for key in TITLES:
        text = (WORK / key / 'wanted.md').read_text().strip()
        text = text.replace('window.** Historical', 'window** — Historical').replace(
            'Funding.** Direct', 'Funding** — Direct')
        if key == 'gaps':
            text += (' No verified daily causal wire for Brent on 28 or 30 Dec 2005 or 21 or 26 Dec 2006. '
                     'The old Reuters 31 Dec 2015 file was missing (404). A 31 Dec permalink was in the '
                     '1 Jan archive. See [wire sources](code/wire_sources.csv) and '
                     '[cross-checks](code/wire_checks.csv).')
        wanted.append(text)
    Path('codex_research.json').write_text(json.dumps(digest, indent=2, ensure_ascii=False) + '\n')
    entries = ['# What stands out', '\n'.join(leads), INTRO, *(section(k) for k in TITLES),
               '## Sources wanted', '\n'.join(wanted)]
    Path('stands_out.md').write_text('\n\n'.join(entries) + '\n')


if __name__ == '__main__':
    build()
