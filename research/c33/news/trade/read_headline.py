"""Read one literal headline from the public Reuters mirror without unpickling."""
import argparse
import hashlib
import json
from pathlib import Path
import pickletools


def headline(data, index):
    """Extract the 1-based index in a protocol-0 list of string dictionaries.

    Disassembly only. No object deserialization, global lookup or code execution.
    """
    if index < 1 or len(data) > 2_000_000:
        raise ValueError("Invalid index or archive size")
    memo = {}
    strings = []
    count = 0
    last = None
    for op, arg, _ in pickletools.genops(data):
        if op.name == "STRING":
            last = arg.encode("latin1").decode("utf8", "replace")
            strings.append(last)
        elif op.name == "GET":
            strings.append(memo[arg])
            last = None
        elif op.name == "PUT":
            if last is not None:
                memo[arg] = last
        elif op.name == "APPEND":
            count += 1
            if count == index:
                item = dict(zip(strings[::2], strings[1::2], strict=True))
                if set(item) != {"href", "ts", "title"}:
                    raise ValueError("Unexpected record shape")
                return item
            strings = []
            last = None
        elif op.name in {"MARK", "LIST", "DICT", "SETITEM", "STOP", "NONE"}:
            last = None
        else:
            raise ValueError("Unexpected opcode")
    raise IndexError(index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("record", type=int)
    parser.add_argument("--sha256")
    args = parser.parse_args()
    body = args.file.read_bytes()
    if args.sha256 and hashlib.sha256(body).hexdigest() != args.sha256:
        raise SystemExit("File hash differs")
    print(json.dumps(headline(body, args.record), ensure_ascii=False))
