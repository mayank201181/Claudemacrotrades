// Macro Desk feeder — Google Apps Script that runs inside your own Google account.
// Every 10 minutes it asks the dashboard which emails to collect (MACRO TAKEAWAYS, YouTube,
// Podcast, Grok and Email digests), sends any new ones, sends updated trade_book_current docs,
// then refreshes marks. New tabs only change the server-side list, never this script.
// Setup: paste into a project at script.google.com, set TOKEN, run `setup` once.
// TOKEN is dash.config.ingest_token in Supabase (kept out of this public repo).

const ENDPOINT = 'https://diiwqbxyhtgvozhncoef.supabase.co/functions/v1/dash-ingest';
const MARK = 'https://diiwqbxyhtgvozhncoef.supabase.co/functions/v1/dash-mark';
const TOKEN = 'PASTE_INGEST_TOKEN_HERE';
const BOOK_FOLDERS = { fable: '13xLuNZTYrt4AJ5HZXqZbL3n2JU-c7xKZ', opus: '1LLeuELL8CLpWmtcywt2DiCpJVopNgyqm' };
// Only these emails carry trades. Refreshing marks holds the run for over two minutes of the 90 a day, so other emails
// leave it to the database's own hourly refresh (measured 26 Dec 2026: 9 such waits took 21 minutes).
const TRADE_FEEDS = /^(macro|gemini_macro)$/;
const TIME_BUDGET_MS = 4.5 * 60 * 1000; // stop early; the next 10-minute run carries on

function post_(url, body) {
  const r = UrlFetchApp.fetch(url, {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    payload: JSON.stringify(Object.assign({ token: TOKEN }, body)),
  });
  return { code: r.getResponseCode(), text: r.getContentText() };
}

// Grok Bot emails its reports as an HTML attachment with a one-line body. Neither the dashboard nor the
// digests can open attachments, so use the attachment as the body here, and mail an inline copy to the same
// address (subject + INLINE) once, for the digests to read. A long body is left alone.
const INLINE = ' | inline copy';
function bodyOf_(m) {
  const body = m.getBody();
  const atts = m.getAttachments().filter(function (a) {
    return /html/i.test(a.getContentType()) || /\.html?$/i.test(a.getName());
  });
  // R97 (17 Dec 2026): an oversize Takeaways keeps only theme titles + leans in the body and attaches the complete
  // edition as macro_takeaways_<book>_<date>_full.html. Ingest that file so the Themes page keeps the detail.
  // fromAttachment stays false: the body is already readable, so no inline copy is mailed.
  const full = atts.filter(function (a) { return /_full\.html?$/i.test(a.getName()); })[0];
  if (full) return { html: full.getDataAsString('UTF-8'), fromAttachment: false };
  if (body.replace(/<[^>]*>/g, '').length > 2000) return { html: body, fromAttachment: false };
  const att = atts[0];
  return att ? { html: att.getDataAsString('UTF-8'), fromAttachment: true } : { html: body, fromAttachment: false };
}

function syncMacroDesk() {
  const started = Date.now();
  const props = PropertiesService.getScriptProperties();
  let changed = false;

  // 1. Trade books: post whenever the newest trade_book_current doc changes.
  Object.keys(BOOK_FOLDERS).forEach(function (model) {
    const it = DriveApp.getFolderById(BOOK_FOLDERS[model]).getFilesByName('trade_book_current');
    let best = null;
    while (it.hasNext()) { const f = it.next(); if (!best || f.getLastUpdated() > best.getLastUpdated()) best = f; }
    if (!best) return;
    const stamp = best.getId() + '|' + best.getLastUpdated().getTime();
    if (props.getProperty('book_' + model) === stamp) return;
    // A run may write the book as a plain-text file instead of a Google Doc (Opus, 18 Dec 2026). DocumentApp throws on
    // that, which stopped every later step (no digest reached the dashboard for two hours), so read non-Docs as text and
    // never let one book stop the run.
    let text;
    try {
      text = best.getMimeType() === MimeType.GOOGLE_DOCS
        ? DocumentApp.openById(best.getId()).getBody().getText()
        : best.getBlob().getDataAsString('UTF-8');
    } catch (e) { console.log('book ' + model + ' unreadable: ' + e); return; }
    const res = post_(ENDPOINT, { kind: 'trade_book', fileId: best.getId(), data: { fileContent: text } });
    console.log('book ' + model + ' → ' + res.code + ' ' + res.text.slice(0, 200));
    if (res.code === 200) { props.setProperty('book_' + model, stamp); changed = true; }
  });

  // 2. Emails: the list of searches comes from the dashboard.
  const cr = post_(ENDPOINT, { kind: 'config' });
  let cfg = {};
  try { cfg = JSON.parse(cr.text); } catch (e) { console.log('config → ' + cr.code + ' ' + cr.text.slice(0, 200)); }
  const since = cfg.backfill_since || '2026/09/23';
  // From 3 hours before the last run that went through cleanly, not always 3 days, so that the same old digests
  // are not opened every 10 minutes (Google allows 90 minutes of run time a day for all scripts; 25 Dec 2026).
  const mailOk = Number(props.getProperty('mail_ok'));
  const recent = mailOk ? 'after:' + Math.floor((mailOk - 3 * 3600000) / 1000) : 'newer_than:3d';
  let outOfTime = false, clean = !!cfg.feeds;
  (cfg.feeds || []).forEach(function (spec) {
    if (outOfTime) return;
    const done = props.getProperty('backfilled_' + spec.key);
    // in:anywhere: deleted mail counts too (owner, 27 Dec 2026); a plain Gmail search leaves the Trash out.
    const query = 'in:anywhere -in:spam ' + spec.query + ' ' + (done ? recent : 'after:' + since);
    const re = new RegExp(spec.match, 'i');
    let allOk = true;
    GmailApp.search(query, 0, 200).forEach(function (thread) {
      thread.getMessages().forEach(function (m) {
        if (outOfTime) return;
        if (Date.now() - started > TIME_BUDGET_MS) { outOfTime = true; return; }
        const subject = m.getSubject();
        // Replies and forwards quote the digest but are not digests.
        if (/^\s*(re|fwd?|fw)\s*:/i.test(subject) || !re.test(subject) || props.getProperty('s:' + m.getId())) return;
        if (subject.indexOf(INLINE) >= 0) return; // our own copy of an attachment already sent below
        const b = bodyOf_(m);
        if (b.fromAttachment && !props.getProperty('inl:' + m.getId())) {
          GmailApp.sendEmail(m.getTo(), subject + INLINE, 'HTML copy of the attached report.', { htmlBody: b.html });
          props.setProperty('inl:' + m.getId(), String(Date.now()));
        }
        const res = post_(ENDPOINT, { kind: 'gmail_thread', data: { messages: [{
          id: m.getId(), subject: subject, date: m.getDate().toISOString(), htmlBody: b.html }] } });
        console.log(spec.key + ' ' + subject.slice(0, 70) + ' → ' + res.code + ' ' + res.text.slice(0, 120));
        if (res.code === 200) {
          props.setProperty('s:' + m.getId(), String(Date.now()));
          if (TRADE_FEEDS.test(spec.key)) changed = true;
        } else { allOk = clean = false; }
      });
    });
    if (allOk && !outOfTime) props.setProperty('backfilled_' + spec.key, '1');
  });

  if (clean && !outOfTime) props.setProperty('mail_ok', String(started));

  // Forget message ids older than 10 days (the search window never revisits them).
  const all = props.getProperties();
  Object.keys(all).forEach(function (k) {
    if ((k.indexOf('s:') === 0 || k.indexOf('inl:') === 0) && Date.now() - Number(all[k]) > 10 * 86400000) props.deleteProperty(k);
  });

  if (changed) console.log('marks → ' + post_(MARK, {}).text.slice(0, 200));
  if (outOfTime) console.log('Time budget reached — the next run continues where this one stopped.');
}

// Run once (again after pasting a new version): re-installs the 10-minute trigger and syncs.
function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'syncMacroDesk') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('syncMacroDesk').timeBased().everyMinutes(10).create();
  syncMacroDesk();
}
