"""Owner's separate case book. Downstream only. Never imported by the modelling code."""
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import binom

from design import SHOW, SEED, NDRAW
from panel import gridfile, drivers
from feeds import table, h10
from acquire import G10, INV

OWN = ["SPXabove","DXYabove","flat","US10above","lowVIX"]
TEXT = {"SPXabove":"the S&P above its 50-day mean","DXYabove":"DXY above its 50-day mean",
        "flat":"2s10s below 50 bp","US10above":"10y above its 50-day mean","lowVIX":"VIX below its one-year median"}
FAMILIES = {"M":"month-ends","Q":"quarter-ends","Y":"year-ends"}


def fair(k,n):
    return np.minimum(1.,2*binom.cdf(np.minimum(k,n-k),n,.5))


def pack(rule):
    f = gridfile(rule)
    z = f[(f.M==1)&(f.entry.dt.year>=2005)&f.asset.isin(SHOW)]
    pivot = z.pivot(index="period",columns="asset",values="pct").sort_index()
    c = z[z.asset=="D"].set_index("period").sort_index()
    assert len(c)==252 and c.index.is_unique
    state = drivers()[OWN].reindex(c.entry).set_axis(c.index)
    return c,pivot[SHOW],state


def supplemental_noon(c1,c2):
    """Separate all-H.10 panels for dates with incomplete NY inputs. Never impute NY observations."""
    from acquire import CACHE, TABLES
    notes = {"2005-01":"December 2004 NZD and CAD holes affect the W1b risk window.",
             "2008-07":"July 2008 SEK holes affect W1b entry and the risk window."}
    out = {}
    if not (CACHE/"h10.zip").exists():
        # An offline rerun reuses the separately labelled cells, never as inputs to a test.
        old = pd.read_csv(TABLES/"thin_cases.csv")
        for period,note in notes.items():
            v = old[old.period==period]
            out[period] = {k:v[k].dropna().iat[0] for k in v if k.endswith("_noon_pct") and v[k].notna().any()}
            assert len(out[period])==8, "Obtain h10.zip to check both supplemental dates"
    else:
        us = h10()[G10+["USDSGD"]].dropna(subset=G10).sort_index()
        for period in notes:
            out[period] = {}
            for w,dates in [("W1b",c1),("W2",c2)]:
                a,b = dates.at[period,"entry"],dates.at[period,"end"]
                r = np.log(us.loc[:a,G10].tail(21)).diff().dropna()
                assert len(r)==20 and a==r.index[-1]
                inv = 1/r.std()
                v = (us.loc[b]/us.loc[a]-1)*100
                v.loc[list(INV)] *= -1
                v.loc["D"] = v[G10]@(inv/inv.sum())
                for p in SHOW:
                    assert np.isfinite(v[p])
                    out[period][w+"_"+p+"_noon_pct"] = v[p]
    for period,note in notes.items():
        out[period]["clock_note"] = note+" Noon columns use a separate all-Fed panel outside all tests and counts."
    return out


def book():
    # Each year block keeps month, both legs and all four targets together.
    rng = np.random.default_rng(SEED)
    perms = np.array([rng.permutation(21) for _ in range(NDRAW)])
    packets = {w:pack(w) for w in ["W1b","W2"]}
    f1,_,_ = packets["W1b"]
    f2,_,_ = packets["W2"]
    assert f1.index.equals(f2.index) and (f1.end==f2.entry).all()
    rows = []
    extra = supplemental_noon(f1,f2)
    for anchor,(f,price,state) in packets.items():
        for family,label in FAMILIES.items():
            fam = f[family].values==1
            other = "W2" if anchor=="W1b" else "W1b"
            paired = np.column_stack([price.values,packets[other][1].values])
            y = paired[fam]
            base_down = int((y[:,0]<0).sum())
            base_n = int(np.isfinite(y[:,0]).sum())
            width = y.shape[1]
            pool = y.reshape(21,-1,width)[perms].reshape(NDRAW,len(y),width)
            for k in [2,3,5]:
                for fields in combinations(OWN,k):
                    for mode in (["required","only"] if k<5 else ["required"]):
                        # 'required' leaves unlisted flags free. 'only' demands they are off.
                        cond = (state[list(fields)]>0).all(axis=1)
                        if mode=="only":
                            others = [v for v in OWN if v not in fields]
                            cond &= (state[others]<=0).all(axis=1)
                        mask = cond.values & fam
                        n = int(mask.sum())
                        title = " + ".join(fields)
                        r = dict(anchor=anchor,family=family,mode=mode,flags=title,
                                 flags_n=k,n=n,available=fam.sum(),
                                 meaning=", ".join(TEXT[v] for v in fields))
                        r["other_leg"] = other
                        r["family_D_n"] = base_n
                        r["family_D_down"] = base_down
                        for j,p in enumerate(SHOW+["other_"+x for x in SHOW]):
                            obs = paired[mask,j]
                            nn = int(np.isfinite(obs).sum())
                            down = int((obs<0).sum())
                            r[p+"_n"] = nn
                            r[p+"_down"] = down
                            r[p+"_coin"] = fair(down,nn) if nn else np.nan
                            if nn:
                                a = pool[:,cond.values[fam],j]
                                valid = np.isfinite(a).sum(axis=1)
                                pos = (a<0).sum(axis=1)
                                ok = valid==nn
                                large = abs(2*pos-nn)>=abs(2*down-nn)
                                r[p+"_year_shuffle"] = (1+(ok&large).sum())/(1+ok.sum())
                                r[p+"_draws"] = int(ok.sum())
                        # Spell out the complementary conditions so an isolated row is readable.
                        off = {"SPXabove":"S&P at or below its 50-day mean","DXYabove":"DXY at or below its 50-day mean",
                               "flat":"2s10s at least 50 bp","US10above":"10y at or below its 50-day mean",
                               "lowVIX":"VIX at or above its one-year median"}
                        qualifier = (" ("+", ".join(off[v] for v in OWN if v not in fields)+")"
                                     if mode=="only" else "")
                        words = [TEXT[v] for v in fields]
                        description = ", ".join(words[:-1])+" and "+words[-1]
                        start = f"With {description}{qualifier}"
                        span = "into" if anchor=="W1b" else "after"
                        known = r["D_n"]
                        if known:
                            noun = label if known!=1 else label[:-1]
                            count = f"{known} {noun}" if known==n else f"{known} observed {noun} ({n} matches)"
                            r["takeaway"] = (f"{start}, the dollar fell {span} {r['D_down']} of {count},"
                                             f" against {base_down} of {base_n} overall in 2005–25. "
                                             f"Either direction was at least this lopsided {r['D_coin']:.1%} of the time"
                                             f" with fair signs and {r['D_year_shuffle']:.1%} when shuffling years within the calendar.")
                        else:
                            r["takeaway"] = (f"{start}, no {label} supplied a complete dollar return at the {anchor} entry."
                                             if n else f"No {label} in 2005–25 matched the {anchor} entry conditions {description}{qualifier}.")
                        for per in f.index[mask].tolist() or [None]:
                            row = dict(r,period=per)
                            if per is not None:
                                row.update(entry=f.at[per,"entry"].date(),
                                           W1b_entry=f1.at[per,"entry"].date(),
                                           boundary=f1.at[per,"end"].date(),
                                           W2_exit=f2.at[per,"end"].date(),
                                           active=" + ".join(v for v in OWN if state.at[per,v]>0))
                                for w,(a,b,u) in packets.items():
                                    for p in SHOW:
                                        val = b.at[per,p]
                                        row[w+"_"+p+"_pct"] = val
                                        row[w+"_"+p+"_direction"] = ("missing" if not np.isfinite(val) else
                                             ("lower" if val<0 else "higher" if val>0 else "flat"))
                            if per is not None:
                                def move(v):
                                    if not np.isfinite(v):
                                        return "was unavailable"
                                    return "was flat" if v==0 else ("fell " if v<0 else "rose ")+f"{abs(v):.3f}%"
                                if per in extra:
                                    row.update(extra[per])
                                def describe(w):
                                    def detail(p):
                                        value = row[w+"_"+p+"_pct"]
                                        subject = "the dollar basket" if p=="D" else "USD/"+p[3:]
                                        if np.isfinite(value):
                                            return subject+" "+move(value)
                                        return (subject+" lacked full NY data (separate Fed noon series "
                                                +move(row[w+"_"+p+"_noon_pct"])+")")
                                    return ", ".join(detail(p) for p in SHOW)
                                row["case_takeaway"] = (f"From {row['W1b_entry']} to {row['boundary']}, {describe('W1b')}. "
                                                        f"From {row['boundary']} to {row['W2_exit']}, {describe('W2')}.")
                            rows.append(row)
    # No case from this file enters a validation, ranking or grade.
    z = pd.DataFrame(rows)
    first = "anchor family flags_n flags mode n D_n D_down D_coin D_year_shuffle entry period W1b_entry boundary W2_exit".split()
    first += [w+"_"+p+"_pct" for w in packets for p in SHOW]
    first += ["takeaway","case_takeaway","active"]
    table("thin_cases",z[first+[k for k in z if k not in first]])


if __name__=="__main__":
    book()
