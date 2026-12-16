"""Freeze the latest versions of all fourteen branches independently of the pinned audit."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import snapshot
from assemble import read_rows, write_rows


def capture():
    refs = ["refs/heads/"+b+"-data" for b in snapshot.REFS]
    source = "https://github.com/"+snapshot.REPO+".git"
    head = subprocess.check_output(["git","ls-remote",source,*refs],text=True).strip().splitlines()
    seen = datetime.now(timezone.utc).isoformat(timespec="seconds")
    latest = {r.split()[1].split("/")[-1].removesuffix("-data"): r.split()[0] for r in head}
    assert latest.keys()==snapshot.REFS.keys()
    return [dict(branch=k,prior=snapshot.REFS[k],revision=latest[k],utc=seen) for k in sorted(latest)]


def prepare(rows):
    keys = {r["branch"]:r["revision"] for r in rows}
    assert keys.keys()==snapshot.REFS.keys() and all(re.fullmatch("[a-f0-9]{40}",v) for v in keys.values())
    old = dict(snapshot.REFS)
    assert old=={r["branch"]:r["prior"] for r in rows}
    prior = snapshot.CACHE
    after = prior/"audit-follow"
    snapshot.REFS.update(keys)
    snapshot.CACHE = after
    tasks = [(b,k+".json") for b,values in snapshot.FILES.items() for k in values.split()
             if b in keys and keys[b]!=old[b]]

    def load(pair):
        b,p = pair
        cached = after/b/p
        receipt=after/b/(p+".sha")
        if cached.is_file() and (not receipt.is_file() or receipt.read_text()!=keys[b]):
            raise ValueError("Use a fresh C06_CACHE to compare another set of commits")
        data = snapshot.download(b,p).read_bytes()
        receipt.write_text(keys[b])
        return dict(branch=b,path=p,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                    identical_to_primary=data==(prior/b/p).read_bytes())

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            return list(pool.map(load,tasks))
    finally:
        snapshot.REFS.update(old)
        snapshot.CACHE=prior


if __name__=="__main__":
    path=HERE/"editions.csv"
    versions=read_rows(path) if path.exists() else capture()
    write_rows(path,versions)
    checks=prepare(versions)
    write_rows(HERE/"files.csv",checks)
    print(len(versions), len(checks), sum(r["identical_to_primary"] for r in checks))
