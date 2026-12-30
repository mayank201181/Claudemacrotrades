/* Macro Desk — Comparison view on Themes (22 Dec 2026, owner's ask): what the Fable Takeaways carries and the Opus one
   does not, and the reverse, per day to 3 Jan 2027. Rows come from public.dash_edition_compare() (migration 050), written
   each morning by a scheduled Opus 5.6 run that matches the two editions on meaning. Neither book reads them.
   An item marked late reached the desk after the other edition was built, so it is listed apart and never counted as a
   miss. A day with more than two runs (24 Dec 2026: two models at two efforts) carries its own tables and lists in
   `sections`: { title, note, fold, cols, rows } or { title, note, fold, items }. app.js calls MacroDeskCompare.html(). */
(() => {
  const SIDES = [['fable', 'Fable', 'Opus'], ['opus', 'Opus', 'Fable']];
  const list = (v) => (Array.isArray(v) ? v.filter((x) => x && typeof x === 'object' && x.title) : []);
  const RANK = { High: 0, Med: 1, Low: 2 };
  const rank = (x) => RANK[x.imp] ?? 3;

  function split(day, side) {
    const all = list(day?.[side + '_only']).map((x, i) => [x, i]).sort((a, b) => rank(a[0]) - rank(b[0]) || a[1] - b[1]).map((x) => x[0]);
    return {
      big: all.filter((x) => x.big && !x.late),
      small: all.filter((x) => !x.big && !x.late),
      late: all.filter((x) => x.late),
    };
  }
  const counts = (day, side) => {
    const s = split(day, side);
    return { big: s.big.length, small: s.small.length, high: [...s.big, ...s.small].filter((x) => x.imp === 'High').length, late: s.late.length };
  };

  function item(x, other, esc) {
    return `<li class="cmp-item">
      <div><b>${esc(x.title)}</b>${x.imp ? ` <span class="pill cmp-${esc(String(x.imp).toLowerCase())}">${esc(x.imp)}</span>` : ''}</div>
      ${x.what ? `<div>${esc(x.what)}</div>` : ''}
      ${x.so ? `<div class="cmp-so">${esc(x.so)}</div>` : ''}
      <div class="muted small">${[x.where, x.other ? `${other}: ${x.other}` : '', x.late && typeof x.late === 'string' ? x.late : ''].filter(Boolean).map(esc).join(' · ')}</div>
    </li>`;
  }
  const items = (xs, other, esc) => `<ul class="cmp-list">${xs.map((x) => item(x, other, esc)).join('')}</ul>`;

  function column(day, [side, name, other], esc) {
    const s = split(day, side);
    return `<section class="card cmp-col" data-side="${side}">
      <h2 class="cmp-h">In ${name}, not in ${other}</h2>
      <h3 class="sec">Big themes (${s.big.length})</h3>
      ${s.big.length ? items(s.big, other, esc) : `<p class="muted small">None. Every big ${name} theme has a match in ${other}.</p>`}
      <h3 class="sec">Smaller items (${s.small.length})</h3>
      ${s.small.length ? items(s.small, other, esc) : '<p class="muted small">None.</p>'}
      ${s.late.length ? `<details><summary>Newer than the ${other} edition, so not a miss (${s.late.length})</summary>${items(s.late, other, esc)}</details>` : ''}
    </section>`;
  }

  // One row per morning, newest first, then the total. Late items sit in their own column.
  function tally(days, date, dayLabel, esc) {
    const sum = { fable: { big: 0, small: 0, high: 0, late: 0 }, opus: { big: 0, small: 0, high: 0, late: 0 } };
    const cells = (c) => `<td class="num">${c.big}</td><td class="num">${c.small}</td><td class="num">${c.high}</td><td class="num muted">${c.late}</td>`;
    const rows = days.map((day) => {
      const c = { fable: counts(day, 'fable'), opus: counts(day, 'opus') };
      for (const s of ['fable', 'opus']) for (const k of Object.keys(sum[s])) sum[s][k] += c[s][k];
      return `<tr${day.d === date ? ' class="cmp-on"' : ''}><td>${esc(dayLabel(day.d))}</td>${cells(c.fable)}${cells(c.opus)}<td>${esc(day.edge || '')}</td></tr>`;
    }).join('');
    return `<div class="tablewrap"><table class="grid cmp-tally">
      <thead><tr><th></th><th colspan="4">Only in Fable</th><th colspan="4">Only in Opus</th><th></th></tr>
      <tr><th>Day</th>${'<th>Big</th><th>Small</th><th>High</th><th>Late</th>'.repeat(2)}<th>Better that day</th></tr></thead>
      <tbody>${rows}${days.length > 1 ? `<tr class="cmp-sum"><td>All ${days.length} days</td>${cells(sum.fable)}${cells(sum.opus)}<td></td></tr>` : ''}</tbody></table></div>
      <p class="muted small">High counts the big themes and smaller items marked High. Late items reached the desk after the other edition was built and are left out of the other counts.</p>`;
  }

  const edition = (e, name, esc) => (e ? `${name} built ${esc(e.built || 'time unknown')}${e.themes != null ? `, ${esc(e.themes)} themes` : ''}${e.words != null ? `, ${Number(e.words).toLocaleString('en-US')} words` : ''}` : `${name} edition missing`);

  const many = (day) => Array.isArray(day?.sections);
  const reading = (day, esc) => (Array.isArray(day.read) ? day.read : []).map((p) => `<p class="cmp-read">${esc(p)}</p>`).join('');

  function section(s, esc) {
    const num = (v) => /^[$~]*[\d.,]+ ?%?$/.test(String(v ?? ''));
    const body = Array.isArray(s.rows)
      ? `<div class="tablewrap"><table class="grid cmp-many"><thead><tr>${(s.cols || []).map((c) => `<th>${esc(c)}</th>`).join('')}</tr></thead>
        <tbody>${s.rows.map((r) => `<tr>${(Array.isArray(r) ? r : []).map((v, i) => `<td class="${i && num(v) ? 'num' : ''}">${esc(v ?? '')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
      : `<ul class="cmp-list">${list(s.items).map((x) => item(x, 'Elsewhere', esc)).join('')}</ul>`;
    const note = s.note ? `<p class="muted small">${esc(s.note)}</p>` : '';
    return s.fold ? `<details class="card"><summary><b>${esc(s.title)}</b></summary>${note}${body}</details>` : `<div class="card"><h2 class="sec">${esc(s.title)}</h2>${note}${body}</div>`;
  }

  function html(days, date, { esc, dayLabel }) {
    const day = days.find((x) => x.d === date);
    if (many(day)) return `<div class="cmp-runs"><div class="card"><h2 class="sec">The read</h2>${reading(day, esc)}</div>${day.sections.filter((s) => s?.title).map((s) => section(s, esc)).join('')}</div>`;
    if (!day) return '<div class="card empty">No comparison for this day yet. It is written each morning after both editions land.</div>';
    const diff = list(day.differs).filter((x) => x.fable || x.opus);
    return `
      <div class="card"><h2 class="sec">The read</h2>
        ${reading(day, esc)}
        <p class="muted small">${edition(day.fable, 'Fable', esc)} · ${edition(day.opus, 'Opus', esc)}. Matched on meaning against the whole of the other edition. Facts are as the edition prints them. Trade cards are on the Old trades tab.</p></div>
      ${tally(days.filter((x) => !many(x)), date, dayLabel, esc)}
      <div class="cmp-cols">${SIDES.map((s) => column(day, s, esc)).join('')}</div>
      ${diff.length ? `<div class="card"><h2 class="sec">In both, but a different call</h2>${diff.map((x) => `<div class="cmp-diff"><b>${esc(x.title)}</b>
        <div><span class="muted">Fable:</span> ${esc(x.fable || 'no view')}</div><div><span class="muted">Opus:</span> ${esc(x.opus || 'no view')}</div></div>`).join('')}</div>` : ''}`;
  }

  window.MacroDeskCompare = { html, split, counts };
})();
