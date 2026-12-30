"""Render the frozen D04 scan and digest from public event-level evidence.

Run with CPython 3.12 and assertions enabled. No network access is needed.
See README.md for the distinct, optional raw-data reconstruction.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

CODE = Path(__file__).resolve().parent
ROOT = CODE.parent
WORK = ROOT / 'work'
AS_OF = '2026-12-17'
# This is the editorial priority. The detailed sections retain the brief's order.
LEADS = {
    2: ('BoJ', 'Lean USDJPY higher through +1. It rose in 7/9 hikes from the prior NY close to +1 '
        '(median +0.91%). Net yen shorts are lighter than in all six with CFTC data.'),
    1: ('Sterling', 'Skip a fresh short. In 16 holds with 15–25bp in OIS and no large fixing jump, '
        'FX fell in 13 from prior close to D0 and six from D0 to +5. Only five UK cases, none 5–4.'),
    6: ('Won', 'USD/KRW fell in 5/6 from the last sell day’s Fed noon fix to +5, but only 2/6 '
        'from confirmation at +1 to +5. The current streak may continue.'),
    8: ('Malaysia', 'November CPI estimate 1.9% vs 2.0% reported median (10 economists), core 1.6%. '
        'Fuel explains the gap in a 57-month fit with only four Novembers. Trade is due at the same time.'),
    3: ('Brent', 'The 17 Dec jump missed the 21-close high. Of 25 supply breakouts, 16 fully retraced '
        'on a close by +20. Only one followed a negative month like this one.'),
    4: ('SPX', 'With SPX ≥+2.5% and 10y ≥+8bp, full givebacks by +20 ran 6/9 on wider HY vs 23/55 '
        'on tighter HY. Six wideners were in 2008. The 17 Dec spread is missing.'),
    5: ('Semis', 'On 16 jumps ≥7% alongside the SPX and 10y signal, SOX gained a median 6.63% '
        'from D0 to +20 but beat SPX only 9 times. Just three had a prior drawdown under 10%.'),
    7: ('India', 'After the 2y fell ≥35bp in three sessions it rose in 6/7 from that close to +5 '
        '(median +30.5bp). The reported 14–17 Dec drop of 42bp is unconfirmed.'),
}

READING = """**Cut** · Thu 17 Dec 2026 New York close. Friday’s Asian cash markets had yet to close. The BoJ decision, Malaysian CPI and end of the Korean selling run were unresolved.

**Reading the tables** · D0 is the event session. +1, +5, +10, +20 and +60 count subsequent observations in each market. Policy moves start at the prior close. Other moves start at the event close unless labelled. A full retracement means any close at or below the pre-jump close. The 17–18 Dec markers stay out of historical counts.

Expand each section for the pre-event splits and closest dates. The [C12 definitions and dated inputs](code/README.md) use the last pre-event close for 5- and 21-session moves, 50- and 200-session trends, 2y yields, realised volatility and public positioning. Windows can overlap. This is a descriptive scan.

[Eight-item digest](codex_research.json) · [Sources wanted](#sources-wanted)"""


def generate():
    (ROOT / 'charts').mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    env = {**os.environ, 'MPLBACKEND': 'Agg', 'MPLCONFIGDIR': str(WORK / 'mpl'),
           'PYTHONDONTWRITEBYTECODE': '1', 'OPENBLAS_NUM_THREADS': '1'}
    commands = [
        ('t01_holds.py',), ('t02_boj.py', '--replay'), ('t03_brent.py', '--replay'),
        ('equity_note.py',), ('t04_verify.py',), ('t05_verify.py',),
        ('t06_korea.py',), ('t07.py', '--replay'), ('t08_bridge.py',),
    ]
    for script, *opts in commands:
        print('Replaying', script, flush=True)
        subprocess.run([sys.executable, '-B', str(CODE / script), *opts], cwd=ROOT,
                       env=env, check=True, stdout=subprocess.DEVNULL)


def assemble():
    sections, digests, wanted, slugs = {}, {}, [], {}
    for i in range(1, 9):
        folder = WORK / f't{i:02d}'
        note = (folder / 'section.md').read_text(encoding='utf-8').strip()
        title = note.splitlines()[0]
        assert title.startswith(f'## {i}. ')
        sections[i] = note
        slugs[i] = re.sub('[^a-z0-9 -]', '', title[3:].lower()).replace(' ', '-')
        item = json.loads((folder / 'digest.json').read_bytes())
        assert item['as_of'] == AS_OF
        digests[i] = item
        gap = (folder / 'wanted.md').read_text(encoding='utf-8').strip()
        if gap:
            if not gap.startswith('- '):
                label, sep, description = gap.partition(' · ')
                gap = f'- **{label}**{sep}{description}' if sep else '- ' + gap
            gap = re.sub(r'^- \*\*([^*]+?)(?: \([0-9–]+\))?\.\*\* ', r'- **\1** · ', gap)
            wanted.append(gap)
    intro = '\n'.join(f'- **[{name}](#{slugs[i]})** · {claim}'
                      for i, (name, claim) in LEADS.items())
    parts = ['# What stands out · 18 Dec 2026', intro, READING, *sections.values(),
             '## Sources wanted', '\n'.join(wanted)]
    md = '\n\n'.join(parts).rstrip() + '\n'
    data = json.dumps([digests[i] for i in LEADS], ensure_ascii=False, indent=2, allow_nan=False)
    (ROOT / 'stands_out.md').write_text(md, encoding='utf-8')
    (ROOT / 'codex_research.json').write_text(data + '\n', encoding='utf-8')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    generate()
    assemble()
    from check import verify
    verify()
