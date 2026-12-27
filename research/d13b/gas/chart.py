"""The 13 hand-picked histories and the nine episode weights. No external assets."""
from html import escape
import numpy as np
import pandas as pd
from inputs import BASE


def chart(cases,paths):
    events = cases[(cases.asset=='TTF') & (cases.group=='advance')]
    xs = paths[(paths.asset=='TTF') & (paths.group=='advance')]
    ink='#122735'
    light='#59717c'
    down='#007764'
    up='#b64628'
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 780" width="1120" height="780">',
             '<title>TTF at each dated supply cutoff. Rolling and same-contract comparisons.</title>',
             '<rect width="1120" height="780" fill="#fcfcfa"/>']
    def text(x,y,word,size=16,col=ink,weight=400,anchor='start'):
        parts.append(f'<text x="{x}" y="{y}" fill="{col}" font-family="Arial, sans-serif" '
                     f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(word))}</text>')
    def line(x,y,xx,yy,color,w=1):
        parts.append(f'<line x1="{x:.2f}" y1="{y}" x2="{xx:.2f}" y2="{yy}" stroke="{color}" stroke-width="{w}"/>')
    def dot(x,y,color,fill,r=5):
        parts.append(f'<circle cx="{x:.2f}" cy="{y}" r="{r}" stroke="{color}" stroke-width="2" fill="{fill}"/>')
    text(40,44,'Dutch gas around announced supply cuts',30,ink,700)
    text(40,76,'D−1 close to D+1 close, %  •  D0 is the first session on or after implementation.',18,light)
    text(40,112,'Effective date',15,light,700)
    text(184,112,'Supply event',15,light,700)
    text(416,112,'Front',15,light,700,'end')
    text(510,112,'Fixed',15,light,700,'end')
    text(1070,112,'Rolling and fixed returns (%)',15,light,700,'end')
    limit = np.ceil(np.nanmax(abs(events[['D1_pct','fixed_pct']].values))/5)*5
    xx = lambda v: 808+v*255/limit
    for level in (-limit,-limit/2,0,limit/2,limit):
        x=xx(level)
        line(x,126,x,654,'#cad6d5' if level else '#5d7278',1 if level else 1.5)
        text(x,674,f'{level:g}',14,light,400,'middle')
    for num,ev in enumerate(events.itertuples()):
        y = 149+40*num
        if not ev.counted:
            parts.append(f'<rect x="28" y="{y-22}" width="1058" height="39" fill="#dfe9eb" opacity="0.58"/>')
        tone = down if ev.D1_pct<0 else up
        text(40,y+5,ev.effective.strftime('%d %b %Y'),16,ink)
        text(184,y+5,ev.event,16,ink)
        text(416,y+5,f'{ev.D1_pct:+.2f}',16,tone,700,'end')
        text(510,y+5,f'{ev.fixed_pct:+.2f}',16,light,400,'end')
        line(xx(0),y,xx(ev.D1_pct),y,tone,3)
        dot(xx(ev.D1_pct),y,tone,tone,5)
        dot(xx(ev.fixed_pct),y,ink,'none',8)
        line(28,y+19,1086,y+19,'#e4ecea')
    dot(46,705,down,down)
    text(62,711,'Rolling front',16)
    dot(206,705,ink,'none',7)
    text(222,711,'D+1 delivery held from D−1',16)
    text(508,711,'Shaded events share the 11 May 2022 episode.',16,light)
    text(40,751,'Source  •  D13 T08 event ledger and public TTF curve archive. January cases start at the last December mark.',15,light)
    parts.append('</svg>')
    (BASE/'cutoffs.svg').write_text('\n'.join(parts)+'\n')
