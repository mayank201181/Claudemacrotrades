"""Render editorial copy from published cells, after cards.py.

The primary tests, ranks, late and fade screens and membership are read-only.
Each observation links to the cells needed to audit the page's single sentence.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def render(root=HERE):
    with (root/'tests.csv').open(encoding='utf-8',newline='') as f:
        tests={r['id']:r for r in csv.DictReader(f)}
    cards=json.loads((root/'shock_cards.json').read_text(encoding='utf-8'))
    for card in cards.values():
        k=card['kind']
        refs=[]
        def at(cell,field='event'):
            key=f'{k:02}/'+cell
            if key not in refs:
                refs.append(key)
            return float(tests[key][field])
        def pct(cell,field='event'):
            return f'{at(cell,field):.0%}'
        def count(cell,prefix=''):
            value=at(cell,prefix+'event')
            n=int(at(cell,prefix+'n'))
            return f'{round(value*n)} of {n}'
        def z(cell,field='event'):
            return f'{at(cell,field):+.2f}z'

        if k==1:
            r='WTI/close/hit'
            line=(f'WTI rose on {count(r,"early_")} disruption dates through 2018 and '
                  f'{count(r,"late_")} from 2019, so the pooled hit rate hides a reversal.')
        elif k==2:
            line=(f'TOPIX rose on {count("TOPIX/close/hit")} relief dates while WTI fell on '
                  f'{count("WTI/close/hit")}, and neither hit rate cleared the full correction.')
        elif k==3:
            r='USDCNH/h1/median'
            line=(f'The first-hour USDCNH median of {z(r)} cleared the statistical cut '
                  f'but fell to {z(r,"net_z")} after the round-trip allowance.')
        elif k==4:
            line=(f'From 2019 USDJPY fell in the first hour on {count("USDJPY/h1/hit","late_")} releases '
                  f'and from the first close to close +5 on just {count("USDJPY/late/hit","late_")}.')
        elif k==5:
            r='TTF/fade/probability'
            line=(f'TTF gave back half its first move on {count(r)} qualifying paths versus '
                  f'{pct(r,"control")} of controls, but every case was after 2018.')
        elif k==6:
            r='GB10Y/close/hit'
            line=(f'UK ten-year yields fell at the first close on only {count(r)} dovish dates across the four banks '
                  f'against {pct(r,"control")} of matched sessions.')
        elif k==7:
            r='US30Y/close/hit'
            line=(f'US 30-year yields rose at the first close on {count(r)} fiscal dates across four issuers, '
                  f'below the {pct(r,"control")} matched rate.')
        elif k==8:
            r='NDX/close/hit'
            line=(f'The Nasdaq 100 fell on {count(r)} adverse chip or AI news dates, '
                  f'just above the {pct(r,"control")} matched frequency.')
        elif k==9:
            line=(f'The Hang Seng fell on {count("HSI/close/hit")} restriction dates while '
                  f'USDCNH rose on {count("USDCNH/close/hit")} with usable closes.')
        elif k==10:
            r='VIX/d5/hit'
            line=(f'VIX was lower by close +5 on {count(r)} easing dates versus {pct(r,"control")} of controls, '
                  f'with only {int(at(r,"early_n"))} cases before 2019.')
        elif k==11:
            line=(f'The CSI 300 median in the news direction was {z("CSI300/d5/median")} by close +5 '
                  f'and {z("CSI300/d20/median")} by +20 on the available samples.')
        else:
            r='NZDUSD/close/hit'
            line=(f'NZDUSD led the early ranking but matched the expected direction on {count(r,"late_")} later dates '
                  f'against {pct(r,"late_control")} of controls.')
        card['one_sentence']=line
        card['sentence_tests']=refs
        card['evidence_note']=('A requires the pooled multiple-test cut, positive matched excess and support in both eras. '
                              'Ranking alone is descriptive. Price changes include the initial reaction before execution.')
    (root/'shock_cards.json').write_text(json.dumps(cards,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


if __name__=='__main__':
    render()
