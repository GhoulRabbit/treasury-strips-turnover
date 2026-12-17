"""Rebuild the paper's inputs and outputs in an empty scratch directory."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
from subprocess import run
import argparse
import sys


def compare(a,b):
    def manifest(p):
        return {x.name:sha256(x.read_bytes()).digest() for x in p.iterdir() if x.is_file()}
    left,right=manifest(a),manifest(b)
    assert left and left==right, sorted(k for k in set(left)|set(right) if left.get(k)!=right.get(k))
    print(f'{len(left)} {a.name} files reproduced byte for byte.',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream',type=Path,metavar='CACHE',help='fetch any missing annual JSON files here and check the data, then run offline tests')
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    with TemporaryDirectory(prefix='strips-') as td:
        scratch=Path(td)
        def check(name,*rest):
            run([sys.executable,'-B','-E','-S',str(root/'code'/name),*map(str,rest)],check=True)
        if args.upstream is not None:
            check('source.py',args.upstream.resolve(),scratch/'data')
            compare(root/'data',scratch/'data')
        check('analysis.py',scratch/'results')
        compare(root/'results',scratch/'results')
        check('check.py')
        check('timing.py')


if __name__=='__main__':
    if not __debug__ or sys.version_info<(3,10):
        raise SystemExit('Use Python 3.10 or later with assertions enabled.')
    main()