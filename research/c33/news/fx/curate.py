"""Compile the hand-verified 2019+ kind-12 announcements. Run after sources are present."""
import csv, hashlib, datetime, json, re
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent
r={d['file']:d for d in csv.DictReader((root/'raw_receipts.csv').open())}
fn=['date','time_utc','precision','kind','entity','polarity','description','scheduled','expectedness','actual','consensus','unit','surprise','source','source_date','evidence']
rows=[]; used=set()
def source(f):
 data=(root/'sources'/f).read_bytes()
 assert len(data)==int(r[f]['bytes']) and hashlib.sha256(data).hexdigest()==r[f]['sha256']
 used.add(f)
 return r[f]['url']
def add(day,symbol,polarity,news,f,evidence,tm=None,expected='Unknown, no dated poll.',sched='no',srcdate=None,precision=None):
 if not tm:
  tm=dict(INR='18:29',IDR='16:59',TWD='15:59',CNH='15:59',MYR='15:59',KRW='14:59',JPY='14:59')[symbol]
 if precision is None:precision='date'
 rows.append(dict(zip(fn,[day,tm,precision,12,symbol,polarity,news,sched,expected,'','','','',source(f),day if srcdate is None else srcdate,evidence])))
def source_text(f):return (root/'sources'/f).read_text()
# The RBI's stance on dollar delivery is defined by the first leg of each swap.
# Use the initial policy or operation announcement instead of its later bidding circular.
ops=[
 ('2019-03-13',46542,-1,5,'three years','26 March','Opening and auction table'),
 ('2019-04-01',46698,-1,5,'three years','23 April','Opening and auction table'),
 ('2020-03-12',49501,1,2,'six months','16 March','Opening and auction table'),
 ('2020-03-16',49525,1,2,'six months','23 March','Opening and auction table, further auction'),
 ('2022-02-21',53302,1,5,'two years','8 March','Opening and auction table'),
 ('2022-03-29',53483,1,5,'until 23 October 2023','26 April','Opening and auction table'),
 ('2025-01-27',59611,-1,5,'six months','31 January','Liquidity measures item c'),
 ('2025-02-21',59819,-1,10,'three years','28 February','Opening and auction table'),
 ('2025-03-05',59903,-1,10,'three years','24 March','Liquidity measures item b'),
 ('2025-12-05',61750,-1,5,'three years',None,'Governor’s Statement para 5'),
 ('2025-12-23',61875,-1,10,'three years','13 January 2026','Liquidity measures, second bullet'),
 ('2026-01-23',62100,-1,10,'three years','4 February','Liquidity measures, swap bullet'),
 ('2026-05-20',62775,-1,5,'three years','26 May','Opening and auction table')
]
def rbi_ref(f):
 raw=source_text(f)
 return re.findall(r'\b(20[1-2]\d-20[1-2]\d/\d+)',raw)[-1]
for d,code,side,amt,tenor,auction,ref in ops:
 f=f'rbip{code}.md';raw=source_text(f)
 assert d in raw and 'swap' in raw.lower()
 sign='sold' if side>0 else 'bought'
 direction='sell/buy' if side>0 else 'buy/sell'
 text=f'The RBI announced a USD {amt}bn {direction} swap'
 if auction:text+=' auction for '+auction
 text+=', '+('selling' if side>0 else 'buying')+' dollars against rupees spot and reversing the trade '+(tenor.replace('until ','on ') if tenor.startswith('until ') else 'after '+tenor)+'.'
 timed=code==61750
 clk='C03 row 4229 at 04:30 UTC, hour bound' if timed else 'India day end'
 add(d,'INR',side,text,f,f'RBI {rbi_ref(f)}. {ref}. {clk}. USD {sign} on first leg assumed INR-{"supportive" if side>0 else "negative"}.',
     **(dict(tm='04:59',precision='hour',sched='yes',expected='Scheduled MPC statement. No poll for FX operation.') if timed else {}))
add('2020-05-22','INR',1,'The RBI approved a 90-day INR 150bn credit line for Exim Bank to access a US dollar swap facility.','rbip49844.md',
    'RBI 2019-2020/2392, section 4. C03 row 4195 at 04:30 UTC, hour bound. Easier USD access assumed INR-supportive.',
    tm='04:59',precision='hour',sched='no',expected='Meeting outside the published calendar (RBI 2019-2020/2248). No poll for the FX facility.')
source('rbip49700.md')
# BIS archive records the actual announcement date per country. Blank source_date
# denotes an undated, extended workbook, not the date of its parent research paper.
bis='work934-data.xlsx'
add('2020-03-02','IDR',1,'Bank Indonesia announced more intensive spot and domestic NDF intervention and cut bank FX reserve requirements from 8% to 4%.',bis,
    'BIS WP934, Announcements rows 538 and 540, BI SP_221520. Foreign exchange rows 49–50. Jakarta day end. USD supply assumed IDR-supportive.',srcdate='')
add('2020-10-10','CNH',-1,'The PBoC cut the FX risk reserve ratio on forward foreign currency sales from 20% to zero.',bis,
    'BIS WP934, Announcements row 256 and Foreign exchange row 19 date fields, despite ID typo. Effective 12 Oct. Beijing day end. Cheaper USD forwards assumed CNH-negative.',srcdate='')
add('2021-05-31','CNH',-1,'The PBoC raised the reserve requirement on foreign currency deposits from 5% to 7%.',bis,
    'BIS WP934, Announcements row 260 and Foreign exchange row 23. Effective 15 Jun. Beijing day end. Tighter USD liquidity assumed CNH-negative.',srcdate='')
# The settlement and hedging changes below affect eligibility, as distinct from
# unchanged renewal and disclosure commitments.
add('2020-08-31','IDR',1,'Indonesia and Japan opened a framework for direct rupiah and yen settlement of bilateral trade and direct investment through appointed dealers.','bi20.html',
    'BI and Japan MOF joint statement, paragraphs 1–3. Jakarta day end. Less USD intermediation assumed IDR-supportive.',
    expected='A cooperation memorandum was signed in December 2019. No dated poll for launch terms.')
add('2021-08-05','IDR',1,'Indonesia and Japan added cross-currency swaps and domestic NDFs to their local settlement framework and raised the documentation exemption to USD 500,000.','bi21.html',
    'BI and Japan MOF joint release, expansion bullets 1–2. Prior threshold USD 25,000. Jakarta day end. Wider local settlement assumed IDR-supportive.')
add('2025-12-18','IDR',1,'Indonesia and Japan expanded eligibility for rupiah and yen settlement from trade and direct investment to all bilateral economic transactions.','bi25.html',
    'BI and Japan MOF joint release, paragraph 3. Ministry publication index dated 18 Dec, agreement applied 15 Dec. Jakarta day end. Less USD intermediation assumed IDR-supportive.')
source('bsab.html')
add('2026-08-19','IDR',1,'Bank Indonesia raised its sell-swap hedge incentive to 12.5% and offered 15% for domestic NDF sell hedges.','bi.csv',
    'BI 2816226 rows 3792 and 3801. C03 row 3780 at 07:30 UTC, hour bound. Portfolio inflow incentives assumed IDR-supportive.',
    tm='07:59',precision='hour',sched='yes',expected='Scheduled policy decision. No dated poll for FX incentives.')
add('2026-09-23','IDR',1,'Bank Indonesia extended swap and domestic NDF hedge incentives beyond portfolio inflows to bank foreign loans and foreign direct investment.','bi.csv',
    'BI 2819326 rows 3810 and 3818. C03 row 3781 at 07:00 UTC, hour bound. Wider inflow eligibility assumed IDR-supportive.',
    tm='07:59',precision='hour',sched='yes',expected='Scheduled policy decision. No dated poll for FX eligibility.')
add('2025-07-15','TWD',-1,'Taiwan inserted a restriction on converting foreign currency loans into Taiwan dollars, exempting export loans after shipment and central bank exceptions.','eG0450011.json',
    'Taiwan CBC bank FX regulations, amendment 13 and new article 38-1, order 1140026954. Taipei day end. Fewer conversions assumed TWD-negative. Prior operating guidance may overlap.')
source('zG0450011_2025-08-02.json')
source('zG0450011_2023-08-17.json')
twprop=source('fx_July-2026-FX-Report.pdf')
add('2026-02-05','TWD',-1,'Taiwan issued a rule allowing qualifying life insurers to amortise unrealised FX gains and losses on eligible unhedged foreign debt over its remaining term.','eG0390085.json',
    'FSC order 11504903801, amendment 20, article 12. Applies to FY2026. Taipei day end. Less demand to hedge USD holdings assumed TWD-negative.',
    expected='Proposed 23 Dec 2025. No adoption poll. US Treasury July 2026 p37 footnote 29 '+twprop)
source('zG0390085_2026-02-20.json')
# Korean decree dates are promulgation days. No inference from nearby press
# speculation, open hours, or the dates of later legal archive commits.
def korea(day,num,stanza,desc,why):
 f=f'krd{num}.md'
 body=source_text(f)
 assert '공포일자: '+day in body and "공포번호: '"+str(num)+"'" in body
 add(day,'KRW',1,desc,f,f'Korea FX Transactions Act decree {num}, {stanza}. Seoul promulgation day end. {why} assumed KRW-supportive.')
korea('2019-05-28',29787,'arts 7(6), 13(2) and 14',
 'Korea added the central federation of community credit cooperatives to the institutions eligible for FX registration.',
 'Wider domestic FX access')
korea('2020-03-03',30496,'art 21-4(2)(2)',
 'Korea extended its FX levy deduction for qualifying institutions active in the won and renminbi spot market to fiscal years 2019 and 2020.',
 'Lower cost of direct local currency dealing')
korea('2021-09-14',31976,'arts 20-3 and 21-4(2–3), effective 16 Sep',
 'Korea permitted delegation of FX order intake and payment handling to eligible firms and broadened the framework for FX levy deductions.',
 'Wider FX access')
korea('2023-07-04',33616,'art 18(4)(4)',
 'Korea added securities finance companies to the eligible counterparties of FX brokers.',
 'Wider domestic FX access')
korea('2023-10-04',33777,'arts 7(8), 13 and 18(4)(6)',
 'Korea opened brokered won FX trading to foreign financial institutions that meet registration and financial requirements.',
 'Wider onshore market access')
korea('2025-09-16',35743,'art 19(2)(4), effective 19 Sep',
 'Korea permitted approved FX brokers to conduct designated offshore brokerage business through partnerships with foreign corporations.',
 'Wider FX market access')
# Supplementary comparison material records the amendment against the old text.
for h in ['517831b','26e1cfa','11cfee9','8149dec','c723dcc','41c0be1']:
 source('kr'+h+'.json')
# Extended public records can be added here before final validation.
rows.sort(key=lambda r:(r['date'],r['time_utc']))
assert len(set(r['date'] for r in rows))==len(rows)
for row in rows:
 assert set(row)==set(fn)
 datetime.datetime.fromisoformat(row['date']+'T'+row['time_utc'])
with (root/'news.csv').open('w') as f:
 out=csv.DictWriter(f,fieldnames=fn,lineterminator='\n')
 out.writeheader();out.writerows(rows)
with (root/'receipts.csv').open('w') as f:
 out=csv.DictWriter(f,fieldnames=['file','url','retrieved_utc','sha256','bytes'],lineterminator='\n')
 out.writeheader();out.writerows(r[k] for k in sorted(used))
print(len(rows),Counter(row['entity'] for row in rows),len(used),'sources')
