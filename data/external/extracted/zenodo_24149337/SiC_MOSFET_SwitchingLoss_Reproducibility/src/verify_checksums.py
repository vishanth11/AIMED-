#!/usr/bin/env python3
"""Verify (default) or create (--make) checksums.sha256 for this package. Works on Windows, macOS and Linux.

  python src/verify_checksums.py          # verify every listed file
  python src/verify_checksums.py --make   # rewrite checksums.sha256 for all files (except itself)

The file uses the standard `sha256sum` format ("<hash>  <relative/path>"), so on Linux/macOS
`sha256sum -c checksums.sha256` or `shasum -a 256 -c checksums.sha256` gives the same result.
Note: re-running the pipeline rewrites the *_log.txt files and results/paper/run_metadata.json
(they contain run times), so those files are expected to differ after a re-run, as does the
`python` version field of numbers.json and results/base/data_audit.json on another Python patch
release. Data, code, numerical results, result tables and the workbook should match; figures are
pixel-identical, although PNG bytes may differ with the system zlib/libpng.
"""
import argparse, hashlib, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
LIST = root / 'checksums.sha256'
SKIP_DIRS = {'__pycache__', '.git', '.ipynb_checkpoints'}


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def files():
    for p in sorted(root.rglob('*')):
        if p.is_file() and p != LIST and not (set(p.relative_to(root).parts) & SKIP_DIRS):
            yield p


ap = argparse.ArgumentParser(); ap.add_argument('--make', action='store_true'); a = ap.parse_args()
if a.make:
    lines = [f'{sha256(p)}  {p.relative_to(root).as_posix()}' for p in files()]
    LIST.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    print(f'wrote {LIST.name}: {len(lines)} files')
    sys.exit(0)

bad, missing, n = [], [], 0
for line in LIST.read_text(encoding='utf-8').splitlines():
    if not line.strip():
        continue
    h, rel = line.split(None, 1); rel = rel.strip().lstrip('*'); p = root / rel; n += 1
    if not p.exists():
        missing.append(rel)
    elif sha256(p) != h:
        bad.append(rel)
listed = {l.split(None, 1)[1].strip() for l in LIST.read_text(encoding='utf-8').splitlines() if l.strip()}
extra = [p.relative_to(root).as_posix() for p in files() if p.relative_to(root).as_posix() not in listed]
print(f'{n} files listed: {n - len(bad) - len(missing)} OK, {len(bad)} changed, {len(missing)} missing, {len(extra)} not listed')
for tag, xs in (('CHANGED', bad), ('MISSING', missing), ('NOT LISTED', extra)):
    for x in xs:
        print(f'  {tag}: {x}')
sys.exit(1 if (bad or missing) else 0)
