const {test}=require('node:test');
const assert=require('node:assert/strict');
const {dailyEpisodes,episodeGroups}=require('../../../site/analogs.js');
const {episodes,match}=require('../../../site/analogs-worker.js');

test('one date across methods, different tails, exact-touch intervals, all pairs and adjacent pairs',()=>{
  const searches=[
    {win:'20',method:'vol',refs:[[100,200],[200,240]]},
    {win:'60',method:'vol',refs:[[100,120],[140,220]]},
    {win:'120',method:'shape',refs:[[100,170],[230,300]]}
  ];
  const original=structuredClone(searches);
  const {rows,n,adjacent,overlaps}=episodeGroups(searches);
  assert.deepEqual(searches,original);
  assert.deepEqual([n,rows.length,adjacent,overlaps],[6,4,3,3]);
  assert.deepEqual([rows[0].end,rows[0].links.length,rows[0].methods.size],[100,3,2]);
  assert.ok(!rows[0].links[1].overlap && rows[0].links[2].overlap);
  assert.ok(!rows[0].others.has(200));
  searches[0].refs[0][1]++;
  assert.equal(episodeGroups(searches).overlaps,4);
});

test('projected credit groups use original dates and withhold unknown clocks',()=>{
  const choice={refs:[[0,null,60]]};
  const book={dates:{start:'2000-01-03',gaps:'',count:1},groups:{20:{dtw:{60:choice}}}};
  assert.deepEqual(dailyEpisodes(book,true,60,60),[]);
  choice.selected_dates=[['2000-01-04','2000-02-01','2000-03-29','2000-03-29','2000-03-29']];
  const [g]=dailyEpisodes(book,true,120,60);
  assert.deepEqual(g.refs,[[Date.parse('2000-01-04'),Date.parse('2000-03-29')]]);
});

test('all joint search links preserve rank, common dates, horizon and correlation penalty',()=>{
  const legs=['A','B'].map((symbol,k)=>{
    const dates=Array.from({length:850},(_,i)=>(i+1)*86400000).filter(t=>!k || t/86400000%7!==0);
    return {symbol,unit:'%',dates,values:dates.map(t=>100+Math.sin(t/86400000*.1*(k+1)+20261217))};
  });
  const request={legs,minimum:120,horizon:120,penalty:2};
  const groups=episodes(request);
  assert.ok(groups.length>=16);
  for(const g of groups) {
    const {lines,width}=match({...request,win:g.win,method:g.method});
    assert.deepEqual(g.refs,lines.slice(1).map(l=>[l.dates[width],l.dates[width+120]]));
  }
  assert.equal(new Set(groups.map(v=>[v.width,v.method].join('/'))).size,groups.length);
});
