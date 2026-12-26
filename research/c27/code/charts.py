"""Two figures built exclusively from the checked C27 CSVs. No extra inference."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'charts'
INK, MUTED, HAIR, BG = '#152e42','#485f73','#d6e0e5','#ffffff'
TEAL, WARM, BLUE, FAINT = '#007871','#bc5130','#325777','#b5c7d1'
plt.rcParams.update({'figure.facecolor':BG,'axes.facecolor':BG,'text.color':INK,
                     'font.family':'DejaVu Sans','font.size':11,'axes.labelcolor':MUTED,
                     'xtick.color':MUTED,'ytick.color':MUTED,'axes.unicode_minus':True})


def table(name,folder='tables'):
    return pd.read_csv(ROOT/folder/(name+'.csv'))


def fmt(v,places=1):
    return f'{v:+.{places}f}'.replace('-','−')


def place(fig,x,y,text,size=12,color=INK,weight='normal',ha='left',**kw):
    fig.text(x,y,text,color=color,fontsize=size,weight=weight,ha=ha,va='center',**kw)


def rule(fig,y,lo=.052,hi=.95):
    fig.add_artist(Line2D([lo,hi],[y,y],lw=1,transform=fig.transFigure,color=HAIR))


def base(tag,title,subtitle):
    fig=plt.figure(figsize=(14.6,9.6),dpi=130)
    place(fig,.052,.954,'C27    /    '+tag.upper(),11,TEAL,'bold')
    place(fig,.95,.954,'26 DEC 2026     •     RESEARCH',10,MUTED,'bold','right')
    place(fig,.052,.898,title,23,INK,'bold')
    place(fig,.052,.852,subtitle,13,MUTED)
    rule(fig,.818)
    return fig


def clean(ax):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=7,labelsize=10)
    ax.set_axisbelow(True)


def finish(fig,filename,note):
    rule(fig,.067)
    place(fig,.052,.036,note,10,MUTED)
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT/filename,metadata={'Software':'C27'})
    plt.close(fig)


def fx():
    a=table('fx_turns').query("pair=='EURAUD' and sample in ('fresh','spent')").sort_values('year')
    assert a.year.tolist()==list(range(1985,2026))
    leg=table('fx_leg_summary').query("pair=='EURAUD' and sample=='spent'").set_index('half')
    hist=table('fx_best_histogram').query("sample=='2005-25'")
    null=table('fx_placebo').iloc[0]
    assert int(hist.draws.sum())==null.draws
    fig=base('FX   /   Year turn','EURAUD fell in 16 of 21 turns. The earlier record is weaker.',
             'First full close after Christmas to the last close by 8 January   •   Simple return by December year')
    for sample,x,text in [('fresh',.052,'BIS  /  1985–2004'),('spent',.523,'New York 17:00  /  2005–25')]:
        r=a.loc[a['sample']==sample,'ret_pct']
        place(fig,x,.782,text,12,BLUE,'bold')
        place(fig,x,.747,f'{(r<0).sum()} of {len(r)} lower     •     {fmt(r.median(),2)}% median',14,INK,'bold')
    ax=fig.add_axes([.085,.459,.861,.256])
    clean(ax)
    ax.axvspan(2004.5,2025.8,facecolor='#f2f6f8',zorder=0)
    ax.axvline(2004.5,color='#adc1cb',lw=1.1)
    ax.grid(axis='y',color=HAIR,lw=.75)
    ax.bar(a.year,a.ret_pct,color=np.where(a.ret_pct<0,TEAL,WARM),width=.76,zorder=2)
    ax.axhline(0,color=INK,lw=.85)
    ax.set(ylim=(-7.6,5),xlim=(1984.2,2025.8))
    ax.set_xticks(np.arange(1985,2026,5))
    ax.set_yticks([-6,-4,-2,0,2,4],['−6%','−4%','−2%','0','+2%','+4%'])
    for y in [1994,1998,2008,2015]:
        r=a.loc[a.year.eq(y),'ret_pct'].item()
        ax.text(y,r+np.sign(r)*.64,fmt(r,2)+'%',color=WARM if r>0 else TEAL,
                ha='center',va='center',weight='bold',fontsize=10)
    rule(fig,.403)
    place(fig,.052,.362,'The driver switched at New Year',16,INK,'bold')
    place(fig,.052,.325,'Mean contribution to EURAUD in log bp, 2005–25',11,MUTED)
    ax=fig.add_axes([.161,.115,.284,.18])
    clean(ax)
    ax.axvline(0,lw=1,color=INK)
    z=np.array([3.45,2.45,1.15,.15])
    for j,(h,c) in enumerate([('Dec','base'),('Dec','quote'),('Jan','base'),('Jan','quote')]):
        v=leg.at[h,'mean_'+c+'_contribution_bp']
        col=BLUE if c=='base' else TEAL
        ax.barh(z[j],v,height=.57,color=col)
        ax.text(v+np.sign(v)*2,z[j],fmt(v),ha='right' if v<0 else 'left',
                va='center',color=col,weight='bold',fontsize=12)
    ax.axhline(1.8,lw=.8,color=HAIR)
    ax.set_yticks(z,['Dec  ·  EURUSD','Dec  ·  −AUDUSD','Jan  ·  EURUSD','Jan  ·  −AUDUSD'])
    ax.set(xlim=(-84,37),xticks=[],ylim=(-.4,4))
    place(fig,.525,.362,f'{null.p_best_count:.1%} of shuffles produced ≥{int(null.down)} hits',15,INK,'bold')
    place(fig,.525,.325,'Best count in either direction across all 45 G10 pairs',11,MUTED)
    ax=fig.add_axes([.565,.134,.38,.16])
    clean(ax)
    ax.grid(axis='y',color=HAIR,lw=.7)
    ax.bar(hist.best_count,hist.draws/null.draws,width=.8,
           color=np.where(hist.best_count>=null.down,TEAL,FAINT))
    ax.axvline(null.down-.5,color=TEAL,ls=(0,(3,3)),lw=1.2)
    ax.set(xticks=hist.best_count,xlim=(11.35,21.65),ylim=(0,.37))
    ax.set_yticks([0,.1,.2,.3],['0','10%','20%','30%'])
    ax.text(17.15,.314,'≥16 of 21',color=TEAL,weight='bold',fontsize=12,ha='left')
    finish(fig,'euraud.png','BIS converted DEM through 1998, then EUR. OANDA USD legs at NY close from 2005. 50,000 shared-date draws. The standardized maximum gives p = %.3f.'%null.p_max)



def matrix(fig,x,y,w,h,values,labels):
    """All cells share the same zero-centered ±8 bp palette."""
    ax=fig.add_axes([x,y,w,h])
    clean(ax)
    ax.set(xlim=(0,5),ylim=(0,5.75),xticks=[],yticks=[])
    cmap=LinearSegmentedColormap.from_list('change',[TEAL,'#f3f6f8',WARM],257)
    norm=TwoSlopeNorm(vcenter=0,vmin=-8,vmax=8)
    for j,name in enumerate(['5y','10y','20y','30y','10s30s']):
        ax.text(j+.5,5.52,name,ha='center',va='center',fontsize=11,weight='bold',color=BLUE)
    for i,(lab,row) in enumerate(zip(labels,values)):
        y0=[4.48,3.53,2.58,1.43,.45][i]
        ax.text(-.16,y0,lab,ha='right',va='center',fontsize=10.6,weight='bold' if i==3 else 'normal')
        if i==3:
            ax.axhline(2.01,lw=1,color=HAIR,clip_on=False)
        for j,v in enumerate(row):
            ax.add_patch(Rectangle((j+.016,y0-.446),.969,.89,fc=cmap(norm(v)),ec='none'))
            val=fmt(v) if abs(v)>.0001 else '0.0'
            ax.text(j+.5,y0,val,ha='center',va='center',fontsize=12.3,
                    color='white' if abs(v)>=6 else INK,weight='bold' if i==3 or j==1 else 'normal')


def japan():
    events=table('jgb_windows')
    q=table('jgb_quarter_ends')
    bucket=table('jp_maturities','inputs').tail(4)
    cols=['5y_bp','10y_bp','20y_bp','30y_bp','10s30s_bp']
    steps=events[events.near_200bn].sort_values('date')
    assert steps.date.unique().tolist()==['2026-03-31','2026-06-16','2026-09-30']
    assert bucket.date.tolist()[:3]==steps.date.unique().tolist()
    last=steps[(steps.date=='2026-09-30')&(steps.window=='D1')].iloc[0]
    fig=base('Japan   /   JGB purchases',
             f'The 10y JGB yield rose {last["10y_bp"]:.1f} bp after September’s ¥200bn cut',
             'Three guided cuts of about ¥200bn per month   •   Change in MOF yields and 30y less 10y, basis points')
    for is_next,(window,x,title,sub) in enumerate([
            ('D0',.052,'Announcement date','Tokyo 15:00 close versus prior close'),
            ('D1',.528,'Next session','Tokyo 15:00 close versus announcement date')]):
        a=steps[steps.window==window].sort_values('date')
        ctrl=q[(q.window==window)&q.no_cut]
        assert len(a)==3 and len(ctrl)==35
        labels=(['31 Mar  ·  time unknown','16 Jun  ·  15:00 / MPM','30 Sep  ·  17:00'] if not is_next else
                [pd.Timestamp(d).strftime('%-d %b') for d in a.cash_end])
        labels+=['Median of 3','Other quarter ends¹']
        values=np.vstack([a[cols].to_numpy(),a[cols].median(),ctrl[cols].median()])
        place(fig,x,.779,title,15,INK,'bold')
        place(fig,x,.745,sub,11.5,MUTED)
        matrix(fig,x+.136,.452,.284,.275,values,labels)
    place(fig,.052,.415,'The June schedule landed at the cash fix on a policy day. September’s announcement came two hours after the fix.',11.4,MUTED)
    rule(fig,.386)
    place(fig,.052,.347,'The cut shifted towards shorter maturities',15,INK,'bold')
    place(fig,.052,.307,'Monthly nominal reduction, ¥bn',11,MUTED)
    place(fig,.287,.307,'■  1–10y',11,BLUE,'bold')
    place(fig,.37,.307,'■  10–25y',11,'#996014','bold')
    ax=fig.add_axes([.139,.105,.34,.181])
    clean(ax)
    ax.set(ylim=(-.52,3.52),xlim=(0,207),xticks=[])
    ax.set_yticks([3,2,1,0],['31 Mar 2026','16 Jun 2026','30 Sep 2026','25 Dec 2026'])
    for i,row in enumerate(bucket.itertuples()):
        short=-(row.change_gt1_le3+row.change_gt3_le5+row.change_gt5_le10)
        longer=-row.change_gt10_le25
        assert short+longer==-row.change_nominal_total_bn and row.change_gt25==0
        ax.barh(3-i,short,color=BLUE,height=.68)
        ax.barh(3-i,longer,left=short,color='#e3b566',height=.68)
        for pos,value,color in [(short/2,short,'white'),(short+longer/2,longer,INK)]:
            ax.text(pos,3-i,str(int(value)),va='center',ha='center',fontsize=11.5,color=color,weight='bold')
    place(fig,.528,.347,'Q1 2027 leaves the longest bucket unchanged',14.5,INK,'bold')
    place(fig,.528,.296,'¥180bn of the ¥200bn reduction falls in 1–10y.',12.5,TEAL,'bold')
    place(fig,.528,.254,'The cut to 10–25y shrinks from ¥45bn in March to ¥20bn.',11.3)
    place(fig,.528,.216,'Buying beyond 25y stays at ¥150bn a month in all four plans.',11.3)
    place(fig,.528,.158,'The 25 December notice came at 17:00 JST. The next',11.3,MUTED)
    place(fig,.528,.121,'Tokyo close falls beyond the 26 December research cutoff.',11.3,MUTED)
    finish(fig,'jgb.png','¹ Medians for 35 quarter ends since 2016 with no known cut overlap. Teal means lower yields or flattening. Sources include MOF, BoJ feeds and dated reports.')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--only',choices=['fx','japan'])
    args=ap.parse_args()
    if args.only!='japan':
        fx()
    if args.only!='fx':
        japan()
