"""Small accessible vector figures drawn directly from the published CSVs."""
from xml.sax.saxutils import escape
import pandas as pd
from design import ROOT
from sources import T

FIG=ROOT/'figures'
FIG.mkdir(exist_ok=True)
INK='#142F40'
MUTED='#445C69'
TEAL='#096A6C'
ORANGE='#AB4A21'
GRAY='#D6DEE1'
BG='#FCFBF7'


class Chart:
    def __init__(self,title,caption,legend,height):
        self.e=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 {height}" width="1040" height="{height}" role="img" aria-labelledby="title desc">',
                '<title id="title">'+escape(title)+'</title>','<desc id="desc">'+escape(caption)+'</desc>',
                f'<rect width="1040" height="{height}" fill="{BG}"/>']
        self.text(36,33,'US LABOUR  /  C21                                      26 DEC 2026',14,TEAL,700)
        self.text(36,76,title,30,INK,700)
        self.text(36,108,caption,17,MUTED)
        for label,x,color in zip(legend,[36,331,623],[TEAL,ORANGE,GRAY]):
            self.rect(x,130,16,16,color)
            self.text(x+24,144,label,16,INK,600)

    def text(self,x,y,s,size=17,color=INK,weight=400,anchor='start'):
        self.e.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="DejaVu Sans, sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">'+escape(str(s))+'</text>')

    def rect(self,x,y,w,h,fill):
        self.e.append(f'<rect x="{x:.2f}" y="{y:.2f}" height="{h}" width="{w:.2f}" fill="{fill}"/>')

    def label(self,y,title):
        self.rect(36,y-21,968,1,GRAY)
        self.text(36,y+5,title,16,MUTED,700)

    def row(self,y,name,vals):
        total=sum(vals)
        self.text(36,y+6,name,17)
        x=365
        for v,c in zip(vals,[TEAL,ORANGE,GRAY]):
            w=544*v/total
            if w:
                self.rect(x,y-15,w,30,c)
            if w>=20:
                self.text(x+w/2,y+6,v,16,INK if c==GRAY else '#FFFFFF',700,'middle')
            x+=w
        self.text(1003,y+6,'n = '+str(total),16,MUTED,500,'end')

    def write(self,name):
        (FIG/(name+'.svg')).write_text('\n'.join(self.e+['</svg>'])+'\n')


def rates():
    p=pd.read_csv(T/'packet_sensitivity.csv')
    y=pd.read_csv(T/'yield_disagreements.csv')
    c=Chart('Revisions change the two-year reading',
            'First-hour yield direction from futures when payrolls and unemployment give opposite signals.',
            ['Followed payrolls','Followed unemployment','Flat'],648)
    c.label(190,'All conflicts with a complete price window')
    for part,level in [('2010-18',226),('2019-26',270)]:
        g=y[(y.part==part)&(y.asset=='TU')&(y.horizon=='m60')&(y.left=='NFP')&
            (y.right=='U3')&(y.case=='any')].iloc[0]
        c.row(level,part.replace('-','–'),[g.follows_left,g.follows_right,g.flat])
    for case,level,title in [('intact',320,'Payroll surprise retained its sign after both prior-month revisions'),
                             ('offset',450,'Revisions erased or reversed the payroll surprise')]:
        c.label(level,title)
        for part,offset in [('2010-18',36),('2019-26',80)]:
            g=p[(p.part==part)&(p.asset_window=='TU_m60')&(p.case==case+'_with_both')].iloc[0]
            c.row(level+offset,part.replace('-','–'),[g.NFP,g.U3,g.flat])
    c.text(36,583,'One recent release lacked comparable revisions. The eight-for-eight result has shuffle p 0.0046 and pooled q 0.223.',15,MUTED)
    c.text(36,609,'Counts inside bars. Figures use sign-reversed TU price moves. Revisions arrive with the report.',15,MUTED)
    c.write('revisions')


def calendar():
    c=Chart('The wage skew narrows at the current poll',
          'First prints versus consensus. Each bar shows the split within the labelled historical sample.',
          ['Below','Above','On consensus'],650)
    p=pd.read_csv(T/'component_dates.csv')
    p=p[p.year.between(2010,2026)&p.surprise.notna()]
    a=p[p.release=='AHE']
    z=a[(a.workdays==20)&(a.fifteenth==0)]
    u=p[(p.release=='U3')&(p.implied_change==.1)]
    c.label(190,'Hourly earnings m/m')
    def dates(y,txt,x):
        s=x.surprise
        c.row(y,txt,[(s<0).sum(),(s>0).sum(),(s==0).sum()])
    dates(228,'All reports',a)
    dates(272,'20 weekdays, 15th outside',z)
    dates(316,'Same calendar and 0.3% poll',z[z.consensus==.3])
    dates(360,'Same calendar, December',z[z.month==12])
    c.label(412,'Unemployment when consensus was up 0.1 percentage point')
    dates(452,'All such polls',u)
    dates(496,'Prior exact above printed rate',u[u.prior_rate_residual>0])
    dates(540,'Prior exact at least 0.025 higher',u[u.prior_rate_residual>=.025])
    c.text(36,590,'Counts inside bars. December is the reference month. A 20-weekday gap means four weeks between survey weeks.',15,MUTED)
    c.text(36,616,'The slices overlap. None changes the grade of the preselected rule.',15,MUTED)
    c.write('calendar')


if __name__=='__main__':
    rates()
    calendar()
