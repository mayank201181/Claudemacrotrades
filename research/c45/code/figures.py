"""Small dependency-free SVG charts drawn from the checked-in event tables."""
from html import escape
from design import ROOT
from cascade import read
from scorecard import sign

O=ROOT/"figures"
INK="#142d45"
GREY="#476072"
PALE="#e4ebef"
TEAL="#027868"
RUST="#b2412e"
BLUE="#1a5f9a"
SAND="#f4f7f8"
WHITE="#ffffff"


def fmt(x,n=1):
    return f"{x:.{n}f}" if abs(x)<1e-8 else sign(x,n)


class Chart:
    def __init__(self,number,title,sub,h):
        self.h=h
        self.lines=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{h}" viewBox="0 0 1120 {h}" role="img">',
                    f'<title>{escape(title)}</title>', f'<desc>{escape(sub)}</desc>',
                    '<style>text{font-family:Inter,Arial,Helvetica,sans-serif;font-variant-numeric:tabular-nums}</style>']
        self.box(0,0,1120,h,WHITE)
        self.box(0,0,1120,6,INK)
        self.box(0,0,210,6,TEAL)
        self.text(34,36,f"C45   /   {number}     •     MACRO SURPRISES",14,TEAL,700)
        self.text(1086,36,"27 DEC 2026     /     00:17 UTC",14,GREY,600,"end")
        self.text(34,79,title,31,INK,700)
        self.text(34,111,sub,17,GREY)
    def text(self,x,y,t,size=15,color=INK,weight=400,anchor="start"):
        self.lines.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(t))}</text>')
    def box(self,x,y,w,h,color):
        self.lines.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{color}"/>')
    def line(self,x,y,x1,y1,color=PALE,width=1):
        self.lines.append(f'<path d="M{x:.2f} {y:.2f} L{x1:.2f} {y1:.2f}" stroke="{color}" fill="none" stroke-width="{width}"/>')
    def dot(self,x,y,r,color,stroke="none",sw=0):
        self.lines.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{color}" stroke="{stroke}" stroke-width="{sw}"/>')
    def save(self,name,notes):
        self.line(34,self.h-75,1086,self.h-75)
        self.text(34,self.h-48,notes[0],15,GREY)
        self.text(34,self.h-22,notes[1],14,GREY)
        self.lines.append('</svg>')
        (O/(name+".svg")).write_text("\n".join(self.lines)+"\n")


def euro():
    d=read("market_schatz_dates").query("unanimous3==1").sort_values("time_utc")
    assert len(d)==15 and d.surprise.gt(0).sum()==13 and d.eur_60m_fx_bp.lt(0).sum()==12
    c=Chart("01","Thirteen headline beats, twelve first-hour euro declines",
            "All 15 occasions when Spain, France and Germany beat before the euro flash. Rows use Eurostat release dates.",798)
    for x,caption,units in [(34,"Release","UTC"),(205,"Headline","error, pp"),(411,"Core","error, pp"),
                            (637,"German 2y","noon to noon, bp"),(883,"EUR/USD","first hour, log bp")]:
        c.text(x,151,caption,17,INK,700)
        c.text(x,170,units,14,GREY)
    for i,r in enumerate(d.itertuples()):
        y=198+31*i
        if i%2==0:c.box(30,y-16,1060,30,SAND)
        c.text(34,y+5,r.time_utc.strftime("%d %b %Y"),15,INK,500)
        if not r.all_annual:c.text(145,y+5,"m",13,GREY,700)
        for zero,mult,pos,val,n in [(229,145,384,r.surprise,1),(435,145,564,r.core_surprise,1),
                                    (696,4.6,820,r.schatz_yield_bp,0),(953,4.7,1081,r.eur_60m_fx_bp,1)]:
            color=TEAL if val>0 else RUST if val<0 else GREY
            c.line(zero,y-13,zero,y+13,"#bacad3",1)
            if val:c.box(min(zero,zero+mult*val),y-5,abs(mult*val),10,color)
            else:c.dot(zero,y,3,color)
            c.text(pos,y+5,fmt(val,n),15,color,600,"end")
    c.line(34,660,1086,660,INK,1.3)
    c.text(34,692,"Median",17,INK,700)
    for x,name,n in [(384,"surprise",1),(564,"core_surprise",1),(820,"schatz_yield_bp",0),(1081,"eur_60m_fx_bp",1)]:
        c.text(x,692,fmt(d[name].median(),n),17,INK,700,"end")
    c.save("euro",["m marks a monthly national surprise used in place of a missing annual poll. All other rows use annual errors.",
                   "Sources  /  Survey calendars, Bundesbank BBSSY and OANDA. The cash yield window also includes earlier news."])


def states():
    d=read("state_estimates").query("lean!=0").sort_values("time_utc")
    assert len(d)==14 and d.same_call_all_sets.sum()==6
    c=Chart("02","Only six German calls survive every eligible triplet",
            "State-implied error against the German survey, pp. The third release was tied on every date.",796)
    c.box(35,140,23,16,PALE)
    c.text(68,153,"Inside the gate",15,GREY)
    c.line(242,148,274,148,BLUE,4)
    c.text(283,153,"Range across tied states",15,GREY)
    c.dot(533,148,6,BLUE)
    c.text(549,153,"Fixed three",15,GREY)
    c.dot(697,148,6,WHITE,INK,3)
    c.text(713,153,"National error",15,GREY)
    c.text(937,153,"All clear?",15,INK,700,"middle")
    c.text(1083,153,"Usable sets",15,INK,700,"end")
    def scale(x):return 537+615*x
    for i in range(-6,6):
        pos=scale(.1*i)
        c.text(pos,191,fmt(.1*i),14,GREY,400,"middle")
        c.line(pos,203,pos,691,PALE)
    c.text(35,191,"Month",14,GREY)
    for i,r in enumerate(d.itertuples()):
        y=222+34.5*i
        c.text(35,y+5,r.period,15,INK,500)
        c.box(scale(-r.cutoff_if_ready),y-13,1230*r.cutoff_if_ready,26,PALE)
        c.line(scale(0),y-17.25,scale(0),y+17.25,"#849eae",1.5)
        c.line(scale(r.lower_bound),y-3,scale(r.upper_bound),y-3,BLUE,3)
        for bound in [r.lower_bound,r.upper_bound]:
            c.line(scale(bound),y-9,scale(bound),y+3,BLUE,1.5)
        c.dot(scale(r.implied_surprise),y-3,5.7,BLUE)
        c.dot(scale(r.surprise),y+5,5,WHITE,INK,2.6)
        c.text(924,y+5,"Yes" if r.same_call_all_sets else "No",15,
               TEAL if r.same_call_all_sets else GREY,700 if r.same_call_all_sets else 400)
        c.text(1080,y+5,f"{r.eligible_sets}/{r.possible_sets} sets",14,GREY,400,"end")
    c.save("states",["Each triplet includes every strictly earlier state. Alphabetical order decides ties for the fixed estimate.",
                     "Source  /  First national and state CPI prints. Two dates lack some prior state values. None of the alternatives flipped the call."])


def fuel():
    f=read("fuel_and_base").query("part=='all'").set_index(["release","model","side"])
    names=[("th","fuel","Thailand","Baht Brent"),("ph","fuel","Philippines","Peso Brent"),
           ("kr","fuel","Korea","Won Brent"),("id","fuel","Indonesia","Rupiah Brent"),
           ("es","pump","Spain","Retail pump"),("au","energy","Australia","Brent + relief")]
    c=Chart("03","The Thai downside result clears a high base rate",
            "Strict hits by direction. Open markers show the same outcome’s frequency across all eligible releases.",641)
    c.dot(42,145,6,TEAL)
    c.text(58,150,"Hit rate on calls",15,GREY)
    c.dot(262,145,6,WHITE,INK,2)
    c.text(278,150,"Frequency before conditioning",15,GREY)
    for start,title in [(220,"Below consensus"),(671,"Above consensus")]:
        c.text(start,192,title,19,INK,700)
        for i in range(5):
            x=start+73*i
            c.line(x,224,x,555,PALE,1)
            c.text(x,215,f"{i*25}%",13,GREY,400,"middle")
    for i,(k,m,name,tag) in enumerate(names):
        y=252+54*i
        c.text(34,y-2,name,17,INK,700)
        c.text(34,y+17,tag,14,GREY)
        for side,start,field in [("below",220,"miss"),("above",671,"beat")]:
            r=f.loc[k,m,side]
            value=r[field]/r.n
            base=r["unconditional_"+side]
            x1=start+292*base
            x2=start+292*value
            c.line(start,y,start+292,y,PALE,1)
            c.line(x1,y,x2,y,BLUE,2)
            c.dot(x1,y,6,WHITE,INK,2)
            c.dot(x2,y,6,TEAL if value>base else RUST)
            c.text(start+318,y+4,f"{r[field]}/{r.n}",15,INK,700)
            c.text(start+414,y+4,f"{value:.0%}",15,TEAL if value>base else RUST,700,"end")
    c.save("fuel",["Red marks a hit rate below the relevant base rate. Calls must exceed half the rule’s own past standard deviation.",
                   "Sources  /  First release errors, EIA, ECB, EU Weekly Oil Bulletin and Australian support schedules. No retrospective variants."])


if __name__=="__main__":
    O.mkdir(exist_ok=True)
    euro()
    states()
    fuel()
