"""Recreate the derived panel from the public U.S. Treasury Fiscal Data API.

Use Python 3.10 or later. Run 'python -B code/source.py CACHE NEWDIR' in the release.
Raw annual JSONs are local cache files. No API key, third-party module or
security identifier list is required.
"""
import calendar
import csv
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

BASE = 'https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/debt/mspd/mspd_table_5'
COLS = ('record_date,cusip,security_class1_desc,security_class2_desc,interest_rate_pct,'
        'maturity_date,outstanding_amt,portion_stripped_amt,portion_unstripped_amt,'
        'reconstituted_amt,src_line_nbr')
YEARS = range(2009, 2027)
TYPES = {'Treasury Notes': 'N', 'Treasury Bonds': 'B'}
FIRST = 2009*12
SCORE = 2012*12
LAST = 2026*12 + 10


def url(y):
    end = f'{y+1}-01-01' if y < 2026 else '2026-12-01'
    return (f'{BASE}?fields={COLS}&filter=record_date:gte:{y}-01-01,record_date:lt:{end}'
            '&sort=record_date,src_line_nbr&page%5Bsize%5D=10000')


def get(cache, y):
    p = cache / f'{y}.json'
    if not p.exists():
        for attempt in range(4):
            try:
                req = Request(url(y), headers={'User-Agent': 'Treasury-STRIPS-replication/1.0'})
                with urlopen(req, timeout=100) as f:
                    blob = f.read()
                json.loads(blob)
                p.write_bytes(blob)
                time.sleep(0.6)
                break
            except (OSError, ValueError):
                if attempt == 3:
                    raise
                time.sleep(3*(attempt+1))
    doc = json.loads(p.read_bytes())
    rows = doc['data']
    assert len(rows) == doc['meta']['total-count'] < 10000
    assert all(int(d['record_date'][:4]) == y for d in rows)
    assert all('Thousands' in doc['meta']['labels'][k] for k in COLS.split(',') if k.endswith('_amt'))
    return rows


def csv_out(p, names, it):
    with p.open('w', encoding='utf8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(names.split())
        w.writerows(it)


def month(s):
    return 12*int(s[:4]) + int(s[5:7]) - 1


def stamp(n):
    return f'{n//12:04}-{n%12+1:02}'


def build(cache, out):
    cache.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    rows = defaultdict(dict)
    audit = []
    seen = set()
    for y in YEARS:
        raw = get(cache, y)
        count = Counter()
        total_error = D(0)
        canon = []
        for d in raw:
            dt = date.fromisoformat(d['record_date'])
            assert dt.day == calendar.monthrange(dt.year, dt.month)[1]
            t = month(d['record_date'])
            assert FIRST <= t <= LAST
            seen.add(t)
            cl = d['security_class1_desc']
            if cl not in TYPES:
                count['other'] += 1
                continue
            name = d['security_class2_desc']  # original Treasury, not the corpus
            if name == 'Total '+cl:
                count['subtotals'] += 1
                continue
            assert len(name) == len(d['cusip']) == 9
            label = TYPES[cl]
            mat = month(d['maturity_date'])
            assert t < mat
            vals = []
            for k in ('portion_stripped_amt', 'portion_unstripped_amt',
                      'reconstituted_amt', 'outstanding_amt'):
                x = D(d[k])*10  # thousands -> hundreds, exactly in decimal arithmetic
                err = abs(x-round(x))
                assert err <= D('0.000001') and x >= 0
                total_error = max(total_error, err)
                vals.append(round(x))
            b, w, r, outstanding = vals
            assert b+w == outstanding and t not in rows[name]
            info = (label, mat, d['interest_rate_pct'], d['cusip'], d['maturity_date'])
            assert all(c != 'null' for c in info)
            rows[name][t] = (info, b, w, r)
            count['principal'] += 1
            canon.append([t, name, *info, *vals])
        digest = sha256(json.dumps(sorted(canon), separators=(',', ':')).encode()).hexdigest()
        audit.append((y, len(raw), count['principal'], count['subtotals'], count['other'],
                      format(total_error, 'f'), digest, url(y)))
        print(y, count['principal'], digest[:10], flush=True)
    assert seen == set(range(FIRST, LAST+1))
    packets = []
    boundary = []
    for name, data in rows.items():
        first, last = min(data), max(data)
        if last < SCORE-1:
            continue
        assert last-first+1 == len(data)
        assert len({v[0] for v in data.values()}) == 1
        label, mat, rate, corpus, md = data[first][0]
        assert last == min(LAST, mat-1)
        if first > FIRST:
            assert mat-first in {n*12-e for n in (2, 3, 5, 7, 10, 20, 30) for e in (0, 1)}
        # For the first snapshot we use stock only. Each subsequent birth is
        # identified by the stock change plus the gross reconstitution amount.
        panel = []
        for t in range(first, last+1):
            meta, b, w, r = data[t]
            if t == FIRST:
                r = 0
            elif t == first:
                assert b+r <= b+w
            else:
                _, old, whole, _ = data[t-1]
                assert 0 <= b-old+r <= whole
            panel.append((stamp(t), b, r))
        if label == 'B' and first >= month('2020-05'):
            assert md.endswith('-15') and mat-first in {239, 240, 359, 360}
        bucket = boundary if last == SCORE-1 else packets
        bucket.append(((label, mat, D(rate), first, name), panel))
    def numbered(batch, prefix):
        for idx, ((label, mat, rate, first, name), p) in enumerate(sorted(batch), 1):
            for t, b, r in p:
                yield (prefix+label+str(idx).zfill(4), stamp(mat), t, b, r)
    csv_out(out/'panel.csv', 'issue maturity month stock exits', numbered(packets, ''))
    csv_out(out/'boundary.csv', 'issue maturity month stock exits', numbered(boundary, 'J'))
    csv_out(out/'sources.csv', 'year rows nominal subtotals other max_rounding_error sha256_normalized url', audit)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O so that checks are active.')
    if len(sys.argv) != 3:
        raise SystemExit('Use: python -B code/source.py CACHE NEWDIR')
    cache, out = map(Path, sys.argv[1:])
    build(cache, out)
