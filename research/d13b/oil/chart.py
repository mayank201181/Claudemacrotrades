"""One self-contained SVG. No network calls or provider series."""
from html import escape


def chart(merged, out):
    key = merged[merged.test=='D13 Brent']
    dated = merged[merged.test=='Dated Brent']
    dates = key.index[key.qualified | dated.qualified]
    width, height = 1140, 256+len(dates)*39
    navy,soft,green,red,ice = '#153348','#435c6b','#006c64','#aa4229','#dce9ed'
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
             '<title>How often did Brent retain half the opening gap?</title>',
             '<desc>Weekend attacks for which either the daily or the dated opening mark gives an up gap of at least one percent. Repeated episode members are flagged.</desc>',
             '<rect width="100%" height="100%" fill="#fff"/>',
             '<g font-family="DejaVu Sans, Arial, sans-serif">']

    def text(x,y,string,size=16,fill=navy,anchor='start',bold=False):
        lines.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                     f'font-weight="{700 if bold else 400}">{escape(string)}</text>')

    def line(x1,y1,x2,y2,colour=ice,weight=1):
        lines.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{colour}" stroke-width="{weight}" />')

    text(30,35,'BRENT   /   WEEKEND ATTACK REPORTS   /   2005–2026',15,green,bold=True)
    text(30,76,'Does Tuesday keep half of the opening gap?',30,bold=True)
    text(30,105,'All weekends qualifying on either clock. The last column shows the alternative mark used for the gap.',17,soft)
    for x,t,anchor in [(30,'Monday','start'),(310,'Daily gap','end'),(474,'Kept Tue','end'),
                       (667,'Revised gap','end'),(835,'Kept Tue','end'),(875,'Source','start')]:
        text(x,151,t,16,soft,anchor,True)
    line(30,165,1105,165,navy,2)
    for i,d in enumerate(dates):
        a,b = key.loc[d],dated.loc[d]
        y = 191+i*39
        if i%2==0:
            lines.append(f'<rect x="30" y="{y-24}" width="1075" height="38" fill="#f2f7f9"/>')
        text(35,y,str(d.date()),17,bold=True)
        for r,u,v in [(a,310,474),(b,667,835)]:
            text(u,y,f'{r.gap_pct:+.2f}%' if r.gap_pct==r.gap_pct else 'n/a',17,navy,'end')
            if r.qualified:
                # Bars share a 0–500% scale. The fixed 50% reference is
                # the vertical marker. Negative retentions point left.
                extent = max(-1.,min(5.,float(r.kept_tue)))*12
                line(v-128,y-6,v-56,y-6,ice,3)
                line(v-116,y-6,v-116+extent,y-6,green if r.hit else red,7)
                line(v-110,y-13,v-110,y+1,navy,1.5)
                text(v,y,f'{r.kept_tue:.0%}'+(' *' if r.linked else ''),17,
                     green if r.hit else red,'end',True)
                lines.append(f'<circle cx="{v+18}" cy="{y-6}" r="5" fill="{green if r.hit else red}"/>')
            else:
                text(v,y,'outside',15,soft,'end')
        text(875,y,{'daily':'Daily only','hour':'18:00 NY bar','EIA ICE':'ICE via EIA'}[b.measure],16,soft)
    line(30,height-72,1105,height-72)
    text(30,height-46,'Tick = 50% retained. Red = below 50%.  * Later linked weekend, excluded from the count.',15,soft)
    text(30,height-20,'D13, EIA and Yahoo Finance. The hourly bar is a proxy. ICE and NYMEX BZ can give different opens.',15,soft)
    lines.append('</g></svg>')
    out.write_text('\n'.join(lines)+'\n')
