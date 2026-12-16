// Stream selected relative changes and derived moments directly back to the in-memory checker.
const path = require('node:path');
const {match} = require(path.resolve('site/analogs-worker.js'));
const {calculate,correlations} = require(path.resolve('site/analogs-portfolio.js'));
const {readFileSync}=require('node:fs');
const request=JSON.parse(readFileSync(0,'utf8'));
const results = [];
for(const run of request.runs){
  const result = match({...run,legs:request.legs});
  const descriptions=request.descriptions;
  const portfolios = request.sizes.map(settings=>{
    const {vol,weights,vols,shares,paths,band}=calculate(result,descriptions,settings);
    return {vol,weights,vols,shares,paths,band};
  });
  const converted=result.lines.map(line=>correlations(line,descriptions,true));
  results.push({result,converted,portfolios});
}
process.stdout.write(JSON.stringify(results,(_,d)=>ArrayBuffer.isView(d)?Array.from(d):d));
