"""Standalone item 3 figure. All plotted observations are saved as CSVs."""
from html import escape
from math import ceil
import pandas as pd
from shared import CHARTS, TABLES


def draw():
    fresh=pd.read_csv(TABLES/'i3_fresh.csv')
    controls=pd.read_csv(TABLES/'i3_controls.csv')
    grid=pd.read_csv(TABLES/'i3_fragility.csv')
    base=grid[grid.cut==1].set_index('measure')
    raw=fresh[fresh.measure=='spot_d1'].set_index('sample')
    pair=controls[(controls['sample']=='matched on RV20')&(controls.measure=='spot_d1')].iloc[0]
    rows=[('One hour, exact',base.loc['spot_exact_1h']),('Same NY close',base.loc['spot_d0']),
          ('Next NY close',raw.loc['Thai full']),('First half',raw.loc['first']),
          ('Second half',raw.loc['second']),('Matched on RV20',pair)]
    xmax=ceil(10*max(max(row.miss_median_abs,row.ordinary_median_abs) for _,row in rows))/10
    start=260
    width=485
    ink='#102b43'
    secondary='#4a6176'
    miss='#a13b17'
    normal='#036d75'
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="615" viewBox="0 0 1100 615" role="img" aria-labelledby="title desc">',
         '<title id="title">USDTHB move sizes by window and prior volatility</title>',
         '<desc id="desc">Median absolute percent moves after larger Thai deficit surprises versus ordinary releases. Counts in parentheses.</desc>',
         '<rect width="1100" height="615" fill="#fff"/>']
    def text(x,y,s,size=17,color=ink,weight=400,anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans, Arial, sans-serif" '
                   f'font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')
    def line(x1,y1,x2,y2,color,w):
        svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{w}"/>')
    def x(v):
        return round(start+width*v/xmax,2)
    text(34,48,'USDTHB after a wider Thai customs deficit',30,ink,700)
    text(34,82,'Median absolute move from the last pre-release quote, %   ·   Sample counts in parentheses',18,secondary)
    line(34,106,1066,106,'#d4dee4',1)
    text(34,144,'HORIZON',15,secondary,700)
    text(899,144,'Wider deficit',17,miss,700,'end')
    text(1064,144,'Ordinary',17,normal,700,'end')
    svg.append('<rect x="23" y="277" width="1054" height="52" fill="#f0f5fa"/>')
    for k in range(round(10*xmax)+1):
        gx=x(k/10)
        line(gx,161,gx,512,'#dbe3e9',1)
        text(gx,144,f'{k/10:.1f}',15,secondary,400,'middle')
    text(34,359,'NEXT CLOSE',15,secondary,700)
    for (title,row),y in zip(rows,[190,247,304,395,448,501]):
        a,b=row.miss_median_abs,row.ordinary_median_abs
        text(34,y+6,title,18,ink,700 if title=='Next NY close' else 400)
        line(x(a),y,x(b),y,'#afbdc7',4)
        svg.append(f'<rect x="{x(b)-7}" y="{y-7}" width="14" height="14" fill="{normal}"/>')
        svg.append(f'<circle cx="{x(a)}" cy="{y}" r="8" fill="{miss}" stroke="#fff" stroke-width="1"/>')
        text(899,y+6,f'{a:.3f}  ({int(row.miss_n)})',18,miss,700,'end')
        text(1064,y+6,f'{b:.3f}  ({int(row.ordinary_n)})',18,normal,700,'end')
    line(34,536,1066,536,'#d4dee4',1)
    text(34,567,'A deficit at least 1 prior SD below consensus versus releases inside ±1 SD. NY close at 17:00.',16,secondary)
    text(34,592,'RV20 uses the previous 20 daily returns. Matched counts include reused controls. D12 public releases and OANDA.',15,secondary)
    svg.append('</svg>')
    (CHARTS/'i3.svg').write_text('\n'.join(svg)+'\n')
