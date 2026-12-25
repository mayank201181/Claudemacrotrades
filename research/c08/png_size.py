"""Lossless recompression for the pull-request size limit. Compare every decoded pixel."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from pathlib import Path
import sys
from PIL import Image

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/".cache/codec"))
from zopfli import png


def lossless(path):
    old=path.read_bytes()
    new=png.optimize(old,num_iterations=8,num_iterations_large=4)
    if len(new)<len(old):
        before=Image.open(BytesIO(old)).convert("RGB")
        after=Image.open(BytesIO(new)).convert("RGB")
        assert before.size==after.size and before.tobytes()==after.tobytes()
        path.write_bytes(new)
        return len(old),len(new)
    return len(old),len(old)


def run():
    paths=sorted((ROOT/"charts").rglob("*.png"))
    with ProcessPoolExecutor(4) as ex:
        sizes=list(ex.map(lossless,paths))
    print(len(sizes),"PNGs, identical pixels. Bytes before / after",*[sum(v) for v in zip(*sizes)])


if __name__=="__main__":
    run()
