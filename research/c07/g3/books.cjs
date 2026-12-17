// Offline cross-check of each rank link against the original daily books.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {createHash}=require('node:crypto');
const {dailyEpisodes,episodeGroups}=require('../../../site/analogs.js');
const read=name=>fs.readFileSync(path.join(process.argv[2],name+'.json'));
const {cutoff,universe}=JSON.parse(read('index'));
const horizons=[20,60,120,250];
let books=0,links=0,withheld=0;
for (const {symbol,projected,rev,last} of universe) {
  if (!rev) continue;
  const body=read('assets/'+symbol);
  assert.equal(createHash('sha256').update(body).digest('hex'),rev);
  const doc=JSON.parse(body);
  assert.equal(doc.cutoff,cutoff);
  const b=doc.data;
  const {start,count,gaps,breaks}=b.dates;
  const times=[Date.parse(start)];
  let j=0;
  for (const digit of Buffer.from(gaps,'base64').toString('hex').slice(0,count-1)) {
    times.push(times.at(-1)+86400000*(digit==='f'?breaks[j++]:parseInt(digit,16)));
  }
  assert.equal(times.length,count);
  if (projected && !Object.values(Object.values(b.groups)[0])[0][60].selected_dates) {
    assert.deepEqual(dailyEpisodes(b,true,60,60),[]);
    withheld++;
    continue;
  }
  if (!projected) assert.equal(times.at(-1),Date.parse(last));
  books++;
  for (const h of horizons) for (const m of new Set([60,Math.max(h,60)])) {
    const {rows,n}=episodeGroups(dailyEpisodes(b,projected,h,m));
    const seen=new Set();
    const refs=Object.values(b.groups).flatMap(w=>Object.values(w).flatMap(method=>method[m]?.refs||[]));
    assert.equal(n,refs.length);
    assert.equal(new Set(rows.map(r=>r.end)).size,rows.length);
    for (const r of rows) {
      assert.equal(r.methods.size,new Set(r.links.map(l=>l.method)).size);
      for (const {win,width,method,rank,through,overlap} of r.links) {
        assert.equal(win==='turn'?+b.turn:+win,width);
        const choice=b.groups[width][method][m], [index,,tail]=choice.refs[rank-1];
        const dates=projected?choice.selected_dates[rank-1].map(t=>Date.parse(t)):null;
        assert.equal(r.end,dates?dates[0]:times[index]);
        assert.equal(through,dates?dates[horizons.indexOf(h)+1]:times[index+Math.min(h,tail)]);
        const intersects=rows.some(q=>q!==r && q.links.some(l=>Math.max(q.end,r.end)<Math.min(l.through,through)));
        assert.equal(!!overlap,intersects);
        seen.add([width,method,rank].join('/'));
      }
    }
    assert.equal(seen.size,n);
    links+=n;
  }
}
console.log(cutoff,{books,links,withheld});
