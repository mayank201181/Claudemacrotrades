/* One plain sentence per Attention row (owner's ask, 26 Dec 2026): what is unusual in this market and on which side, in
   words that need no key. Built from the published row alone. It describes the reading and never suggests a trade.
   A row type it does not know gets the general sentence at the end, so no card is left blank. */
(() => {
  'use strict';
  const fin = v => typeof v === 'number' && Number.isFinite(v);
  const count = (n, one) => n.toLocaleString('en-GB') + ' ' + one + (n === 1 ? '' : 's');
  const COMMODITY = {GOLD:'Gold', SILVER:'Silver', COPPER:'Copper', BRENT:'Brent', NATGAS:'Natural gas', PLAT:'Platinum',
    PALL:'Palladium', HenryHub:'Henry Hub gas'};
  const FUTURES = {...COMMODITY, UST2:'US 2y', UST5:'US 5y', UST10:'US 10y', ULTRA10:'US ultra 10y', BOND:'US long bond',
    ULTRA:'US ultra bond'};

  // "SILVER_FUT · Daily Gap to prior 52w high / ATR" names its market first.
  function market(r) {
    const raw = r.label.split(' · ')[0], id = raw.replace(/_FUT$/, '');
    const name = COMMODITY[id] || id;
    if (id !== raw) return name + ' (futures)';
    return /^[A-Z]{2,3}\d+Y$/.test(id) ? id + ' yield' : name;
  }
  const of = name => name + (/s$/.test(name) && !/gas$/.test(name) ? '’' : '’s');

  // "than on any of the past 1,071 days". Round down, so a rank just short of the record never reads as the record.
  function rank(r, unit, join = 'on') {
    const share = r.pctl > 50 ? r.pctl : 100 - r.pctl, past = 'the past ' + count(r.x.n, unit);
    return share >= 100 ? `than ${join} any of ${past}` : `than ${join} ${Math.floor(share)}% of ${past}`;
  }
  const higher = r => r.pctl > 50 ? 'higher' : 'lower';
  // The larger of the two published changes is the one that raised a SURGE or DROP.
  function change(r, month = 'month') {
    const w = r.chg_1w_sd, m = r.chg_1m_sd, week = Math.abs(w || 0) >= Math.abs(m || 0);
    return {size:Math.abs((week ? w : m) || 0).toFixed(1), over:week ? 'week' : month};
  }
  const moved = r => ['SURGE','DROP'].includes(r.signal);

  const FRAME = {D:['daily','day','day'], W:['weekly','week','week'], H4:['4-hour','reading at this hour','bar']};
  function technicals(r) {
    const [frame, unit, bar] = FRAME[r.x.frame], m = market(r), side = higher(r);
    const past = rank(r, unit, r.x.frame === 'W' ? 'in' : 'on')
      .replace(/readings? at this hours?/, 'readings at this hour');
    if (r.x.event) {
      const [, hits, n] = /\((\d+) in (\d+) prior/.exec(r.reason), who = {td:'DeMark: ', bollinger:'Bollinger bands: '}[r.x.study] || '';
      const what = r.x.frame === 'H4' ? 'readings at this hour' : bar + 's';
      return `${m} has a rare signal on its ${frame} chart, “${who}${r.x.event}”. ` +
        (+hits ? `It came up on only ${hits} of the past ${(+n).toLocaleString('en-GB')} ${what}.`
          : `It had not come up on any of the past ${(+n).toLocaleString('en-GB')} ${what}.`);
    }
    if (r.signal === 'CONFLUENCE') {
      const [, tails, all] = /(\d+)\/(\d+) studies/.exec(r.reason), {n_low:low, n_high:high} = r.x;
      const end = window.MacroDeskAttention?.side?.(r) || 0, word = end < 0 ? 'low' : 'high';
      const split = low && high ? ` (${low} low, ${high} high)` : '';
      const where = !end ? 'at an extreme, but not on one side' + split
        : split || Math.max(low, high) < +tails ? `at an extreme, mostly on the ${word} side` + split : `at an extreme ${word}`;
      return `${tails} of ${of(m)} ${all} ${frame} indicators are ${where} at the same time. ` +
        'The score ranks how many are extreme, not the price.';
    }
    const average = (fast, slow, kind = 'average') =>
      `${of(m)} ${fast}-${bar} ${kind} is ${side} against its ${slow}-${bar} ${kind} ${past}.`;
    const against = what => `${m} is ${side} against its ${what} ${past}.`;
    switch (r.x.study) {
      case 'highlow52': return (r.pctl <= 50 ? `${m} is further below its earlier 52-week high ${past}`
        : `${m} is higher against its earlier 52-week high ${past}`) + `, measured in normal ${frame} ranges.`;
      case 'sma50200': return average(50, 200);
      case 'sma535': return average(5, 35);
      case 'ema2050': return average(20, 50, 'exponential average');
      case 'stretch200': return against(`200-${bar} average`);
      case 'keltner': return against(`20-${bar} average`);
      case 'ichimoku': return against('Ichimoku cloud');
      case 'sar': return against('parabolic stop line');
      case 'supertrend': return against('Supertrend line');
      case 'bollinger': return `${m} sits ${side} against its Bollinger bands ${past}.`;
      case 'donchian20': case 'donchian55':
        return `${m} sits ${side} in its ${r.x.study.slice(8)}-${bar} range ${past}.`;
      case 'adx': return `${m} is trending ${r.pctl > 50 ? 'more' : 'less'} strongly ${past}. ` +
        'This measures strength, not direction.';
      case 'contraction': return `${of(m)} latest ${frame} range is ${r.pctl > 50 ? 'wider' : 'narrower'} ${past}. ` +
        'This says nothing about direction.';
      case 'macd': case 'rsi': case 'cci': case 'stochastic': case 'willr':
        return `${of(m)} ${frame} momentum (${{macd:'MACD', rsi:'RSI', cci:'CCI', stochastic:'stochastic', willr:'Williams %R'}[r.x.study]}) is ${side} ${past}.`;
    }
  }

  function trend(r) {
    const m = market(r), side = higher(r), past = rank(r, 'day'), {metric} = r.x, event = r.reason;
    const pace = moved(r) && change(r), way = r.signal === 'SURGE' ? 'up' : 'down';
    const fast = pace && `unusually fast over the past ${pace.over}`;
    if (metric === 'tm1') {
      const [, from, to] = /TM1 replay .*?\) ([A-Z_]+) → ([A-Z_]+)/.exec(event), plain = s => s.toLowerCase().replace('_', ' ');
      return `The combined trend score for ${m.replace(' yield', '')} moved from “${plain(from)}” to “${plain(to)}”.` +
        (event.includes('bond direction') ? ' Up in this score means higher bond prices.' : '');
    }
    if (metric === 'vix') return r.signal === 'FLIP' ? `The trend in ${m} changed at the latest close.`
      : pace ? `${m} has moved ${way} ${fast}.` : `${m} is ${side} ${past}.`;
    const [a, b] = {short:['5-day average','35-day average'], primary:['20-day average','100-day average'],
      momentum:['price','5-day average']}[metric];
    if (r.signal === 'FLIP') {
      if (metric === 'momentum') {
        const [, to, against] = /Momentum (?:turned|flipped) (up|down)( against the short trend)?/.exec(event) || [];
        return `${of(m)} very short-term momentum (its price against its 5-day average) ` +
          (to ? `turned ${to} at the latest close${against ? ', against its short-term trend' : ''}.` : 'changed at the latest close.');
      }
      const [, from, to] = (metric === 'short' ? /5\/35 (\w+) → (\w+)/ : /20\/100 (\w+) → (\w+)/).exec(event);
      return `${of(m)} ${metric === 'short' ? 'short' : 'medium'}-term trend (its ${a} against its ${b}) turned from ${from} to ${to} at the latest close.`;
    }
    return pace ? `${of(m)} ${a} has moved ${way} against its ${b} ${fast}.`
      : `${of(m)} ${a} is ${side} against its ${b} ${past}.`;
  }

  function analogs(r) {
    const m = market(r), {metric} = r.x, up = ['EXTREME HIGH','SURGE'].includes(r.signal), fast = moved(r);
    const over = change(r, 'four weeks').over;
    if (metric === 'agreement') {
      const way = r.x.up ? 'rise' : 'fall';
      // The share as the row prints it: 60.5 rounds to 60 in the job and to 61 here.
      const usual = /normally (\d+)% of the time/.exec(r.reason)?.[1] ?? Math.round(r.x.usual);
      return `All five past periods most like ${of(m)} recent chart were followed by a ${way} over the next 60 sessions. ` +
        `For comparison, any 60 sessions in this market end in a ${way} about ${usual}% of the time.`;
    }
    if (metric === 'dispersion') {
      const five = `The five past periods most like ${of(m)} recent chart`;
      if (fast) return `${five} now ${up ? 'disagree much more' : 'agree much more'} about the next 60 sessions than they did ` +
        `${over === 'week' ? 'a week' : 'four weeks'} ago. This is not about how high the price is.`;
      return up ? `${five} went very different ways over the next 60 sessions, so they give no clear guide. ` +
          '“High” means disagreement, not a high price.'
        : `${five} went on to move unusually alike over the next 60 sessions. This card does not show which way.`;
    }
    if (metric === 'distance') {
      const last = `${of(m)} last 120 sessions`;
      if (fast) return `The closest past match to ${last} has become a much ${up ? 'worse' : 'better'} fit over the past ${over}. ` +
        'This is about the fit, not the price.';
      return up ? `No past period looks much like ${last}: even the closest match is a worse fit ${rank(r, 'week', 'in')}.`
        : `One past period looks unusually like ${last}: the closest match is a better fit ${rank(r, 'week', 'in')}.`;
    }
    if (metric === 'turnover') {
      const [, n] = /^(\d) of 5 new/.exec(r.reason);
      return up ? `${n} of the 5 past periods that best match ${of(m)} chart are new since last week, so the comparison has just changed.`
        : `${+n ? 'Only ' + n : 'None'} of the 5 past periods that best match ${of(m)} chart ${+n > 1 ? 'are' : 'is'} new since last week, ` +
          'so the comparison is steadier than usual.';
    }
  }

  const GROUP = {lev:'Leveraged funds', am:'Asset managers', dealer:'Dealers', mm:'Managed money', pm:'Producers',
    sd:'Swap dealers', nc:'Large speculators', cm:'Commercial hedgers'};
  const futures = id => {
    const name = FUTURES[id] || id;
    return (/^(Brent|Henry Hub|US)/.test(name) || !COMMODITY[id] ? name : name.toLowerCase()) + ' futures and options';
  };
  const TENTH = {'top decile':'the top tenth', 'bottom decile':'the bottom tenth', middle:'the middle'};
  function cftc(r) {
    const who = GROUP[r.x.group], what = futures(r.id), [, net] = /\(net (long|short|flat)\)/.exec(r.reason);
    const now = net === 'flat' ? 'flat' : 'net ' + net, be = r.x.group === 'mm' ? 'is' : 'are';
    if (r.signal === 'FLIP') {
      const [from, to] = r.x.flip.split(' to ');
      return TENTH[from] ? `${of(who)} net position in ${what} moved from ${TENTH[from]} to ${TENTH[to]} of its three-year range in a week. ` +
          `${who} ${be} ${now}.`
        : `${who} went from net ${from} to net ${to} in ${what} in a week.`;
    }
    if (moved(r)) {
      const {size, over} = change(r, 'four weeks');
      return `${of(who)} net position in ${what} ${r.signal === 'SURGE' ? 'rose' : 'fell'} far more than usual in ` +
        `${over === 'week' ? 'a week' : 'four weeks'} (${size} standard deviations). ${who} ${be} ${now}.`;
    }
    const stance = net === 'flat' ? (r.pctl > 50 ? 'longer' : 'shorter')
      : ((r.pctl > 50) === (net === 'long') ? 'more ' : 'less ') + now;
    return `${who} ${be} ${stance} in ${what} ${rank(r, 'week', 'in')}.`;
  }

  function scanner(r) {
    const name = r.label.split(' · ')[0], up = r.pctl > 50, past = rank(r, 'reading', 'in');
    switch (r.x.study) {
      case 'CFTC': {
        const [, id, group] = /^(.*) \((.*)\)$/.exec(name);
        const who = {'lev funds':'Leveraged funds', 'managed money':'Managed money'}[group] || group;
        return `${of(who)} net position in ${futures(id)} is ${up ? 'longer' : 'shorter'} ${rank(r, 'week', 'in')}.`;
      }
      case 'BB_STREAK': return `${name} has closed ${up ? 'above' : 'below'} its 20-day Bollinger band for an unusually long run of days.`;
      case 'STRETCH': return `${name} is ${up ? 'higher' : 'lower'} against its 20-day average ${past}.`;
      case 'RSI': return `${of(name)} daily momentum (RSI) is ${up ? 'higher' : 'lower'} ${past}.`;
      case 'Z20': return `${of(name)} 20-day move is ${up ? 'higher' : 'lower'} ${past}.`;
      case 'PAIR_DIV': {
        const [a, b] = name.split(' vs ');
        return `${a} looks unusually ${up ? 'high' : 'low'} against ${b}, given how the two normally move over 20 days.`;
      }
    }
  }

  function moves(r) {
    const [, sign, size] = /move ([+-])([\d.]+) sd/.exec(r.reason);
    return `${market(r)} made an unusually large move ${sign === '+' ? 'up' : 'down'} in one day: ${size} standard deviations.`;
  }

  function vol(r) {
    const [symbol, tenor] = r.label.split(' '), since = r.x.first.slice(0, 4), up = r.pctl > 50;
    const share = up ? r.pctl : 100 - r.pctl;
    const level = `${up ? 'higher' : 'lower'} than on ${share >= 100 ? 'any day' : Math.floor(share) + '% of days'} since ${since}`;
    const thing = r.x.metric === 'ratio' ? `The price of a ${symbol} ${tenor} straddle, against how far ${symbol} actually moved,`
      : `${of(symbol)} ${tenor} implied vol`;
    if (!moved(r)) return `${thing} is ${level}.`;
    const rose = r.signal === 'SURGE';
    return `${thing} has ${rose ? 'risen' : 'fallen'} unusually fast over the past ${change(r).over} and is ` +
      `${rose === up ? 'now' : 'still'} ${level}.`;
  }

  function hybrid(r) {
    const {a, b, adir, bdir, tenor, original_signal:signal} = r.x, way = d => d > 0 ? 'up' : 'down';
    const months = {21:'one month', 63:'three months', 126:'six months'}[tenor];
    const pair = `${a} ${way(adir)} and ${b} ${way(bdir)} together over ${months}`;
    if (signal === 'rho_flip') {
      const [, from, to] = /ρ ([+-][\d.]+) → ([+-][\d.]+)/.exec(r.reason);
      return `The daily correlation between ${a} and ${b} moved from ${from} to ${to}.`;
    }
    if (signal === 'correl_rise' || signal === 'correl_fall') {
      const [, now, chance] = /joint ([\d.]+)% vs ([\d.]+)% independent/.exec(r.reason), more = signal === 'correl_rise';
      return `${pair} used to happen ${more ? 'less' : 'more'} often than chance. Over the past year it happened ` +
        `${more ? 'more' : 'less'} often: ${now}% of the time, against ${chance}% by chance.`;
    }
    const [, before, now] = /Joint ([\d.]+)% → ([\d.]+)%/.exec(r.reason);
    return `${pair} has become unusually ${+now > +before ? 'common' : 'rare'}: ${now}% of the time over the past year, ` +
      `against ${before}% over the full history.`;
  }

  const countries = r => `${r.label.replaceAll(' · ', ', ')}: ` + (moved(r)
    ? `${r.signal === 'SURGE' ? 'up' : 'down'} unusually fast over the past ${change(r).over}.`
    : `${higher(r)} ${rank(r, 'reading', 'in')}.`);

  const WORDS = {technicals, trend, analogs, cftc, scanner, moves, vol, hybrid, countries};
  function sentence(r) {
    try {
      const said = Object.hasOwn(WORDS, r.tab) && WORDS[r.tab](r);
      if (said && !/undefined|null|NaN/.test(said)) return said;
    } catch {} // An unexpected label or reason still gets the general sentence.
    const name = String(r?.label || 'This reading').replaceAll(' · ', ', ');
    return fin(r?.pctl) ? `${name}: this reading ranks at ${Math.round(r.pctl)} on a scale from 0 (its lowest) to 100 (its highest).`
      : `${name}: this reading is unusual against its own history.`;
  }
  window.MacroDeskAttentionWords = sentence;
})();
