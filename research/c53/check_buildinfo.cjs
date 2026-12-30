'use strict';
const path = require('node:path');
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const local = require('node:module').createRequire(path.resolve('test.cjs'));
const packages = ['tldts', 'tldts-core', 'tough-cookie', 'jsdom'];
const versions = {};
for (const p of packages) {
  assert(local.resolve(p).startsWith(path.resolve('node_modules',p)+path.sep));
  versions[p] = JSON.parse(fs.readFileSync(path.resolve('node_modules',p,'package.json'))).version;
}
const cache = new Map();
function es6(specifier,ref) {
  const filename = specifier.startsWith('.') ? path.resolve(path.dirname(ref.identifier),specifier + '.js') :
     path.resolve('node_modules',specifier,'dist/es6/index.js');
  if (!cache.has(filename)) {
    assert(filename.startsWith(path.resolve('node_modules/tldts')));
    cache.set(filename,new vm.SourceTextModule(fs.readFileSync(filename,'utf8'), {identifier:filename}));
  }
  return cache.get(filename);
}
async function exercise() {
  const cjs = local('tldts');
  const root = es6('tldts');
  await root.link(es6);
  await root.evaluate();
  const esm = root.namespace;
  assert.deepEqual(Object.keys(esm).sort(),Object.keys(cjs).sort());
  const parsed = [];
  for (const item of ['https://toy.example.co.uk/abc','http://guest.example.com/','https://sample.test','127.0.0.1']) {
    const a = cjs.parse(item), b = esm.parse(item);
    assert.deepEqual(a,b);
    parsed.push([a.hostname,a.domain,a.isIp]);
  }
  assert.equal(parsed[0][1],'example.co.uk');
  assert.equal(parsed[1][1],'example.com');
  assert.equal(parsed[3][2],true);
  const core = local('tldts-core'), coreMod = es6('tldts-core');
  assert.deepEqual(core.getEmptyResult(),coreMod.namespace.getEmptyResult());
  const jar = new (local('tough-cookie').CookieJar)();
  jar.setCookieSync('test_cookie=one; Domain=example.co.uk; Path=/','https://toy.example.co.uk');
  assert.equal(jar.getCookieStringSync('https://other.example.co.uk'),'test_cookie=one');
  assert.equal(jar.getCookieStringSync('https://example.com'),'');
  assert.throws(()=>jar.setCookieSync('bad_cookie=bad; Domain=co.uk; Path=/','https://toy.example.co.uk'));
  const dom = new (local('jsdom').JSDOM)('<h1>Fixture</h1>',{url:'https://toy.example.co.uk/'});
  dom.window.document.cookie='fixture=demo; Path=/';
  assert.equal(dom.window.document.cookie,'fixture=demo');
  dom.window.close();
  console.log(JSON.stringify({versions,es6Modules:cache.size,parsed,cookieChecks:4}));
}
exercise().catch(error=>{ console.error(error); process.exitCode=1; });
