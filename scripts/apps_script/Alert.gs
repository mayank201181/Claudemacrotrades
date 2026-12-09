// Macro Desk morning alert: tells you when the day's Fable or Opus Takeaways email has not arrived.
// It runs inside your own Google account, so it still works when Claude is out of usage or down.
// Both are due by 07:45 Singapore time (hard deadline since 7 Dec 2026). Once a day, between 07:46 and
// about 08:10, it looks through Gmail (every folder, Trash included) for a digest whose subject starts
// "MACRO TAKEAWAYS [Fable" and one whose subject starts "MACRO TAKEAWAYS [Opus", each sent today.
// If either is missing it mails you one short alert that names which, at most once a day.
// It uses only what Code.gs already uses (Gmail, triggers, script properties), so adding it asks for
// no new permission and holds no address or token: the alert goes to the address the digests go to.
// Setup: add this file to the same Apps Script project as Code.gs, then run `setupTakeawaysAlert` once.

const MTA_TZ = 'Asia/Singapore';
const MTA_MODELS = ['Fable', 'Opus'];
const MTA_NOT_BEFORE = 7 * 60 + 46; // minutes after midnight, Singapore time: the digests are due by 07:45
const MTA_REPLY = /^\s*(re|fwd?|fw)\s*:/i;       // replies and forwards quote a digest but are not one

// 00:00 Singapore time on the day of `now`, as epoch milliseconds (Singapore is UTC+8 all year).
function mtaDayStart_(now) {
  const sgt = new Date(now.getTime() + 8 * 3600000);
  return Date.UTC(sgt.getUTCFullYear(), sgt.getUTCMonth(), sgt.getUTCDate()) - 8 * 3600000;
}

function mtaStamp_(d) { return Utilities.formatDate(d, MTA_TZ, 'EEE d MMM yyyy HH:mm') + ' SGT'; }

// Newest digests of one model ('Fable' or 'Opus') first, any version tag. Returns today's digest if there is one,
// the latest one seen, and its address.
function mtaScan_(now, model) {
  const start = mtaDayStart_(now);
  const out = { model: model, today: null, last: null, to: '' };
  const MTA_DIGEST = new RegExp('^\\s*MACRO TAKEAWAYS \\[' + model, 'i');
  GmailApp.search('in:anywhere subject:"MACRO TAKEAWAYS [' + model + '" newer_than:30d', 0, 10).forEach(function (thread) {
    thread.getMessages().forEach(function (m) {
      const subject = m.getSubject() || '';
      if (MTA_REPLY.test(subject) || !MTA_DIGEST.test(subject)) return;
      const at = m.getDate();
      if (!out.last || at.getTime() > out.last.at.getTime()) { out.last = { at: at, subject: subject }; out.to = m.getTo(); }
      if (at.getTime() >= start && (!out.today || at.getTime() < out.today.at.getTime())) out.today = { at: at, subject: subject };
    });
  });
  return out;
}

// The daily check. Safe to run by hand: it mails at most one alert per Singapore day, and never before 07:46.
function checkTakeaways() {
  const now = new Date();
  const props = PropertiesService.getScriptProperties();
  const day = Utilities.formatDate(now, MTA_TZ, 'yyyy-MM-dd');
  // A spent one-off retry (below) is removed; the daily trigger is left alone.
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'checkTakeawaysRetry') ScriptApp.deleteTrigger(t);
  });
  // nearMinute is plus or minus 15 minutes, so Google may fire this as early as 07:40. Before 07:46 nothing is
  // late yet: come back once at 07:47 instead of checking, so an early slot never turns the check off.
  const hm = Utilities.formatDate(now, MTA_TZ, 'HH:mm').split(':');
  const early = MTA_NOT_BEFORE - (Number(hm[0]) * 60 + Number(hm[1]));
  if (early > 0) {
    if (early <= 30) ScriptApp.newTrigger('checkTakeawaysRetry').timeBased().after((early + 1) * 60000).create();
    console.log('Before 07:46 SGT: the Takeaways are not due yet' + (early <= 30 ? '; checking again in ' + (early + 1) + ' min.' : '.'));
    return 'early';
  }
  const scans = MTA_MODELS.map(function (m) { return mtaScan_(now, m); });
  const to0 = scans.map(function (s) { return s.to; }).filter(Boolean)[0] || '';
  if (to0) props.setProperty('mta_to', to0);
  const missing = scans.filter(function (s) { return !s.today; });
  if (!missing.length) {
    console.log(scans.map(function (s) { return s.model + ' Takeaways for ' + day + ' arrived ' + mtaStamp_(s.today.at); }).join('; '));
    return 'ok';
  }
  const names = missing.map(function (s) { return s.model; }).join(' or ');
  if (props.getProperty('mta_alerted') === day) {
    console.log('No ' + names + ' Takeaways for ' + day + '; alert already sent today.');
    return 'already';
  }
  const to = to0 || props.getProperty('mta_to');
  if (!to) throw new Error('No ' + names + ' Takeaways today, and no digest in the last 30 days to take the address from.');
  const checked = Utilities.formatDate(now, MTA_TZ, 'HH:mm') + ' SGT';
  const subject = 'ALERT: no ' + names + ' Takeaways email yet (' + Utilities.formatDate(now, MTA_TZ, 'EEE d MMM') + ', checked ' + checked + ')';
  const body = [
    'No ' + names + ' Takeaways email sent today is in Gmail as of ' + checked + ' (every folder checked, Trash included). Both are due by 07:45 SGT.',
  ].concat(scans.map(function (s) {
    return s.today ? s.model + ': arrived ' + mtaStamp_(s.today.at) + '.'
      : s.model + ': MISSING. Latest one found: ' + (s.last ? mtaStamp_(s.last.at) : 'none in the last 30 days') + '.';
  })).concat([
    '',
    'Usual causes: the Claude usage limit is spent (https://claude.ai/settings/usage), or the morning run and its retry both failed.',
    'To get today\'s edition, open the Macro Desk project in Claude and ask for today\'s Takeaways run.',
    '',
    'Sent by Alert.gs in your own Google account, at most once a day. It does not depend on Claude.',
  ]).join('\n');
  GmailApp.sendEmail(to, subject, body);
  props.setProperty('mta_alerted', day);
  console.log('Alert sent: ' + subject);
  return 'alerted';
}

// Fired once, a minute after 07:46, on a day when Google ran the daily trigger early.
function checkTakeawaysRetry() { return checkTakeaways(); }

// Run once (again after pasting a new version): installs the daily check and mails one confirmation,
// so you can see the alert reach you. The triggers of Code.gs and Spec.gs are untouched.
function setupTakeawaysAlert() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'checkTakeaways' || t.getHandlerFunction() === 'checkTakeawaysRetry') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('checkTakeaways').timeBased().atHour(7).nearMinute(55).everyDays(1).inTimezone(MTA_TZ).create();
  const now = new Date();
  const scans = MTA_MODELS.map(function (m) { return mtaScan_(now, m); });
  const props = PropertiesService.getScriptProperties();
  const to0 = scans.map(function (s) { return s.to; }).filter(Boolean)[0] || '';
  if (to0) props.setProperty('mta_to', to0);
  const to = to0 || props.getProperty('mta_to');
  if (!to) throw new Error('Daily check installed, but no Fable or Opus digest was found in the last 30 days to take your address from.');
  const seen = scans.map(function (s) {
    return s.today ? 'Today\'s ' + s.model + ' edition arrived ' + mtaStamp_(s.today.at) + '.'
      : 'No ' + s.model + ' edition sent today is in Gmail right now; the latest one found is ' + (s.last ? mtaStamp_(s.last.at) : 'none') + '.';
  }).join(' ');
  GmailApp.sendEmail(to, 'Takeaways alert is on (daily check between 07:46 and 08:10 SGT)', [
    'From tomorrow this account checks once a day, between 07:46 and 08:10 Singapore time, for the day\'s Fable and Opus Takeaways emails (both due by 07:45).',
    'If either is missing you get one email whose subject starts "ALERT: no" and names which. If both have arrived you hear nothing.',
    '',
    'What the check sees now: ' + seen,
    '',
    'To switch it off, delete the checkTakeaways trigger in the Apps Script project (Triggers, the clock icon).',
  ].join('\n'));
  console.log('Daily check installed. ' + seen + ' Confirmation mailed.');
}
