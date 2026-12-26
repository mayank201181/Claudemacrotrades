"""Build a strictly historical example for each of the last sixty evenings."""
import json

import numpy as np

from capture import END, NY, OUT
from panel import COL

PHRASE = {
    "growth": ("stronger growth", "weaker growth"),
    "inflation": ("more inflation pressure", "less inflation pressure"),
    "central_bank": ("tighter policy", "easier policy"),
    "term_premium": ("a rising term premium", "a falling term premium"),
    "risk_aversion": ("risk aversion", "a return of risk appetite"),
    "dollar_funding": ("tighter dollar funding", "easier dollar funding"),
    "energy_supply": ("tighter energy supply", "easier energy supply"),
    "china": ("a stronger China outlook", "a weaker China outlook"),
    "ai_chips": ("chip stocks leading a rally", "chip stocks leading a sell-off"),
}
KEY = {"USD":"the dollar basket", "EM":"the dollar against emerging currencies",
       "SLOPE":"the relative ten-year yield move", "TECH":"Nasdaq 100 performance against small caps",
       "OIL":"crude oil", "CHINA":"Chinese stocks", "SPX":"the S&P 500", "NDX":"the Nasdaq 100",
       "US10Y":"the US ten-year yield", "US2Y":"the US two-year yield", "US30Y":"the US thirty-year yield",
       "VIX":"the VIX", "AUDUSD":"the Australian dollar", "GOLD":"gold"}
META = dict(as_of=END, cut="18:30 America/New_York", calendar="US cash sessions",
            units="Price changes in bp of price, yields in bp. z uses only the prior 21 valid moves.",
            like="Earlier same name and polarity, same sign in today's leader, including unnamed as its own group.",
            normal="All earlier valid evenings with the same sign in today's leader.",
            outcome="From the day's local close in that market, aligned to the starting sign, in starting normal days. Only paths published by the card time.",
            confidence="Rule margin and confirmations. Not a probability or an attribution of cause.")


def num(x):
    return round(float(x),6) if np.isfinite(x) else None


def sentence(r):
    m = r["leader"]
    if r["name"]=="unnamed":
        return f"{m} moved the most for its own history, but no pattern had enough support."
    from name_day import TERMS
    desc = PHRASE[r["name"]][0 if r["polarity"]==1 else 1]
    def clause(k, s):
        return KEY.get(k,k) + (" rose" if s*r["polarity"]>0 else " fell")
    a,b = [clause(k,s) for k,s in TERMS[r["name"]][:2]]
    return a[0].upper()+a[1:]+" and "+b+", a pattern consistent with "+desc+"."


def summary(gross, fee):
    n = len(gross)
    return dict(n=n, continued=int((gross>0).sum()), share=num((gross>0).mean()) if n else None,
                mean_z=num(gross.mean()) if n else None, round_trip_z=num(fee.mean()) if n else None,
                net_z=num((gross-fee).mean()) if n else None)


def card(p, labels, i):
    r = labels.rows[i]
    leader = r["leader"]
    j = COL[leader]
    direction = np.sign(labels.z[i,j])
    old = (np.arange(p.n)<i) & labels.active
    normal = old & (np.sign(labels.z[:,j])==direction)
    like = normal & (labels.name==r["name"]) & (labels.side==r["polarity"])
    # The only inputs to the history filter are observable on or before this card.
    follow = {}
    for h in (5,20):
        y = p.y[h][:,j]*direction
        good = np.isfinite(y) & (p.known[h][:,j]<=i)
        follow[str(h)] = {key:summary(y[good&mask], p.cost[good&mask,j])
                          for key,mask in (("like",like),("normal",normal))}
    return dict(date=str(p.days[i].date()), available_utc=p.cut[i].isoformat(),
                singapore_date=str(p.cut[i].tz_convert("Asia/Singapore").date()),
                name=r["name"], polarity=int(r["polarity"]), leader=leader,
                runner_up=r["runner_up"], runner_polarity=int(r["runner_polarity"]),
                runner_fits=bool(r["runner_fits"]), confidence=r["confidence"],
                rule_score=num(r["score"]), margin=num(r["margin"]),
                prices=[dict(market=k, move_bp=num(p.bp[i,COL[k]]), z=num(z))
                        for k,z in r["deciding_z"].items()],
                like_days=int(like.sum()), following=follow, sentence=sentence(r))


def export(p, labels):
    days = [card(p,labels,i) for i in range(p.n-60,p.n)]
    assert days[-1]["date"] == END
    audit = {r.market:dict(last=str(r.last), stale_calendar_days=int(r.stale_at_cut_days), role=r.role)
             for r in p.coverage.itertuples()}
    for name,obj in (("day_types",dict(**META,days=days)),
                     ("today",dict(**META,day=days[-1],coverage=audit))):
        (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
