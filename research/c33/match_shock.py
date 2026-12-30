#!/usr/bin/env python3
"""Offline lookup. python match_shock.py "US delays new China tariffs" or --kind 10."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

HOME = Path(__file__).resolve().parent
SLUGS = ('oil_disruption','oil_relief','hot_cpi','weak_jobs','hawkish','dovish','fiscal',
         'chips','china_restrictions','china_truce','china_credit','asia_fx')
ALIASES = {'oil attack':1,'oil supply':1,'supply returns':2,'ceasefire':2,'hot us cpi':3,
           'weak us jobs':4,'weak nfp':4,'hawk':5,'dove':6,'fiscal scare':7,'ai rout':8,
           'tariff':9,'trade truce':10,'truce or easing':10,'china stimulus':11,'fx intervention':12}
FIRMS = {'amd':'amd','intel':'intc','qualcomm':'qcom','micron':'mu','broadcom':'avgo',
         'nvidia':'nvda','texas instruments':'txn','deep seek':'deepseek'}
NAMES = {'federal reserve':'fed','bank of japan':'boj','bank of england':'boe',
         'european central bank':'ecb','us federal reserve':'fed','people s bank of china':'pboc',
         'fomc':'fed','south korea':'krw','korea':'krw','won':'krw','yen':'jpy','rupee':'inr',
         'rupiah':'idr','ringgit':'myr','yuan':'cnh','renminbi':'cnh','taiwan dollar':'twd',
         'nonfarm payrolls':'nfp','non farm payrolls':'nfp','payrolls':'nfp',
         'inflation':'cpi','cease fire':'ceasefire','chips':'chip','tariffs':'tariff',
         'reopens':'reopen','eases':'ease','exports':'export','misses':'miss',
         'missed':'miss','semiconductors':'semiconductor','chinese':'china',**FIRMS}
STOP = set('a an and as at against above below by for from in into is its of on or that the their this to was were with vs than it are after about says reported announces us'.split())


def clean(text):
    s = unicodedata.normalize('NFKC', str(text)).casefold()
    s = re.sub(r'[^a-z0-9]+',' ',s).strip()
    for src, dest in NAMES.items():
        s = re.sub(r'\b'+re.escape(src)+r'\b',dest,s)
    return s


def compare_headline(query):
    """Read a simple actual versus consensus pair. Never guess the order."""
    raw = unicodedata.normalize('NFKC', str(query)).casefold().replace('−','-')
    raw = re.sub(r'(?<=\d),(?=\d{3}\b)', '', raw)
    # K and M suffixes matter for payrolls. For policy changes compare
    # magnitudes and let the caller supply the direction of the action.
    number = r'([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*(k|m|thousand|million|percent|%|bps?|basis points?)?'
    raw = re.sub(r'\bwith\s+(?=[\d.]+\s*(?:bps?\s*)?(?:priced|expected|forecast)\b)', 'vs ', raw)
    link = r'\s*(?:(?:m/?m|mom|y/?y|yoy)\s*)?(?:vs\.?|versus|instead of|rather than|against)\s*'
    m = re.search(number+link+r'(?:(?:the|a|an|poll|forecast|expected|consensus|estimate|of|est\.?)\s+)*'+number,raw)
    if not m or re.search(r'(?:consensus|expected|forecast)\s*(?:of\s*)?$',raw[:m.start()]):
        return None
    a, u, b, v = m.groups()
    scale = {'k':1e3, 'thousand':1e3, 'm':1e6, 'million':1e6}
    return float(a)*scale.get(u or v,1), float(b)*scale.get(v or u,1)


def classify(query):
    s = clean(query)
    if not s:
        raise ValueError('Enter a shock kind or a news headline.')
    key = re.fullmatch(r'(?:kind |k)?0*(\d{1,2})',s)
    if key and 1 <= int(key[1]) <= 12:
        return int(key[1])
    if s in ALIASES:
        return ALIASES[s]
    for k, label in enumerate(SLUGS,1):
        if s == clean(label):
            return k

    def has(pattern):
        return bool(re.search(r'\b(?:'+pattern+r')\b',s))

    # A broad headline can navigate to a kind. If the line explicitly rules
    # out the surprise or the jurisdiction, do not silently return that card.
    if has('cpi|consumer price[a-z]*|nfp|payroll|jobs?|employment') and not has('us|u s|american|nfp') and has(
            'uk|u k|british|australia[n]?|euro ?zone|euro area|european|canad(?:a|ian)|japan(?:ese)?|tokyo|china|india[n]?|german[y]?|france|french|swiss|korea[n]?|krw|new zealand'):
        raise ValueError('The inflation and payroll archives cover the US.')
    if has('cpi|consumer prices?') and (has('core (?:cpi )?(?:in line|matched|unchanged|as expected)')
                                      or has('headline only|headline cpi') and not has('core')):
        raise ValueError('This card requires a surprise in monthly core CPI.')
    if has('fed|boe|boj|ecb|mpc|fomc|cpi|nfp|payroll') and has(
            'as expected|in line with (?:the )?(?:poll|consensus|estimates?|forecasts?|expectations)|matches? (?:the )?(?:poll|consensus)') and not has(
            'votes?|split|dissent[a-z]*|surprise[a-z]*|unexpected[a-z]*|vs|versus'):
        raise ValueError('This line describes an in-line release.')
    if has('tariff|oil|supply|crude|pipeline|hormuz|export control[a-z]*') and has(
            'threat[a-z]*|consider[a-z]*|warn[a-z]* of (?:a )?(?:possible|potential)|could|may impose') and not has(
            'signs?|signed|orders?|announces?|imposes?|formal proposal|files?|effective|confirmed|attack[a-z]*'):
        raise ValueError('A threat alone is outside the news rules.')
    if has('tariff|export control[a-z]*') and has('canada|european union|eu|mexico|india|brazil') and not has('beijing|china|huawei|zte'):
        raise ValueError('This trade archive is specific to US measures against China.')
    if has('rbi|boj|mof|bok|pboc|krw|inr|jpy|idr|twd|myr|cnh|indonesia|taiwan') and has(
            'forward (?:position )?(?:cap|limit)[a-z]*|non deliverable|fx reserves? (?:rule|ratio)|usd auction|buy sell swap|sell buy swap|fx access|net open position[a-z]*|fx hedg[a-z]*|dollar sale[a-z]*|dollar purchase[a-z]*'):
        return 12
    if has('interven[a-z]*|fx rules?|currency rules?|fixing mechanism|countercyclical factor|dollar auction|capital control[a-z]*|ndf rules?|swap window|fx regulation[a-z]*|fx band|remittance limit') and has(
            'jpy|cnh|cny|krw|idr|twd|inr|myr|mof|mas|boj|rbi|bok|pboc|ringgit|taiwan|india|indonesia|asian?|fx|currency|japan|china|malaysia'):
        return 12
    if has('mof|boj|japan|rbi|pboc|bok|indonesia|taiwan|krw|idr|inr|jpy|twd|myr|cnh') and has(
            '(?:buys?|bought|sells?|sold|selling|buying) (?:dollars?|usd|jpy|inr|krw|cnh|idr|twd|myr)|props? up|supports? (?:the )?(?:jpy|inr|cnh|twd)|defends?|fixing|currency support'):
        return 12
    chip_rule = (has('china|beijing') and has('chip|gpu[a-z]*|semiconductor|nvda|huawei|zte') and
                 has('sales?|shipments?|export|access') and has('bans?|curb[a-z]*|restrict[a-z]*|blocks?|limits?|control[a-z]*'))
    if chip_rule or has('tariff|export (?:curb[a-z]*|control[a-z]*|limit[a-z]*|licen[a-z]*|restriction[a-z]*|ban[a-z]*)|trade (?:war|deal|truce|talks)|entity list|chip ban|chip export[a-z]*|section 232|section 301|import dut[a-z]*'):
        if has('china retaliates|beijing retaliates|china (?:imposes|raises|hikes|slaps).*(?:american|us) (?:imports|goods)'):
            raise ValueError('China-only retaliation is outside this library.')
        if has('talks') and not has('tariff|export|suspension|agreement|truce|deal'):
            raise ValueError('Talks alone do not change a trade restriction.')
        if has('loosen[a-z]*|truce|pause[a-z]*|delay[a-z]*|waive[a-z]*|waiver[a-z]*|defer[a-z]*|susp[a-z]*|relief|reprieve|remove[a-z]*|halt[a-z]*|ease[a-z]*|easing|rollback|rolls? back|licen[cs]es? granted|grant[a-z]*|exempt[a-z]*|deal|cut[a-z]*(?! off)|lower[a-z]*|lift[a-z]*|drop[a-z]*|relax[a-z]*|reduce[a-z]*|resc[ia][a-z]*|postpone[a-z]*|standstill'):
            return 10
        return 9
    if has('ceasefire|peace deal|peace agreement|restores? (?:oil|crude|flows)|supply (?:returns?|resumes?|restored)|spr release'):
        if has('breaks down|collapses?|violated|ends?') and has('attack[a-z]*|closure|closes?|strikes?'):
            return 1
        return 2
    if has('oil|crude|hormuz|tanker[a-z]*|refiner[a-z]*|brent|pipeline|opec|saudi|abqaiq|aramco|strait|oilfield|port loading[a-z]*|spr'):
        if has('restart[a-z]*|resume[a-z]*|reopen[a-z]*|restor[a-z]*|returns?|back online|back on line|normalis[a-z]*|flows again|waiver[a-z]*|release[a-z]*|truce|lifts?|lifted|resumption|easing'):
            return 2
        if has('attack[a-z]*|hit[a-z]*|bomb[a-z]*|blast|outage[a-z]*|drone[a-z]*|strik[a-z]*|block[a-z]*|clos[a-z]*|shut[a-z]*|loss|sabotage|explosion|supply|disrupt[a-z]*|halt[a-z]*|embargo|force majeure|suspend[a-z]*|cuts?|fires?'):
            return 1
    comparison = compare_headline(query)
    if comparison:
        a, b = comparison
        if has('cpi|consumer price[a-z]*'):
            if a > b and (not has('core') or a-b >= .1-1e-8):
                return 3
            raise ValueError('No qualifying hot inflation surprise.')
        if has('nfp|payroll|jobs?|employment|nonfarm'):
            # Small, unitless counts in wire headlines conventionally mean thousands.
            units = re.search(r'\d\s*(?:k|m|thousand|million)\b',str(query).casefold())
            if (b-a)*(1000 if not units and max(abs(a),abs(b)) < 10000 else 1) >= 50000:
                return 4
            raise ValueError('The payroll shortfall does not reach 50 thousand.')
        if has('fed|fomc|boe|boj|ecb|mpc') and has('rates?|target|cuts?|hikes?|raises?|tightening|easing'):
            if a == b and not has('votes?|split|dissent[a-z]*'):
                raise ValueError('The reported rate is in line with the poll.')
            if has('rates?|target') and not has('hikes?|cuts?|raises?|easing|tightening') and a != b:
                return 5 if a>b else 6
        if has('fed|fomc|boe|boj|ecb|mpc') and abs(a) != abs(b):
            if has('cuts?|easing'):
                return 5 if abs(a) < abs(b) else 6
            if has('hikes?|raises?|tightening'):
                return 5 if abs(a) > abs(b) else 6
            if has('rates?|target'):
                return 5 if a>b else 6
    if has('cpi|consumer price[a-z]*|price print') and has('hot[a-z]*|upside|above|beat[a-z]*|high[a-z]*|exceed[a-z]*|accelerat[a-z]*|firmer|strong[a-z]*|surge[a-z]*|overshoot[a-z]*'):
        return 3
    if has('nfp|payroll|jobs?|employment|labou?r market|nonfarm') and has('weak[a-z]*|miss[a-z]*|lower|below|soft[a-z]*|downside|cool[a-z]*|fell|drop[a-z]*|slump[a-z]*|disappoint[a-z]*|fewer|shortfall|slower|negative|lost'):
        return 4
    if has('china|beijing|pboc|evergrande|country garden|lpr|rrr') and has(
            'stimulus|credit|lending|loans?|property|housing|mortgage[a-z]*|easing|liquidity|lpr|rrr|reserve requirement[a-z]*|developer[a-z]*|default[a-z]*|bailout|rate cut|financing|tsf'):
        return 11
    if has('fiscal|long end|mini budget|gilt[a-z]*|jgb[a-z]*|sovereign|debt issuance|borrowing estimate|refunding|deficit|bond (?:rout|selloff)|treasury borrowing|credit rating|rating downgrade|budget hole|bond vigilantes'):
        return 7
    if has('chip|chipmaker[a-z]*|semiconductor|ai|gpu[a-z]*|deepseek|nvda|intc|amd|qcom|avgo|mu|txn|tsmc|asml|sk hynix|data center'):
        if has('beats?|raises? guidance|upgrades?|positive surprise|record profits?') and not has(
                'falls?|warn[a-z]*|guidance cut|cuts?|weak[a-z]*|miss|disappoint[a-z]*|downside|lower[a-z]*'):
            raise ValueError('This library covers adverse company news.')
        return 8
    if has('hawk[a-z]*'):
        return 5
    if has('dov[a-z]*'):
        return 6
    if has('fed|fomc|boe|boj|ecb|mpc|central bank'):
        if has('holds?|on hold|unchanged|stands? pat|no change|steady|pauses?|keeps? rates?') and has(
                'vs|versus|anticipated|expected|forecast|priced|market|pricing|instead|rather|despite|consensus|against'):
            if has('cuts?|easing|lower'):
                return 5
            if has('hikes?|increase|tightening|higher'):
                return 6
        if has('smaller (?:rate )?cut|cuts? less|less easing|priced for (?:a )?cut|pricing (?:a )?cut|expected (?:a )?cut|instead of (?:a )?cut|fewer cuts|against (?:a )?cut|more hikes|votes? to hike'):
            return 5
        if has('smaller (?:rate )?hike|hikes? less|less tightening|priced for (?:a )?hike|pricing (?:a )?hike|expected (?:a )?hike|instead of (?:a )?hike|fewer hikes|against (?:a )?hike|more cuts|votes? to cut'):
            return 6
        if has('hik[a-z]*|rais[a-z]*|tighten[a-z]*|higher|unwind[a-z]*|upside'):
            return 5
        if has('cut[a-z]*|eas[a-z]*|lower[a-z]*|reduce[a-z]*|downside'):
            return 6
    raise ValueError('No clear match. Supply a kind from 1 to 12 or a more specific headline.')


def features(text):
    """Expand names of institutions and FX legs within the identified kind."""
    s = clean(text)
    tokens = set(s.split()) - STOP
    for names,entity in [('rbi india','inr'),('boj mof japan','jpy'),('bok korean','krw'),
                         ('taiwan','twd'),('pboc cny','cnh'),('indonesia','idr'),
                         ('malaysia','myr'),('fomc','fed'),('britain gilts','uk'),
                         ('france french','fr'),('japan jgb','jp')]:
        if tokens.intersection(names.split()):
            tokens.add(entity)
    # Preserve the two sides of a swap. The second leg reverses the first.
    buy = r'(?:buys?|buying|bought|purchases?|purchasing)'
    sell = r'(?:sells?|selling|sold|sales? of)'
    usd = r'(?:usd|dollars?)'
    own = r'(?:jpy|cnh|inr|twd|myr|krw|idr)'
    for direction,fx,tag in ((buy,usd,'usd_buy'),(sell,own,'usd_buy'),
                             (sell,usd,'usd_sell'),(buy,own,'usd_sell')):
        if re.search(r'\b'+direction+r' (?:the )?'+fx+r'\b',s):
            tokens.add(tag)
    if re.search(r'\bsell buy swap',s):
        tokens.add('usd_sell')
    if re.search(r'\bbuy sell swap',s):
        tokens.add('usd_buy')
    if re.search(r'\b(?:guidance|preannounce\w*|guides?|warning)\b',s):
        tokens.add('guidance')
    return tokens


def closest(query, cases):
    """Within kind, weight rare content words, giving an exact entity a bonus."""
    q = features(query)
    docs = [features(r['entity']+' '+r['description']) for r in cases]
    freq = Counter(t for doc in docs for t in doc)

    def weight(items):
        return sum(1+math.log((1+len(docs))/(1+freq[t])) for t in sorted(items))
    def key(i):
        row = cases[i]
        common = q & docs[i]
        score = weight(common)/math.sqrt(max(1,weight(q)*weight(docs[i])))
        if q & (set(clean(row['entity']).split())-STOP):
            score += 3
        if q & {'usd_buy','usd_sell'}:
            desired = 1 if 'usd_sell' in q else -1
            if common & {'usd_buy','usd_sell'}:
                score += 1
            if row.get('polarity') and int(row['polarity'])!=desired:
                score -= 1
        if 'guidance' in common:
            score += 1
        return score,row['date'],row['time_utc']
    return [cases[i] for i in sorted(range(len(cases)),key=key,reverse=True)[:5]]


def match_shock(query, root=HOME):
    kind = classify(query)
    root = Path(root)
    cards = json.loads((root/'shock_cards.json').read_text(encoding='utf-8'))
    card = cards[SLUGS[kind-1]]
    with (root/'events.csv').open(encoding='utf-8',newline='') as f:
        data = [r for r in csv.DictReader(f) if int(r['kind']) == kind]
    if len(data) != card['cases']:
        raise ValueError('Card and event editions differ.')
    if clean(query) in (clean(SLUGS[kind-1]), clean(card['name']), *ALIASES) or re.fullmatch(
            r'(?:kind |k)?\d+',clean(query)):
        query = ''
    return {'card':card,'closest_five':closest(query,data)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('description',nargs='*',help='One line of news, a kind number, or a short name')
    p.add_argument('--kind',help='Kind number or name')
    args = p.parse_args(argv)
    if args.kind and args.description:
        p.error('Give either --kind or one line of news.')
    query = args.kind or ' '.join(args.description)
    if not query and not sys.stdin.isatty():
        query = sys.stdin.readline().strip()
    try:
        print(json.dumps(match_shock(query),indent=2,ensure_ascii=False,allow_nan=False))
    except ValueError as err:
        p.error(str(err))


if __name__ == '__main__':
    main()
