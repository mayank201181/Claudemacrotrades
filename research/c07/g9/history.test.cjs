const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('../../../tests/node_modules/jsdom');
const seed = 20261217;
const date = i => new Date(Date.UTC(Math.floor(seed/10000),11,i)).toISOString().slice(0,10);
function setup(t) {
  const {window:w} = new JSDOM('<main></main>',{runScripts:'outside-only',url:'https://example.invalid/'});
  t.after(()=>w.close());
  Object.assign(w,{TextEncoder,Blob,matchMedia:()=>({matches:true})});
  w.Date.now=()=>Date.parse(date(17));
  for (const f of ['history','history-export','history-curves']) w.eval(fs.readFileSync('site/'+f+'.js','utf8'));
  return w;
}
function fixture(pairs) {
  const d = pairs.map(p=>p[0]), c = pairs.map(p=>p[1]), blank = d.map(()=>null);
  const meta = {id:'UNIT',name:'Generated',asset_class:'Rates',aliases:'UNIT',region:'Test',source:'Fixture',
    first:d[0],last:d.at(-1),rows:d.length,unit:'bp',bar_type:'close',status:'ok',sha256:'a'.repeat(64),stale:0,next:[]};
  return {meta,data:{id:meta.id,d,c,o:blank,h:blank,l:blank,rolls:[]},lookup:new Map(d.map((stamp,i)=>[stamp,i]))};
}
test('same observed endpoint, all ties, signed values, quarantines, and future perturbations',t=>{
  const {closeRanks}=setup(t).MacroDeskHistory;
  const {data,meta}=fixture([0,1,2,3,4,5].map(i=>[date(i),[-5,-7,1,-5,2,3][i]]));
  meta.quarantine=[{date:date(1),action:'quarantine'}];
  const {full,cut}=closeRanks(data,meta,date(3));
  assert.equal(full.n,5);
  assert.equal(full.pct,40);
  assert.equal(cut.pct,200/3);
  assert.equal(cut.n,3);
  assert.equal(cut.to,date(3));
  assert.equal(cut.from,date(0));
  data.c[5]=-10;
  const revised=closeRanks(data,meta,date(3));
  assert.equal(revised.full.pct,60);
  assert.deepEqual(revised.cut,cut);
  assert.equal(closeRanks(data,meta,date(1)),null);
  data.d[4]=data.d[3];
  assert.equal(closeRanks(data,meta,date(3)),null);
});
test('a premature close cannot be the target or enter a full rank in a table, spread or export',async t=>{
  const w=setup(t), {closeRanks,rankNotes}=w.MacroDeskHistory, exp=w.MacroDeskHistoryExport;
  const {data,meta}=fixture([[date(15),7],[date(16),2],[date(17),6],[date(18),-4]]);
  assert.equal(closeRanks(data,meta,date(16)).full.n,3);
  assert.equal(closeRanks(data,meta,date(18)),null);
  for (const m of [{...meta,expected:date(16)},{...meta,checkInputs:[{expected:date(17)},{expected:date(16)}]}]) {
    assert.equal(closeRanks(data,m,date(17)),null);
    const notes=rankNotes(data,m,date(16));
    const item={meta:m,data,from:date(15),to:date(16),rankNotes:notes};
    for (const f of [exp.csvFile(item),exp.workbook([item])])
      assert.ok((await f.text()).includes('full current history · 50.0% · n=2 · '+date(15)+' to '+date(16)));
  }
});
test('range and both export formats carry the actual date, pre-range prefix and revision warning',async t=>{
  const w=setup(t), el=w.document.querySelector('main');
  const $=s=>el.querySelector(s);
  const {data,meta}=fixture([1,2,3,5,6].map((d,i)=>[date(d),[8,2,4,9,6][i]]));
  w.fetch=async url=>({ok:true,json:async()=>url.includes('?')?data:{series:[meta],asof:meta.last,version:1}});
  const exp=w.MacroDeskHistoryExport, files=[];
  exp.xlsx=items=>files.push(exp.workbook(items));
  exp.csv=item=>files.push(exp.csvFile(item));
  const tick=()=>new Promise(setImmediate);
  await w.MacroDeskHistory.render(el,{esc:String,active:()=>true,session:async()=>({user:{id:'fixture'},access_token:'test'})});
  $('[data-add]').click();
  $('[data-table]').click(); await tick();
  for (const [sel,d] of [['from',2],['to',4]]) {
    const field=$('[data-'+sel+']');
    field.value=date(d);
    field.dispatchEvent(new w.Event('change',{bubbles:true}));
  }
  const note=$('.hist-ranks').textContent;
  assert.match(note,/Truncated current history 66.7% vs full 40.0%/);
  assert.ok(note.includes(date(3)) && note.includes(date(4)));
  for (const id of ['csv','xlsx','workbook']) { $('[data-'+id+']').click(); await tick(); }
  assert.equal(files.length,3);
  for (const [i,f] of files.entries()) {
    if (process.env.C07_EXPORT_DIR) fs.writeFileSync(
      require('node:path').join(process.env.C07_EXPORT_DIR,['single.csv','single.xlsx','basket.xlsx'][i]),
      Buffer.from(await f.arrayBuffer()));
    const text=await f.text();
    assert.ok(text.includes(date(3)+' · full current history · 40.0% · n=5 · '+date(1)+' to '+date(6)));
    assert.ok(text.includes(date(3)+' · truncated current history · 66.7% · n=3 · '+date(1)+' to '+date(3)));
    assert.equal(text.split('No archived vintage.').length-1,i?2:1); // individual and aligned XLSX sheets
    assert.doesNotMatch(text,/NaN|undefined/);
  }
});
test('rank metadata preserves the CSV and workbook offsets with and without quarantines',async t=>{
  const w=setup(t), exp=w.MacroDeskHistoryExport;
  const item=fixture([[date(14),4],[date(15),5],[date(16),6]]);
  for (const n of [0,1]) {
    item.meta.quarantine=n?[{date:date(15),source:'Fixture',reason:'hold',action:'quarantine'}]:[];
    const ranked={...item,rankNotes:w.MacroDeskHistory.rankNotes(item.data,item.meta,date(16))};
    const lines=async x=>(await exp.csvFile(x).text()).trimEnd().split('\r\n');
    const original=await lines(item), updated=await lines(ranked);
    assert.match(updated[11],/As of.* \| Full percentile · .* \| End percentile · /);
    assert.equal(updated[11].split('","')[1].split(' | ')[0],original[11].split('","')[1]);
    assert.deepEqual(updated.slice(0,11),original.slice(0,11));
    assert.deepEqual(updated.slice(12),original.slice(12));
    assert.match(updated[12+n],/^"Date"/);
    const xml=await exp.workbook([ranked]).text();
    assert.equal(xml.split('<c r="A'+(13+n)+'" t="inlineStr" s="2"><is><t>Date</t>').length-1,2);
    assert.equal(xml.split('\nFull percentile · ').length-1,2);
    assert.equal(xml.split('\nEnd percentile · ').length-1,2);
  }
});
test('curve workbook uses complete tenor samples, no substitution when selected quote missing',t=>{
  const w=setup(t);
  const leg=fixture([1,2,3,4].map(d=>[date(d),d]));
  const short=fixture([1,2].map(d=>[date(d),d]));
  const [a,b]=w.MacroDeskCurves.workbookItems([leg,short],[{day:date(3)},{day:date(1)}]);
  assert.equal(a.data.d.length,2);
  assert.match(a.rankNotes[0],/75.0% · n=4/);
  assert.match(a.rankNotes[1],/100.0% · n=3/);
  assert.equal(b.rankNotes[0],'Unavailable');
});
test('real two-year Treasury sample, 4 tenors × 3 historical endpoints',
  {skip:!process.env.C07_TREASURY_DIR},t=>{
  const api=setup(t).MacroDeskHistory;
  for (const tenor of ['2 Yr','5 Yr','10 Yr','30 Yr']) {
    const points=require('./treasury.cjs').closes(tenor);
    const {meta,data}=fixture(points);
    for (const [d,x] of [-126,-63,-21].map(j=>points.at(j))) {
      const r=api.closeRanks(data,meta,d);
      for (const [sample,p] of [[points,r.full],[points.filter(([day])=>day<=d),r.cut]]) {
        assert.equal(p.n,sample.length);
        assert.equal(p.pct,100*sample.filter(([,v])=>v<=x).length/sample.length);
        assert.equal(p.to,sample.at(-1)[0]);
      }
    }
  }
});
