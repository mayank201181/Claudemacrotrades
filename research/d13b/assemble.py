"""Apply the pre-specified three-test BH procedure and assemble reviewed sections.

The data and research decisions are in oil/, gas/ and equity/. Pass --scores to
print the joint decision after all three stats.json files have been generated.
Without that flag also rebuild verdicts.md, completeness.md and the digest.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOPICS = ('oil', 'gas', 'equity')
LABELS = ('Brent', 'TTF', 'Equity ranks')
FIELDS = ('topic', 'headline', 'n', 'base_rate', 'caveat', 'assets', 'as_of', 'why_rejected', 'grade')
WARNING = ('**These three ideas were selected from a scan of ten topics with many splits each.** '
           'The original counts were known before confirmation. The tests below measure how much of that evidence survives.')


def bh(probabilities):
    """Return monotone adjusted p-values in input order, including ties."""
    if not probabilities or not all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities):
        raise ValueError('invalid family of probabilities')
    n = len(probabilities)
    indices = sorted(range(n), key=probabilities.__getitem__)
    answer = [1.] * n
    running = 1.
    for rank in range(n, 0, -1):
        i = indices[rank - 1]
        running = min(running, probabilities[i] * n / rank)
        answer[i] = running
    return answer


def grade(fresh, matched, search_p, adjusted):
    if fresh not in ('reverse', 'unresolved', 'agree') or type(matched) is not bool:
        raise ValueError('unknown replication direction or matched status')
    if fresh == 'reverse':
        return 'D'
    if fresh != 'agree':
        return 'C'
    missed = sum((not matched, search_p >= 0.05, adjusted > 0.10))
    return 'ABC'[min(2, missed)]


def load(folder, name):
    return json.loads((HERE / folder / (name + '.json')).read_text())


def decisions():
    stats = [load(folder, 'stats') for folder in TOPICS]
    adjusted = bh([s['search_p'] for s in stats])
    for label, s, q in zip(LABELS, stats, adjusted):
        assert math.isfinite(s['raw_p']) and 0 <= s['raw_p'] <= 1
        yield dict(topic=label, raw_p=s['raw_p'], search_p=s['search_p'], bh_q=q,
                   fresh=s['fresh'], matched=s['matched'], fdr_pass=q <= .1,
                   grade=grade(s['fresh'], s['matched'], s['search_p'], q))


def score_table(rows):
    text = ['## How much survived the search?', '',
            '| Rule | Fixed p | Search p | BH q | 10% FDR | Fresh evidence | Beat matches | Grade |',
            '|---|---:|---:|---:|:---:|---|:---:|:---:|']
    wording = {'agree': 'Agrees', 'reverse': 'Reversed', 'unresolved': 'Unresolved'}
    for row in rows:
        bits = [row['topic'], *(f"{row[k]:.3%}" for k in ('raw_p', 'search_p', 'bh_q')),
                'Yes' if row['fdr_pass'] else 'No', wording[row['fresh']],
                'Yes' if row['matched'] else 'No', '**' + row['grade'] + '**']
        text.append('| ' + ' | '.join(bits) + ' |')
    text += ['', 'Fixed p tests the specified direction after counting linked cases once. Search p also allows '
             'for choices within the original topic. BH q applies Benjamini–Hochberg to the three unrounded '
             'search probabilities. It leaves the original selection across ten topics unresolved.',
             '', '[Frozen rules and grading](protocol.md) · [Full precision](decisions.csv) · '
             '[Coverage by test](completeness.md) · [Reproduction](README.md)']
    return '\n'.join(text)


def rebase(body, folder):
    """Resolve the relative links in each self-contained topic from the report root."""
    def adjust(match):
        path = match[1]
        if path.startswith(('#', '/', 'https:', 'http:', 'mailto:')):
            return match[0]
        if path.startswith('../'):
            return '](' + path[3:] + ')'
        return '](' + folder + '/' + path.removeprefix('./') + ')'
    return re.sub(r'\]\(([^)\n]+)\)', adjust, body)


def documents(rows):
    top = ['# D13b | Three confirmation tests · 27 December 2026', WARNING]
    sections = []
    checks = ['# D13b | Coverage by test', '', WARNING, '',
              '| Item | Test | Status | Reason or evidence |', '|:---:|---|:---:|---|']
    items = []
    for i, (folder, row) in enumerate(zip(TOPICS, rows), 1):
        here = HERE / folder
        body = (here / 'report.md').read_text().strip()
        front = (here / 'summary.md').read_text().strip()
        checklist = (here / 'checks.md').read_text().strip()
        item = load(folder, 'item')
        assert item['grade'] == row['grade'], (folder, row, item['grade'])
        assert item['topic'] == i and set(item) == set(FIELDS)
        assert len([x for x in front.splitlines() if x.strip()]) == 3, folder
        top.append(rebase(front, folder))
        sections.append(rebase(body, folder))
        checks.extend(rebase(checklist, folder).splitlines())
        items.append({k: item[k] for k in FIELDS})
    checks += ['| All | Benjamini–Hochberg across three search probabilities | done | '
               '[Joint decisions](decisions.csv) use unrounded values at 10% FDR. |']
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return {
        'decisions.csv': out.getvalue(),
        'verdicts.md': '\n\n'.join([*top, score_table(rows), *sections]) + '\n',
        'codex_research.json': json.dumps(items, indent=2, ensure_ascii=False, allow_nan=False) + '\n',
        'completeness.md': '\n'.join(checks) + '\n',
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scores', action='store_true')
    args = parser.parse_args()
    rows = list(decisions())
    print(score_table(rows))
    if not args.scores:
        for name, content in documents(rows).items():
            (HERE / name).write_text(content)
