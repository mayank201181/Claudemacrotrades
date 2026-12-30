"""Small dependency-free SVG exhibits made from checked-in result tables."""
from html import escape

import pandas as pd
import numpy as np
from design import ROOT
from replay import read

NAVY='#102d42'
SLATE='#465f70'
GREY='#738797'
TEAL='#007065'
TERRA='#af422b'
LIGHT='#e9eff2'
RULE='#c9d7de'
OUT=ROOT/'charts'


class Chart:
    def __init__(self,w,h,title,desc):
        self.name=title
        self.lines=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
          f'<title id="title">{escape(title)}</title>',f'<desc id="desc">{escape(desc)}</desc>',
          '<g font-family="DejaVu Sans, Arial, sans-serif">']
        self.rect(0,0,w,h,'#ffffff')
        self.rect(0,0,w,5,TEAL)

    def text(self,x,y,s,size=15,color=NAVY,weight=400,anchor='start'):
        self.lines.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def rect(self,x,y,w,h,fill,rad=0):
        self.lines.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{rad}" fill="{fill}"/>')

    def save(self,name):
        OUT.mkdir(exist_ok=True)
        (OUT/(name+'.svg')).write_text('\n'.join(self.lines+['</g>','</svg>'])+'\n')


def disagreements():
    a=read('cleveland_winners').query('stage=="final" and clock=="as_available" and side==0').set_index(['release','part'])
    chart=Chart(1136,532,'How often Cleveland beat the poll',
      'Of 31 large monthly core PCE disagreements since 2022, Cleveland was closer twice. The other 29 favoured the survey.')
    t=chart.text
    t(34,36,'01     /     INFLATION      •      RELEASE-EVE ESTIMATES',13,TEAL,700)
    t(33,77,'When the two disagreed, the survey usually won',29,NAVY,700)
    t(34,105,'Cleveland wins / disagreements of at least 0.05 percentage point. Smaller absolute first-print error wins.',16,SLATE)
    for j,(part,label) in enumerate([('through_2021','Through 2021'),('since_2022','2022–26')]):
        x=260+j*430
        t(x,155,label,18,NAVY,700)
        t(x+288,154,'50%',13,GREY,400,'middle')
        for i,(k,series) in enumerate([('headline_m','CPI m/m'),('headline_y','CPI y/y'),('core_m','Core CPI m/m'),
                             ('core_y','Core CPI y/y'),('pce_m','Core PCE m/m'),('pce_y','Core PCE y/y')]):
            y=185+45*i
            s=a.loc[k,part]
            assert s.tie==0
            accent=TERRA if k.startswith('pce_') else TEAL
            if j==0:
                t(34,y+8,series,17,NAVY,700 if k.startswith('pce_') else 400)
                if i in (1,3):
                    chart.rect(34,y+24,1066,1,RULE)
            chart.rect(x,y-7,288,17,LIGHT,1)
            chart.rect(x,y-7,288*2*s.model/s.n,17,accent,1)
            chart.rect(x+287,y-11,1.5,25,SLATE)
            t(x+305,y+7,f'{int(s.model)}/{int(s.n)}',16,accent,700)
            t(x+409,y+7,f'{s.model/s.n:.0%}',15,SLATE,400,'end')
    chart.rect(34,445,1066,1.4,NAVY)
    t(34,475,'The 2022–26 monthly core PCE result is still 5/31 when the outcome is measured before rounding.',16,NAVY,700)
    t(34,505,'Cleveland dated forecasts, first-release indices and archived surveys  ·  26 Dec 2026  ·  Years refer to publication.',13,SLATE)
    chart.save('cleveland')


def atlanta():
    gate=read('atlanta_gate')
    df=gate[gate.time_utc.dt.year.ge(2022)].merge(read('gdp_attribution')[['period','deflator','TY_m30']],on='period')
    assert len(df)==20 and (df.surprise*df.lean>0).sum()==8 and (df.surprise*df.ex_lean>0).sum()==15
    ch=Chart(1190,526,'Atlanta and advance GDP since 2022',
      'All eight thresholded calls were right. Removing 2020 and 2021 from training gives 15 overlapping correct calls. Rates could move the other way.')
    t=ch.text
    t(32,37,'02     /     ADVANCE GDP      •      RELEASE YEAR',13,TEAL,700)
    t(32,78,'Atlanta got eight calls right. Rates often went the other way.',28,NAVY,700)
    t(32,106,'Each column is one release. The first two rows show annualised percentage points relative to the poll.',16,SLATE)
    x0,dx=218,47
    for i in range(5):
        x=x0+4*i*dx
        t(x+2*dx-2,146,str(2022+i),17,NAVY,700,'middle')
        ch.rect(x,155,4*dx-5,2,SLATE)
    labs=['Release month','GDP surprise','Atlanta gap','Full history','Ex 2020–21','Price surprise','TY at +30 min']
    yy=[181,217,252,294,331,373,409]
    for i,(lab,y) in enumerate(zip(labs,yy)):
        t(32,y,lab,15,SLATE if i==0 else NAVY,700 if i in (3,4) else 400)
    for i,r in enumerate(df.itertuples()):
        x=x0+dx*i
        a=x+21
        t(a,yy[0],r.time_utc.strftime('%b'),13,SLATE,400,'middle')
        for row,val in [(1,r.surprise),(2,r.gap)]:
            s=f'{val:+.1f}' if row==1 else f'{val:+.2f}'
            t(a,yy[row],s.replace('-','−'),13,NAVY,700 if row==1 else 400,'middle')
        for row,val in [(3,r.lean),(4,r.ex_lean)]:
            ch.rect(x,yy[row]-21,43,29,TEAL if val else LIGHT,2)
            t(a,yy[row],'↑' if val>0 else '↓' if val<0 else '–',17,'white' if val else GREY,700,'middle')
        for row,v in [(5,r.deflator*r.surprise),(6,r.TY_m30)]:
            color=SLATE if pd.isna(v) or not v else TEAL if v>0 else TERRA
            label='n/a' if pd.isna(v) else ('0' if v==0 else ('Yes' if v>0 else 'No'))
            t(a,yy[row],label,13,color,700,'middle')
    ch.rect(32,431,1122,1,NAVY)
    t(32,458,'Arrows show above / below calls. Both samples overlap. A dash means no call.',15,NAVY,700)
    t(32,483,'Yes = the GDP price index surprise or the implied yield move agreed with the growth surprise. 0 = flat.',14,SLATE)
    t(32,506,'Atlanta dated GDPNow, advance GDP, archived surveys and TY futures  ·  26 Dec 2026  ·  n/a = no matched quote or survey.',13,SLATE)
    ch.save('atlanta')


def figures():
    disagreements()
    atlanta()


if __name__=='__main__':
    figures()
