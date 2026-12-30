// Macro Desk: Grok's daytime emails to the dashboard's Grok tab, checked every 5 minutes (owner's asks, 25 Dec 2026).
// Its own small run, because Google allows all scripts of an account 90 minutes a day: the whole of syncMacroDesk every
// 5 minutes would pass that (about 71 minutes a day were in use on 25 Dec), this search takes a second or two.
// The morning report and the crowding check still come through Code.gs. Uses post_, bodyOf_, INLINE and ENDPOINT of
// Code.gs, so it needs no new permission. Setup: add this file to the same Apps Script project, run `setupGrok` once.

// Most of Grok's subjects say Grok; its six daily "VIRAL FINTWIT" emails do not (26 Dec 2026), so the search names both.
// GROK_OK is renamed when a kind is added: the next run then reads the past week again and sends only what is missing.
// Deleted mail is read like any other (owner's words, 27 Dec 2026: "always whenever checking emails, do check deleted
// folder too"): Gmail leaves the Trash out unless the search says in:anywhere, which would add spam as well.
// The writers' News pages come the same way (owner, 30 Dec 2026: a checked page must be up at once, not after 15 minutes);
// Code.gs still collects them as a second route, and one id is sent once.
const GROK_OK = 'grok_ok_trash';
const GROK_LIVE = /^(GROK\b(?!.*(FULL CONSOLIDATED|CROWDING CHECK))|DESK INPUT\s*[—–-]+\s*Grok\b|VIRAL FINTWIT\b|SIX WRITERS \[)/i;

function syncGrok() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return; // the run before is still going
  try {
    const started = Date.now();
    const props = PropertiesService.getScriptProperties();
    // From an hour before the last clean run, so nothing is lost after an outage; the first run takes a week.
    const last = Number(props.getProperty(GROK_OK)) || started - 7 * 86400000;
    let clean = true;
    GmailApp.search('in:anywhere -in:spam from:me {subject:grok subject:viral subject:"SIX WRITERS"} after:' + Math.floor((last - 3600000) / 1000), 0, 300).forEach(function (thread) {
      if (Date.now() - started > 4 * 60 * 1000) { clean = false; return; } // the next run carries on
      thread.getMessages().forEach(function (m) {
        const subject = m.getSubject();
        if (!GROK_LIVE.test(subject) || subject.indexOf(INLINE) >= 0 || props.getProperty('s:' + m.getId())) return;
        const res = post_(ENDPOINT, { kind: 'gmail_thread', data: { messages: [{
          id: m.getId(), subject: subject, date: m.getDate().toISOString(), htmlBody: bodyOf_(m).html }] } });
        console.log(subject.slice(0, 70) + ' → ' + res.code + ' ' + res.text.slice(0, 120));
        if (res.code === 200) props.setProperty('s:' + m.getId(), String(Date.now())); else clean = false; // Code.gs clears old ids
      });
    });
    if (clean) props.setProperty(GROK_OK, String(started));
  } finally { lock.releaseLock(); }
}

// Run once: installs the 5-minute trigger (the other triggers are untouched) and does a first run.
function setupGrok() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'syncGrok') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('syncGrok').timeBased().everyMinutes(5).create();
  syncGrok();
}
