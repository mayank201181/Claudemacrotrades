"""Assemble the dated PM scan and the quoteable digest after all twelve topics."""
import json
import re

from sources import ROOT, WORK, verify

# The ordering reflects the relevance of each observation to the upcoming window.
# Preserve the event clocks in the summary even when adjacent sections use other cuts.
LEAD = """# D10 · What stands out for 24 Dec 2026 – 15 Jan 2027

- **[USDCNH over the turn](#t06)** touched −0.5% in 11/15 years vs 40.5% of 3,779 other starts and +0.5% in 2/15 vs 39.0%. From 23 Dec to 8 Jan, 17:00 NY closes, weekends back to Friday, 8–11 sessions. The closest RV20 years gave 3/5 and 0/5.
- **[TAIEX](#t01)** rose in 4/14 cases after an up week, a ≥3% fall and a higher SOX vs 19/37 with a lower SOX and 2,109/3,865 prior-up starts. From the first Taipei close after the US close through two more closes. Ten of 14 predate 2010.
- **[KOSPI](#t11)** rose in 4/18 cases after a positive week vs 1,000/1,740 comparable buys. Measure from the first foreign net-buy close after ≥10 straight sales to +5 KRX closes. Flows arrive after the close. Background, not caused by the event.
- **[BoJ Summary, 28 Dec](#t07)** · After hikes, the median absolute USDJPY move from just before 08:50 Tokyo to +60 minutes was 0.145% (n=6) vs 0.064% (n=2,662). By 17:00 NY it was 0.301% vs 0.290%. Three releases coincided with other data.
- **[US 10y](#t02)** fell from prior close to release close on 10/15 home-sales misses of ≥1.5 SD vs 104/223 releases. By the next close 72% of the original bp remained vs 68% overall. No earlier date also had a core-orders miss that large.
- **[USDMXN](#t10)** fell in 10/22 first hours after a first-half CPI beat following a Banxico hold vs 59/129 releases. From just before CPI to the second subsequent NY close it fell in 15/22 vs 68/129. The 23 Dec poll was YoY. Earlier surveys use half-month changes.
- **[JGB 10y](#t08)** · After a down month and the first ≥15 bp five-session jump in 20 closes, the yield fell from signal close to +5 Tokyo closes in 7/8 vs 1,882/3,578 prior-down starts. Six predate 2005. Background, not caused by the event.
- **[US 5y real](#t03)** rose from the first decade high in 60 sessions to the fifth subsequent Treasury close in 3/3 vs 1,660/3,431 starts. The 3 Dec high prevents another qualifying close through 15 Jan.

**Also covered** · [Brent](#t04) · [India](#t05) · [Singapore CPI](#t09) · [Korea CPI](#t12)

**Cutoff** · Wednesday 23 Dec 2026 closes in Asia and New York. The [mark checks](code/README.md) document the missing daily quotes. Each linked state table gives the split counts, all-date comparator and nearest earlier setups. Unfinished windows stay blank. [Digest](codex_research.json) · [Rules for later confirmation](confirm_candidates.md) · [Sources wanted](#sources-wanted)"""

# Keep access gaps together. Retain the observed Indian cut-off and the Mexican
# fixing qualification in their sections rather than burying them in the source list.
GAPS = {
    2: ('Historical pre-release snapshots of the exact nondefence ex-aircraft survey, intraday US 2y '
        'and finer TNX bars around 10:00 NY. ForexFactoryScraper covers core durables ex transport. '
        'Cash SPX is closed at 08:30.'),
}


def section(i):
    text=(WORK/f't{i:02}.md').read_text().strip()
    match=re.search(r'\*\*Sources wanted\.?\*\*\s*(?:— |include )?([^\n]*)',text)
    if match:
        text=text[:match.start()].rstrip()+'\n\n'+text[match.end():].lstrip()
        request=match.group(1)
        if i in (5,10):
            request,detail=request.split('. ',1)
            request+='.'
            text=text.rstrip().rstrip('.')+'. '+detail
        GAPS[i]=request[0].upper()+request[1:]
    return text.strip()


def assemble():
    verify()
    topics=range(1,13)
    items=[json.loads((WORK/f't{i:02}.json').read_text()) for i in topics]
    sections=[section(i) for i in topics]
    assert len({v['topic'] for v in items})==12
    assert all(s.startswith(f'## {i}. ') for i,s in enumerate(sections,1))
    assert set(GAPS)==set(topics)-{3}
    gaps='## Sources wanted\n\n'+'\n'.join(f'- **{i}.** {GAPS[i]}' for i in sorted(GAPS))
    linked=[f'<a id="t{i:02}"></a>\n\n{body}' for i,body in enumerate(sections,1)]
    report='\n\n'.join([LEAD,*linked,gaps])
    assert not re.search(r'(?m)[ \t]+$',report)
    (ROOT/'stands_out.md').write_text(report+'\n')
    (ROOT/'codex_research.json').write_text(json.dumps(items,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


if __name__=='__main__':
    assemble()
