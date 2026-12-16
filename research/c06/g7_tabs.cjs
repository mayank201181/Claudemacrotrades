// node --test research/c06/g7_tabs.cjs
const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const {JSDOM} = require('../../tests/node_modules/jsdom');

function setup(iso='2026-12-16T20:31Z') {
  const {window:w} = new JSDOM('<main></main>', {runScripts:'outside-only'});
  w.Date.now = () => Date.parse(iso);
  w.eval(fs.readFileSync('site/cftc.js','utf8'));
  w.eval(fs.readFileSync('site/positioning.js','utf8'));
  return w;
}

test('15:30 New York and holiday moves, stale clock starts with the first missed release', () => {
  const status = setup().MacroDeskCftc.freshness;
  assert.equal(status('2026-12-08').state, 'late');
  assert.equal(status('2026-12-08', new Date('2026-12-20T12:00Z')).state, 'stale');
  assert.equal(status('2026-12-08', new Date('2026-12-23T21:00Z')).days, 7);
  assert.equal(status('2027-03-15', new Date('2027-03-17T19:30Z')).exp, '2027-03-15');
  assert.equal(status('2027-06-14', new Date('2027-06-18T21:00Z')).state, 'ok');
  assert.equal(status('2027-06-14', new Date('2027-06-21T19:30Z')).state, 'late');
  assert.equal(status('2027-11-08', new Date('2027-11-12T21:00Z')).state, 'ok');
  assert.equal(status('2027-12-27', new Date('2027-12-31T21:00Z')).state, 'ok');
  assert.equal(status('2026-12-99').state, 'unverified');
});
