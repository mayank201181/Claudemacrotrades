/* Write-only, local XLSX and CSV. No library, remote endpoint or formula cells.
   XLSX uses SpreadsheetML with inline strings inside a ZIP (STORE) container. */
(() => {
  'use strict';
  const XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  const BOOK = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main';
  const REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
  const MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.';
  const encoder = new TextEncoder();
  const crcTable = Uint32Array.from({length:256}, (_,i) => {
    for (let n = 0; n < 8; n++) i = i & 1 ? 0xedb88320 ^ (i >>> 1) : i >>> 1;
    return i;
  });

  // PKWARE APPNOTE §4.3. Local and central record integer fields are little-endian.
  function zip() {
    const files = [], directory = [];
    let offset = 0;
    function add(path, xml) {
      const name = encoder.encode(path), bytes = encoder.encode(XML + xml);
      let crc = 0xffffffff;
      for (let i = 0; i < bytes.length; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ bytes[i]) & 255];
      for (const central of [false,true]) {
        const start = central ? 46 : 30;
        const header = new Uint8Array(start + name.length);
        const view = new DataView(header.buffer);
        view.setUint32(0, central ? 0x02014b50 : 0x04034b50, true);
        if (central) {
          view.setUint16(4,20,true);
          view.setUint32(42,offset,true);
        }
        const p = central ? 6 : 4;
        view.setUint16(p,20,true);
        view.setUint16(p+8,33,true); // Minimum DOS date
        view.setUint32(p+10,crc ^ 0xffffffff,true);
        view.setUint32(p+14,bytes.length,true);
        view.setUint32(p+18,bytes.length,true);
        view.setUint16(p+22,name.length,true);
        header.set(name,start);
        if (central) directory.push(header);
        else files.push(header,bytes);
      }
      offset += 30 + name.length + bytes.length;
    }
    function finish() {
      const tail = new DataView(new ArrayBuffer(22));
      tail.setUint32(0,0x06054b50,true);
      tail.setUint16(8,directory.length,true);
      tail.setUint16(10,directory.length,true);
      tail.setUint32(12,directory.reduce((size,b) => size + b.length,0),true);
      tail.setUint32(16,offset,true);
      return new Blob([...files,...directory,tail],{type:MIME+'sheet'});
    }
    return {add,finish};
  }

  const styles = `<styleSheet xmlns="${BOOK}">
    <numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-mm-dd"/></numFmts>
    <fonts count="3">
      <font><sz val="11"/><name val="Calibri"/></font>
      <font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
      <font><b/><sz val="11"/><color rgb="FF0F766E"/><name val="Calibri"/></font>
    </fonts>
    <fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
      <fill><patternFill patternType="solid"><fgColor rgb="FF115E59"/><bgColor indexed="64"/></patternFill></fill></fills>
    <borders count="1"><border/></borders>
    <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
    <cellXfs count="5">
      <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
      <xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
      <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFill="1" applyFont="1"/>
      <xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
      <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="center"/></xf>
    </cellXfs>
    <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
  </styleSheet>`;

  function escape(s) {
    return String(s).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g,'')
      .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }

  function column(n) {
    let name = '';
    while (n > 0) {
      name = String.fromCharCode(65 + (n-1)%26) + name;
      n = Math.floor((n-1)/26);
    }
    return name;
  }

  function sheetName(id,used) {
    const base = id.replace(/[\[\]\\/:*?'\x00-\x1f]/g,'_').trim().slice(0,31) || 'Series';
    let name = base;
    for (let n=2; used.has(name.toLowerCase()); n++) {
      const tail = '_' + n;
      name = base.slice(0,31 - tail.length) + tail;
    }
    used.add(name.toLowerCase());
    return name;
  }

  const labels = ['Instrument','Primary','Primary URL','Earlier source','Earlier URL',
    'Check source','Check URL','Convention','Unit','Splice','Roll','As of'];
  const join = (...values) => values.filter(Boolean).join(' · ') || 'None';

  function selected({meta,data,from,to,lagText,rankNotes}, separator = '\n') {
    if (!meta.id || meta.id !== data.id) throw Error('Mismatched series.');
    const forward = meta.id.startsWith('FWD_');
    if (forward && (meta.sub_class !== 'TRADED' || !/_[TBO]$/.test(meta.id) ||
        !data.method || !data.forward || !data.differential)) throw Error('Invalid forward export.');
    const rows = [];
    const events = (meta.checkInputs || [meta]).flatMap(m => m.quarantine || []);
    const held = new Set(events.filter(e => e.action === 'quarantine').map(e => e.date));
    for (let i=0; i<data.d.length; i++) {
      const day = data.d[i];
      if (held.has(day)) continue;
      if (from && day < from) continue;
      if (to && day > to) break;
      const values = [data.o[i],data.h[i],data.l[i],data.c[i]];
      if (forward) values.push(data.spot[i],data.forward[i],data.differential[i]);
      if (!Number.isFinite(values[3]) || values.some(x => x !== null && !Number.isFinite(x))) {
        throw Error('Invalid observation for ' + meta.id);
      }
      rows.push([day,...values]);
    }
    const headers = ['Date',...['Open','High','Low','Close'].map(k => k + ' (' + meta.unit + ')')];
    if (forward) {
      headers[4] = 'Points (pips)';
      headers.push('Spot (price)','Outright (price)','Implied yield diff. (% p.a.)');
    }
    const lag = lagText ?? (meta.stale ? 'stale by ' + meta.stale + ' days' : '');
    const warning = meta.status === 'mismatch' ? 'source mismatch' : meta.status === 'failed' ? 'update failed' : '';
    const clock = window.MacroDeskHistory?.timing?.(meta);
    const reference = meta.accuracy?.reference;
    const prefix = meta.bar_type === 'close' ? (meta.prefix || 'Prior source') : 'Close only';
    const last = meta.last || data.d.at(-1);
    // Curve workbooks pass only the selected snapshots. Source coverage still
    // belongs to the index, even if this extract starts years after a splice.
    const first = meta.first || data.d[0];
    const primary = meta.primary_first || (meta.prefix_last ? '' : first);
    const earlier = meta.prefix_last && first ? first + ' – ' + meta.prefix_last : 'Unused';
    const extract = !rows.length ? 'No observations in extract' :
      rows.at(-1)[0] !== last ? 'Extract through ' + rows.at(-1)[0] : '';
    const notes = [
      join(meta.id,meta.name,forward && meta.sub_class),
      join(meta.source,meta.symbol,primary && primary + ' – ' + last,meta.source_note),
      meta.source_url || 'Unavailable',
      meta.prefix ? join(meta.prefix,earlier,meta.prefix_note) : 'None',
      meta.prefix_url || 'None',
      join(meta.second && join(meta.second,meta.checked ? 'Checked' : 'Unchecked',meta.second_source_note),reference?.name),
      join(meta.second_source_url,reference?.url),
      join(meta.convention,forward && data.method),
      meta.unit, meta.splice ? prefix + ' before ' + meta.splice : 'None', meta.roll_note || 'None',
      join(clock?.note || join(last,lag,warning),extract)
    ];
    // Keep the original sheet, CSV and quarantine offsets. Add the dated
    // comparisons to each series' own As of cell, including aligned sheets.
    if (rankNotes) {
      const i = labels.indexOf('As of');
      notes[i] = [notes[i], 'Full percentile · '+rankNotes[0], 'End percentile · '+rankNotes[1]].join(separator);
    }
    if (events.length) notes.push(...(window.MacroDeskHistory?.quarantineRows?.(meta)
      || events.map(e => [e.date,e.source,e.reason,e.action].join(' · '))));
    return {meta,notes,headers,rows};
  }

  const fieldNames = count => labels.concat(Array(count-labels.length).fill('Quarantine review'));
  function sheet(headers,notes,rows,aligned) {
    const cols = headers.map((_,i) => column(i+1)), end = cols.at(-1);
    const fields = fieldNames(Math.max(...notes.map(n => n.length)));
    const top = fields.length + 1;
    const width = aligned ? 36 : headers.length > 5 ? 30 : 19;
    // Group the provenance rows for easy collapse. Keeping them outside the
    // frozen pane lets a small screen scroll past long URLs to the data.
    const xml = [`<worksheet xmlns="${BOOK}"><sheetPr><outlinePr summaryBelow="0"/></sheetPr>
      <dimension ref="A1:${end}${top+rows.length}"/>
      <sheetViews><sheetView workbookViewId="0">
        <pane xSplit="1" ySplit="1" topLeftCell="B2" activePane="bottomRight" state="frozen"/>
      </sheetView></sheetViews>
      <sheetFormatPr defaultRowHeight="15" outlineLevelRow="1"/>
      <cols><col min="1" max="1" width="19" customWidth="1"/>
      <col min="2" max="${cols.length}" width="${width}" customWidth="1"/></cols><sheetData>`];
    const inline = (ref,text,style) => `<c r="${ref}" t="inlineStr" s="${style}"><is><t>${escape(text)}</t></is></c>`;
    fields.forEach((label,i) => {
      const values = notes.map(fields => fields[i] || '');
      const chars = aligned ? width - 4 : width*(cols.length-1) - 6;
      const lines = v => String(v).split('\n').reduce((n,s) => n + Math.max(1,Math.ceil(s.length/chars)),0);
      const height = Math.min(300,Math.max(...values.map(lines)) * 17 + 4);
      xml.push(`<row r="${i+1}" ht="${height}" customHeight="1" outlineLevel="${i ? 1 : 0}">`,inline('A'+(i+1),label,3));
      values.forEach((v,j) => xml.push(inline(cols[j+1]+(i+1),v,4)));
      xml.push('</row>');
    });
    xml.push(`<row r="${top}" ht="21" customHeight="1">`);
    headers.forEach((h,i) => xml.push(inline(cols[i]+top,h,2)));
    xml.push('</row>');
    rows.forEach((row,i) => {
      const r = i + top + 1;
      // Preserve pre-1900 observations as ISO text. Excel's 1900 system has a fictitious leap day.
      const date = row[0], serial = Date.parse(date)/86400000 + (date < '1900-03-01' ? 25568 : 25569);
      xml.push(`<row r="${r}">`,serial < 1 ? inline('A'+r,date,0) : `<c r="A${r}" s="1"><v>${serial}</v></c>`);
      for (let j=1; j<row.length; j++) {
        if (row[j] != null) xml.push(`<c r="${cols[j]}${r}"><v>${row[j]}</v></c>`);
      }
      xml.push('</row>');
    });
    xml.push(`</sheetData><autoFilter ref="A${top}:${end}${top+rows.length}"/>`);
    if (!aligned) {
      xml.push(`<mergeCells count="${fields.length}">`);
      fields.forEach((_,i) => xml.push(`<mergeCell ref="B${i+1}:${end}${i+1}"/>`));
      xml.push('</mergeCells>');
    }
    return xml.join('') + '</worksheet>';
  }

  function workbook(items) {
    if (!items.length) throw Error('Select at least one series.');
    const out = zip(), used = new Set(['closes','history']);
    const names = [], notes = [], headers = ['Date'], byDay = new Map();
    items.forEach((item,j) => {
      const s = selected(item);
      names.push(sheetName(s.meta.id,used));
      notes.push(s.notes);
      headers.push(s.meta.id + ' (' + s.meta.unit + ')');
      out.add('xl/worksheets/sheet' + names.length + '.xml',sheet(s.headers,[s.notes],s.rows,false));
      for (const row of s.rows) {
        if (!byDay.has(row[0])) byDay.set(row[0],[row[0]]);
        byDay.get(row[0])[j+1] = row[4];
      }
    });
    names.push('Closes');
    const aligned = Array.from(byDay.keys()).sort().map(day => byDay.get(day));
    out.add('xl/worksheets/sheet' + names.length + '.xml',sheet(headers,notes,aligned,true));
    const relationships = entries => '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
      entries.map(([type,path],i) => `<Relationship Id="rId${i+1}" Type="${REL}/${type}" Target="${path}"/>`).join('') + '</Relationships>';
    out.add('_rels/.rels',relationships([['officeDocument','xl/workbook.xml']]));
    out.add('xl/_rels/workbook.xml.rels',relationships([
      ...names.map((_,i) => ['worksheet','worksheets/sheet' + (i+1) + '.xml']),['styles','styles.xml']]));
    out.add('xl/styles.xml',styles);
    out.add('xl/workbook.xml',`<workbook xmlns="${BOOK}" xmlns:r="${REL}"><sheets>` +
      names.map((name,i) => `<sheet name="${escape(name)}" sheetId="${i+1}" r:id="rId${i+1}"/>`).join('') + '</sheets></workbook>');
    out.add('[Content_Types].xml',`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
      <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
      <Default Extension="xml" ContentType="application/xml"/>
      <Override PartName="/xl/workbook.xml" ContentType="${MIME}sheet.main+xml"/>
      <Override PartName="/xl/styles.xml" ContentType="${MIME}styles+xml"/>` +
      names.map((_,i) => `<Override PartName="/xl/worksheets/sheet${i+1}.xml" ContentType="${MIME}worksheet+xml"/>`).join('') + '</Types>');
    return out.finish();
  }

  function csvFile(item) {
    const {headers,notes,rows} = selected(item,' | ');
    // CSV fields can be evaluated as formulas even when quoted. Neutralise
    // untrusted text only, retaining genuine negative numbers in observations.
    const text = value => {
      const v = String(value).replace(/[\r\n\t]+/g,' ');
      return '"' + (/^\s*[=+@-]/.test(v) ? "'" : '') + v.replace(/"/g,'""') + '"';
    };
    const details = fieldNames(notes.length).map((label,i) => [label,notes[i],...Array(headers.length-2).fill('')]);
    const header = [...details,headers].map(row => row.map(text).join(',')+'\r\n').join('');
    return new Blob(['\uFEFF',header,rows.map(row => row.join(',')+'\r\n').join('')],{type:'text/csv;charset=utf-8'});
  }

  function save(blob,name) {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href),30000);
  }

  const filename = ({meta,data,from,to}) => [meta.id,from || data.d[0],to || data.d.at(-1)].join('_');
  window.MacroDeskHistoryExport = {
    workbook,csvFile,
    xlsx:items => save(workbook(items),(items.length === 1 ? filename(items[0]) : 'History_'+items.length+'_series') + '.xlsx'),
    csv:item => save(csvFile(item),filename(item)+'.csv')
  };
})();
