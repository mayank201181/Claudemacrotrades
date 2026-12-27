"""GitHub read-only history for C53. Run from the repository with gh already configured."""
import collections, datetime as dt, json, pathlib, statistics, subprocess, sys, time

W = pathlib.Path(sys.argv[1]).resolve()
if W.is_relative_to(pathlib.Path.cwd()):
    raise SystemExit('Cache must be outside checkout')
W.mkdir(exist_ok=True, parents=True)
repo = 'mayank201181/Claudemacrotrades'
cut = dt.datetime.fromisoformat('2026-12-27T09:50:00Z')
date = dt.datetime.fromisoformat
iso = lambda t: t.isoformat().replace('+00:00', 'Z')

def get(url, key, fields):
    p = W / (key + '.json')
    if p.exists():
        return json.loads(p.read_bytes())
    for attempt in range(5):
        r = subprocess.run(['gh', 'api', '--method', 'GET', 'repos/' + repo + '/' + url,
                            '--jq', fields], stdout=subprocess.PIPE)
        if not r.returncode:
            value = json.loads(r.stdout)
            p.write_text(json.dumps(value))
            return value
        time.sleep(2 ** (1 + attempt))
    raise RuntimeError(url)

def branches():
    refs = {}
    page = 1
    while True:
        batch = get(f'pulls?state=all&sort=created&direction=desc&per_page=100&page={page}',
                    f'pr-{page}', '[.[]|{n:.number, ref:.head.ref, owner:.head.repo.full_name, sha:.head.sha, base:.base.ref, made:.created_at, state, merged_at, closed_at}]')
        for pr in batch:
            if pr['owner'] == repo and date(pr['made']) < cut:
                refs.setdefault(pr['ref'], []).append(pr)
        if len(batch) < 100:
            break
        page += 1
    grouped = collections.defaultdict(list)
    for row in (W / 'heads').read_text().splitlines():
        sha, ref = row.split()
        name = ref.removeprefix('refs/heads/')
        if name == 'main':
            continue
        matches = refs.get(name, [])
        exact = [p for p in matches if p['sha'] == sha]
        item = next(iter(exact or matches), None)
        suffix = ''
        if item:
            suffix = ' #' + str(item['n'])
            if not exact:
                suffix += ' *'
            if item['base'] != 'main':
                suffix += ' (other base)'
        state = ('Open' if not item or not item['closed_at'] or date(item['closed_at']) >= cut
                 else 'Merged' if item['merged_at'] else 'Closed')
        if not item:
            state = 'Open refs without a matching PR'
        grouped[state].append(f'`{name}`{suffix}')
    print('## Remote heads at the audit cut\n')
    print('All heads except `main`, grouped by most recent same-repo PR matching its tip, then by name. '
          'An asterisk means the tip differs. Merged describes the PR, without implying later commits landed. '
          'The last group includes publication and infrastructure branches. No pruning proposed here.\n')
    for key in ['Merged','Closed','Open','Open refs without a matching PR']:
        rows = grouped[key]
        print(f'### {key} ({len(rows)})\n')
        for i in range(0,len(rows),4):
            print('- ' + ', '.join(rows[i:i+4]))
        print()

def runs():
    result = {}
    for i in range(14):
        a = cut - dt.timedelta(days=14-i)
        b = a + dt.timedelta(days=1, seconds=-1)
        field = '{n:.total_count, runs:[.workflow_runs[]|{id,path,event,run_started_at,created_at,updated_at,conclusion,run_attempt,status,head_branch}]}'
        page = 1
        while True:
            block = get('actions/runs?created='+iso(a)+'..'+iso(b)+f'&per_page=100&page={page}',
                        f'runs-{i}-{page}', field)
            assert block['n'] <= 1000
            result.update({r['id']:r for r in block['runs']})
            if page*100 >= block['n']:
                break
            page += 1
    return list(result.values())

def seconds(a,b):
    return (date(b)-date(a)).total_seconds()

def history(all_runs, group):
    by = collections.defaultdict(list)
    for r in all_runs:
        name = r['path'].split('/')[-1]
        if not name.endswith(('.yml','.yaml')):
            continue
        if group == 'cron' and r['event'] != 'schedule':
            continue
        if group == 'related' and r['event'] not in ('workflow_dispatch','workflow_run','workflow_call','repository_dispatch') and not (r['event']=='push' and name in ('desk-jobs-marker.yml','desk-jobs-trigger.yml')):
            continue
        if r['status'] != 'completed' or not r['run_started_at'] or date(r['updated_at']) >= cut:
            continue
        jobs = get(f"actions/runs/{r['id']}/jobs?per_page=100", 'job-'+str(r['id']),
                   '{n:.total_count, jobs:[.jobs[]|{started_at,completed_at,steps:[.steps[]|{name,started_at,completed_at}]}]}')
        assert jobs['n'] == len(jobs['jobs'])
        steps = [(seconds(s['started_at'],s['completed_at']),s['name'])
                 for j in jobs['jobs'] for s in j['steps']
                 if s['started_at'] and s['completed_at']]
        dt_s = seconds(r['run_started_at'], r['updated_at'])
        by[name].append((dt_s, r['id'], r['conclusion'], max(steps,default=(0,'No step'))))
    print('| Workflow | Runs | Non-success | Median s | Worst s | Most frequent longest step (wins, median s when longest) | Longest step in worst run (s) |')
    print('|---|---:|---:|---:|---:|---|---|')
    median = lambda rows: statistics.median(x[0] for x in rows)
    for name, rows in sorted(by.items(), key=lambda x:-median(x[1])):
        freq = collections.Counter(x[3][1] for x in rows)
        leader, count = freq.most_common(1)[0]
        peak, num, _, (sec, which) = max(rows)
        def esc(x):
            if x.startswith('Run if '):
                return 'Event and date gate'
            return x.replace('|','/').replace(chr(10),' ')[:100]
        typical = statistics.median(x[3][0] for x in rows if x[3][1]==leader)
        fails = sum(r[2]!='success' for r in rows)
        url = f'https://github.com/{repo}/actions/runs/{num}'
        print(f'| {name} | {len(rows)} | {fails} | {median(rows):g} | [{peak:g}]({url}) | {esc(leader)} ({count}, {typical:g}) | {esc(which)} ({sec:g}) |')
    print()
if __name__ == '__main__':
    if sys.argv[2]=='branches':
        branches()
    else:
        items = runs()
        print(len(items), collections.Counter(r['event'] for r in items), file=sys.stderr)
        history(items,sys.argv[2])
