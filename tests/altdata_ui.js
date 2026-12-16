// node tests/altdata_ui.js — no network, no browser dependency.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const js = fs.readFileSync(path.join(__dirname, '../site/altdata.js'), 'utf8');
const now = new Date().toISOString();
const panel = (id, country, name) => ({
  id, country, name, kind: 'daily', as_of: now.slice(0, 10), max_lag: 2,
  unit: 'units', latest: {yoy7_adj: 0.1, yoy28_adj: 0.2, yoy91: 0.15}
});
const data = {
  built_at: now,
  series: [panel('kr_imp20', 'KOR', 'Imports <20>'), panel('pw_exp_deu', 'DEU', 'German exports'),
    panel('indeed_de', 'DE', 'Postings'), {...panel('stale', 'DE', 'Old'), as_of: '2000-01-01'}],
  alerts: ['! kr_imp20 | Imports | as of today | Korean observation', '! stale | x | x | stale alert']
};
const el = {
  innerHTML: '', selector: { focus() {} }, refresh: {}, cell: {},
  querySelector(tag) {
    if (tag === '#altCountry') return this.selector;
    if (tag === '#altRefresh') return this.refresh;
    if (tag === '#altStudy') return this.innerHTML.includes('id="altStudy"') ? this : null;
    if (tag === '#altCell') return this.cell;
    throw Error(tag);
  },
  querySelectorAll(tag) {
    if (tag === 'button[data-heat]') {
      this.btn = { dataset: {heat: 'safe text'} };
      return [this.btn];
    }
    return [];
  }
};
const ctx = {window: {}, fetch: async () => ({ok: true, json: async () => data})};
vm.runInNewContext(js, ctx);
const esc = (s) => String(s).replaceAll('<', '&lt;').replaceAll('>', '&gt;');
ctx.window.MacroDeskAlt.render(el, {esc, active: () => true});
setImmediate(() => {
  assert.match(el.innerHTML, /Korean observation/);
  assert.doesNotMatch(el.innerHTML, /stale alert|Imports <20>/);
  assert.match(el.innerHTML, /data-heat="Imports &lt;20&gt;/);
  assert.equal((el.innerHTML.match(/<h3 /g) || []).length, 2);
  el.btn.onclick();
  assert.equal(el.cell.textContent, 'safe text');
  el.selector.value = 'Germany';
  el.selector.onchange();
  assert.match(el.innerHTML, /3 of 4 series/);
  assert.match(el.innerHTML, /German exports/);
  assert.match(el.innerHTML, /Postings/);
  assert.doesNotMatch(el.innerHTML, /Korean observation|data-id="kr_imp20"/);
  assert.match(el.innerHTML, /STALE by/);
  el.selector.value = 'Korea';
  el.selector.onchange();
  assert.match(el.innerHTML, /1 of 4 series/);
  assert.match(el.innerHTML, /Korean observation/);
  console.log('Alt economy filter, heat details, escaping and alert freshness passed.');
});
