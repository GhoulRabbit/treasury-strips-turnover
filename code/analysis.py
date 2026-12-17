"""Rebuild the result tables and both frontiers of each matched cohort."""
from collections import defaultdict
import csv
from itertools import accumulate
import json
from pathlib import Path
import sys

from source import LAST, SCORE, month, stamp, csv_out
from frontier import months, curve, pool, allocate
from transport import certify

ROOT = Path(__file__).resolve().parents[1]
UNIT = 10**7  # lots per billion dollars
HORIZONS = (1, 3, 6, 12, 18, 20, 21, 22, 23, 24, 36)


def read(boundary=False):
    z = defaultdict(dict)
    maturity = {}
    with (ROOT/'data'/('boundary.csv' if boundary else 'panel.csv')).open(encoding='utf8',newline='') as f:
        for row in csv.DictReader(f):
            c = row['issue']
            i = month(row['month'])
            assert i not in z[c]
            z[c][i] = (int(row['stock']), int(row['exits']))
            assert maturity.setdefault(c, month(row['maturity'])) == month(row['maturity'])
    for c, data in z.items():
        assert max(data) == min(LAST, maturity[c]-1)
        assert max(data)-min(data)+1==len(data)
        assert (max(data)==SCORE-1 if boundary else max(data)>=SCORE)
    return dict(z), maturity


def window(data, start, end, h):
    # Preserve the full h-month lookback, padding only pre-issue dates with zero.
    assert min(data)<=end<=max(data)
    pairs = [data.get(i,(0,0)) for i in range(start-h,end+1)]
    B = [v[0] for v in pairs]
    R = [v[1] for v in pairs]
    R[0] = 0
    return months(B, R, h-1, h)


def dual(book, m):
    """A second lower-bound calculation. Charge each arc once by backtracking."""
    score = [0]*(book.K+1)
    prev = {}
    for t in book.scored:
        cost, j, tag = min([(score[t-1]+book.R[t], t-1, 'exit')] +
                           [(score[j]+book.B[j]-(j>=book.K)*m, j, 'stock')
                            for j in range(book.b[t], t)])
        score.append(cost)
        prev[t]=(j,tag)
    t = book.T
    charge = count = 0
    while t>book.K:
        j,tag=prev[t]
        if tag=='exit':
            assert j==t-1
            charge += book.R[t]
        else:
            assert book.b[t]<=j<t
            count += (j>=book.K)
            charge += book.B[j]-m*(j>=book.K)
        t=j
    assert charge==score[-1]
    return book.total-charge,count


def unconditional(p, h):
    m = p.D
    qlo = p.counts(m,'lo')
    plan = p.realize(m,qlo)
    assert certify(p.B,p.R,p.K,p.b,plan,1,0)==sum(qlo)
    lo = sum(qlo)
    assert lo == dual(p,m)[0]
    qhi = p.counts(p.M,'hi')
    plan = p.realize(p.M,qhi)
    assert certify(p.B,p.R,p.K,p.b,plan,-1,0)==-sum(qhi)
    hi = sum(qhi)
    assert hi == p.short_prefix()[0][-1]
    # Sharp at each exit separately. Earlier exits are free to use other vintages.
    alo = sum(max(0,p.R[t]-min(p.B[t-h:t])) for t in p.scored)
    A = list(accumulate(p.X))
    ahi = sum(min(p.R[t], A[t]-A[t-h]) for t in p.scored)
    assert 0<=alo<=lo<=hi<=ahi<=p.total
    return p.total, lo, hi, alo, ahi


def windows(z, maturity, out):
    totals = []
    detail = []
    last = LAST
    intervals = [('full',SCORE,last),('closed_years',SCORE,month('2025-12')),
                 ('nyfed',month('2024-07'),month('2025-06'))]
    for label,start,end in intervals:
        for h in HORIZONS if label=='full' else (1,12,24):
            by_type = defaultdict(list)
            for c, data in z.items():
                t = min(end, max(data))
                if t<start or t<min(data):
                    continue
                book = window(data, start, t, h)
                if not book.total:
                    continue
                r = unconditional(book,h)
                by_type['all'].append(r)
                by_type[c[0]].append(r)
                if label=='full':
                    detail.append([c,h,*r])
            for k in ('all','B','N'):
                records=by_type[k]
                r = list(map(sum,zip(*records)))
                # Check the effect of omitting one issue, chosen adversarially.
                d = max(x[1]*2-x[0] for x in records)
                totals.append([label,stamp(start),stamp(end),k,h,len(records),*r,2*r[1]-r[0]-d])
    hdr='flow low high local_low local_high'
    csv_out(out/'windows.csv','sample start end class h active '+hdr+' leave_one_margin',totals)
    csv_out(out/'issues.csv','issue h '+hdr,detail)


def audit_pooled(books, curves, agg, targets):
    checked=0
    for m in sorted(set(targets)):
        for side,expected in zip(('lo','hi'),agg.bounds(m)):
            split=allocate(curves,m,side)
            assert sum(split)==m
            actual=0
            sign = 1 if side=='lo' else -1
            ix = int(sign==-1)
            if m>agg.D:
                price = sign*(expected-agg.bounds(m-1)[ix])
            elif m<agg.M:
                price = sign*(agg.bounds(m+1)[ix]-expected)
            else:
                price = 0
            for b,c,x in zip(books,curves,split):
                q=b.counts(x,side)
                plan=b.realize(x,q)
                assert certify(b.B,b.R,b.K,b.b,plan,sign,price)==sign*sum(q)-price*x
                v=sum(q)
                assert v==c.bounds(x)[int(side=='hi')]
                if side=='lo':
                    assert v==dual(b,x)[0]
                actual+=v
            assert actual==expected
            checked+=1
    return checked


def matched(z, out):
    summaries=[]
    grids=[]
    selected=[]
    js=[]
    tested=0
    for year in (2012,2020,2024):
        start=12*year
        for h in (12,24):
            subset={c:a for c,a in z.items() if min(a)<start and max(a)==LAST}
            books=[window(a,start,LAST,h) for a in subset.values()]
            curves=[curve(p,h) for p in books]
            agg=pool(curves)
            start_stock=sum(p.B[p.K] for p in books)
            end_stock=sum(p.B[-1] for p in books)
            # Illegally pooling principal across issues is a deliberately weaker diagnostic.
            merged=months(list(map(sum,zip(*(v.B for v in books)))),
                          list(map(sum,zip(*(v.R for v in books)))),h-1,h)
            weak=curve(merged,h)
            assert weak.D<=agg.D<=agg.M<=weak.M
            majority=agg.majority()
            cap=agg.D+agg.ceiling-agg.high
            summaries.append((year,h,len(books),sum(s.startswith('B') for s in subset),
                              start_stock,end_stock,agg.total,agg.D,agg.M,cap,majority,
                              weak.D,weak.M,weak.low))
            points=[]
            for x in agg.knots():
                a,b=agg.bounds(x)
                points.append([x,a,b])
                grids.append((year,h,x,a,b))
            more={v*UNIT for v in [10,15,25,50,100,125,140,145,150,155,250,300,325,350,360]
                  if agg.D<=v*UNIT<=agg.M}
            if majority is not None:
                more.add(majority)
                if majority>agg.D:
                    more.add(majority-1)
            for x in sorted(more.union({agg.D,agg.M})):
                a,b=agg.bounds(x)
                c,d=weak.bounds(x)
                assert c<=a<=b<=d
                selected.append((year,h,x,a,b,c,d))
            tested+=audit_pooled(books,curves,agg,more.union(agg.knots()))
            js.append(dict(year=year,h=h,n=len(books),opening=start_stock,end=end_stock,
                           total=agg.total,majority=majority,points=points))
    csv_out(out/'cohorts.csv',
            'start_year h n bonds opening closing flow D M plateau majority merged_D merged_M merged_low',
            summaries)
    csv_out(out/'frontiers.csv','start_year h core low high',grids)
    csv_out(out/'scenarios.csv','start_year h core low high merged_low merged_high',selected)
    (out/'frontiers.json').write_text(json.dumps(js,separators=(',',':'))+'\n',
                                     encoding='utf8',newline='\n')
    print(f'{tested} pooled boundaries reconstructed and checked across all six regions.')


def coupon(z, maturity, out):
    """Spell crosses fewer than j semiannual payments. All dated on the 15th.

    With unknown within-month timing, a coupon in the birth or exit month
    may count at the lower endpoint. At the upper endpoint it need not.
    The artificial index 0 has no supply for these complete histories.
    """
    rows=[]
    for c, data in z.items():
        if not c.startswith('B') or min(data)<month('2020-05'):
            continue
        o=min(data)
        tenor=(maturity[c]-o+1)//12
        first=maturity[c]-tenor*12+6
        assert tenor in (20,30) and first-o in (5,6) and max(data)==LAST
        R=[0]+[x[1] for x in data.values()]
        B=[0]+[x[0] for x in data.values()]
        A=list(accumulate([0]+[B[i]-B[i-1]+R[i] for i in range(1,len(B))]))
        for j in (1,2,3,4):
            # Maximum possible seasoned principal at a coupon count of j.
            # A same-month coupon can also count, in which case the
            # mandatory interval of occupied month-ends is empty.
            low_cut=[0]
            high_cut=[0]
            P=[0]
            F=[0]
            early=0
            best=None
            for i in range(1,len(R)):
                t=o+i-1
                def cut(e):
                    due=first+6*((t-e-first)//6-j+1)
                    return due-o+1-e if due>=first else 0
                b, a = cut(0), cut(1)
                low_cut.append(b)
                high_cut.append(a)
                assert 0<=a<=b<=i and a<i
                P.append(min([P[-1]+R[i]]+[P[k]+B[k] for k in range(b,i)]))
                v=F[-1]-A[a]
                best=v if best is None else min(best,v)
                F.append(min(F[-1]+R[i],A[i]+best))
                if t<first+6*(j-1):
                    early+=R[i]
            n=sum(R)
            lo=n-P[-1]
            hi=F[-1]
            assert early<=lo<=hi<=n
            for side,cut,total,mark in [(1,low_cut,lo,P),(-1,high_cut,hi,F)]:
                # All exits with b[i]=i are late. A zero-supply opening lets
                # us realize the intervals directly without any core units.
                q=[0]
                for t in range(1,len(B)):
                    change=mark[t]-mark[t-1]
                    q.append(R[t]-change if side==1 else change)
                assert sum(q)==total
                from frontier import Book
                p=Book(tuple(B),tuple(R),0,tuple(cut))
                plan=p.realize(0,q)
                assert certify(B,R,0,cut,plan,side,0)==side*total
            rows.append((c,tenor,stamp(o),stamp(maturity[c]),j,n,lo,hi,early))
    assert all(sum(x[1]==v for x in rows)==27*4 for v in (20,30))
    csv_out(out/'coupons.csv','issue tenor first_month maturity j flow low high pre_jth',rows)



def stress(z, maturity, out):
    """Allow unreported reconstitutions in each issue's maturity month.

    Add a dummy final exit for the entire last stock, including January 2012
    maturities held outside panel.csv. Only late dummy exits become actual
    reconstitutions in the extremal history. Young survivors simply mature.
    """
    trim_order = []
    extras, extra_mat = read(True)
    assert not set(extras).intersection(z)
    life = {**maturity, **extra_mat}
    rows = []
    for h in HORIZONS:
        observed = low = additional = exposure = issues = 0
        by_issue = []
        for c,a in {**z, **extras}.items():
            last = max(a)
            disappearing = life[c]<=LAST
            data = dict(a)
            if disappearing:
                assert last+1==life[c]
                exposure += a[last][0]
                data[last+1]=(0,a[last][0])
                issues += 1
            p = window(data, SCORE, max(data), h)
            q = p.counts(p.D,'lo')
            plan = p.realize(p.D,q)
            assert certify(p.B,p.R,p.K,p.b,plan,1,0)==sum(q)
            s = -1 if disappearing else len(q)
            volume = sum(p.R[p.K+1:s])
            least = sum(q[:s])
            gain = p.R[-1]-q[-1] if disappearing else 0
            by_issue.append((c, volume, least, gain))
            observed += volume
            low += least
            if disappearing:
                additional += p.R[-1]-q[-1]
            if last>=SCORE and disappearing:
                old = window(a,SCORE,last,h)
                assert q[:-1]==old.counts(old.D,'lo')
        assert additional<=exposure
        rows.append((h,issues,exposure,observed,low,additional,observed+additional,
                     2*low-observed-additional))
        for include in (0,1):
            # The signed majority margin adds across issues. Take the largest
            # positive contributions first to break a strict majority with the
            # fewest omissions. Stop if no positive denominator remains.
            gaps = [(2*l-v-include*g,c,v,l,include*g) for c,v,l,g in by_issue]
            v, l, g = observed, low, include*additional
            assert sum(e[0] for e in gaps)==2*l-v-g
            trim_order.append((h,include,0,'',v,l,g,2*l-v-g))
            for k,(impact,c,flow,least,extra) in enumerate(sorted(gaps,reverse=True),1):
                if 2*l<=v+g or impact<=0:
                    break
                v -= flow
                l -= least
                g -= extra
                assert v+g>0
                trim_order.append((h,include,k,c,v,l,g,2*l-v-g))
            assert 2*l<=v+g
    csv_out(out/'deletions.csv','h maturity_completion omitted last_issue observed low missing_late margin',trim_order)
    csv_out(out/'stress.csv','h maturities final_stock observed low missing_late enlarged_denominator margin',rows)


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    z,maturity=read()
    print(len(z),'issues,',sum(len(x) for x in z.values()),'monthly observations.')
    windows(z,maturity,out)
    stress(z,maturity,out)
    coupon(z,maturity,out)
    matched(z,out)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O.')
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'results')
