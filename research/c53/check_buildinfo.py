"""Build two new, otherwise byte-identical snapshots of a public Git revision. Never remove files."""
from pathlib import Path
import json, os, subprocess, sys
base="42c10620dbe162e5213399573bf5bfed21ea9dc8"
paths={
    "node_modules/tldts-core/dist/cjs/tsconfig.tsbuildinfo",
    "node_modules/tldts-core/dist/es6/tsconfig.bundle.tsbuildinfo",
    "node_modules/tldts/dist/cjs/tsconfig.tsbuildinfo",
    "node_modules/tldts/dist/es6/tsconfig.bundle.tsbuildinfo"}
target=Path(sys.argv[1])
target.mkdir()
dirs=[target/"full",target/"omit"]
for d in dirs: d.mkdir()
tree=subprocess.check_output(["git","ls-tree","-rz",base]).split(b"\0")
tracked=set()
seen=[]
sizes={}
refs=[]
configs=[]
with subprocess.Popen(["git", "cat-file", "--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
    for ent in tree:
        if not ent: continue
        head,path=ent.split(b"\t",1)
        mode,kind,sha=head.split()
        assert kind==b'blob'
        proc.stdin.write(sha+b'\n')
        proc.stdin.flush()
        objid,kind,size=proc.stdout.readline().split()
        assert sha==objid and kind==b'blob'
        buf=proc.stdout.read(int(size))
        assert len(buf)==int(size) and proc.stdout.read(1)==b'\n'
        name=os.fsdecode(path)
        tracked.add(name)
        assert not name.startswith("/") and ".." not in Path(name).parts
        if 'tsconfig' in name and name.endswith('.json'): configs.append(name)
        if name.endswith('.tsbuildinfo'):
            assert name in paths
            x=json.loads(buf)
            assert 'fileInfos' in x and 'fileNames' in x
            seen.append(name)
            sizes[name]=len(buf)
            print(name,len(buf),x.get("version"),len(x["fileNames"]), "sources")
        elif b'tsbuildinfo' in buf.lower(): refs.append(name)
        for d in dirs:
            if d==dirs[1] and name in paths: continue
            obj=d/name
            obj.parent.mkdir(parents=True,exist_ok=True)
            if mode==b'120000':
                assert name=="node_modules/.bin/tldts" and buf==b"../tldts/bin/cli.js"
                obj.symlink_to(os.fsdecode(buf))
            else:
                with obj.open("xb") as stream: stream.write(buf)
                if mode==b"100755": obj.chmod(0o755)
    proc.stdin.close()
    assert proc.wait()==0
assert set(seen)==paths
print("Other references",refs,"TypeScript configs",configs,"bytes omitted",sum(sizes.values()))
def manifest(d):
    return {f.relative_to(d).as_posix() for f in d.rglob("*") if f.is_file() or f.is_symlink()}
a,b=(manifest(d) for d in dirs)
assert a==tracked and a-b==paths and b-a==set()
for name in b:
    x,y=(d/name for d in dirs)
    assert x.lstat().st_mode==y.lstat().st_mode
    assert x.read_bytes()==y.read_bytes()
print("Identical retained files",len(b),"of",len(a),"omissions",len(a-b),"extra",len(b-a))
