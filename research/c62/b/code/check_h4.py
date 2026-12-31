"""Audit the timestamp cutoffs, event aggregates and as-of reconstructions."""
from h4 import *
def run():
    ev=pd.read_csv(OUT/'h4_events.csv.gz',parse_dates=['day','end','entry','exit','last_d','last_w','exit_day'])
    assert ((ev.end<ev.entry)&(ev.entry<ev.exit)&(ev.last_d<=ev.end)&(ev.last_w<=ev.end)).all()
    assert (ev.last_d.dt.hour==17).all() and (ev.last_w.dt.hour==17).all() and (ev.last_w.dt.day_of_week==4).all()
    assert (ev.entry.dt.hour==ev.exit.dt.hour).all() and ((ev.day.dt.year<=2018)==(ev.exit_day.dt.year<=2018)).all()
    assert (ev.gross-ev.cost-ev.net).abs().max()<1e-7
    assert (ev.D*ev.W==1).all() and ((ev.D*ev.turn>0)==ev.side.eq('with')).all()
    assert not ev.duplicated(['symbol','end','h']).any()
    hr=pd.read_csv(OUT/'panel/hourly.csv.gz',float_precision='round_trip')
    table=pd.read_csv(OUT/'h4.csv')
    audit=[]
    for sym,d in hr.groupby('symbol',sort=False):
        z=ev[ev.symbol==sym]
        bars,daily,log=build(sym,d)
        x=z[z.h==1].sort_values('end')
        # Truncate all input at the event clock, rebuild each frame, check last turn.
        cuts=x.iloc[np.linspace(0,len(x)-1,4,dtype=int)]
        for row in cuts.itertuples():
            end=pd.Timestamp(row.end,tz=NY).tz_convert('UTC').timestamp()
            sub=d.loc[d.utc_start+3600<=end]
            bar,day,_=build(sym,sub)
            sig=signals(sym,bar.loc[bar.segment==bar.segment.max()],day)
            assert sig is not None
            a=sig.iloc[-1]
            assert a.end==row.end
            assert (a.turn,a.D,a.W)==(row.turn,row.D,row.W)
            assert np.isclose(a.unit,row.unit)
        checked=0
        for row in table[(table.scope==sym)&(table['sample']=='outside_roll')&(table.period=='all')].itertuples():
            q=z[(z.h==row.h)&~z.roll_window]
            for side in ['with','against']:
                a=q[q.side==side]
                if a.empty:continue
                assert a.week.nunique()==getattr(row,side+'_weeks')
                for field in ['gross','cost','net']:
                    v=a.groupby('week')[field].mean().mean()
                    assert abs(v-getattr(row,side+'_'+field))<1e-8
                    checked+=1
        nroll=0
        if sym in FUT:
            for r in z.itertuples():
                assert bool(np.any(window(sym,pd.date_range(r.day,r.exit_day))))==r.roll_window
                nroll+=1
        audit.append(dict(symbol=sym,records=len(z),prefixes=len(cuts),arm_means=checked,roll_filters=nroll,failures=0))
    save('h4_checks.csv',audit)
if __name__=='__main__':run()
