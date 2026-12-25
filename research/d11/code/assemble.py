"""Publish the nine topic outputs together. The order is an editorial choice for this turn."""
import json
import re

from sources import ROOT, WORK, verify

LEAD = """# D11 · What stands out for 28 Dec 2026 – 15 Jan 2027

- **[Diesel · 24 Dec](#t07)** Heating oil fell 3.85% as prompt Brent rose 0.17%. From that type of close to +2 NYMEX sessions in backwardation, Brent fell in 14/39 vs 1,482/3,348. The latest path is open.
- **[Yuan · 24 Dec](#t04)** With USD/CNH down ≥0.35% and a stronger fix, SGD gained net of DXY from the prior mark to +2 CNH sessions on 83/103 vs 1,348/2,672 dates. The fix and SGD mark precede the CNH close.
- **[Yen · 24 Dec–5 Jan](#t08)** After a daily USD/JPY move of ≥1.5%, spot revisited the prior close by the second following close in 2/15 cases vs 164/569 outside the turn. Jumps cluster and daily bars can miss same-day reversals.
- **[China PMI · 31 Dec, 09:30 SGT](#t09)** With FX open, AUD/USD rose from just before the print to the first 30–60 minutes on 7/11 large beats vs 67/122 prints. Only one December beat cleared 1 SD in 2012–25.
- **[Treasuries](#t02)** ZN fell from CFTC publication day to +10 settlements on 7/8 three-year short records scaled by open interest vs 416/817 releases. The 11 Dec contract record failed that test.
- **[US claims · 26–31 Dec](#t05)** The 10y yield rose from prior to release close on 4/5 strong prints vs 3/14 ordinary and 7/19 overall. Just five holiday cases, with other data often released alongside.
- **[French supply](#t06)** With a larger plan and wider Q4, the 10y OAT−Bund proxy widened from the last December close to 15 Jan in 1/5 vs 10/22 Januaries. The 2027 plan is provisional and Q4 is open.
- **[China technology restrictions](#t01)** USD/CNH rose from the last pre-announcement close to two closes after D0 in 4/17 vs 1,132/2,303 cases. Some Chinese actions answered tariffs.

**Through Thursday 24 Dec 2026** · [SPX streaks and VIX](#t03) · [22–24 Dec marks](code/market_coverage.csv) · [Methods and clocks](code/README.md) · [Frozen rules](confirm_candidates.md) · [Digest](codex_research.json)

The tables count only observed endpoints. Each topic links to its full pre-event splits, five closest past setups and any paths split at the last December close. The French spread is unknown on 24 Dec. FX uses the session’s closing date in New York or the stated local reference mark.
"""

LABELS = ['China restrictions','Treasury futures','SPX','Yuan','Claims','France','Diesel','Yen','PMI']


def assemble():
    verify()
    parts = [LEAD.strip()]
    items, wanted = [], []
    for i, label in enumerate(LABELS, 1):
        key = f't{i:02}'
        section = (WORK / f'{key}.md').read_text().strip()
        assert section.startswith(f'## {i}. ') and f'(charts/{key}.png)' in section
        section, _, note = section.partition('**Sources wanted**')
        if note:
            wanted.append(f'- **[{label}](#{key})** ' + note.strip().lstrip('·— '))
        parts.extend([f'<a id="{key}"></a>',section.strip()])
        items.append(json.loads((WORK / f'{key}.json').read_text()))
    # Prevent edits to calculations from silently leaving stale editorial comparisons.
    for line in LEAD.splitlines():
        if not line.startswith('- '):
            continue
        n=int(re.search(r'\(#t(\d\d)\)',line)[1])
        for ratio in re.findall(r'\b[\d,]+/[\d,]+\b',line):
            assert ratio in parts[2*n],(n,ratio)
    parts.extend(['## Sources wanted','\n'.join(wanted)])
    (ROOT/'stands_out.md').write_text('\n\n'.join(parts)+'\n')
    (ROOT/'codex_research.json').write_text(json.dumps(items,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


if __name__=='__main__':
    assemble()
