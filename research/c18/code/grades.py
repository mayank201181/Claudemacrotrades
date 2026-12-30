"""Frozen grade criteria. The case book never enters the evidence family."""
import numpy as np
import pandas as pd
from acquire import TABLES
from feeds import table


def grade(past,significant,split,reversal):
    checks = int(past)+int(significant)+int(split)
    if checks==3:
        return "A"
    if checks==2:
        return "B"
    if reversal:
        return "D"
    return "C"


def grades():
    walk = pd.read_csv(TABLES/"walk.csv")
    null = pd.read_csv(TABLES/"placebo.csv").set_index(["window","asset","stage"])
    scan = pd.read_csv(TABLES/"marginal_null.csv")
    raw = scan[(scan.kind=="calendar")&(scan.family=="Y")].set_index(["window","asset"])
    cal = pd.read_csv(TABLES/"calendar.csv")
    cal = cal[cal.family=="Y"].set_index(["window","asset","sample"])
    scored = []
    for s in walk[(walk.family=="Y")&(walk.asset!="pool")&
                  walk.stage.isin(["calendar","linked","regime","interaction"])].itertuples():
        w,p,k = s.window,s.asset,s.stage
        a = cal.loc[w,p,"main"]
        prior = 1 if w!="W2" else -1
        win = s.brier_gain>0 and s.logloss_gain>0 and s.payoff_gain>0
        if k=="calendar":
            test = raw.loc[w,p]
            early = prior*cal.at[(w,p,"early"),"delta"]
            late = prior*cal.at[(w,p,"late"),"delta"]
            hit = prior*a.delta>0
            win = win and hit
            reverse = prior*a.delta<0 or early>0>late
        else:
            test = null.loc[w,p,k]
            early,late = s.early_brier,s.late_brier
            hit = s.brier_gain>0
            reverse = s.brier_gain<0 or early>0>late
        survives = hit and test.p<=.10 and test.q<=.10
        halves = early>0 and late>0
        mark = grade(win,survives,halves,reverse)
        scored.append(dict(window=w,asset=p,stage=k,grade=mark,years=s.years,n=s.n,normal=a.base,
                           year_p=a.p,mean_em=a.mean_em,mean_pct=a.mean_pct,median_pct=a.median_pct,
                           against_short=a.against_short,against_long=a.against_long,
                           brier_gain=s.brier_gain,log_gain=s.logloss_gain,payoff_gain=s.payoff_gain,
                           p=test.p,q=test.q,early=early,late=late,pass_walk=win,pass_null=survives,
                           pass_halves=halves,reverse=reverse,retained=s.retained))
    table("grades",scored)


if __name__=="__main__":
    grades()
