"""Simple, price-blind text score for comparable policy passages, including the Chair's answers."""
import re
import numpy as np
import pandas as pd
from t08_inputs import D, W, source, save

# Count directional clauses, capped at one vote per side per sentence.
HAWK=[
 r'\b(?:further|additional|more|continued|ongoing) (?:policy |monetary |interest rate |rate )?(?:firming|tightening|increases?|hikes?)\b',
 r'\b(?:raise|increase|raising|increasing) (?:the )?(?:target range|policy rate|federal funds rate|interest rates?)\b',
 r'\b(?:more restrictive|maintain(?:ing)? (?:a )?restrictive|tighter (?:policy|monetary)|higher (?:policy |interest )?rates?|less accommodative|insufficiently restrictive)\b',
 r'\b(?:upside risks? to (?:the )?inflation|persistent inflation|inflation (?:is |was |remains? |remained )?(?:too high|elevated|persisten\w*)|inflationary pressures?|risks? of higher inflation)\b',
 r'\b(?:reduc(?:e|ing) the (?:degree|amount) of (?:policy )?accommodation|remov(?:e|ing|al of) (?:policy )?accommodation|tapering (?:of )?(?:asset |our )?purchases)\b']
DOVE=[
 r'\b(?:further|additional|more|continued|ongoing) (?:policy |monetary |interest rate |rate )?(?:easing|accommodation|cuts?|reductions?)\b',
 r'\b(?:lower|reduce|lowering|reducing) (?:the )?(?:target range|policy rate|federal funds rate|interest rates?)\b',
 r'\b(?:less restrictive|lower (?:interest |policy )?rates?|more accommodative|overly restrictive|too restrictive|easing of (?:monetary )?policy|gradually reduc\w* (?:the )?degree of policy restraint)\b',
 r'\b(?:downside risks? to (?:the )?(?:labor market|employment|growth|economic activity|economy)|labor market (?:has |had )?(?:weakened|softened|cooled)|disinflationary pressures?|inflation (?:is |was |remains? |remained )?(?:too low|subdued|muted))\b',
 r'\b(?:maintain(?:ing)? (?:a |an )?(?:highly )?accommodative|exceptionally low levels|substantial (?:monetary |policy )?accommodation)\b']
RULES=[re.compile('|'.join(k),re.I) for k in [HAWK,DOVE]]
SPEAKER=re.compile(r'\b(?:QUESTION|[A-Z][A-Z’\-]+(?: [A-Z][A-Z’\-]+){1,3})[.:] ')

def sections(p):
    m=source(p.vote_url)
    a=re.search(r"(?:Participants.{1,4} Views on Current (?:Economic )?Conditions|Policymakers.{1,4} Discussion of Current Conditions)",m,re.I)
    assert a,p.meeting
    end=re.search('Committee Policy Action',m[a.end():],re.I)
    assert end,p.meeting
    m=m[a.end():a.end()+end.start()]
    pc=source(p.presser_url)
    parts=list(SPEAKER.finditer(pc))
    spoken=[pc[q.end():parts[i+1].start() if i+1<len(parts) else len(pc)] for i,q in enumerate(parts)
            if re.match(r'CHAIR(?:MAN)? (?:BERNANKE|YELLEN|POWELL|WARSH)[.:]',q[0])]
    assert spoken and len(spoken[0])>1500,(p.meeting,pc[:350])
    return {'minutes':m,'chair':' '.join(spoken),'opening':spoken[0]}

def score(text):
    q=' '.join(text.lower().replace('–','-').replace('‑','-').replace('­','').split())
    q=q.replace('u.s.','us')
    words=len(re.findall(r'\b[a-z]+\b',q))
    hits=[[],[]]
    for s in re.split(r'[.?!]+\s+',q):
        for side,r in enumerate(RULES):
            for k in r.finditer(s):
                # Exclude immediately negated phrases rather than arbitrarily invert them.
                if re.search(r'\b(?:not|no|never|unlikely to|against|no need to)\s+(?:be |to )?$',s[:k.start()]):
                    continue
                hits[side].append(k[0])
                break
    h,d=map(len,hits)
    return [words,h,d,1000*(h-d)/words,' | '.join(hits[0]),' | '.join(hits[1])]

def run():
    x=pd.read_csv(D/'08_calendar.csv')
    out=[]
    records=[]
    for row in x[x.presser_url.notna() & ~x.scheduled_only].itertuples():
        item={'date':row.date,'meeting':row.meeting,'selected':row.selected,'december':row.december,'hike':row.hike,'two_plus':row.two_plus}
        for key,text in sections(row).items():
            vals=score(text)
            item.update({key+'_'+k:v for k,v in zip(['words','hawk','dove','net'],vals)})
            records.append([row.date,key,*vals])
        for label in ['chair','opening']:
            delta=item['minutes_net']-item[label+'_net']
            item[label+'_gap']=delta
            item[label+'_comparison']='hawkish' if delta>.5 else ('dovish' if delta<-.5 else 'flat')
        out.append(item)
    y=pd.DataFrame(out)
    save(y,'tone')
    save(pd.DataFrame(records,columns=['date','section','words','hawk','dove','net','hawk_hits','dove_hits']),'tone_hits')
    print(y[['minutes_words','chair_words','opening_words']].describe().round(1))
    for label,q in [('all',y),('selected',y[y.selected]),('ordinary',y[~y.selected]),('December',y[y.december]),('hike',y[y.hike]),('2+',y[y.two_plus]),('December hike',y[y.hike&y.december])]:
        print(label,len(q),q.chair_comparison.value_counts().to_dict(),q.opening_comparison.value_counts().to_dict())
    print(y[y.december][['date','chair_gap','chair_comparison','opening_comparison']].to_string(index=False))
if __name__=='__main__':run()
