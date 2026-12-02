"""Seal only the private history for the CI cache. Never place cleartext in Actions/cache."""
import argparse
import base64
import io
import os
from pathlib import Path
import secrets
import tarfile
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def key():
    value=os.environ.get("HYBRID_CACHE_KEY","")
    if not value:
        raise ValueError("HYBRID_CACHE_KEY is absent")
    data=base64.b64decode(value,validate=True)
    if len(data)!=32:
        raise ValueError("HYBRID_CACHE_KEY must be base64 of 32 random bytes")
    return data


def safe_file(path):
    return path.is_file() and not path.is_symlink()


def seal(raw, target):
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode="w:gz",compresslevel=4) as tf:
        for path in sorted(raw.rglob("*")):
            if safe_file(path):
                tf.add(path,arcname=str(path.relative_to(raw)),recursive=False)
    nonce=secrets.token_bytes(12)
    prefix=b"A43-v1"
    cipher=AESGCM(key()).encrypt(nonce,buffer.getvalue(),prefix)
    target.parent.mkdir(exist_ok=True,parents=True)
    temp=target.with_suffix(".tmp")
    temp.write_bytes(prefix+nonce+cipher)
    temp.replace(target)


def unseal(raw, target):
    data=target.read_bytes()
    if data[:6]!=b"A43-v1":
        raise ValueError("unknown cache format")
    clear=AESGCM(key()).decrypt(data[6:18],data[18:],data[:6])
    raw.mkdir(parents=True,exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(clear),mode="r:gz") as tf:
        members=tf.getmembers()
        if any(not m.isfile() or Path(m.name).is_absolute() or ".." in Path(m.name).parts for m in members):
            raise ValueError("invalid cache member")
        tf.extractall(path=raw,members=members,filter="data")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=["seal","unseal","validate-key"])
    cli.add_argument("--cache",required=True,type=Path)
    cli.add_argument("--archive",required=True,type=Path)
    args=cli.parse_args()
    if args.mode=="validate-key":
        key()
    else:
        (seal if args.mode=="seal" else unseal)(args.cache,args.archive)
