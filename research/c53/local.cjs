// Local replay for bench.cjs. Nothing is forwarded. The literal configuration
// file is never served. All session, history and RPC objects below are invented.
const H = require('node:http2'), fs = require('node:fs'), path = require('node:path');
const {gzipSync} = require('node:zlib'), {execFileSync} = require('node:child_process');
const day = '2026-12-24', stamp = day + 'T04:00:00Z';
const many = (n,f) => Array.from({length:n},(_,i)=>f(i));
const toy = i => 'Sample block ' + (i + 1);
function answer(fn,a) {
  const family = a.p_family, source = family === 'takeaways' ? 'antigravity_opus_writer' : 'opus';
  const entry = {family,source,d:day,subject:toy(0),gmail_id:'fiction',sent_at:stamp,
    sections:many(12,i=>({title:i ? toy(i) : 'Top line',html:'<p>Fictional blue square '+i+'</p>'}))};
  switch (fn) {
    case 'dash_index': return {digests:[{d:day,model:'fable',built:stamp}],book:{}};
    case 'dash_feed_index': return [{d:day,sources:[source],n:1}];
    case 'dash_feed': return [entry];
    case 'dash_grok_live': return [{...entry,source:'grokbot'}];
    case 'dash_digest': return {...entry,model:a.p_model};
    case 'dash_debates': return {d:day,built_at:stamp,themes:[{k:'cube',name:toy(0),
      q:'Which shape?',sides:[{t:'Circle',why:[]},{t:'Square',why:[]}],voices:[]}]};
    case 'dash_edition_compare': return [{d:day,built_at:stamp}];
    case 'dash_research': return {runs:[{id:'toy',title:toy(0),items:[toy(1)],d:day}],scans:[]};
    case 'dash_voices': return {scope:'all',leaders:[],coverage:{}};
    case 'dash_questions': return {questions:[]};
    case 'dash_review': return {rules:[],lessons:[]};
    case 'dash_positioning': return {asof:stamp,rows:[{id:'toy',name:toy(0),group:'FX',kind:'spec',d:day}]};
    case 'dash_trend': return {run:{run_date:day,as_of:{},fetch_errors:{}},states:[],events:[],barriers:[]};
    case 'dash_trades': return {trades:[],tested:[],book:{}};
    case 'history': return {version:1,asof:day,series:many(64,i=>({id:'TOY'+i,asset_class:'FX',
      name:toy(i),type:'fx',region:'Sample',unit:'ratio',source:'Sample',status:'ok',
      rows:1,first:day,last:day,sha256:'0'.repeat(64)}))};
    default: return [];
  }
}
const cfg = "window.DASH_CONFIG={supabaseUrl:location.origin,supabaseKey:'fiction'};" +
  "const createLocal=supabase.createClient;window.supabase={createClient(...args){" +
  "const c=createLocal(...args);c.auth.getSession=async()=>({data:{session:{" +
  "user:{id:'toy',email:'toy@example.invalid'},access_token:'fiction'}}});return c}};";
const fonts = ['Inter','JetBrains Mono'];
const css = fonts.map((f,i)=>"@font-face{font-family:'"+f+"';font-weight:100 900;font-display:swap;src:url(/"+i+".woff2)}").join('');
const types = {css:'text/css',js:'text/javascript',mjs:'text/javascript',svg:'image/svg+xml',
  json:'application/json',html:'text/html',woff2:'font/woff2',png:'image/png'};
exports.serve = async (root, cache) => {
  const tls=execFileSync('openssl',['req','-x509','-newkey','rsa:2048','-nodes','-subj','/CN=localhost',
    '-days','1','-keyout','-','-out','-'],{stdio:['ignore','pipe','ignore']}).toString();
  const server=H.createSecureServer({key:tls,cert:tls});
  const {createHash,createPublicKey}=require('node:crypto');
  const pin=createHash('sha256').update(createPublicKey(tls).export({format:'der',type:'spki'})).digest('base64');
  const stored = new Map(), missing = new Set(), sockets=new Set();
  let closedBytes=0,requests=0,bodyBytes=0;
  server.on('secureConnection',socket=>{
    sockets.add(socket);
    socket.once('close',()=>{closedBytes+=socket.bytesWritten;sockets.delete(socket)});
  });
  const counters=()=>({requests,bodyBytes,wire:closedBytes+[...sockets].reduce((a,s)=>a+s.bytesWritten,0)});
  function asset(p) {
    if (p==='/config.js') return cfg;
    if (p==='/fonts.css') return css;
    if (p==='/supabase.min.js' || /^\/[01]\.woff2$/.test(p)) return fs.readFileSync(cache+p);
    const base=p.startsWith('/snap/')?path.join(cache,'data'):path.join(root,'site');
    const file=path.resolve(base,'.'+p.replace(/^\/snap\//,'/'));
    if(!file.startsWith(base+'/') || !fs.existsSync(file) || !fs.statSync(file).isFile()) return null;
    const buf=fs.readFileSync(file);
    if(!/\.(js|html|mjs)$/.test(file)) return buf;
    return buf.toString()
      .replaceAll('https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/', '/snap/')
      .replace(/https:\/\/cdn\.jsdelivr\.net\/[^"]+supabase\.min\.js/g, '/supabase.min.js')
      .replace(/<link rel="preconnect"[^>]+>/, '')
      .replace(/https:\/\/fonts\.googleapis\.com\/css2[^"]+/, '/fonts.css');
  }
  server.on('stream',(s,h)=>{
    requests++;s.on('error',()=>{});
    const p=decodeURIComponent(h[':path'].split('?')[0]).replace(/^\/$/,'/index.html');
    let body='';
    s.on('data',d=>body+=d);
    s.on('end',()=>{
      if(s.destroyed || s.closed) return;
      const rpc=p.startsWith('/rest/v1/rpc/')||p==='/api/history/read';
      let entry=stored.get(p);
      if (!entry) {
        const source=rpc ? JSON.stringify(answer(p.startsWith('/api/')?'history':p.split('/').pop(),
          JSON.parse(body||'{}'))) : asset(p);
        if(source===null){
          missing.add(p);s.respond({':status':404});s.end();return;
        }
        const plain=Buffer.from(source), zip=!/\.(woff2|png)$/.test(p);
        entry={raw:plain.length,zip,bytes:zip?gzipSync(plain,{level:6}):plain};
        if(!rpc) stored.set(p,entry);
      }
      const headers={'content-type':rpc?types.json:types[p.split('.').pop()]||'text/plain',
        'cache-control':rpc?'no-store':p.startsWith('/snap/')?'public,max-age=300':'public,max-age=3600',
        'content-security-policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; worker-src 'self' blob:"};
      if(!rpc) headers.etag='"local-'+entry.raw+'"';
      if(headers.etag && h['if-none-match']===headers.etag){
        s.respond({...headers,':status':304});s.end();return;
      }
      if(entry.zip) headers['content-encoding']='gzip';
      headers['content-length']=entry.bytes.length;
      bodyBytes+=entry.bytes.length;s.respond(headers);s.end(entry.bytes);
    });
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  return {server,missing,counters,pin,origin:'https://127.0.0.1:'+server.address().port};
};
