"""Apply the ten review diffs to a fresh detached worktree. No merge, commit or push.

Example with local branches or remote tracking refs after fetching:
    python research/c05/assemble.py BASE /tmp/c05-check --prefix origin/astra/c05-
BASE must include the original main used for the work. Apply each three-dot
diff independently so later additions in any parent PR are exercised as well.
"""
import argparse
import subprocess as sp
from pathlib import Path

STACK = ("audit-fixes", "ta-summary", "flip-distances", "breadth-strength",
         "ratio-rows", "divergence", "state-context", "what-changed")
PARENTS = dict(zip(STACK, (None, *STACK[:-1])))
PARENTS.update(ui="flip-distances", research=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("out", type=Path)
    parser.add_argument("--prefix", default="astra/c05-")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Require a new directory")
    sp.run(["git", "worktree", "add", "--detach", str(args.out.resolve()), args.base], check=True)
    for item, parent in PARENTS.items():
        ref = args.prefix + item
        base = args.prefix + parent if parent else args.base
        patch = sp.check_output(["git", "diff", "--binary", base + "..." + ref])
        print(item, sp.check_output(["git", "rev-parse", ref], text=True).strip(), flush=True)
        for options in (["--check"], []):
            sp.run(["git", "apply", "--whitespace=error", *options, "-"],
                   cwd=args.out, input=patch, check=True)
    sp.run(["git", "diff", "--check"], cwd=args.out, check=True)


if __name__ == "__main__":
    main()
