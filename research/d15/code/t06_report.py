"""Rebuild the leader scan after t06_search.py and t06_scan.py."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from common import D
from t06_scan import TMP, NAMES
from market import hours, fx

E = pd.read_csv(D/'t06_ranked.csv')
A = pd.read_csv(D/'t06_archives.csv')
S = pd.read_csv(D/'t06_sources.csv').set_index('name').url
Q = pd.read_csv(D/'t06_nearest.csv')
T = pd.read_csv(D/'t06_target.csv').iloc[0]
J = E[E.tier.eq('direct')]
assert J.D1_n.tolist() == [162, 1388] and J.D1_base_fall.tolist() == [79, 284]
assert J.D2_n.tolist() == [162, 1381] and J.D2_base_fall.tolist() == [72, 234]
assert len(J)==2 and J.D1.lt(0).all() and J.D2.lt(0).sum()==1
assert E.hike.eq('no').all()
chance = J.D1_chance_of_sign.prod()
assert int(hours('IDR').loc['2026-12-28','mark']) == 18458
assert round(fx('IDR').loc['2026-12-28']) == 18448


def chart():
    fig, panels = plt.subplots(1,2,figsize=(10.7,3.65))
    for ax, row in zip(panels,J.itertuples()):
        vals=[getattr(row,k) for k in NAMES.values()]
        med=[getattr(row,k+'_median') for k in NAMES.values()]
        n=[getattr(row,k+'_n') for k in NAMES.values()]
        ax.axvspan(2.5,3.5,color='#f3f1e9')
        ax.axhline(0,color='#91a0b3',lw=0.8)
        ax.plot(range(4),med,color='#b87927',marker='s',ms=5,lw=1.4,linestyle='--')
        ax.plot(range(4),vals,color='#126a71',marker='o',lw=2.2)
        gap=(max(vals+med)-min(vals+med))*.13
        for i,v in enumerate(vals):
            offset=gap*(.77 if v==med[i] or (i==3 and row.code=='TRY') else -1.18)
            ax.text(i,v+offset,f'{v:+.2f}%',ha='center',fontsize=9,color='#0a4f5c',weight='bold')
        ax.set(xlim=(-.44,3.44),ylim=(min(vals+med)-gap*1.65,max(vals+med)+gap*1.5))
        ax.set_xticks(range(4),[f'{k}\nn={z:,}' for k,z in zip(['D0','+1','+2','+20*'],n)])
        ax.tick_params(length=0,labelsize=9,colors='#415367')
        ax.spines[:].set_visible(False)
        ax.set_title(f'USD{row.code}    {row.date}',loc='left',fontsize=11,color='#1a3449',weight='bold')
    fig.text(.052,.946,'Two finance ministers, different second days',fontsize=14,weight='bold',color='#1a3449')
    fig.text(.052,.878,'Prior reference fix to dated report and +1, +2, +20 sessions   •   cumulative %   •   negative = local currency stronger',fontsize=10)
    fig.text(.05,.085,'●   Remark (one per panel)',color='#126a71',fontsize=9,weight='bold')
    fig.text(.31,.085,'■   Median, decade low today or prior 3 sessions, 1997–28 Dec 2026 (n on axis)',color='#a4651f',fontsize=9)
    fig.text(.05,.025,'BIS reference grid   •   Separate scales   •   * Background only, not caused by the event   •   Intermediate dates omitted',fontsize=9,color='#415367')
    fig.subplots_adjust(left=.06,right=.99,bottom=.26,top=.74,wspace=.18)
    fig.savefig(D/'charts/t06_remarks.png',dpi=155)
    plt.close(fig)


def prices(df, base=False):
    result=[]
    for i,r in enumerate(df.itertuples(),1):
        fields=[r.date+' '+r.code]
        if base:
            fields += [r.tier, f'{r.distance:.2f}']
        for k in NAMES.values():
            v = f'{getattr(r,k):+.2f}'
            if base:
                v += f" / {getattr(r,k+'_median'):+.2f} ({getattr(r,k+'_n'):,})"
            fields.append(v)
        result.append('| '+' | '.join(fields)+' |')
    return '\n'.join(result)


def setup():
    rows=[]
    for r in [T, *(row for _,row in E.iterrows())]:
        pos='unknown' if pd.isna(r.pos) else f'{r.pos:+,.0f} / {r.pctile:.0f}'
        rows.append(f'| {r.code} {r.date[:10]} | {r.w5:+.2f} / {r.w21:+.2f} | {r.ma50:+.2f} / {r.ma200:+.2f} | {r.y5:+.0f} / {r.y21:+.0f} | {r.rv:.2f} | {pos} |')
    return '\n'.join(rows)


def details():
    text=f"""# 6 · What qualified as a currency call

**THIN.** Two firm, personally attributed positions survived. Both were finance ministers. One local currency was stronger on the second subsequent reference date. Neither the cross-country difference nor the timing establishes an effect from the words.

## Admission before returns

Search 1997 through 28 Dec 2026. We checked the file years, source spans, available days and language coverage before merging prices. The [fixed reading list](t06_screen.csv) contains decisions and candidate interpretations, including rejected and collective remarks. Repeated headlines on one statement count once. [All proximity checks](t06_admission.csv) show each qualifying low date. No expansion based on returns.

* [BIS annual files](t06_archives.csv) include {A.loc[A.archive.eq('BIS speeches'),'n'].sum():,} speech documents across all 30 annual files, ending {A.loc[A.archive.eq('BIS speeches'),'end'].max()}. Search institutional and country names in the heading and currency words around a rebound, appreciation or undervaluation phrase. There were 97 candidate passages before reading for speaker, meaning and attribution. The BIS collection misses off-the-cuff executive, press and interview remarks.
* Reuters public archive, 295 dated headline files in deliberately selected stress periods. Calendar coverage spans Oct–Nov 2008, Feb–Mar 2009, Jun–Jul and Aug–Sep 2013, late Jul–early Oct and late Nov–mid Dec 2015, Jan–Feb and Jun 2016. Exact files and missing source receipts are [listed individually](t06_sources.csv). These stress dates oversample crises. The news archive is neither random nor continuous.
* Local corpora below use currency and directional words within roughly 150 characters, then assess personal attribution and the force of the language. [Exact regex and replay](code/t06_search.py) retain snippets privately in the local run cache. Counts are records scanned and matching passages, before deduplication across sources. Dates can be release dates. Absence of an admitted hit has little force.

|Search language and dated source|Records|Passages|Example search and disposition|
|---|---:|---:|---|
|[Indonesian BI statements]({S['bi.csv']}) Jul 2005–Sep 2026|262|34|rupiah + akan menguat or undervalued. 13 collective candidates retained, one proximity hit.|
|[Korean news]({S['kr1.zip']}) 2016–17 and [minutes]({S['kr2.zip']}) 2008–22|22,836 + 300|659 + 138|원화 or 원/달러 + 저평가 or 절상될. No qualifying attributed call identified. Mixed news date fields and unattributed speakers.|
|[Turkish Nayn]({S['tr.zip']}) May 2016–Dec 2018 and [supplement]({S['tr2.zip']}) with mixed dates|41,083 + 775|28 + 0|TL or lira + güçleneceğ or değer kazanacak. One firm call.|
|[Spanish Mexican pressers]({S['mex.zip']}) Dec 2018–Sep 2024 and speaker extracts Mar–Apr 2020|1,550 + 38|24 + 8|el peso + fortaleciendo or subvaluad. One tentative call by a president in range.|
|[Portuguese presidential speeches]({S['br6.zip']}) Jan 1997–Sep 2022|4,812|8|o real or o dólar + subvalorizad or vai cair. No firm call in range.|

Malformed records, noisy OCR, wording outside these expressions and jurisdictions without accessible news or executive archives all reduce recall. Language archives have very different spans. No complete 1997–2026 census is claimed.

## What was said

* **22 Jan 2016, Mexican finance minister.** [Reuters news archive]({S['20160122.pkl']}), L2N1550V7, 08:54 UTC. Newspaper report that the peso was undervalued and auctions would continue. USD highs on 20 and 21 Jan. This is a report date, with no verified interview clock.
* **14 Aug 2018, Treasury and Finance Minister Berat Albayrak.** [Nayn archive]({S['tr.zip']}), 2018 file, record 149999. “TL'nin daha da güçleneceğini göreceğiz” expresses further lira strengthening. USD highs on 9, 10 and 13 Aug. The day's fix may predate the remark.
* **Governor, conditional.** [Reuters, 22 Sep 2015]({S['20150922.pkl']}), L4N11R1HX, 03:14 UTC, Bank Negara chief. Ringgit recovery hinged on resolution of 1MDB. Proximity is visible only afterwards, on 23 and 25 Sep.
* **President, expectation.** [López Obrador, 10 Mar 2020]({S['mex_marzo10.csv']}), “espero que se vaya fortaleciendo el peso”. The low was still two sessions away on 12 Mar. No qualifying PM.
* **Institution.** BI release 176315b, 18 Aug 2015, collective assessment around lows on 13 and 17 Aug. No personal attribution. None of these last three enters the direct count.

## Reference date outcomes

A ten-year low means a high including ties in local units per USD versus all observed fixes since the exact calendar anniversary, with no missing fix in the full decade. Any window with a gap is ineligible, which removes many early comparison dates. An all-time low with that history qualifies automatically. Earlier records without ten years of reliable history are missed. D0 is the report date or next reference date. Use the same day and three sessions either side. Separate the dates that qualify only by a subsequent low to avoid putting future information into the main comparison. Fixing times differ by country and preclude intraday attribution.

Ranked by C12 state distance to 28 Dec IDR using all five rows. Only two direct remarks exist here. Each entry shows **observed % / all comparable dates' median % (n)**. USD pair, previous reference to D0, +1, +2 and +20 reference sessions. +20 is background only, **not caused by the event**. Base includes all complete same-country dates since 1997 in the same low timing category, including the event. Exclude crossing-year controls. No reported event crosses 31 Dec. [Counts, directions, absolute moves](t06_baselines.csv) and [exact endpoints](t06_cases.csv).

|Report|Reading|Distance|D0|+1|+2|+20 background|
|---|---|---:|---:|---:|---:|---:|
{prices(E,True)}

On +1, a local rise occurred on 79/162 comparable Mexican dates and 284/1,388 Turkish dates. Multiplying those proportions gives **{chance:.1%}** for two of two under independent draws. This rough benchmark ignores clustered stress days, retrospective wording and selection. On +2 the Mexican pair had fully reversed. Local appreciation was then 1/2 against 72/162 and 234/1,381 respectively. The Turkish magnitude dominates any pooled statistic.

**Policy through D0 + seven calendar days.** Compare BIS effective rates from the last local business day before the remark through the last open day of the week, checking each weekday against national holidays. No increase across the two direct cases or the three supplementary rows. The Turkish holiday on 21 Aug 2018 leaves 20 Aug as the final policy observation. [Prior and last dates, rates and coverage](t06_cases.csv). Mexico [sold USD 200m at auction on 26 Jan]({S['20160126.pkl']}), Reuters E1N14R006 at 16:13 UTC. Reserve sales in Turkey and all supplementary observations are unknown. Thus confirmed policy support n=1, verified neither n=0, unresolved n=1 among direct remarks. A weekly reserve change would mix intervention with valuation and other flows.

## State at the previous reference fix

5/21-session changes and distance from 50/200 means in %. US two-year moves in bp over 5/21 observations, with US rates and leveraged positioning lagged one day at the previous fix. Realised volatility is 20-session versus its preceding 252-session median. MXN positioning is leveraged net local contracts and percentile. [All higher, lower or equal, and unknown cells](t06_splits.csv) include n, dates, outcomes and unsplit counts for direct and wider sets separately.

|Anchor|5 / 21|50 / 200|US 2y|RV ratio|Leveraged|
|---|---:|---:|---:|---:|---:|
{setup()}

**Alternative same-currency comparison.** The five nearest previous IDR same or prior-three-session low settings with complete paths, regardless of speeches. Same C12 distance and reference windows. March dates overlap. [Components and endpoints](t06_nearest.csv).

|IDR date|D0 %|+1 %|+2 %|+20 % background, not caused by the event|
|---|---:|---:|---:|---:|
{prices(Q)}

On 28 Dec USDIDR was 18,448.00 by ECB cross, a ten-year high on this grid, and 18,458 on the final available Yahoo hourly bar ending 16:00 New York. Neither verifies the exact 18,457 print in the brief. Prior fix 24 Dec. The [22–28 Dec audit](t06_marks.csv) uses ECB crosses on 22–24 and 28, with 25–27 outside the reference grid. BIS policy levels end 21 Dec for IDR, MYR, MXN and 18 Dec for TRY. Subsequent policy states unknown.

## Sources wanted

A dated Indonesian statement identifying the speaker on 28 Dec, full regional executive and wire archives, country-by-country gross reserve sales, and seven supplemental Mexican speaker extracts returned HTTP 503 (3, 11, 20, 24 and 31 Mar, 4 and 21 Apr 2020). [Source receipts](t06_sources.csv) list the failed URLs. Rebuild the shared market inputs, then run t06_search.py, t06_scan.py and t06_report.py in order. The manual ledger is in [t06_freeze.py](code/t06_freeze.py).
"""
    (D/'t06_tables.md').write_text(text)


def section():
    text=f"""## 6. A stronger currency after the promise lasted through +2 in one of two cases

**THIN.** Both finance ministers saw the currency strengthen through +1. In Mexico the gain disappeared by +2 even with dollar sales that week. The Turkish move was far larger. The archives give a selective list, with no unequivocal head-of-state, PM or governor hit. Indonesia on 28 Dec reached 18,448 by ECB cross and 18,458 on the 16:00 New York hourly mark. Neither the exact 18,457 nor the attributed statement is confirmed.

USD pair % from the preceding reference fix to report day, +1, +2 and +20 sessions. Figures after the slash are medians for all dates since 1997 with a ten-year low on that date or the three preceding sessions. +20 is background, **not caused by the event**.

|Finance minister, one report each|D0|+1|+2|+20|Base n, D0 / +1 / +2 / +20|
|---|---:|---:|---:|---:|---:|
|MXN 22 Jan 2016|−0.19 / +0.22|−0.35 / +0.07|+0.09 / +0.14|−1.44 / +0.04|162 / 162 / 162 / 157|
|TRY 14 Aug 2018|−5.58 / +0.06|−11.15 / +0.14|−15.37 / +0.22|−6.11 / +1.57|1,395 / 1,388 / 1,381 / 1,268|

Local gains through +1 on 79/162 and 284/1,388 comparable dates put two of two at roughly {chance:.1%} by chance under independent draws. Dates overlap. Both USD pairs had risen over 5 and 21 sessions, stood above both means and followed a US 2y fall over five observations. High RV n=1, TRY, retained the gain. Lower RV n=1, MXN, lost it with leveraged funds short pesos. No rate hike in seven days. Turkish reserve sales unknown.

[Five-language search, separate governor and presidential near misses, splits and five closest IDR settings](t06_tables.md)

![Two finance ministers and matched low dates](charts/t06_remarks.png)
"""
    (TMP/'section.md').write_text(text)
    digest=dict(topic=6,headline="Both local currencies gained through +1. Only TRY held through +2.",
                n=2,base_rate="Through +1 MXN rose on 79/162 comparable dates and TRY on 284/1,388. Through +2 the counts were 72/162 and 234/1,381.",
                caveat="THIN. Selective archives, both finance ministers. IDR quote unverified. Sales unknown for Turkey.",
                assets=['USDMXN','USDTRY','USDIDR','USDMYR'],as_of="2026-12-28",why_rejected="")
    (TMP/'digest.json').write_text(json.dumps(digest,indent=2)+'\n')
    rows=[
        ('Dated Asian and Latin American remarks, 1997–2026','partial','Two direct reports. BIS annual files and selected national and wire corpora leave large executive and press gaps.'),
        ('Five local-language searches and construction','done','Indonesian, Korean, Turkish, Spanish and Portuguese. Archive spans, keywords, negatives and frozen ledger in t06_tables.md.'),
        ('Record or decade low within three sessions','partial','Exact decade with complete grid coverage and ±3 reference dates. Shorter-history records and intraday lows missed.'),
        ('28 Dec Indonesia verification','partial','ECB 18,448 and indicative hourly 18,458. Exact 18,457 and speaker unknown.'),
        ('D0, +1, +2 table and +20 background','done','Prior fix to report and each subsequent horizon, endpoints in t06_cases.csv.'),
        ('Rate rise in seven days','done','No rise across covered cases. Holidays checked separately.'),
        ('Reserve sales and either policy action','partial','Mexico auction confirmed. Other outcomes unknown. No verified neither cell.'),
        ('Heads of state, PM, ministers and governors apart','partial','Both firm attributions are ministers. One conditional governor and one tentative president separate. No qualifying PM.'),
        ('Pre-event split','done','t06_splits.csv has dates and unknown cells, CFTC MXN where available.'),
        ('Five nearest setups','partial','Two direct reports. All five broader candidates ranked separately from five IDR settings.'),
        ('Comparable dates and chance','done','Country and low timing matched, overlapping base dates. See t06_baselines.csv.'),
        ('Chart','done','Prior reference to D0, +1, +2 and +20 against matched medians.')]
    (TMP/'coverage.md').write_text(''.join(f'| 6 | {name} | {stage} | {reason} |\n' for name,stage,reason in rows))


if __name__ == '__main__':
    chart()
    details()
    section()
