// Synthetic, unitless bars. No network or user records.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { sleeveLimitFill } from '../supabase/functions/_shared/sleeve.ts';
import { markLinear, HOUR } from '../supabase/functions/_shared/marks.ts';

const read = path => readFileSync('supabase/functions/' + path, 'utf8');
const at = day => Date.parse(day + 'T12:00Z');
const bar = (day, n) => ({ts:at(day), o:n, h:n+1, l:n-1, c:n, live:true});

test('a resting limit cannot claim an earlier wick as a post-fill target', () => {
  for (const dir of [1, -1]) {
    const fillTs = at('2026-12-07');
    const entry = 1, stop = entry-dir, target = entry+dir;
    const t = {dir, entry, stop, target, oneR:1, fillTs, restingLimit:true};
    const b = {ts:fillTs, o:entry+dir/2, h:entry+2, l:entry-2, c:entry};
    const mark = (...bars) => markLinear(bars, [], t, fillTs+3*HOUR);
    assert.equal(mark(b).target_touched, null);
    assert.equal(mark(b).stop_touched, true);
    assert.equal(mark({...b,c:stop}).stop_closed_h, true);
    assert.equal(mark({...b,c:target}).target_touched, true);
    assert.equal(mark({...b,o:entry}).target_touched, true);
    assert.equal(mark(b,{...b,ts:fillTs+HOUR}).target_touched, true);
    assert.match(read('dash-mark/index.ts'), /restingLimit: .*filled_by/);
  }
});

test('the tenth session uses the proxy venue, excluding holidays on either leg', () => {
  function check(proxy, day) {
    const t = {proxy, direction:1, entry:1, ref:1, stop:0, opened:'2026-12-20'};
    const bars = [bar('2026-12-18',1), bar(day,1)];
    return sleeveLimitFill(t, bars, at(day)+2*HOUR);
  }
  assert.equal(check('^GSPC','2027-01-04').kind,'fill');
  assert.equal(check('^GSPC','2027-01-05').kind,'fill');
  assert.equal(check('^GSPC','2027-01-06').kind,'waiting');
  assert.equal(check('^GSPC','2026-12-25').kind,'waiting');
  assert.equal(check('^GSPC/^N225','2026-12-31').kind,'waiting');
  assert.equal(check('^GSPC/^N225','2027-01-06').kind,'fill');
  assert.equal(check('^N225','2027-01-01').kind,'waiting');
});

test('a backfilled edition sees only contemporaneous proposals with stable tie breaks', () => {
  // Replay the actual WHERE and ORDER BY clauses with portable fixed UTC text.
  const clause = read('dash-ingest/index.ts').match(/const recent = await sql`[^\u0060]*?from dash.feeds ([^\u0060]+)`/)[1]
    .replaceAll('(${d}::date - 10)', "'2026-11-22'")
    .replaceAll('${d}::date', "'2026-12-02'")
    .replaceAll('${sentAt}::timestamptz', "'2026-12-02T08:00Z'");
  const db = new DatabaseSync(':memory:');
  const result = db.prepare(`with sample(gmail_id,d,sent_at) as (values
    ('after','2026-12-02','2026-12-02T09:00Z'), ('future','2026-12-05','2026-12-01T01:00Z'),
    ('a','2026-12-01','2026-12-01T01:00Z'), ('b','2026-12-01','2026-12-01T01:00Z'),
    ('missing','2026-12-02',null)),
    feeds as (select *, 'takeaways' family, 'neon' source from sample)
    select gmail_id from feeds ${clause}`).all();
  assert.deepEqual(result.map(r=>r.gmail_id), ['b','a']);
  db.close();
});
