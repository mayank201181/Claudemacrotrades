// Official Treasury annual CSVs. Supply a directory of YYYY.csv files, oldest or newest first.
const fs = require('node:fs');
const path = require('node:path');
const seed = 20261217, year = Math.floor(seed/10000);
function closes(label='10 Yr') {
  const points = [];
  for (const y of [year-1,year]) {
    const text = fs.readFileSync(path.join(process.env.C07_TREASURY_DIR, y+'.csv'),'utf8');
    const [header,...rows] = text.replaceAll('"','').trim().split(/\r?\n/);
    const i = header.split(',').indexOf(label);
    if (i<1) throw Error('Treasury column unavailable');
    for (const row of rows) {
      const cells=row.split(','), [m,d,yr]=cells[0].split('/');
      const iso=[yr,m.padStart(2,'0'),d.padStart(2,'0')].join('-');
      if (cells[i] && Number.isFinite(+cells[i]) && +iso.replaceAll('-','') < seed)
        points.push([iso, Math.round(Number(cells[i])*100)]);
    }
  }
  return points.sort(([a],[b])=>a.localeCompare(b));
}
module.exports={year,closes};
