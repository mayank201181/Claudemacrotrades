"""Build a strictly historical example for each of the last sixty evenings."""
import json
from datetime import date

import numpy as np

from capture import END, NY, OUT
from name_day import TERMS
from panel import COL

PHRASE = {
    "growth": ("stronger growth", "weaker growth"),
    "inflation": ("more inflation pressure", "less inflation pressure"),
    "central_bank": ("tighter policy", "easier policy"),
    "risk_aversion": ("risk aversion", "a return of risk appetite"),
    "energy_supply": ("tighter energy supply", "easier energy supply"),
    "china": ("a stronger China outlook", "a weaker China outlook"),
}
KEY = {"USD":"the dollar basket", "EM":"the dollar against emerging currencies",
       "SLOPE":"the relative ten-year yield move", "TECH":"Nasdaq 100 performance against small caps",
       "OIL":"crude oil", "CHINA":"Chinese stocks", "SPX":"the S&P 500", "NDX":"the Nasdaq 100",
       "US10Y":"the US ten-year yield", "US2Y":"the US two-year yield", "US30Y":"the US thirty-year yield",
       "VIX":"the VIX", "AUDUSD":"the Australian dollar", "GOLD":"gold"}
SHORT = {"growth":"growth", "inflation":"inflation", "central_bank":"policy",
         "risk_aversion":"risk appetite", "term_premium":"term premium", "ai_chips":"technology",
         "dollar_funding":"dollar funding", "energy_supply":"oil supply", "china":"China"}
META = dict(as_of=END, cut="18:30 America/New_York", calendar="US cash sessions",
            units="Price changes in bp of price, yields in bp. z uses only the prior 21 valid moves.",
            like="Earlier same name and polarity, same sign in today's leader, including unnamed as its own group.",
            normal="All earlier valid evenings with the same sign in today's leader.",
            outcome="From the day's local close in that market, aligned to the starting sign, in starting normal days. Only paths published by the card time.",
            tests="Signed z in support of the winner or nearest family. The two anchors need 0.35 each and one needs 1. Two other votes need 0.10 each.",
            runner="On an unnamed date the runner is the closest pattern and the score refers to it.",
            confidence="Rule margin and confirmations. Not a probability or an attribution of cause.")


def num(x):
    return round(float(x),6) if np.isfinite(x) else None


def sentence(r):
    name, votes = r["name"], r["votes"]
    if name == "unnamed":
        near = SHORT[r["runner_up"]]
        a,b = list(votes)[:2]
        if votes[a] is None or votes[b] is None:
            return f"The {near} pattern lacked one of its two main prices, so the day went unnamed."
        if min(votes[a], votes[b]) < .35:
            k = a if votes[a] < votes[b] else b
            why = "went the other way" if votes[k] < 0 else "moved too little"
            return f"The {near} pattern came closest, but {KEY[k]} {why}."
        if max(votes[a], votes[b]) < 1:
            return f"The {near} pattern came closest, but neither main move reached a full normal day."
        return f"The {near} pattern came closest, but too few other markets confirmed it."
    up = r["polarity"] == 1
    if name == "ai_chips":
        move = "rose and beat" if up else "fell and trailed"
        return f"The Nasdaq 100 {move} small caps on a volatility-adjusted basis, with support from Asian equities."
    if name == "term_premium":
        move, direction = ("rose", "above") if up else ("fell", "below")
        return (f"The US thirty-year yield {move} and the ten-year move was {direction} the two-year move "
                "after adjusting each for its usual volatility.")
    if name == "dollar_funding":
        move, reading = ("rose", "tighter") if up else ("fell", "easier")
        return f"The dollar {move} against both major and emerging currencies, consistent with {reading} dollar funding."
    desc = PHRASE[name][0 if up else 1]
    def clause(k, s):
        return KEY[k] + (" rose" if s*r["polarity"]>0 else " fell")
    a,b = [clause(k,s) for k,s in TERMS[name][:2]]
    return a[0].upper()+a[1:]+" and "+b+", a pattern consistent with "+desc+"."


def support(r):
    a,b,*rest = r["votes"].items()
    return {key:{k:num(v) if v is not None else None for k,v in entries}
            for key,entries in (("anchors",[a,b]),("confirmations",rest))}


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
                rule_score=num(r["score"]), margin=num(r["margin"]), signed_support=support(r),
                prices=[dict(market=k, move_bp=num(p.bp[i,COL[k]]), z=num(z))
                        for k,z in r["deciding_z"].items()],
                like_days=int(like.sum()), following=follow, sentence=sentence(r))


def export(p, labels):
    days = [card(p,labels,i) for i in range(p.n-60,p.n)]
    assert days[-1]["date"] == END
    audit = {}
    for r in p.coverage.itertuples():
        if r.market == "REAL10":
            continue
        age = (date.fromisoformat(END)-r.last_z.date()).days
        audit[r.market] = dict(
            last=str(r.last), stale_calendar_days=int(r.stale_at_cut_days),
            last_z=str(r.last_z.date()), z_stale_calendar_days=age,
            z_status=f"stale by {age} days" if age else "current",
            eligible=bool(np.isfinite(labels.z[-1, COL[r.market]])), role=r.role)
    for name,obj in (("day_types",dict(**META,days=days)),
                     ("today",dict(**META,day=days[-1],coverage=audit))):
        (OUT/(name+".json")).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
