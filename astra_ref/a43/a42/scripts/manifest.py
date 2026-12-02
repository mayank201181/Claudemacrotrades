"""Catalog all deployed package members; verify every content hash before delivery."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]


def members():
    return sorted(p for p in ROOT.rglob("*") if p.is_file() and
                  "__pycache__" not in p.parts and p.suffix not in {".pyc", ".zip"})


def row_info(path, data):
    if path.suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            return max(0,sum(1 for _ in csv.reader(fh))-1), "data rows excluding header"
    if path.name=="comove.json":
        d=json.loads(data)
        return len(d["pairs"]["rows"]), "pair-window rows; nested tables described in table_rows"
    if path.suffix==".json":
        return 1, "JSON document"
    return len(data.splitlines()), "text lines"


def make():
    files={}
    for path in members():
        if path.name=="manifest.json":
            continue
        content=path.read_bytes()
        count, basis=row_info(path,content)
        files[str(path.relative_to(ROOT))]=dict(sha256=hashlib.sha256(content).hexdigest(),
                                                bytes=len(content),rows=count,row_basis=basis)
    dashboard=json.loads((ROOT/"comove.json").read_text())
    doc=dict(as_of=dashboard["as_of"],seed=dashboard["settings"]["seed"],
             hash_scope="Every member except this manifest. The archive has a separate SHA-256.",
             table_rows={k:len(v["rows"]) for k,v in dashboard["tables"].items()},
             files=files)
    (ROOT/"manifest.json").write_text(json.dumps(doc,indent=2)+"\n")


def package(dest):
    with ZipFile(dest,"w",compression=ZIP_DEFLATED,compresslevel=9) as archive:
        for p in members():
            info=ZipInfo(str(p.relative_to(ROOT)),date_time=(2026,12,2,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644 << 16
            archive.writestr(info,p.read_bytes(),compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(dest) as archive:
        assert archive.testzip() is None
        manifest=json.loads(archive.read("manifest.json"))
        assert set(archive.namelist())==set(manifest["files"])|{"manifest.json"}
        for name,detail in manifest["files"].items():
            assert hashlib.sha256(archive.read(name)).hexdigest()==detail["sha256"], name
    if dest.stat().st_size>=9_000_000:
        raise ValueError("Archive exceeds 9 MB")
    print(dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--zip",type=Path)
    args=p.parse_args()
    make()
    if args.zip:
        package(args.zip)
