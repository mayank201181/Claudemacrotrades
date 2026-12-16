// Offline Trend detail checks, keeping all numerical data out of the result.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
const [tree,ref] = process.argv.slice(2);
function render(rev, edition) {
  const source=execFileSync('git',['-C',tree,'show',rev+':site/trend.js'],{encoding:'utf8'});
  const ctx={window:{}};
  vm.createContext(ctx);
  vm.runInContext(source.replace('MacroDeskTrend = { render };','MacroDeskTrend = { render, deskDetails };'),ctx);
  const doc=JSON.parse(fs.readFileSync(path.join(process.env.C06_CACHE,edition,'trend/ta_summary.json'),'utf8'));
  const counts={peerDates:0,peerBuilds:0,baseUsdReversed:0,quoteUsdReversed:0,quoteUsd:0,
                cot:0,reportLabel:0,oldCalendarLabel:0,nikkeiReportLabel:false};
  for(const row of doc.rows) {
    if(!row.laggard && !row.cftc) continue;
    const html = ctx.window.MacroDeskTrend.deskDetails(row,doc,String);
    if(row.laggard) {
      const stamp=new Date(row.laggard.as_of).toLocaleString('en-GB',{day:'numeric',month:'short',
        hour:'2-digit',minute:'2-digit',timeZone:'Asia/Singapore'})+' SGT';
      counts.peerDates+=Number(html.includes(row.laggard.last_bar_date));
      counts.peerBuilds+=Number(html.includes('Laggards scan '+stamp));
      const reversed = html.includes('sign reversed from USD strength');
      if(row.asset.endsWith('USD')) {
        counts.quoteUsd++;
        counts.quoteUsdReversed+=Number(reversed);
      } else counts.baseUsdReversed+=Number(reversed);
    }
    if(row.cftc) {
      const report=html.includes('156 weekly reports');
      counts.cot++;
      counts.reportLabel+=Number(report);
      counts.oldCalendarLabel+=Number(html.includes('(3y)'));
      if(row.cftc.contract==='NKY') counts.nikkeiReportLabel=report;
    }
  }
  return counts;
}
const output={};
for (const [name,edition] of [['primary',''],['second','audit-follow']]) {
  const before=render('6ca027b',edition), after=render(ref,edition);
  assert.equal(before.peerDates,after.peerBuilds);
  assert.equal(before.cot,after.reportLabel);
  assert.equal(after.baseUsdReversed,0);
  assert.equal(after.quoteUsdReversed,after.quoteUsd);
  assert.ok(after.nikkeiReportLabel);
  output[name]={before,after};
}
console.log(JSON.stringify({ref,...output},null,2));
