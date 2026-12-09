// Macro Desk: emails you the 8-character code when someone asks to open a code-gated share link (Trades,
// whole dashboard, Technicals scan; the name in the mail says which).
// Every minute it asks the dashboard for new requests (each is returned once) and mails you one line per
// request: who asked and the code to give them. The same code is also listed under your Countries tab.
// It uses only what Code.gs already uses (Gmail, UrlFetch, triggers) and the TOKEN constant in Code.gs,
// so it asks for no new permission. The key below is the site's public key (site/config.js).
// Setup: add this file to the same Apps Script project as Code.gs, then run `setupTradeCodes` once.

const ACC_RPC = 'https://diiwqbxyhtgvozhncoef.supabase.co/rest/v1/rpc/dash_trades_mail';
const ACC_KEY = 'sb_publishable_brk4QefQ4bHXdKY1lNBbbA_5LR2AsAr';

// The address the digests go to (no address is stored in this script).
function accOwner_() {
  const props = PropertiesService.getScriptProperties();
  let to = props.getProperty('ACC_TO');
  if (to) return to;
  const threads = GmailApp.search('in:anywhere subject:"MACRO TAKEAWAYS" newer_than:30d', 0, 5);
  for (let i = 0; i < threads.length && !to; i++) to = threads[i].getMessages()[0].getTo();
  if (to) props.setProperty('ACC_TO', to);
  return to;
}

function mailTradeCodes() {
  const r = UrlFetchApp.fetch(ACC_RPC, {
    method: 'post', contentType: 'application/json', muteHttpExceptions: true,
    headers: { apikey: ACC_KEY, Authorization: 'Bearer ' + ACC_KEY },
    payload: JSON.stringify({ p_token: TOKEN }),
  });
  if (r.getResponseCode() !== 200) return;
  const list = JSON.parse(r.getContentText() || '[]');
  if (!list.length) return;
  const to = accOwner_();
  if (!to) return; // the code is still listed under the Countries tab
  list.forEach(function (x) {
    GmailApp.sendEmail(to, 'Share link: ' + x.name + ' is asking for access, code ' + x.code, [
      x.name + ' opened a Macro Desk share link and typed that name.',
      'Code: ' + x.code,
      'The code is 8 characters, letters and digits, with no 0, O, 1, I or L; capitals, spaces and hyphens do not matter when it is typed.',
      'Give the code only if you expect this person. Their device opens the link after they type it; five wrong tries lock the request.',
      'To cut someone off later: Macro Desk, Countries tab, bottom, Code link access, Revoke.',
    ].join('\n\n'));
  });
}

function setupTradeCodes() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'mailTradeCodes') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('mailTradeCodes').timeBased().everyMinutes(1).create();
}
