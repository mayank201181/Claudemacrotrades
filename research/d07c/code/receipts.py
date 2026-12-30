"""Keep dated source receipts in the PR and raw market archives in the external cache."""
from hashlib import sha256
import json
import os
from pathlib import Path
import pandas as pd

from pins import ROOT, PREVIOUS, git, verify


def main():
    verify()
    work = Path(os.environ['D07_WORK']).resolve()
    out = ROOT/'sources'
    out.mkdir(parents=True,exist_ok=True)
    for key,path in [('market','market_sources.csv'),('uk','i01/receipts.csv')]:
        frame = pd.read_csv(work/path).sort_values('file')
        dest = out/(key+'.csv.gz')
        if dest.exists():
            prior = pd.read_csv(dest).set_index('file')
            fresh = frame.set_index('file')
            assert prior.url.equals(fresh.url)
            if key=='uk':
                assert prior.sha256.equals(fresh.sha256)
            # D07b verifies normalized daily panel and positioning hashes on every acquisition.
            print(key,'payload changes since original fetch:',int((prior.sha256!=fresh.sha256).sum()))
        else:
            frame.to_csv(dest, index=False, compression=dict(method='gzip',mtime=0))
    table = (work/'reconstructed.csv').read_bytes()
    assert table==git('cat-file', 'blob', PREVIOUS['D07b']+':research/d07b/code/panels.csv')
    (out/'panels.csv').write_bytes(table)
    probes = out/'checks.csv'
    if not probes.exists():
        files = sorted(p for p in (work/'primary').glob('*.meta') if not p.name.startswith('EURGBP-'))
        rows = [json.loads(p.read_text()) for p in files]
        assert any(str(r['http_status'])=='429' and r['file']=='duk_bid.bi5' for r in rows)
        pd.DataFrame(rows).sort_values('file').to_csv(probes,index=False)
    frozen = out/'lineage.csv'
    entries = []
    for tag, paths in {
        'D07': ('research/d07/code/assemble.py','research/d07/code/t12.py','research/d07/code/t12_uk.csv',
                'research/d07/code/t12_sources.csv','research/d07/code/market_sources.csv'),
        'D07b': ('research/d07b/rules.md','research/d07b/code/inference.py','research/d07b/code/family.py',
                 'research/d07b/grades.csv','research/d07b/prior_research.csv','research/d07b/variants.csv',
                 *(f'research/d07b/i0{k}/rules.md' for k in [1,3,4])),
        'C09': ('research/c09/replay_selection.md','research/c09/study.md'),
        'C12': ('research/c12/code/fx.py',),'codex-inputs': ('README.md',)
    }.items():
        for path in paths:
            rev = PREVIOUS[tag]
            entries.append(dict(source=tag,commit=rev,file=path,
                                commit_date=git('show','-s','--format=%cI',rev).decode().strip(),
                                sha256=sha256(git('cat-file','blob',f'{rev}:{path}')).hexdigest()))
    pd.DataFrame(entries).to_csv(frozen, index=False)


if __name__=='__main__':
    main()
