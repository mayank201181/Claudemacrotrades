// Read public derived histories on stdin. Return only dates and derived diagnostics.
const fs=require('node:fs');
const {match}=require('../../../site/analogs-worker.js');
const {calculate}=require('../../../site/analogs-portfolio.js');
const {legs,edits}=JSON.parse(fs.readFileSync(0,'utf8'));
const result=match({legs,win:120,method:'vol'});
const dates=result.lines.map(l=>l.dates[result.width]);
const risk=edits.map(({sizes,mode})=>{
  const {weights,comparisons}=calculate(result,sizes,{mode});
  return {weights,comparisons};
});
process.stdout.write(JSON.stringify({dates,risk}));
