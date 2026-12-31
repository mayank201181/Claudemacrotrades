"""Check that public references are reachable. Run independently of the study."""
import csv
import subprocess
from pathlib import Path
import sys

def check(url):
    p = subprocess.run(['curl','-fLsS','--max-time','25','--retry','1','--retry-delay','1',
                        '-o','/dev/null','-w','%{http_code} %{size_download} %{content_type}',url],
                        text=True, capture_output=True)
    print(url, p.stdout, p.stderr.strip(), flush=True)
    return p.returncode == 0 and p.stdout.startswith('200 ') and int(p.stdout.split()[1])>1000

if __name__ == '__main__':
    with (Path(__file__).resolve().parents[1]/'prior_research.csv').open(encoding='utf-8') as f:
        ok = [check(s['url']) for s in csv.DictReader(f)]
        sys.exit(0 if ok and all(ok) else 1)
