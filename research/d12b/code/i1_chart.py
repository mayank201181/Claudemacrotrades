"""One SVG, comparing the frozen sample and each fresh population on identical axes."""
from html import escape
import pandas as pd
from shared import CHARTS, TABLES


def chart():
    samples = pd.read_csv(TABLES / 'i1_fresh.csv').set_index('sample')
    grid = pd.read_csv(TABLES / 'i1_fragility.csv')
    first = grid[(grid.series == 'front') & (grid.sessions == 5) &
                 (grid.cutoff_pct == 5) & grid.omitted_year.isna()].iloc[0]
    rows = [('Nifty · January', 100 * first.down / first.n, 100 * first.all_down / first.all_n,
             first.n, first.all_n)]
    for name, label in [('Sensex before 2002', 'Sensex · Jan 1989–2001'),
                        ('Nifty excluding January', 'Nifty · February–December'),
                        ('Five importers, year-weighted', 'Importer mean · January'),
                        *[(k, k) for k in ('KOSPI', 'TAIEX', 'Nikkei 225', 'SET', 'TOPIX')]]:
        s = samples.loc[name]
        rows.append((label, s.rate_signal, s.rate_all, s.n_signal, s.n_all))
    navy, gray, teal, orange = '#152f42', '#496273', '#006b67', '#bc490d'
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="716" viewBox="0 0 1120 716" role="img" aria-labelledby="title description">',
             '<title id="title">First five local sessions after a Brent fall of at least five percent</title>',
             '<desc id="description">Rate of negative equity index returns in highlighted periods versus all starts. The importer mean gives each January equal weight.</desc>',
             '<rect width="1120" height="716" fill="white"/>',
             '<g font-family="Arial, Helvetica, sans-serif" font-variant-numeric="tabular-nums">']

    def txt(x, y, s, size=17, color=navy, weight=400, anchor='start'):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" '
                     f'text-anchor="{anchor}">{escape(s)}</text>')

    def line(x1, y1, x2, y2, stroke, width=1):
        parts.append(f'<line x1="{x1}" x2="{x2}" y1="{y1}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"/>')

    def marker(x, y, signal):
        if signal:
            parts.append(f'<circle cx="{x}" cy="{y}" r="7" fill="{orange}" stroke="white" stroke-width="1.5"/>')
        else:
            parts.append(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" fill="{teal}" stroke="white" stroke-width="1.5"/>')

    txt(34, 41, 'How often did equities finish lower after five sessions?', 29, navy, 700)
    txt(34, 73, 'Local price index from the preceding month-end to session five. All starts are in 2002–26 unless shown.', 18, gray)
    marker(43, 106, True)
    txt(60, 112, 'After Brent fell at least 5% in the prior month', 17, orange, 600)
    marker(475, 106, False)
    txt(492, 112, 'All comparable starts', 17, teal, 600)
    txt(34, 156, 'Sample', 16, gray, 600)
    for i in range(0, 101, 20):
        x = 309 + 4.4 * i
        txt(x, 156, f'{i}%', 15, gray, 400, 'middle')
        line(x, 169, x, 612, '#dfe7eb')
    for x, label in [(844, 'After fall'), (929, 'All'), (1080, 'n · fall / all')]:
        txt(x, 156, label, 16, gray, 600, 'end')
    line(31, 169, 1083, 169, '#b6c9d2')
    for i, (name, after, base, n, total) in enumerate(rows):
        y = 198 + 46 * i + (13 if i > 0 else 0) + (13 if i > 3 else 0)
        weight = 700 if i in (0, 3) else 400
        if i in (1, 4):
            line(31, y-30, 1083, y-30, '#b6c9d2')
        txt(34 if i < 4 else 53, y+6, name, 18, navy, weight)
        x0, x1 = 309 + 4.4 * base, 309 + 4.4 * after
        if pd.notna(after):
            line(x0, y+4, x1, y-4, '#9faeb7', 3)
            marker(x1, y-4, True)
        marker(x0, y+4, False)
        txt(844, y+6, f'{after:.1f}%' if pd.notna(after) else '—', 18, orange, weight, 'end')
        txt(929, y+6, f'{base:.1f}%', 18, teal, weight, 'end')
        txt(1080, y+6, f'{int(n)} / {int(total)}', 18, navy, weight, 'end')
    line(31, 618, 1083, 618, '#b6c9d2')
    txt(34, 648, 'The first row came from the scan. Each importer year contributes one mean of five decline indicators.', 17, gray)
    txt(34, 679, 'Source  ·  D12 paired Brent closes and dated local cash index files in i1_sources.csv. Cut 26 Dec 2026 SGT.', 15, gray)
    parts.extend(['</g>', '</svg>'])
    (CHARTS / 'i1.svg').write_text('\n'.join(parts) + '\n')


if __name__ == '__main__':
    chart()
