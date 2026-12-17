// Read public derived histories on stdin. Return only dates and derived diagnostics.
const fs=require('node:fs');
const {match,episodes}=require('../../../site/analogs-worker.js');
const {dailyEpisodes,episodeGroups}=require('../../../site/analogs.js');
const {calculate}=require('../../../site/analogs-portfolio.js');
const {legs,edits,basket}=JSON.parse(fs.readFileSync(0,'utf8'));
const result=match({legs,win:120,method:'vol'});
const dates=result.lines.map(l=>l.dates[result.width]);
const risk=edits.map(({sizes,mode})=>{
  const {weights,comparisons}=calculate(result,sizes,{mode});
  return {weights,comparisons};
});
function coverage(searches) {
  const {n,rows,overlaps,adjacent}=episodeGroups(searches);
  return {n,counts:rows.map(r=>[r.end,r.links.length,r.methods.size]),overlaps,adjacent};
}
const daily=[20,60,120,250].flatMap(h=>[...new Set([60,Math.max(h,60)])].map(m=>
  ({h,m,...coverage(dailyEpisodes(basket,false,h,m))})));
const groups=episodes({legs,minimum:60,horizon:60,penalty:.5});
const multi={refs:groups.flatMap(g=>g.refs),...coverage(groups)};
process.stdout.write(JSON.stringify({dates,risk,daily,multi}));
