#!/usr/bin/env python3
"""python3 outside.py data.json OUT_DIR [check_links.py]   every outside link of both News pages, the closed lists and the research cards too.
The judging is check_links.py of the News tools (project files, gemini_race/six_writers/tools): it opens an address once, asks YouTube and X
through their own embed addresses, and never works around a site that turns programs away. Here the pages are only cut into pieces it reads.
OUT_DIR/outside.tsv: verdict, places, link, words, title, note. GONE = nothing there, asked twice. LOOK on a numbered item = it opens but is a front page
or does not speak of the item. In the closed list one line is too short to compare, so there only GONE and a front page count."""
import html, json, os, re, subprocess, sys, time, urllib.parse
data, out = sys.argv[1:3]; tool = sys.argv[3] if len(sys.argv) > 3 else '/mnt/project-files/gemini_race/six_writers/tools/check_links.py'
D = json.load(open(data, encoding='utf-8')); os.makedirs(out, exist_ok=True); names = []; total = set()
A = re.compile(r'<a\b[^>]*?href="(https?://[^"]+)"[^>]*>(.*?)</a>', re.S)
for p in D['pages']:
    t = (p.get('intro') or '') + ''.join(f'<h3>{s.get("title") or ""}</h3>' + (s.get('html') or '') for s in p.get('sections') or [])
    f = os.path.join(out, p['source'].split('_')[0] + '_page.html'); rows = []; k = 0
    for b in re.split(r'(?=<p\b|<li\b|<tr\b|<h[1-4]\b|<article\b|<summary\b)', t):
        L = []
        for h, w in A.findall(b):
            h = html.unescape(h)
            if 'macro-desk-lake' in h:
                m = re.search(r'#card=(.+)$', h)  # a card carries its own sources
                try: L += [(u, n) for n, u in (json.loads(urllib.parse.unquote(m[1])).get('s') or [])] if m else []
                except ValueError: print('LOOK: a research card cannot be read:', h[:90])
            else: L.append((h, w))
        if not L: continue
        words = re.sub(r'<[^>]+>', ' ', b); m = re.match(r'\s*(\d+)\.\s', html.unescape(words)); k += 1
        n = int(m[1]) if m and len(words) > 500 else 1000 + k; total |= {u for u, _ in L}
        rows.append(f'<p><b>{n}. {html.escape(html.unescape(words))}</b>' + ''.join(f'<a href="{html.escape(u)}">{re.sub("<[^>]+>", "", w)}</a>' for u, w in L) + '</p>')
    open(f, 'w', encoding='utf-8').write('\n'.join(rows)); names.append(f)
raw = os.path.join(out, 'outside_raw.tsv'); r = subprocess.run([sys.executable, tool, raw, *names], capture_output=True, text=True)
if r.returncode: sys.exit('LOOK: the outside links were not checked: ' + r.stderr[-400:])
R = [l.rstrip('\n').split('\t') for l in open(raw, encoding='utf-8')]; c = {}
gone = {x[2]: x for x in R if x[0] == 'GONE'}
if gone:  # a page can be away for a minute: ask once more before calling it dead
    time.sleep(45); f, raw2 = os.path.join(out, 'again_page.html'), raw + '.again'
    open(f, 'w', encoding='utf-8').write('\n'.join(f'<p><b>{1000 + i}. x</b><a href="{html.escape(u)}">x</a></p>' for i, u in enumerate(gone)))
    r = subprocess.run([sys.executable, tool, raw2, f], capture_output=True, text=True)
    if r.returncode: print('LOOK: the second try did not run, GONE rests on one try:', r.stderr[-200:])
    else:
        for y in (l.rstrip('\n').split('\t') for l in open(raw2, encoding='utf-8')):
            if y[2] in gone and y[0] != 'GONE': x = gone[y[2]]; x[0], x[4], x[5] = ('OPENS' if y[0] == 'LOOK' else y[0]), y[4], 'away at the first try'
for x in R:
    if x[0] == 'LOOK' and all(int(w.split()[-1]) >= 1000 for w in x[1].split(', ')) and 'FRONT PAGE' not in x[5]: x[0] = 'OPENS'
    c[x[0]] = c.get(x[0], 0) + 1
open(os.path.join(out, 'outside.tsv'), 'w', encoding='utf-8').writelines('\t'.join(x) + '\n' for x in R)
print(len(total), 'outside links:', c)
for x in R:
    if x[0] in ('GONE', 'LOOK'): print(' | '.join([x[0], x[1], x[2], x[3][:60], x[4][:80], x[5]]))
