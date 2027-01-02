/* Macro Desk — a link inside a News page opens the entry it speaks of (owner's ask, 30 Dec 2026, 13:06 SGT).
   The writers link to a tab only (?tab=attention). dress() reads the words around such a link and adds the market to its
   address (&at=SILVER,GOLD: market codes, never a sentence), and the tab then opens at that market's row, in the view and
   with the filters that show it. Pages already stored need no change, and a page of tomorrow needs no new rule.
   If the market has no row there, the tab says so; it never points at another market instead. */
(() => {
  // ---------- market codes: one code for every name a market has in the texts and in the tabs ----------
  // code: [name, tickers (the tab's row, best first), words in a text]
  const M = {
    DXY: ['The dollar index', 'DXY USDX', /\b(?:US )?dollar index\b|\bDXY\b/i],
    SILVER: ['Silver', 'XAGUSD SILVER SILVER_FUT SLV XAG', /\bsilver\b|\bXAG(?:USD)?\b/i],
    GOLD: ['Gold', 'XAUUSD GOLD GOLD_FUT GLD XAU', /\bgold\b(?! coast)|\bXAU(?:USD)?\b|\bbullion\b/i],
    COPPER: ['Copper', 'COPPER CPER LME_COPPER HG', /\bcopper\b/i],
    PLAT: ['Platinum', 'PLAT', /\bplatinum\b/i],
    PALL: ['Palladium', 'PALL', /\bpalladium\b/i],
    TTF: ['European gas', 'TTF', /\bTTF\b|\b(?:European|Dutch)(?: natural)? gas\b/i],
    NATGAS: ['US natural gas', 'NATGAS NATGAS_FUT HENRYHUB NATGAS_SPOT', /\bHenry Hub\b|\bnat(?:ural)?[ -]?gas\b|\bUS gas\b/i],
    BRENT: ['Brent', 'BRENT BRENT_FUT BRENT_SPOT', /\bBrent\b/i],
    WTI: ['WTI crude', 'WTI WTI_FUT USO WTI_SPOT', /\bWTI\b|\bUS crude\b|\bWest Texas\b/i],
    RBOB: ['US gasoline', 'RBOB', /\bgasoline\b/i],
    ULSD: ['US heating oil', 'ULSD', /\bheating oil\b|\bdiesel\b|\bULSD\b/i],
    OJ: ['Orange juice', 'OJ', /\borange juice\b/i],
    COCOA: ['Cocoa', 'COCOA', /\bcocoa\b/i], COFFEE: ['Coffee', 'COFFEE', /\bcoffee\b/i], COTTON: ['Cotton', 'COTTON', /\bcotton\b/i],
    SUGAR: ['Sugar', 'SUGAR', /\bsugar\b/i], CORN: ['Corn', 'CORN', /\bcorn\b/i], WHEAT: ['Wheat', 'WHEAT', /\bwheat\b/i], RICE: ['Rice', 'RICE', /\b(?:rough )?rice\b/i],
    SOYOIL: ['Soybean oil', 'SOYOIL', /\bsoy(?:bean)? ?oil\b/i], SOYMEAL: ['Soybean meal', 'SOYMEAL', /\bsoy(?:bean)? ?meal\b/i], SOY: ['Soybeans', 'SOY', /\bsoy(?:bean)?s?\b/i],
    ALUMINIUM: ['Aluminium', '', /\balumin(?:i)?um\b/i], NICKEL: ['Nickel', '', /\bnickel\b/i], ZINC: ['Zinc', '', /\bzinc\b/i], TIN: ['Tin', '', /\bTin\b|\btin prices?\b/], IRON: ['Iron ore', '', /\biron ore\b/i], RUBBER: ['Rubber', '', /\brubber\b/i],
    // Volatility gauges before their share indices.
    VVIX: ['VVIX', '', /\bVVIX\b/], VIX3M: ['VIX 3-month', 'VIX3M', /\bVIX ?3-?m(?:onth)?\b/i], VIX9D: ['VIX 9-day', 'VIX9D', /\bVIX ?9-?d(?:ay)?\b/i],
    INDIAVIX: ['India VIX', 'INDIAVIX', /\bIndia VIX\b/i], VIX: ['VIX', 'VIX', /\bVIX\b/], OVX: ['The oil volatility index', 'OVX', /\bOVX\b/], GVZ: ['The gold volatility index', 'GVZ', /\bGVZ\b/],
    VXN: ['The Nasdaq volatility index', 'VXN', /\bVXN\b/], RVX: ['The Russell volatility index', 'RVX', /\bRVX\b/], VXTLT: ['Treasury bond volatility', 'VXTLT', /\bVXTLT\b/], MOVE: ['MOVE', 'MOVE', /\bMOVE\b/], VXFXI: ['China share volatility', 'VXFXI', /\bVXFXI\b/], VXEEM: ['Emerging-market share volatility', 'VXEEM', /\bVXEEM\b/],
    SOX: ['US semiconductors', 'SOX', /\bSOX\b|\bPhiladelphia semiconductor\b/i],
    SPX: ['The S&P 500', 'SPX SPY ES', /\bS&P ?500\b|\bSPX\b|\bSPY\b/i],
    NDX: ['The Nasdaq', 'NDX QQQ NQ IXIC', /\bNasdaq\b|\bNDX\b|\bQQQ\b/i],
    RTY: ['The Russell 2000', 'RTY RTY_FUT IWM', /\bRussell(?: 2000)?\b|\bRTY\b/],
    DJI: ['The Dow', 'DJI DJIA YM', /\bDow(?: Jones)?\b/],
    KRE: ['US regional banks', 'KRE', /\bKRE\b|\bregional banks?\b/i], BIZD: ['Private credit lenders', 'BIZD', /\bBIZD\b|\bprivate[- ]credit (?:fund|ETF|lenders)\b/i],
    EMLC: ['Emerging-market local bonds', 'EMLC', /\bEMLC\b|\bEM local[- ]?(?:currency )?bonds?\b|\bemerging[- ]market local bonds?\b/i], EMB: ['Emerging-market dollar bonds', 'EMB', /\bEMB\b|\bEM dollar bonds?\b/i],
    HYG: ['US high yield bonds', 'HYG', /\bHYG\b/], LQD: ['US investment grade bonds', 'LQD', /\bLQD\b/], BKLN: ['US leveraged loans', 'BKLN', /\bBKLN\b|\bleveraged loans?\b/i],
    USHY: ['The US high yield spread', 'BAMLH0A0HYM2', /\bUS high[- ]yield(?: credit)? spreads?\b|\bhigh[- ]yield spreads?\b/i], USIG: ['The US investment grade spread', 'BAMLC0A0CM', /\b(?:US )?investment[- ]grade(?: credit)? spreads?\b/i],
    XLRE: ['US real estate', 'XLRE', /\bXLRE\b/], XLK: ['US technology', 'XLK', /\bXLK\b/], XLE: ['US energy', 'XLE', /\bXLE\b/], XLF: ['US financials', 'XLF', /\bXLF\b/], XLV: ['US health care', 'XLV', /\bXLV\b/], XLU: ['US utilities', 'XLU', /\bXLU\b/], XLP: ['US consumer staples', 'XLP', /\bXLP\b/], XLY: ['US consumer discretionary', 'XLY', /\bXLY\b/], XLI: ['US industrials', 'XLI', /\bXLI\b/], XLB: ['US materials', 'XLB', /\bXLB\b/], XLC: ['US communications', 'XLC', /\bXLC\b/],
    KOSDAQ: ['The KOSDAQ', 'KOSDAQ', /\bKOSDAQ\b/i], KOSPI: ['The KOSPI', 'KOSPI KOSPI200', /\bKOSPI ?(?:200)?\b|\b(?:South )?Korean (?:shares|stocks|equities)\b/i],
    TAIEX: ['Taiwan shares', 'TAIEX TWSE', /\bTAIEX\b|\bTWSE\b|\bTaiwan(?:ese)?(?:'s|’s)? (?:shares|stocks|equities|index)\b/i],
    N225: ['The Nikkei', 'N225 NKD NKY NKY_JPY', /\bNikkei(?: 225)?\b|\bJapan(?:ese)? (?:shares|stocks|equities)\b/i], TOPIX: ['TOPIX', 'TOPIX', /\bTOPIX\b/i],
    HSTECH: ['Hang Seng Tech', 'HSTECH', /\bHang Seng Tech\b|\bHSTECH\b/i], HSCEI: ['The HSCEI', 'HSCEI', /\bHSCEI\b|\bH[- ]shares?\b/], HSI: ['The Hang Seng', 'HSI', /\bHang Seng\b|\bHSI\b|\bHong Kong (?:shares|stocks|equities)\b/i],
    CSI300: ['The CSI 300', 'CSI300 CSI300_ETF', /\bCSI ?300\b|\b(?:Chinese|mainland) (?:shares|stocks|equities)\b/i], SSEC: ['The Shanghai Composite', 'SSEC SHCOMP', /\bShanghai Composite\b|\bSSEC\b/i], FTXIN9: ['The FTSE China A50', 'FTXIN9', /\bA50\b|\bFTXIN9\b/], FXI: ['China large caps (FXI)', 'FXI', /\bFXI\b/],
    NIFTY: ['The Nifty', 'NIFTY', /\bNifty(?: 50)?\b|\bIndian (?:shares|stocks|equities)\b/i], STI: ['The Straits Times Index', 'STI', /\bSTI\b|\bStraits Times Index\b|\bSingapore (?:shares|stocks|equities)\b/],
    JKSE: ['Jakarta shares', 'JKSE', /\bJakarta Composite\b|\bJKSE\b|\bIndonesian? (?:shares|stocks|equities)\b/i], KLCI: ['The KLCI', 'KLCI', /\bKLCI\b/], PSEI: ['The PSEi', 'PSEI', /\bPSEi\b/i], SET: ['Thai shares', 'SET', /\bSET (?:index|50)\b|\bThai (?:shares|stocks|equities)\b/],
    ASX200: ['The ASX 200', 'ASX200 AS51', /\bASX(?: ?200)?\b|\bAustralian (?:shares|stocks|equities)\b/i], SX5E: ['The Euro Stoxx 50', 'SX5E', /\bEuro ?Stoxx(?: 50)?\b|\bSX5E\b/i], DAX: ['The DAX', 'DAX', /\bDAX\b/], CAC40: ['The CAC 40', 'CAC40', /\bCAC(?: ?40)?\b/], FTSE: ['The FTSE 100', 'FTSE', /\bFTSE(?: 100)?\b(?! (?:MIB|China|Russell))/],
    MIB: ['The FTSE MIB', 'MIB FTSEMIB', /\bMIB\b/], IBEX: ['The IBEX', 'IBEX', /\bIBEX(?: 35)?\b/], SMI: ['The SMI', 'SMI', /\bSMI\b/], AEX: ['The AEX', 'AEX', /\bAEX\b/], OMX: ['The OMX 30', 'OMX', /\bOMX(?: ?30)?\b/i],
    BOVESPA: ['The Bovespa', 'BOVESPA EWZ', /\b[BI]?bovespa\b|\bEWZ\b|\bBrazilian (?:shares|stocks|equities)\b/i], MEXBOL: ['Mexican shares', 'MEXBOL', /\bMEXBOL\b|\bMexican (?:shares|stocks|equities)\b/i], TSX: ['The TSX', 'TSX', /\bTSX\b/], JSE: ['South African shares', 'JSE', /\bJSE\b/], EEM: ['Emerging-market shares', 'EEM MSEM VXEEM', /\bEEM\b|\bMSCI E(?:merging|M)\b/],
    TLT: ['Long Treasuries (TLT)', 'TLT', /\bTLT\b/],
  };
  // Currencies: [words]. A single currency is its pair against the dollar.
  const CUR = {
    AUD: /\b(?:the )?(?:Australian dollar|Aussie|AUD)\b/, NZD: /\b(?:New Zealand dollar|NZ dollar|kiwi|Kiwi|NZD)\b/, CAD: /\b(?:Canadian dollar|loonie|Loonie|CAD)\b/, SGD: /\b(?:Singapore dollar|SGD)\b/, HKD: /\b(?:Hong Kong dollar|HKD)\b/, TWD: /\b(?:Taiwan(?:ese)? dollar|TWD)\b/,
    USD: /\b(?:US dollar|(?<!A)(?<!NZ )[Dd]ollar|USD)\b(?! (?:bonds?|index|funding))/,
    EUR: /\b(?:[Ee]uro|EUR)\b(?!(?:[ -](?:area|zone|bloc|STOXX|Stoxx|high yield)))/, JPY: /\b(?:[Yy]en|JPY)\b/, GBP: /\b(?:[Ss]terling|the pound|The pound|British pound|GBP|[Cc]able)\b/, CHF: /\b(?:Swiss franc|[Tt]he franc|CHF)\b/,
    CNH: /\b(?:[Yy]uan|[Rr]enminbi|CNH|CNY)\b/, KRW: /\b(?:[Kk]orean won|[Tt]he won|KRW)\b/, INR: /\b(?:[Rr]upee|INR)\b/, IDR: /\b(?:[Rr]upiah|IDR)\b/, THB: /\b(?:[Bb]aht|THB)\b/, MYR: /\b(?:[Rr]inggit|MYR)\b/, PHP: /\b(?:[Pp]hilippine peso|PHP)\b/,
    NOK: /\b(?:Norwegian krone|[Tt]he krone|NOK)\b/, SEK: /\b(?:Swedish krona|[Tt]he krona|SEK)\b/, PLN: /\b(?:zloty|PLN)\b/, HUF: /\b(?:forint|HUF)\b/, CZK: /\b(?:koruna|CZK)\b/, ILS: /\b(?:shekel|ILS)\b/, ZAR: /\b(?:[Tt]he rand|South African rand|ZAR)\b/, TRY: /\b(?:Turkish lira|[Tt]he lira|TRY)\b/,
    MXN: /\b(?:Mexican peso|MXN)\b/, BRL: /\b(?:Brazilian real|[Tt]he real(?= (?:fell|rose|weakened|strengthened|closed|gained|lost))|BRL)\b/, CLP: /\b(?:Chilean peso|CLP)\b/, COP: /\b(?:Colombian peso|COP)\b/, PEN: /\b(?:Peruvian sol|PEN)\b/, DKK: /\b(?:Danish krone|DKK)\b/,
  };
  const RANK = ['EUR', 'GBP', 'AUD', 'NZD', 'USD', 'CAD', 'CHF', 'NOK', 'SEK', 'SGD', 'HKD', 'CNH', 'KRW', 'INR', 'TWD', 'THB', 'IDR', 'MYR', 'PHP', 'ZAR', 'MXN', 'BRL', 'JPY'];
  const rank = (c) => { const i = RANK.indexOf(c); return i < 0 ? RANK.length - 1.5 : i; };
  const cnh = (c) => (c === 'CNY' ? 'CNH' : c);
  const pair = (a, b) => { a = cnh(a); b = cnh(b); return a === b ? '' : (rank(a) <= rank(b) ? a + b : b + a); };
  const isPair = (s) => /^[A-Z]{6}$/.test(s) && (CUR[s.slice(0, 3)] || s.startsWith('CNY')) && (CUR[s.slice(3)] || s.endsWith('CNY'));
  // Yields and swaps: US10Y is a yield, SG5YS a swap rate, US2Y10Y a curve.
  const LAND = { US: /\bU\.?S\.?(?![\w])|\bTreasur(?:y|ies)\b|\bAmerica/, JP: /\bJapan|\bJGBs?\b|\bTokyo\b/, DE: /\bGerman|\bBunds?\b/, EU: /\b[Ee]uro[- ](?:area|zone|\d)|\bEuribor\b/, UK: /\bUK\b|\bBritain|\bBritish|\b[Gg]ilts?\b|\bSONIA\b/, FR: /\bFrance|\bFrench|\bOATs?\b/, IT: /\bItal|\bBTPs?\b/, ES: /\bSpain|\bSpanish/,
    KR: /\bKorea/, SG: /\bSingapore|\bSORA\b/, CN: /\bChina|\bChinese/, HK: /\bHong Kong/, TW: /\bTaiwan/, IN: /\bIndian?\b/, ID: /\bIndonesia/, MY: /\bMalaysia/, TH: /\bThai/, PH: /\bPhilippine/, AU: /\bAustralia/, NZ: /\bNew Zealand/, CA: /\bCanad/, CH: /\bSwitzerland|\bSwiss/, SE: /\bSwed/, NO: /\bNorw/, HU: /\bHungar/, PL: /\bPoland|\bPolish/, CZ: /\bCzech/, ZA: /\bSouth Africa/, MX: /\bMexic/, BR: /\bBrazil/, CL: /\bChile/, CO: /\bColombia/ };
  const LAND_NAME = { US: 'US', JP: 'Japan', DE: 'Germany', EU: 'Euro area', UK: 'UK', FR: 'France', IT: 'Italy', ES: 'Spain', KR: 'Korea', SG: 'Singapore', CN: 'China', HK: 'Hong Kong', TW: 'Taiwan', IN: 'India', ID: 'Indonesia', MY: 'Malaysia', TH: 'Thailand', PH: 'Philippines', AU: 'Australia', NZ: 'New Zealand', CA: 'Canada', CH: 'Switzerland', SE: 'Sweden', NO: 'Norway', HU: 'Hungary', PL: 'Poland', CZ: 'Czech', ZA: 'South Africa', MX: 'Mexico', BR: 'Brazil', CL: 'Chile', CO: 'Colombia' };
  const YEARS = { one: 1, two: 2, three: 3, five: 5, seven: 7, ten: 10, twenty: 20, thirty: 30, forty: 40 };
  const TENOR = /\b(one|two|three|five|seven|ten|twenty|thirty|forty|\d{1,2})[- ]?(?:year|yr|Y)\b(?![- ](?:high|low|average|range|record|window|contract|minimum|maximum|history|percentile))(?!s? (?:ago|high|low|minimum|maximum))/gi;
  const CCY_LAND = { USD: 'US', EUR: 'EU', GBP: 'UK', JPY: 'JP', AUD: 'AU', NZD: 'NZ', CAD: 'CA', CHF: 'CH', SGD: 'SG', KRW: 'KR', TWD: 'TW', INR: 'IN', IDR: 'ID', MYR: 'MY', THB: 'TH', PHP: 'PH', CNY: 'CN', HKD: 'HK', SEK: 'SE', NOK: 'NO', HUF: 'HU', PLN: 'PL', CZK: 'CZ', ZAR: 'ZA', MXN: 'MX', CLP: 'CL', COP: 'CO' };
  const RATE_ID = { BOND: 'US30Y', ULTRA: 'US30Y', ULTRA10: 'US10Y', DFII10: 'US10YR', T10YIE: 'US10YB', JGB10Y: 'JP10Y', EUR10Y_AAA: 'EU10Y' };

  const BY_ID = new Map(Object.entries(M).flatMap(([code, [, ids]]) => ids.split(' ').filter(Boolean).map((id) => [id, code])));
  // The code of a ticker as a tab or a chart link writes it; '' when it is not one market.
  function codeOf(id) {
    const s = String(id || '').trim().toUpperCase().replace('/', '');
    if (isPair(s)) return pair(s.slice(0, 3), s.slice(3));
    if (BY_ID.has(s)) return BY_ID.get(s);
    if (M[s]) return s;
    if (RATE_ID[s]) return RATE_ID[s];
    if (CUR[cnh(s)]) return pair(s, 'USD');
    let m = /^([A-Z]{2})\d{1,2}Y\d{1,2}Y$/.exec(s); if (m && LAND[m[1]]) return s;
    m = /^UST(\d{1,2})Y?(?:_FUT)?$/.exec(s); if (m) return `US${m[1]}Y`;
    m = /^CRV_([A-Z]{2})_(GOV|OIS|IRS|REAL|BE)_(\d{1,2})Y$/.exec(s); if (m) return `${m[1]}${m[3]}Y${{ GOV: '', OIS: 'S', IRS: 'S', REAL: 'R', BE: 'B' }[m[2]]}`;
    m = /^([A-Z]{2})(\d{1,2})Y[SRB]?$/.exec(s); if (m && LAND[m[1]]) return s;
    m = /^([A-Z]{3})(\d{1,2})Y(?!SPREAD)[A-Z]+\d*[A-Z]*$/.exec(s); if (m && CCY_LAND[m[1]]) return `${CCY_LAND[m[1]]}${m[2]}YS`;
    return '';
  }
  function nameOf(code) {
    if (M[code]) return M[code][0];
    if (isPair(code)) return `${code.slice(0, 3)}/${code.slice(3)}`;
    let m = /^([A-Z]{2})(\d+)Y(\d+)Y$/.exec(code); if (m) return `The ${LAND_NAME[m[1]] || m[1]} ${m[2]}s${m[3]}s curve`;
    m = /^([A-Z]{2})(\d+)Y([SRB]?)$/.exec(code);
    return m ? `The ${LAND_NAME[m[1]] || m[1]} ${m[2]}-year ${{ '': 'yield', S: 'swap rate', R: 'real yield', B: 'breakeven' }[m[3]]}` : code;
  }

  // Every market a text names, in reading order. `weak` ones are guesses (a bare "the dollar") and come last.
  function find(text) {
    let s = String(text || ''); const hits = [], weak = [];
    const blank = (i, n) => { s = s.slice(0, i) + '\u0001'.repeat(n) + s.slice(i + n); };
    const each = (re, fn) => { const g = new RegExp(re.source, re.flags.replace('g', '') + 'g'); for (const m of s.matchAll(g)) if (m[0] && !s.slice(m.index, m.index + m[0].length).includes('\u0001')) fn(m); };
    // Curves and yields first: "US 2s10s", "Singapore's five-year swap rate", "Germany 10Y yield".
    each(/\b(\d{1,2})s\/?(\d{1,2})s\b/, (m) => hits.push([m.index, nearLand(s, m.index, m[0].length) + `${m[1]}Y${m[2]}Y`]));
    each(/\bUS(\d{1,2})Y(\d{1,2})Y\b/, (m) => { hits.push([m.index, m[0]]); blank(m.index, m[0].length); });
    each(/\b(US|JP|DE|EU|UK|KR|SG|CN|FR|IT|AU|TW)(\d{1,2})Y\b/, (m) => { hits.push([m.index, m[0]]); blank(m.index, m[0].length); });
    each(TENOR, (m) => {
      const n = YEARS[m[1].toLowerCase()] || +m[1], after = s.slice(m.index + m[0].length, m.index + m[0].length + 45).split(/[;.]/)[0];
      if (![1, 2, 3, 5, 7, 10, 20, 30, 40].includes(n) || !/yield|swap|bond|rate|Treasur|[Gg]ilt|Bund|JGB|note|real|breakeven|auction|SORA|SOFR/.test(after + s.slice(Math.max(0, m.index - 30), m.index))) return;
      const land = nearLand(s, m.index, m[0].length); if (!land) return;
      const kind = /^[^,]{0,22}\bswap/.test(after) && !/^[^,]{0,22}\bswap spread/.test(after) ? 'S' : /^[- ]?real\b/.test(after) ? 'R' : /^[^,]{0,8}breakeven/.test(after) ? 'B' : '';
      hits.push([m.index, `${land}${n}Y${kind}`]); if (kind === 'S') weak.push([m.index, `${land}${n}Y`]);
    });
    for (const [code, [, , re]] of Object.entries(M)) each(re, (m) => { hits.push([m.index, code]); blank(m.index, m[0].length); });
    // Currencies: a pair as a ticker, two currencies set against each other, then one alone.
    each(/\b([A-Z]{3})[/-]?([A-Z]{3})\b/, (m) => { if (isPair(m[1] + m[2])) { hits.push([m.index, pair(m[1], m[2])]); blank(m.index, m[0].length); } });
    const seen = [];
    for (const [c, re] of Object.entries(CUR)) each(re, (m) => { seen.push({ c, i: m.index, n: m[0].length }); blank(m.index, m[0].length); });
    seen.sort((a, b) => a.i - b.i);
    for (let i = 0; i < seen.length; i++) {
      const a = seen[i], b = seen[i + 1], gap = b ? String(text).slice(a.i + a.n, b.i) : '';
      if (b && a.c !== b.c && gap.length <= 34 && (/^\s?[/-]\s?$/.test(gap) || /^[^,;.]*\b(?:against|versus|vs|per|to) (?:the |a )?$/.test(gap))) { hits.push([a.i, pair(a.c, b.c)]); i++; continue; }
      if (a.c === 'USD') weak.push([a.i, 'DXY']); else hits.push([a.i, pair(a.c, 'USD')]);
    }
    if (LAND.US.test(text) && /\bTreasur(?:y|ies)\b/.test(text)) weak.push([text.length, 'US10Y']);
    const order = (list) => list.sort((a, b) => a[0] - b[0]).map((x) => ({ at: x[0], code: x[1] })).filter((x) => x.code);
    return { hits: order(hits), weak: order(weak) };
  }
  function nearLand(s, i, n) {
    let best = '', gap = 90;
    for (const [c, re] of Object.entries(LAND)) for (const m of s.matchAll(new RegExp(re.source, 'g'))) {
      const d = m.index < i ? i - m.index - m[0].length : (m.index - i - n) + 25; // the country normally stands before
      if (d < gap) { gap = d; best = c; }
    }
    return best;
  }
  const uniq = (list) => [...new Set(list.filter(Boolean))];
  const codesOf = (text) => { const f = find(text); return uniq([...f.hits, ...f.weak].map((x) => x.code)); };

  // The market of a Movers row, from its name there. A spread, a forward contract or a gauge is not the market it names.
  const MOVER = { 'US high yield spread': 'USHY', 'US investment grade spread': 'USIG', 'Indonesia Jakarta': 'JKSE', 'Mexico IPC': 'MEXBOL', 'South Africa All Share': 'JSE', 'Thailand SET': 'SET', 'India 5Y OIS': 'IN5YS' };
  function moverOf(name) {
    if (MOVER[name]) return MOVER[name];
    if (/^[A-Z]{3}\/[A-Z]{3}$/.test(name)) return codeOf(name);
    if (/\bspread\b|, December|\bdispersion\b|VSTOXX|VXSLV|VXHYG|Kansas/.test(name)) return '';
    const last = name.split(' ').pop(); if (M[last]) return last;
    const all = codesOf(name); return all.find((c) => /\dY/.test(c)) || all[0] || '';
  }

  // Asia flows has one row for each kind of investor.
  const FLOWS = [['kr', /\bKorea|\bKOSPI|\bKOSDAQ|\bSamsung\b|\bSK Hynix\b|\bwon\b/], ['tw', /\bTaiwan|\bTAIEX|\bTSMC\b|\bNT\$/], ['jp', /\bJapan|\bNikkei\b|\bTOPIX\b|\bJGB/], ['in', /\bIndia|\bNifty\b|\brupee/], ['hk', /\bsouthbound\b|\bHong Kong\b|\bHang Seng\b/i], ['vn', /\bVietnam|\bHanoi\b/], ['ph', /\bPhilippine/]];
  function flowsOf(text) {
    const at = FLOWS.map(([c, re]) => [text.search(re), c]).filter((x) => x[0] >= 0).sort((a, b) => a[0] - b[0]);
    const bond = /\bbonds?\b|\bdebt\b|\bJGB/i.test(text), retail = /\bretail\b|\bindividuals?\b|\bhouseholds?\b/i.test(text), inst = /\binstitution/i.test(text), foreign = /\bforeign|\boverseas\b/i.test(text);
    return uniq(at.flatMap(([, c]) => c === 'kr' ? [/US (?:shares|stocks|equit)|\bseohak\b/i.test(text) && !foreign && 'kr_res_us_equity', /\bKOSDAQ\b/i.test(text) && !/\bKOSPI\b/i.test(text) && 'kr_foreign_kosdaq', !foreign && retail && 'kr_retail_kospi', !foreign && inst && 'kr_inst_kospi', 'kr_foreign_kospi']
      : c === 'jp' ? (/\bJapanese (?:investors|residents|insurers|lifers)\b/i.test(text) ? [bond ? 'jp_res_bonds' : 'jp_res_equity'] : [bond ? 'jp_nonres_bonds' : 'jp_nonres_equity'])
      : c === 'in' ? [bond ? 'in_fpi_debt' : 'in_fpi_equity'] : [{ tw: 'tw_foreign', hk: 'hk_southbound', vn: 'vn_foreign', ph: 'ph_foreign' }[c]]));
  }

  // ---------- which market a link speaks of ----------
  // Words that mark the part of a sentence the tab's figure stands in.
  const HINT = {
    attention: /\bsessions?\b|\btenth\b|\bdecile\b|\bstays?\b|\bstreak\b|\bstraight\b|\breversal\b/i, seasonality: /\bseason|\bof the (?:past|last) \d+ years\b|\byears?\b.*\b(?:rose|fell|median)\b/i, cftc: /\bspeculat|\bCFTC\b|\bnet (?:long|short)|\bpositioning\b|\bhedge funds?\b/i,
    vol: /\bvol(?:atility)?\b|\bimplied\b|\breali[sz]ed\b|\bcalls?\b|\bputs?\b|\bstraddle\b/i, drivers: /\bmodel\b|\bdrivers?\b|\bexplain/i,
  };
  function choose(tab, { text, at, len = 0, chart = '', head = '' }) {
    if (tab === 'asiaflows') {
      const [a, b] = sentence(text, at);
      return uniq([...flowsOf(text.slice(a, b)), ...flowsOf(head), ...flowsOf(text)]).slice(0, 6);
    }
    const weak = [], own = [];
    const strong = (t) => { const f = find(t); weak.push(...f.weak.map((x) => x.code)); return f.hits; };
    if (at >= 0) {
      own.push(...strong(text.slice(at, at + len)).map((x) => x.code));
      const read = ([from, to]) => {
        const part = text.slice(from, to), hits = strong(part), clauses = [];
        let i = 0;
        for (const m of [...part.matchAll(/[;—]|,? (?:while|whereas|yet|but) /g), { index: part.length, 0: '' }]) { clauses.push([i, m.index]); i = m.index + m[0].length; }
        const here = at - from, inside = ([x, y]) => hits.filter((h) => h.at >= x && h.at < y).map((h) => h.code);
        const near = HINT[tab] ? clauses.filter(([x, y]) => HINT[tab].test(part.slice(x, y)) && inside([x, y]).length).sort((p, q) => gap(p, here) - gap(q, here)) : [];
        return [...near.flatMap(inside), ...hits.map((h) => h.code)];
      };
      const mine = sentence(text, at), got = read(mine);
      // Movers speaks in "times normal": a sentence without it does not carry its figure, so the entry's own market goes first.
      if (tab === 'movers' && !/\btimes (?:(?:a|its|their|the) )?(?:normal|usual)\b/i.test(text.slice(...mine))) own.push(...strong(head).map((x) => x.code));
      own.push(...got);
      if (!got.length && mine[0] > 0) own.push(...read(sentence(text, mine[0] - 1)));
    }
    return uniq([...own, ...strong(head).map((x) => x.code), codeOf(chart), ...strong(text).map((x) => x.code), ...weak]).slice(0, 8);
  }
  const gap = ([a, b], i) => (i < a ? a - i : i >= b ? i - b : 0);
  function sentence(text, at) {
    at = Math.max(0, Math.min(at, text.length));
    let from = 0, to = text.length;
    for (const m of text.matchAll(/(?<!\b(?:U\.S|U\.K|No|vs|Mr|Ms|Dr|St|approx))[.!?]["”’)]*(?=\s+["“‘(]?[A-Z0-9]|\s*$)|\n/g)) {
      const end = m.index + m[0].length;
      if (end <= at) from = end; else { to = end; break; }
    }
    return [from, to];
  }

  const HOME = 'https://macro-desk-lake.vercel.app';
  function deskTab(a) {
    let u; try { u = new URL(a.href, location.href); } catch { return null; }
    if (![location.origin, HOME].includes(u.origin) || u.pathname !== '/' || u.searchParams.has('view') || u.searchParams.has('study') || u.searchParams.has('at')) return null;
    return /^[a-z0-9]{1,20}$/.test(u.searchParams.get('tab') || '') ? u : null;
  }
  const BLOCKS = 'p,li,h1,h2,h3,h4,h5,h6,tr,div,summary,br', ASIDE = '.gt-meta,.tt-src,small,button,figure,iframe';
  // An entry's text with the place of every link in it. Its small line and its Sources box stand apart.
  function readEntry(entry) {
    const at = new Map(); let text = '', last = null;
    (function walk(n) {
      for (const c of n.childNodes) {
        if (c.nodeType === 3) text += c.nodeValue.replace(/\s+/g, ' ');
        else if (c.nodeType === 1 && !c.matches(ASIDE)) {
          if (c.nodeName === 'A') at.set(c, text.length);
          const block = c.matches(BLOCKS);
          if (block && text && !text.endsWith('\n')) text += '\n';
          walk(c); last = c;
          if (block && !text.endsWith('\n')) text += '\n';
        }
      }
    })(entry);
    const head = (entry.querySelector('h1,h2,h3,h4,summary b,p b,b')?.textContent || '').trim();
    const chart = [...entry.querySelectorAll('a[href*="chart="]')].map((a) => /[?&]chart=([A-Z0-9_]{1,32})/.exec(a.getAttribute('href'))?.[1]).find(Boolean) || '';
    return { text, at, head, chart };
  }
  const entryOf = (a) => a.closest('article,.tt-item,li') || a.closest('p') || a.parentElement;
  function dress(root) {
    const seen = new Map();
    const about = (entry) => { if (!seen.has(entry)) seen.set(entry, { ...readEntry(entry), done: new Map() }); return seen.get(entry); };
    const links = [...(root?.querySelectorAll('a[href*="tab="]') || [])].map((a) => ({ a, u: deskTab(a) })).filter((x) => x.u);
    const aside = ({ a }) => !!a.closest(ASIDE);
    for (const x of [...links.filter((l) => !aside(l)), ...links.filter(aside)]) {
      const tab = x.u.searchParams.get('tab'), e = about(entryOf(x.a)), at = e.at.has(x.a) ? e.at.get(x.a) : -1;
      let codes = at < 0 && e.done.get(tab);
      if (tab === 'attention' && /\b(?:upcoming|calendar|next 2 days)\b/i.test(x.a.textContent)) codes = ['UPCOMING'];
      // "Watch tab" under the entry on the days ahead means the calendar, not the attention list.
      if (tab === 'attention' && /\bwatch\b/i.test(x.a.textContent) && /^\W*(?:\d+\W+)?days ahead\b/i.test(e.head)) codes = ['UPCOMING'];
      if (!codes) codes = choose(tab, { ...e, at, len: x.a.textContent.length });
      if (at >= 0 && !e.done.has(tab)) e.done.set(tab, codes);
      if (codes.length) { x.u.searchParams.set('at', codes.join('.')); x.a.setAttribute('href', x.u.href); }
    }
    for (const b of root?.querySelectorAll('[data-gt-go]') || []) {
      const e = about(entryOf(b));
      b.dataset.at = (e.done.get(b.dataset.gtGo) || choose(b.dataset.gtGo, { ...e, at: -1 })).join('.');
    }
  }

  // ---------- landing ----------
  // A writer may put a tab's own ticker in the address (at=UST10Y): it is read as the market's code.
  const parse = (s) => (/^[A-Za-z0-9_.]{1,160}$/.test(s || '') ? uniq(s.split('.').map((c) => codeOf(c) || c)) : []);
  // Where each tab keeps its rows, and the markets of one row.
  const attr = (k) => (r) => [codeOf(r.dataset[k])];
  const TABS = {
    // The plain sentence of an attention row stands in the line above it: he lands on that sentence.
    attention: { rows: 'tr[data-id]', top: (r) => (r.previousElementSibling?.matches('.att-say') ? r.previousElementSibling : r), of: (r) => { const id = (r.dataset.id || '').split('/').pop(); return id.includes('__') ? id.split('__').map(codeOf) : [codeOf(id)]; } },
    movers: { rows: 'tr[data-name]', of: (r) => [moverOf(r.dataset.name)] },
    cftc: { rows: 'tr.click[data-id]', of: attr('id'), all: ['cftcAsset', 'All'] },
    drivers: { rows: 'tr.click[data-k]', of: attr('k'), all: ['drivers.group', 'all'] },
    vol: { rows: 'tr[data-symbol]', of: attr('symbol') },
    asiaflows: { rows: 'tr.click[data-id]', of: (r) => [r.dataset.id] },
    deepdive: { rows: '#feedBody > .card > details', of: (r) => codesOf(r.querySelector('summary')?.textContent), log: (r) => /^\s*call log/i.test(r.querySelector('summary')?.textContent) },
    research: { rows: 'article[data-linked]', of: () => ['LINK'] },
  };
  // The row of the first code that has one. A row about that market alone goes before a pair.
  function match(tab, codes, root = document) { return found(tab, codes, root)?.r || null; }
  function found(tab, codes, root = document) {
    const t = TABS[tab], rows = [...root.querySelectorAll(t.rows)].map((r) => ({ r, of: t.of(r) }));
    for (const c of codes) {
      const hit = rows.filter((x) => x.of.includes(c)).sort((a, b) => (tab === 'deepdive' ? 0 : a.of.length - b.of.length))[0];
      if (hit) return { r: hit.r, c };
    }
    // A deep dive may treat the market without naming it in its title.
    if (tab === 'deepdive') for (const c of codes) { const hit = rows.find((x) => !t.log(x.r) && codesOf(x.r.textContent).includes(c)); if (hit) return { r: hit.r, c }; }
    return null;
  }

  let trip = 0;
  const tickers = (codes) => codes.map((c) => ({ c, ids: isPair(c) ? [c, ...(c === 'USDCNH' ? ['USDCNY'] : [])] : M[c] ? (M[c][1] || c).split(' ') : [c] }));
  const seasonIds = (codes) => tickers(codes).flatMap((x) => (/^[A-Z]{2}\d+Y$/.test(x.c) ? [x.c, `CRV_${x.c.slice(0, 2)}_GOV_${x.c.slice(2)}`] : x.ids));
  // Before the tab draws: the view that holds the market.
  function ready(tab, codes) {
    if (codes.length) window.MacroDeskAttention?.main?.(tab);
    if (tab === 'attention' && codes[0] !== 'UPCOMING') window.MacroDeskAttentionTab?.openList?.();
    if (tab === 'vol') { const ids = tickers(codes).flatMap((x) => x.ids); if (ids.length) window.MacroDeskAttention?.aim?.('vol', { id: ids[0], x: { snapshot: ids } }); }
    if (tab === 'seasonality') window.MacroDeskSeasonality?.aim?.(seasonIds(codes));
    if (tab === 'technicals' && codes.length) window.MacroDeskAttention?.aim?.('technicals', { id: tickers(codes)[0].ids[0], ids: tickers(codes).flatMap((x) => x.ids), x: {}, said: (id) => (id ? other(tab, codes, codeOf(id)) : note(tab, codes)) });
    if (tab === 'hybrid' && codes.length > 1) { const [a, b] = tickers(codes).map((x) => x.ids[0]); window.MacroDeskAttention?.aim?.('hybrid', { id: `${a}__${b}`, x: { a, b } }); }
  }
  async function land(tab, codes, d) {
    const my = ++trip, here = () => my === trip && d.tab() === tab;
    document.querySelector('.dl-note')?.remove();
    if (!codes.length || codes[0] === 'UPCOMING') return;
    if (tab === 'movers') { // its rows are filtered by group: Movers opens the group of the market itself
      const rows = await window.MacroDeskMoves?.list?.().catch(() => []) || [];
      if (!here()) return;
      const c = codes.find((x) => rows.some((r) => moverOf(r.name) === x)), name = c && rows.find((r) => moverOf(r.name) === c).name;
      if (c) other(tab, codes, c);
      if (name) { window.MacroDeskMoves.aim(name); d.redraw(); }
      else if (rows.length) note(tab, codes);
      if (!name) return;
      return keep(() => [...document.querySelectorAll('tr[data-name]')].find((r) => r.dataset.name === name), here);
    }
    if (tab === 'seasonality') { // one market fills its deep dive: the title of that market
      const ids = seasonIds(codes), at = () => window.MacroDeskSeasonality?.shown?.();
      return keep(() => (ids.includes(at()) && document.querySelector('#ssBody h3')) || null, here, () => note(tab, codes), () => !!document.querySelector('#ssBody') && !ids.includes(at()));
    }
    if (!TABS[tab]) return;
    let seen = 0, widened = !TABS[tab].all;
    let told = false;
    return keep(() => { const hit = found(tab, codes); if (hit && !told) { told = true; other(tab, codes, hit.c); } if (!hit) return null;
      const top = TABS[tab].top?.(hit.r) || hit.r; if (top !== hit.r) { top.classList.add('dl-mark'); hit.r.classList.add('dl-mark'); } return top; }, here, () => note(tab, codes), () => {
      if (!document.querySelector(TABS[tab].rows) || ++seen < 6) return false;
      if (widened) return true;
      widened = true; seen = 0; d.store(...TABS[tab].all); d.redraw(); return false; // a filter he left on may hide the row
    });
  }
  // Wait for the row, then hold it in place while the page above it still grows. His own touch ends the hold.
  async function keep(find, here, none, gone, high = false) {
    let el = null;
    for (let i = 0; i < 200 && !el; i++) {
      if (!here()) return;
      if ((el = find())) break;
      if (gone?.()) return none?.();
      await new Promise((r) => setTimeout(r, 150));
    }
    if (!el) return;
    const point = () => { for (let x = el; x; x = x.parentElement) if (x.nodeName === 'DETAILS') x.open = true; window.MacroDeskAttention?.reveal?.(el.nodeName === 'DETAILS' ? el.querySelector('summary') : el);
      if (high) window.scrollBy?.({ top: top() - (document.querySelector('.topbar')?.getBoundingClientRect().bottom || 0) - 12, behavior: 'instant' }); }; // a long summary reads from its first line
    const top = () => (el.nodeName === 'DETAILS' ? el.querySelector('summary') : el).getBoundingClientRect().top;
    point();
    let want = top();
    const align = () => {
      if (!here()) return letGo();
      if (!el.isConnected) { const again = find(); if (!again) return; el = again; point(); want = top(); return; }
      if (Math.abs(top() - want) > 2) { point(); want = top(); }
    };
    const tick = setInterval(align, 200), EV = ['wheel', 'touchstart', 'pointerdown', 'keydown'];
    const letGo = () => { clearInterval(tick); clearTimeout(end); EV.forEach((k) => window.removeEventListener(k, letGo, true)); };
    const end = setTimeout(letGo, 6000);
    EV.forEach((k) => window.addEventListener(k, letGo, { capture: true, passive: true }));
  }
  // A show in the YouTube or Podcast digest (owner's ask, 1 Jan 2027: "it can go into that YouTube or podcast tab. Where the bigger digest ...
  // can be seen. And there ... I can click and open the main show itself"). The key is the video's id on YouTube or the episode's number at Apple.
  const SHOW = /^(?:[\w-]{11}|\d{9,14})$/;
  const keyOf = (a) => { try { const u = new URL(a.href); return /(^|\.)youtu\.be$/.test(u.hostname) ? u.pathname.slice(1, 12) : /(^|\.)youtube\.com$/.test(u.hostname) ? u.searchParams.get('v') || '' : /(^|\.)apple\.com$/.test(u.hostname) ? u.searchParams.get('i') || '' : ''; } catch { return ''; } };
  // Its fullest summary on the page: a section headed by it, a section that opens with it, the numbered section of its line in the take, or that line.
  function showSpot(key, root = document.querySelector('#feedBody')) {
    const links = [...(root?.querySelectorAll('a[href]') || [])].filter((a) => keyOf(a) === key);
    if (!links.length) return null;
    const first = (box) => [...box.querySelectorAll('a[href]')].find(keyOf);
    for (const a of links) { const h = a.closest('h2,h3,h4'); if (h && first(h) === a) return { el: h, a }; }
    for (const a of links) { const d = a.closest('details'); if (d && [...d.querySelectorAll('a[href]')].every((x) => !keyOf(x) || keyOf(x) === key)) return { el: d, a }; }
    for (const a of links) {
      const no = /^\s*(\d+)\.\s/.exec(a.closest('p,li')?.textContent || '')?.[1];
      const d = no && a.closest('p,li').querySelector('a[href]') === a && a.href.includes('apple.com') && [...root.querySelectorAll('details')].find((x) => new RegExp(`^\\s*${no}\\.\\s`).test(x.querySelector('summary')?.textContent || ''));
      if (d) return { el: d, a };
    }
    return { el: links[0].closest('.sl-item') || links[0].closest('p,li') || links[0], a: links[0] };
  }
  const openShow = (href) => { const a = document.createElement('a'); a.href = href; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = 'Open the show itself'; return a; };
  function landShow(tab, key) {
    if (!SHOW.test(key || '')) return;
    const my = ++trip, here = () => my === trip && desk.tab() === tab, body = () => document.querySelector('#feedBody');
    let seen = 0;
    const say = (...x) => { document.querySelector('.dl-note')?.remove(); const p = document.createElement('p'); p.className = 'dl-note note'; p.setAttribute('role', 'status'); p.append(...x); return p; };
    return keep(() => {
      const hit = showSpot(key); if (!hit) return null;
      if (!document.querySelector('.dl-note')) {
        const p = say(hit.el.closest('.sl-shows') ? "Codex's summary of the show you came for. Opus has not checked it. " : 'The summary of the show you came for. ', openShow(hit.a.href));
        (hit.el.nodeName === 'DETAILS' ? hit.el.querySelector('summary') : hit.el).after(p);
        if (hit.el.nodeName !== 'DETAILS') hit.el.classList.add('dl-mark');
      }
      return hit.el;
    }, here, () => { const p = say('This show is not in the summaries of this page. '); if (key.length === 11 && !/^\d+$/.test(key)) p.append(openShow(`https://youtu.be/${key}`)); body()?.before(p); },
    () => !!body()?.querySelector('details,.empty,.sl') && ++seen > 6, true);
  }

  // The market of the link has no row but another one of the same entry has: say which one this is.
  const kin = (a, b) => a === b || (/^[A-Z]{2}\d+Y/.test(a) && a.slice(0, 2) === b.slice(0, 2) && /^[A-Z]{2}\d+Y/.test(b)); // yield and swap of one country
  function other(tab, codes, c) {
    if (kin(codes[0], c) || tab === 'asiaflows' || tab === 'research' || tab === 'deepdive') return;
    note(tab, codes, `${nameOf(c)}, from the same entry, is marked here.`);
    const p = document.querySelector('.dl-note'), x = document.createElement('button'); // he lands lower down, so it stays in sight
    x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', 'Close'); x.onclick = () => p.remove(); p?.classList.add('dl-float'); p?.append(x);
  }
  function note(tab, codes, more = '') {
    document.querySelector('.dl-note')?.remove();
    const name = tab === 'asiaflows' ? 'That flow' : nameOf(codes[0]), p = document.createElement('p');
    p.className = 'dl-note note'; p.setAttribute('role', 'status');
    p.append(`${name[0].toUpperCase() + name.slice(1)} ${tab === 'attention' ? 'is not on the attention list right now. The list changes every day.' : 'has no row of its own on this page.'} ${more}`.trim());
    const next = tab === 'attention' ? ['technicals', 'Technicals'] : ['movers', 'asiaflows'].includes(tab) ? null : ['movers', 'Movers'];
    if (next) {
      const a = document.createElement('a'); a.href = `/?tab=${next[0]}&at=${encodeURIComponent(codes.join('.'))}`; a.textContent = `See it in ${next[1]}`;
      a.onclick = (e) => { if (e.metaKey || e.ctrlKey) return; e.preventDefault(); go(next[0], codes.join('.')); };
      p.append(' ', a);
    }
    const body = document.querySelector('#scoresBody'); body?.parentElement?.insertBefore(p, body);
  }

  let desk = null;
  const start = (d) => { desk = d; };
  // From a button inside the dashboard.
  function go(tab, at) {
    if (!desk) return;
    document.querySelector('.dl-note')?.remove();
    const codes = parse(at); ready(tab, codes); window.scrollTo?.(0, 0); desk.goTab(tab); land(tab, codes, desk);
  }
  // From the address: before() ahead of the first draw, after() behind it.
  function open(tab, at) { const codes = parse(at); ready(tab, codes); return () => land(tab, codes, desk); }
  // Another tab ends the search for the row and takes the note away.
  document.addEventListener('click', (e) => { if (e.target.closest?.('[data-tab]')) { trip++; document.querySelector('.dl-note')?.remove(); } });

  window.MacroDeskLinks = { dress, start, go, open, landOn: (tab, codes) => land(tab, codes, desk), landShow, isShow: (k) => SHOW.test(k || ''), showIn: (html, k) => { const d = new DOMParser().parseFromString(html || '', 'text/html'); return !!showSpot(k, d.body); }, _test: { showSpot, keyOf, find, codesOf, codeOf, choose, flowsOf, match, nameOf, parse, moverOf } };
})();
