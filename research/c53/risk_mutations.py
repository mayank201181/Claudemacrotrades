"""Run with Python 3 and Node 24 in a clean C53 tests checkout. Pass a scratch directory. For C06, pass the first run directory and dependency root."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

P, G, H = '_shared/parse.ts', '_shared/gemini.ts', 'dash-ingest/index.ts'
changes = [
    (P, 'Number(part[1]) > 1', 'Number(part[1]) > 2'),
    (P, "new Date(d).toISOString().slice(0, 10) === d", "true"),
    (P, 'if (!a) return b != null;', 'if (!a) return false;'),
    (P, "(m[2] ?? '00').padStart(2, '0')", "(m[2] ?? '00')"),
    (P, 'trades.push(cur);', 'trades.unshift(cur);'),
    (P, "l.startsWith('THESIS:')", "l.startsWith('THESIS=')"),
    (G, 'text.slice(start.index!, next)', 'text.slice(start.index!)'),
    (G, 'spotRef - entry : 0', 'entry - spotRef : 0'),
    (H, 'cur?.gmail_id === msg.id', 'cur?.gmail_id !== msg.id'),
    (H, 'where excluded.sent_at >=', 'where excluded.sent_at <='),
    (H, 'if (current && n === 0)', 'if (current)'),
    (H, 'if (current && n === 0)', 'if (current && n === 0 && dg.trade_block)'),
    (H, 'parseEmailTested(dg.trade_block, dg.model, dg.d));',
        'parseEmailTested(dg.trade_block, dg.model, dg.d)).catch(() => {});'),
    (H, 'for (const m of (data.messages as Json[] | undefined) ?? [data]) out.push(...await atomically((tx) => writeThread(tx, { messages: [m] })));',
        'out.push(...await atomically((tx) => writeThread(tx, data)));'),
    (H, "await tx`select pg_advisory_xact_lock(hashtext('dash.ingest_book_digest'))`;", 'void 0;'),
    (H, 'Date.now() + 8 * 3600000', 'Date.now()'),
    (H, 'if (isOlderBook(tb.updated, held?.updated))', 'if (false)'),
    (H, 'on conflict (model, pid, d) do nothing', 'on conflict (model, pid, d) do update set mark = excluded.mark'),
    (H, 'stamp >= held.updated', 'stamp <= held.updated'),
    (H, 'ADMIN FLAGS[', 'UNUSED HEADING['),
]

# Optional second pass over the same copies. C06 has nine direct parser checks
# plus browser cases. Select only the parser checks, never loading the site.
if len(sys.argv) == 3:
    runs, deps = (Path(x).resolve() for x in sys.argv[1:])
    suite = Path('research/c06/feeds.test.cjs')
    chosen = ('^(a partial card|an explicit missed|a two-leg|HTML entity variants|'
              'the subject edition|a rationale ending|terminal status words|'
              'the whole instrument header|a missing or impossible subject)')
    assert runs.name.startswith('c53-mutations-') and (deps / 'tests/node_modules/jsdom').is_dir()
    files = []
    for n in range(len(changes)+1):
        work = runs / str(n)
        assert (work/'new.tap').is_file()
        (work / suite.parent).mkdir(parents=True, exist_ok=True)
        if not (work / suite).exists():
            shutil.copyfile(suite, work / suite)
        assert (work / suite).read_bytes() == suite.read_bytes()
        modules = work / 'tests/node_modules'
        if not modules.exists():
            modules.symlink_to(deps / 'tests/node_modules', target_is_directory=True)
        assert modules.resolve() == (deps / 'tests/node_modules').resolve()
        files.append(work / suite)
    result = subprocess.run(['node', '--test', '--test-isolation=none', '--test-concurrency=1',
                             '--test-reporter=tap', '--test-name-pattern=' + chosen, *files],
                            cwd=runs, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (runs/'c06.tap').write_text(result.stdout)
    failed = re.findall(r"location: '.*?/(\d+)/research/c06/feeds.test.cjs:", result.stdout)
    assert f'# tests {9*len(files)}\n' in result.stdout and f'# fail {len(failed)}\n' in result.stdout
    assert '0' not in failed and (result.returncode != 0) == bool(failed)
    print('C06 failures per copy', [failed.count(str(i)) for i in range(len(files))])
    for n in range(1, len(files)):
        folder = runs / str(n)
        origins = re.findall(r"location: '.*?/([^/]+\.test\.ts:\d+):", (folder/'old.tap').read_text())
        origins += re.findall(rf"location: '.*?/{n}/research/c06/(feeds.test.cjs:\d+):", result.stdout)
        ids = re.findall(r'^not ok (\d+) - (?!.*# TODO)', (folder/'new.tap').read_text(), re.M)
        print(n, 'old', origins, 'new', ids)
    sys.exit(0)

root = Path(tempfile.mkdtemp(prefix='c53-mutations-', dir=sys.argv[1])).resolve()
print(root, flush=True)
new = Path('tests/c53_ingest.test.mjs')
sources = Path('supabase/functions')
# Compare all existing shared TypeScript suites that import the ingest modules.
def imports_ingest(path, seen):
    if path in seen:
        return False
    seen.add(path)
    return path.name in {'parse.ts','feeds.ts','gemini.ts','questions.ts'} or any(
        imports_ingest(path.parent / name, seen)
        for name in re.findall(r'''['"]\./([^'"]+\.ts)['"]''', path.read_text()))

old = sorted(p for p in (sources / '_shared').glob('*.test.ts') if imports_ingest(p, set()))
assert len(old) == 7, old
print('Relevant legacy files', [p.name for p in old], flush=True)
for target, before, _ in changes:
    assert (sources / target).read_text().count(before) == 1, before

def run(work, files, log):
    cmd = ['node', '--test', '--test-isolation=none', '--test-concurrency=1',
           '--test-reporter=tap', *files]
    result = subprocess.run(cmd, cwd=work, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (work / log).write_text(result.stdout)
    stats = dict(re.findall(r'^# (tests|fail|todo) (\d+)$', result.stdout, re.M))
    failures = [s for s in re.findall(r'^not ok \d+ - (.+)$', result.stdout, re.M) if '# TODO' not in s]
    assert int(stats['fail']) == len(failures) and (result.returncode != 0) == bool(failures), work
    return stats['tests'], stats['todo'], failures

for n, change in enumerate([None, *changes]):
    work = root / str(n)
    shutil.copytree(sources / '_shared', work / sources / '_shared')
    for path in [sources / H, new]:
        (work / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(path, work / path)
    if change:
        target, before, after = change
        dst = work / sources / target
        dst.write_text(dst.read_text().replace(before, after, 1))
    results = [run(work, old, 'old.tap'), run(work, [new], 'new.tap')]
    if n == 0:
        baseline = [(count,todo) for count,todo,failed in results if not failed]
    assert [(count,todo) for count,todo,_ in results] == baseline, work
    ids = re.findall(r'^not ok (\d+) - (?!.*# TODO)', (work/'new.tap').read_text(), re.M)
    print(n, 'old / new failures', *(len(r[2]) for r in results), 'C53 IDs', ', '.join(ids), flush=True)
