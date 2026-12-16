// One browser evaluation; no state changes. Vertical scrolling is allowed for "in width".
// A row with its own day differs from a tab with a shared cutoff in the heading.
module.exports = function observe(tab) {
  const doc=document.documentElement, nav=document.querySelector('#mainTabs');
  const btn=nav.querySelector('.active');
  if(btn.dataset.tab!==tab) throw new Error('Wrong view after navigation');
  const view=document.querySelector('main > section:not([hidden])');
  const area=document.querySelector('dialog[open]') || view.querySelector('#scoresBody') || view;
  const shown=n=>n.checkVisibility({visibilityProperty:true,opacityProperty:true})
    && n.getClientRects().length && n.getBoundingClientRect().width>0;
  const list=selector=>[...area.querySelectorAll(selector)].filter(shown);
  const boxes=list('*').filter(n=>n.clientWidth>0 && n.scrollWidth>n.clientWidth+1);
  const scrollers=boxes.filter(n=>/auto|scroll/.test(getComputedStyle(n).overflowX));
  // The mobile Technicals layout deliberately parks duplicate column headers far off the left edge.
  const clips=boxes.filter(n=>n.getBoundingClientRect().right>0 && /hidden|clip/.test(getComputedStyle(n).overflowX));
  const text=area.innerText;
  const day=/\b(?:\d{4}-\d\d-\d\d|\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec))/i;
  // Text screening only. Exclude "0 stale" and title attributes. Prose can still match.
  const lag=/\b(?:stale by|overdue|[1-9]\d* (?:days? |sessions? )?behind|kept\b|older snapshot|late by|job not run|source stale|[1-9]\d* delayed|stale IV|freshness unverified|stale ·|out of date|outdated)\b/i;
  const unavailable=/unavailable|could not|cannot load|retry|not available|not published|failed to|unreachable|refresh failed|load error/i;
  const xVisible=(parent,rect)=>{
    let left=0,right=doc.clientWidth;
    for(let n=parent;n && n!==doc;n=n.parentElement) {
      if(!/auto|scroll|clip|hidden/.test(getComputedStyle(n).overflowX)) continue;
      const box=n.getBoundingClientRect();
      left=Math.max(left,box.left);
      right=Math.min(right,box.right);
    }
    return rect.left>=left-0.5 && rect.right<=right+0.5 && rect.width>0;
  };
  // Measure the actual string with a DOM Range. Bounding a wide table cell alone can give a false pass.
  function find(root,re){
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
    let seen=0;
    for(let n=walker.nextNode();n;n=walker.nextNode()){
      const m=re.exec(n.data);
      if(!m || !shown(n.parentElement) || /^(OPTION|STYLE|SCRIPT)$/.test(n.parentElement.tagName)) continue;
      const r=document.createRange();
      r.setStart(n,m.index);r.setEnd(n,m.index+m[0].length);
      if(!r.getClientRects().length)continue;
      if(xVisible(n.parentElement,r.getBoundingClientRect())) return 2;
      seen=1;
    }
    return seen;
  }
  const loc=n=>['none','scroll','in width'][n];
  const rowSelectors={
    trades:'tr.click',positioning:'tr[data-series]',cftc:'tr.click',history:'.hist-row,.hist-view tbody tr',
    trend:'table.tl-grid tbody tr',countries:'.cty-row',
    analogs:'.ag-entry',hybrid:'tr[data-evrow], .hy-list .hy-row > summary',
    vol:'tr[data-symbol]',technicals:'tr[data-row]',drivers:'tr[data-k]',
    altdata:'tr.click',asiaflows:'tr.click',seasonality:'#ssBody tbody tr:has(.ss-id)',
    questions:'tr[data-id]',voices:'tr[data-voice]'
  };
  const rows=rowSelectors[tab]?list(rowSelectors[tab]):[];
  const dates=rows.map(x=>find(x,day));
  const selected=list('#dateSel,#feedDate,#tradeDate').some(n=>day.test(n.selectedOptions[0]?.textContent || '')
    && xVisible(n,n.getBoundingClientRect()));
  const countries=list('.cty-row:not(.cty-txt)').filter(n=>
    /^[-+−]?[\d,.]+$/.test(n.querySelector('.v')?.firstChild?.textContent.trim()||''));
  const without=countries.filter(n=>!n.querySelector('.pctbar') &&
    !/[+−▼▲■-]?\d/.test((n.querySelector('.chg')?.innerText||'').replace(/\d+\s*[my]\b/gi,'')));
  // Test only explicit pairs. A dash or a date printed under an empty field is not a numerical comparator.
  const peers=countries.map(n=>!without.includes(n));
  const number=cell=>/^\s*[+-−]?[\d.]/.test(cell?.innerText||'');
  if(tab==='cftc')for(const n of rows){
    if(number(n.cells[1]))peers.push([2,4,5,6,7].some(k=>number(n.cells[k])));
    if(number(n.cells[9]))peers.push([10,11].some(k=>number(n.cells[k])));
  }
  if(tab==='asiaflows')for(const n of rows){
    for(const k of [4,6])if(number(n.cells[k]))peers.push(number(n.cells[k+1]));
  }
  if(tab==='vol')for(const table of list('.vd-wrap table')){
    const cols=[...table.querySelectorAll('thead button[data-sort]')].map(b=>b.dataset.sort);
    for(const [i,key] of cols.entries()){
      const j=cols.indexOf(key+'_p');
      if(j<0)continue;
      for(const n of table.querySelectorAll('tbody tr[data-symbol]')){
        if(number(n.cells[i]))peers.push(number(n.cells[j]));
      }
    }
  }
  const marker=find(btn,/⚠/);
  const missing=unavailable.test(text);
  const flowNotes=tab==='asiaflows'?rows.map(n=>n.nextElementSibling?.innerText || ''):[];
  const ranked=key=>tab==='asiaflows'?rows.filter(n=>{
    const s=n.cells[key]?.innerText || '';
    return /(?:pct|percentile)\s*\d|\d\s*(?:pct|percentile)/i.test(s);
  }).length:0;
  return {
    width:doc.clientWidth, overflow_px:doc.scrollWidth-doc.clientWidth,
    scroll_boxes:scrollers.length, clipped_boxes:clips.length,
    table_rows:list('tbody tr').length,
    selected_rows:rows.length, dated_rows:dates.filter(Boolean).length,
    dated_in_width:dates.filter(x=>x===2).length,
    body_date:selected?'selected day':loc(find(area,day)),
    lag_text:loc(find(area,lag)), tab_alert:loc(marker),
    read_error_text:missing?loc(find(area,unavailable)):'none',
    digest_banner:!document.querySelector('#alertBar').hidden,
    checked_fields:peers.length, unpaired_fields:peers.filter(x=>!x).length,
    missing_rank_labels:tab==='vol'?(text.match(/No eligible history/gi)||[]).length:0,
    no_prior_ytd:tab==='asiaflows'&&list('tr.detail').some(n=>/prior YTD unavailable/i.test(n.innerText)),
    legacy_ytd_fields:flowNotes.filter(s=>/\bYTD\s+[+−-]?[\d.]+(?:bn|m)(?!\s+vs\b)/i.test(s)).length,
    latest_flow_ranks:ranked(2), short_flow_ranks:ranked(3),
    short_flow_prev:tab==='asiaflows'?rows.filter(n=>/prev\s+[+−-]?[\d.]+(?:bn|m)/.test(n.cells[3].innerText)).length:0,
    no_comparison_keys:without.map(n=>n.dataset.k),
    undated_keys:tab==='countries'?rows.filter((_,i)=>!dates[i]).map(n=>n.dataset.k):[],
    visible_clipped_units:list('.cty-row .u').filter(n=>n.scrollWidth>n.clientWidth+1).length,
    bad_refresh:!!area.querySelector('[data-series="UNVERIFIED"]'),
    invalid_text:/\b(?:NaN|Invalid Date|undefined|Infinity)\b/.test(text),
    nav_overflow_px:Math.max(0,Math.round(btn.getBoundingClientRect().right-nav.getBoundingClientRect().right)),
    marker_present:btn.innerText.includes('⚠'),
    hidden_types:[...new Set(clips.map(n=>n.getAttribute('class') || n.tagName))].join(' / '),
    phone_lag_rows:rows.filter(n=>find(n,lag)===2).length
  };
};
