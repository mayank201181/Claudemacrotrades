"""Read the public task-specific history inbox without checking out a data branch.

Use a private location. The archived inputs are data only. Never import staged
code or write an input back to the repository.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

REPO=Path(__file__).resolve().parents[3]
INBOX='refs/heads/codex-inputs'
SUFFIXES={'.csv','.dta','.gz','.md','.txt','.xls','.xlsx','.zip','.dat','.json','.tsv','.parquet','.pdf'}


def git(*args):
    return subprocess.run(['git','-C',str(REPO),*args],capture_output=True,check=True).stdout


def digest(data):
    return hashlib.sha256(data).hexdigest()


def restore(work,fetch,revision=None):
    """Create a hash-checked, append-free snapshot. Return the history folder."""
    work=Path(work).resolve()
    if work.is_relative_to(REPO):
        raise ValueError('The data staging directory must be outside the checkout.')
    base=work/'staged'
    ledger=base/'receipt.json'
    if ledger.exists():
        cache=json.loads(ledger.read_text())
        if revision and cache['commit']!=revision:
            raise ValueError('A different staging revision needs a fresh work directory.')
        for item in cache['files']:
            item_path=(base/item['path']).resolve()
            if not item_path.is_relative_to(base) or digest(item_path.read_bytes())!=item['sha256']:
                raise OSError('Staged public input changed: '+item['path'])
        return base/'history'
    if revision is None:
        if not fetch:
            raise FileNotFoundError('No staged input ledger. Supply a cached public commit explicitly.')
        revision=git('ls-remote','--exit-code','origin',INBOX).decode().split()[0]
    if not re.fullmatch('[a-f0-9]{40}',revision):
        raise ValueError('Expected a full public staging commit hash.')
    if fetch:
        git('fetch','--no-tags','--no-write-fetch-head','origin',revision)
    entries=git('ls-tree','-rz',revision,'--','history/').decode().split('\x00')
    rows=[]
    for line in sorted(e for e in entries if e):
        meta,rel=line.split('\t',1)
        mode,kind,oid=meta.split()
        if kind!='blob' or mode!='100644':
            continue
        dest=(base/rel).resolve()
        if not dest.is_relative_to(base/'history') or dest.suffix.lower() not in SUFFIXES:
            continue
        data=git('cat-file','blob',oid)
        if data.startswith(b'version https://git-lfs.github.com/spec/'):
            raise ValueError('Received an LFS pointer for '+rel)
        if dest.exists() and dest.read_bytes()!=data:
            raise FileExistsError('Use an empty staging directory for a new snapshot.')
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            dest.write_bytes(data)
        rows.append(dict(path=rel,bytes=len(data),blob=oid,sha256=digest(data)))
    if not rows:
        raise FileNotFoundError('No supported data files in the staging inbox.')
    log=dict(commit=revision,source=INBOX,files=rows,
             retrieved_utc=datetime.now(timezone.utc).isoformat())
    ledger.write_text(json.dumps(log,indent=2,sort_keys=True)+'\n')
    return base/'history'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--revision')
    p.add_argument('--offline',action='store_true')
    args=p.parse_args()
    path=restore(args.work,not args.offline,args.revision)
    info=json.loads((path.parent/'receipt.json').read_text())
    print(info['commit'],len(info['files']),'data files in',path)


if __name__=='__main__':
    main()
