"""Visual audit of terminal-level calls, including missing calendar years."""
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pandas as pd
from common import ROOT

INK, TEAL, RUST, MID = '#122942', '#087E7D', '#C45D27', '#546A80'
LIGHT, GRID = '#F2F6F8','#D8E3E8'


def plot(data):
    samples = data[data.category.isin(['numeric','house subset']) & (data.year<2026)]
    samples = samples.sort_values(['year','pair'])
    assert len(samples)==8
    fig = plt.figure(figsize=(11.5,6.45),facecolor='white')
    ax = fig.add_axes([0,0,1,1],xlim=(0,1150),ylim=(645,0))
    ax.axis('off')
    def label(x,y,text,size=10,color=INK,weight='normal',ha='left'):
        ax.text(x,y,text,fontsize=size,color=color,fontweight=weight,va='center',ha=ha)
    def box(x,y,w,h,c):
        ax.add_patch(Rectangle((x,y),w,h,facecolor=c,edgecolor='none'))
    def line(x1,x2,y,c=GRID,lw=.8):
        ax.plot([x1,x2],[y,y],lw=lw,color=c)
    label(32,27,'06    /    FX YEAR-AHEAD FORECASTS',9,TEAL,'bold')
    label(32,64,'The January miss count stayed close to its base rate',19,INK,'bold')
    label(32,99,'Final December ECB fix to final January, March and December fixes of the following year. '
          'Each move is in the displayed quote.',10,MID)
    label(32,125,'A lower quote supports a down arrow. Only five forecasts have complete years.',10,MID)
    for x,c,t in [(746,TEAL,'With call'),(875,RUST,'Against'),(992,MID,'Unfinished')]:
        box(x,119,11,11,c)
        label(x+19,125,t,9,MID)
    box(30,151,1090,36,INK)
    for x,t in [(43,'Dec'), (116,'Pair'), (227,'Source'), (381,'Target'), (594,'January'),
                (795,'Q1'), (992,'Full year')]:
        label(x,169,t,10,'white','bold','left' if x<500 else 'center')
    houses = {'R08C':'Reuters poll','D15I':'DBS','N16I':'ANZ','F18I':'Fitch','B22G':'BoE poll',
              'N25C':'ANZ','N25J':'ANZ'}
    for pos,r in enumerate(samples.itertuples()):
        y = 208+40*pos
        if pos%2==0:
            box(30,y-19,1090,38,LIGHT)
        label(43,y,str(r.year))
        label(116,y,r.pair,10,INK,'bold')
        label(227,y,houses.get(r.ids,'Four houses'),9,MID)
        arrow = '↑' if r.call_sign>0 else '↓'
        target = ('1.125–1.145' if r.pair=='EURUSD' else
                  f'{r.target_low:.2f}' if r.pair in ('USDCNY','GBPUSD') else f'{r.target_low:.0f}')
        label(381,y,arrow+'  '+target,9,INK,'bold')
        for center,h in [(594,'jan'),(795,'q1'),(992,'fy')]:
            v = getattr(r,h)
            if pd.isna(v):
                label(center,y,'Open',9,MID,ha='center')
                continue
            color = TEAL if v*r.call_sign>0 else RUST
            ax.plot([center,center],[y-15,y+15],lw=.6,color='#9FB3C1')
            length = abs(v)*10
            box(center if v>0 else center-length,y-4,length,8,color)
            label(center + (6 if v<0 else -6),y,f'{v:+.2f}%',9,color,'bold','left' if v<0 else 'right')
    line(30,1120,509,INK)
    label(43,532,'Misses / calls',10,INK,'bold')
    label(227,532,'Against all comparable dates',9,MID)
    for center,t in [(594,'4/8    vs    76/168'),(795,'5/8    vs    78/168'),(992,'3/5    vs    34/100')]:
        label(center,532,t,10,INK,'bold','center')
    line(30,1120,553)
    label(32,579,'Each forecast direction is compared with the same pair over all 21 December turns since 2005 '
          '(20 for full years). Repeated pairs carry more weight.',8.6,MID)
    label(32,602,'THIN. Five completed cases missed 3/5 in January, 4/5 in Q1 and 3/5 at year-end. '
          'Their matched bases are 48/100, 51/100 and 34/100.',8.6,MID)
    label(32,625,'Sources include BoE, Reuters, Economic Times and December house reports. Last ECB mark 24 Dec 2026.',8.6,MID)
    fig.savefig(ROOT/'charts/t06.png',dpi=145)
    plt.close(fig)
