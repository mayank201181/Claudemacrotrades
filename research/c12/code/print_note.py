"""Optional A4 rendering of study.md. Requires ReportLab 4.4.4 and Liberation Sans."""
from __future__ import annotations

from itertools import groupby
import os
from pathlib import Path
import re
import subprocess
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
REF = '48e38ccef43a580a5c6e3f51231f252a336faf60'
BASE = f'https://github.com/mayank201181/Claudemacrotrades/blob/{REF}/research/c12/'
WIDTH, HEIGHT = A4
MARGIN = 34
LINE = WIDTH - 2 * MARGIN
INK, NAVY, MUTED = '#152e40', '#1c4159', '#476478'
TEAL, LIGHT, FOG = '#006d66', '#d6e4e7', '#f0f5f6'
LINK = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')


def fonts():
    for suffix in ('Regular', 'Bold'):
        name = f'LiberationSans-{suffix}.ttf'
        font = os.getenv('LIBERATION_SANS_DIR')
        choices = [Path(font) / name] if font else list(Path('/usr/share/fonts').rglob(name))
        if not choices:
            raise RuntimeError('Set LIBERATION_SANS_DIR to the directory containing Liberation Sans')
        pdfmetrics.registerFont(TTFont(suffix, str(sorted(choices)[0])))
    pdfmetrics.registerFontFamily('Regular', normal='Regular', bold='Bold', italic='Regular', boldItalic='Bold')


def markup(s):
    t = escape(s).replace('–', '-').replace('—', '-')
    t = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', t)
    return LINK.sub(lambda m: f'<a color="{TEAL}" href="{BASE + m[2]}"><u>{m[1]}</u></a>', t)


def text(c, x, y, s, size, color=INK, face='Regular', right=False):
    c.setFillColor(HexColor(color))
    c.setFont(face, size)
    (c.drawRightString if right else c.drawString)(x, y, s)


def rect(c, x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, y, w, h, fill=1, stroke=0)


def paragraph(c, y, s, size, bullet=False, color=INK):
    style = ParagraphStyle('body', fontName='Regular', fontSize=size, leading=1.24*size,
                           textColor=HexColor(color), splitLongWords=False)
    p = Paragraph(markup(s), style)
    left = MARGIN + (10 if bullet else 0)
    w, h = p.wrap(WIDTH - left - MARGIN, HEIGHT)
    if bullet:
        rect(c, MARGIN, y - .78*size, 3.5, 3.5, TEAL)
    p.drawOn(c, left, y-h)
    return y - h - 4.2


def grid(c, y, raw, scale):
    cells = [[v.strip() for v in line.strip('|').split('|')] for line in raw]
    headers, alignment, *rows = cells
    assert all(len(r) == len(headers) for r in cells)
    size = 9.25 * scale
    padding = 3.6
    def unpack(i, value):
        match = LINK.fullmatch(value)
        s = match[1] if match else value.strip('*')
        face = 'Bold' if i == 0 or value.startswith('**') else 'Regular'
        return s, face, match[2] if match else None

    items = [[unpack(i, value) for value in r] for i, r in enumerate([headers] + rows)]
    lengths = [max(pdfmetrics.stringWidth(s, face, size) for s, face, link in col) for col in zip(*items)]
    factor = min(1, (LINE - 2*padding*len(lengths))/sum(lengths))
    size *= factor
    assert size > 8.25, size
    extra = (LINE - sum(lengths)*factor) / len(lengths)
    widths = [width * factor + extra for width in lengths]
    stride = 16.7 * scale
    y -= 2
    for i, row in enumerate(items):
        y -= stride
        if i == 0:
            rect(c, MARGIN, y, LINE, stride, NAVY)
        elif i % 2:
            rect(c, MARGIN, y, LINE, stride, FOG)
        x = MARGIN
        for field, width, align in zip(row, widths, alignment):
            s, face, link = field
            right = align.endswith(':')
            w = pdfmetrics.stringWidth(s, face, size)
            assert w < width - 2 * padding + .01
            pos = x + width - padding if right else x + padding
            baseline = y + (stride - size*.68)/2
            color = '#ffffff' if i == 0 else TEAL if link else INK
            text(c, pos, baseline, s, size, color, face, right)
            if link:
                left = pos - w if right else pos
                c.linkURL(BASE + link, (left, baseline-2, left+w, baseline+size), relative=0)
            x += width
    rect(c, MARGIN, y, LINE, .65, LIGHT)
    return y - 7.3


def page(c, page_no, content, scale=1):
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    title = lines.pop(0).removeprefix('# ')
    meta = next(s for s in lines if s.startswith('*C12'))
    lines.remove(meta)
    caption = meta.split(' · ', 2)[2].split('*')[0]
    c.bookmarkPage(f'section-{page_no}')
    c.addOutlineEntry(title, f'section-{page_no}')
    text(c, MARGIN, HEIGHT-29, 'C12     /     POLICY AND FX', 9.2, TEAL, 'Bold')
    text(c, WIDTH-MARGIN, HEIGHT-29, 'PRE-EVENT STUDY     /     17 DEC 2026', 8.4, MUTED, 'Bold', True)
    rect(c, MARGIN, HEIGHT-37, LINE, .8, LIGHT)
    size = min(21, LINE/pdfmetrics.stringWidth(title, 'Bold', 1))
    text(c, MARGIN, HEIGHT-61, title, size, INK, 'Bold')
    assert pdfmetrics.stringWidth(caption, 'Regular', 9.2) < LINE
    text(c, MARGIN, HEIGHT-77, caption, 9.2, MUTED)
    y = HEIGHT - 87
    for is_table, group in groupby(lines, key=lambda s: s.startswith('|')):
        if is_table:
            y = grid(c, y, list(group), scale)
            continue
        for line in group:
            if line.startswith('## '):
                y -= 13.9 * scale
                text(c, MARGIN, y, line[3:], 12.4 * scale, TEAL, 'Bold')
                y -= 5.2
                continue
            bullet = line.startswith('- ')
            y = paragraph(c, y, line.removeprefix('- '), 10.2 * scale, bullet)
    print(f'Page {page_no} remaining space above footer {y-38:.1f} pt')
    assert y > 39, (page_no, y)
    rect(c, MARGIN, 34, LINE, .8, LIGHT)
    text(c, MARGIN, 20, 'C12    /    PUBLIC SOURCES', 8.0, MUTED, 'Bold')
    text(c, MARGIN+128, 20, 'Data, methods and source register', 8.4, TEAL)
    c.linkURL(BASE+'README.md', (MARGIN+126, 17, MARGIN+269, 30), relative=0)
    text(c, WIDTH-MARGIN, 20, f'{page_no}   /   2', 8.5, MUTED, 'Bold', True)
    c.showPage()


def main():
    fonts()
    source = (ROOT / 'study.md').read_text()
    stamp = subprocess.check_output(['git', 'show', '-s', '--format=%ct', REF], cwd=ROOT, text=True)
    os.environ['SOURCE_DATE_EPOCH'] = stamp.strip()
    c = Canvas(str(ROOT / 'study.pdf'), pagesize=A4, invariant=1, pageCompression=1)
    c.setTitle('C12 | Policy decisions and pre-event price action')
    c.setAuthor('C12')
    c.setSubject('17 Dec 2026, decision snapshot at 11:42 UTC')
    first, second = source.split('<div style="break-after:page"></div>')
    page(c, 1, first, 1.065)
    page(c, 2, second, 1.065)
    c.save()


if __name__ == '__main__':
    main()
