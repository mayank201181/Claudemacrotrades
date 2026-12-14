"""Exercise the paired aggregation path on validation without any holdout access."""
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
import argparse

from design import HERE, digest, load_json, validate
from experiment import evaluate


def rehearse(a,b,registration,workers):
    manifest = load_json(registration / "manifest.json")
    validate(manifest,registration,True)
    if manifest["holdout_runs"]:
        raise RuntimeError("Validation rehearsal only before holdout")
    with TemporaryDirectory(dir=a.parent) as tmp:
        temp = Path(tmp)
        first = temp / "a"
        second = temp / "b"
        for dest, root in [(first,a),(second,b)]:
            (dest / "summary").mkdir(parents=True)
            (dest / "inputs").symlink_to(root.resolve() / "inputs", target_is_directory=True)
            copyfile(root / "summary/directions.csv", dest / "summary/directions.csv")
        evaluate(first, first / "summary", "validation", registration, workers, twin=second)
        for name, sha in manifest["development_rebuild"].items():
            if "validation" in name:
                assert digest(first / "summary" / name)==digest(second / "summary" / name)==sha
                print("match",name)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--a", type=Path, required=True)
    p.add_argument("--b", type=Path, required=True)
    p.add_argument("--registration", type=Path,default=HERE)
    p.add_argument("--workers", type=int,default=4)
    rehearse(**vars(p.parse_args()))
