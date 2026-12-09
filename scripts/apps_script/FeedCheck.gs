// Macro Desk feed check: tells you before the morning run when a feeder file on Drive is not today's.
// It runs inside your own Google account, outside Claude, so it still works when Claude is out of usage or down.
// Once a day, between 06:50 and about 07:10 Singapore time, it looks up each title in FC_TITLES on Drive, takes the
// newest copy that is not in the bin (several files can carry one title) and tests that it was last updated today,
// Singapore time. If any is missing or old it sends ONE mail, "FEEDS STALE: n of 9", listing each with its
// last-updated time and age in hours. When all are today's it sends nothing.
// Every top-level name here starts FC_ (except setupFeedCheck), so it cannot clash with Code.gs, Alert.gs, Spec.gs,
// Sleeve.gs or Access.gs in the same project. It reads file names and dates only, never file contents.
// Setup: add this file to the same Apps Script project as Code.gs, then run `setupFeedCheck` once and accept the
// permission prompt (Drive file names and dates, send mail as you, your own address).

const FC_TZ = 'Asia/Singapore';
const FC_NOT_BEFORE = 6 * 60 + 50; // minutes after midnight, Singapore time: the feeders have written by then
const FC_TITLES = [
  'market_pack_latest', 'predmkt_latest', 'gdelt_attention_latest', 'extremes_latest', 'transcripts_index_latest',
  'inbox_sweep_latest', 'bloomberg_headlines_latest', 'exa_sweep_latest', 'slack_digest_latest',
];

function FC_day_(d) { return Utilities.formatDate(d, FC_TZ, 'yyyy-MM-dd'); }
function FC_stamp_(d) { return Utilities.formatDate(d, FC_TZ, 'EEE d MMM yyyy HH:mm') + ' SGT'; }

// The newest non-trashed Drive file with exactly this title: { title, at } with at = null when there is none,
// or { title, error } when Drive could not be read for it.
function FC_newest_(title) {
  try {
    let at = null;
    const it = DriveApp.getFilesByName(title);
    while (it.hasNext()) {
      const f = it.next();
      if (f.isTrashed() || f.getName() !== title) continue;
      const u = f.getLastUpdated();
      if (!at || u.getTime() > at.getTime()) at = u;
    }
    return { title: title, at: at };
  } catch (e) {
    return { title: title, at: null, error: String(e && e.message ? e.message : e) };
  }
}

// The daily check. Safe to run by hand after 06:50: it only reads Drive and sends at most one mail per run.
function FC_checkFeeds() {
  const now = new Date();
  // A spent one-off retry (below) is removed; the daily trigger is left alone.
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'FC_checkFeedsRetry') ScriptApp.deleteTrigger(t);
  });
  // nearMinute is plus or minus 15 minutes, so Google may fire this as early as 06:40. Before 06:50 the feeders may
  // still be writing: come back once at 06:51 instead of checking, so an early slot never turns the check off.
  const hm = Utilities.formatDate(now, FC_TZ, 'HH:mm').split(':');
  const early = FC_NOT_BEFORE - (Number(hm[0]) * 60 + Number(hm[1]));
  if (early > 0) {
    if (early <= 30) ScriptApp.newTrigger('FC_checkFeedsRetry').timeBased().after((early + 1) * 60000).create();
    console.log('Before 06:50 SGT: not checked' + (early <= 30 ? '; checking again in ' + (early + 1) + ' min.' : '.'));
    return 'early';
  }
  const today = FC_day_(now);
  const bad = FC_TITLES.map(FC_newest_).filter(function (r) { return r.error || !r.at || FC_day_(r.at) !== today; });
  if (!bad.length) {
    console.log('All ' + FC_TITLES.length + ' feeder files were updated today (' + today + ').');
    return 'ok';
  }
  const subject = 'FEEDS STALE: ' + bad.length + ' of ' + FC_TITLES.length;
  const body = [
    bad.length + ' of ' + FC_TITLES.length + ' morning feeder files on Drive are not today\'s, as of ' + FC_stamp_(now) + ':',
    '',
  ].concat(bad.map(function (r) {
    if (r.error) return r.title + ': could not be read (' + r.error + ')';
    if (!r.at) return r.title + ': MISSING (no file with exactly this title outside the bin)';
    return r.title + ': last updated ' + FC_stamp_(r.at) + ', ' + ((now.getTime() - r.at.getTime()) / 3600000).toFixed(1) + ' hours old';
  })).concat([
    '',
    'The Takeaways runs read these files; an old one means that feeder did not run this morning.',
    'Sent by FeedCheck.gs in your own Google account. It does not depend on Claude.',
  ]).join('\n');
  MailApp.sendEmail(Session.getEffectiveUser().getEmail(), subject, body);
  console.log('Mail sent: ' + subject);
  return 'stale';
}

// Fired once, a minute after 06:50, on a day when Google ran the daily trigger early.
function FC_checkFeedsRetry() { return FC_checkFeeds(); }

// Run once (again after pasting a new version): installs the daily check. Its own old triggers are replaced; the
// triggers of the other files are untouched. It sends no mail.
function setupFeedCheck() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'FC_checkFeeds' || t.getHandlerFunction() === 'FC_checkFeedsRetry') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('FC_checkFeeds').timeBased().atHour(6).nearMinute(55).everyDays(1).inTimezone(FC_TZ).create();
  DriveApp.getFilesByName(FC_TITLES[0]).hasNext(); // asks for the Drive permission now, not at 06:55 tomorrow
  console.log('Feed check installed: daily between 06:50 and 07:10 SGT, mail to ' + Session.getEffectiveUser().getEmail() + ' only when a file is not today\'s.');
}
