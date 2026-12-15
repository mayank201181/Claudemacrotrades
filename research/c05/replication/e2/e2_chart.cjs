'use strict';
// In-memory differential on the browser's unmodified dailyFlips function.
const fs=require("node:fs"), vm=require("node:vm");
const readline=require("node:readline");
const code=fs.readFileSync(process.argv[2],"utf8");
const marker=code.indexOf('  let loadLibrary;');
if(marker<0)throw Error("chart threshold helper moved");
const realm=Object.create(null);
vm.runInNewContext(code.slice(0,marker)+'\nglobalThis.__probe = dailyFlips;})();',realm);
const lines=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
lines.on("line",text=>{
  const {bars,unit} = JSON.parse(text);
  const {groups, notes} = realm.__probe(bars,unit);
  process.stdout.write(JSON.stringify({groups, notes})+"\n");
});
