"""Independent finite checks of the joint region. No optimizer in the enumeration."""
from itertools import combinations_with_replacement as multisets, product
from random import Random
from frontier import Book, months, curve, pool, allocate, calendar_chain
from itertools import accumulate


def match(x, y):
    # All distinct causal assignments to the labelled exits in sorted order.
    if not y:
        yield ()
        return
    for j, birth in enumerate(x):
        if birth > y[0]:
            break
        if j and birth == x[j-1]:
            continue
        for a in match(x[:j]+x[j+1:], y[1:]):
            yield (birth,)+a


def cuts(book, m, q):
    B, R, b, K, T = book.B, book.R, book.b, book.K, book.T
    if any(q[i] and b[i]==i for i in book.scored):
        return False
    for j in range(T+1):
        late = sum(R[t]-q[t] for t in book.scored if b[t]<=j<t)
        if late + m*(j>=K) > B[j]:
            return False
        for a in range(1, j+1):
            early = sum(q[t] for t in book.scored if a-1<=b[t] and t<=j)
            if early+(B[-1]-m)*(j==T and a<=K+1)>sum(book.X[a:j+1]):
                return False
    return True


def exhaustive():
    count = panels = vectors = envelopes = 0
    sample = []
    for T, nmax in ((3, 4), (4, 3)):
        for n in range(1, nmax+1):
            for x in multisets(range(T+1), n):
                for y in multisets(range(1, T+2), n):
                    if any(a>b for a, b in zip(x, y)):
                        continue
                    R = tuple(y.count(t) for t in range(T+1))
                    B = tuple(sum(a<=t<b for a, b in zip(x, y)) for t in range(T+1))
                    matches = list(match(x, y))
                    for K in range(T):
                        for tail in multisets(range(T+1), T-K):
                            b = (0,)*(K+1)+tail
                            if any(b[t]>t for t in range(K+1,T+1)):
                                continue
                            book = Book(B, R, K, b)
                            pairs = set()
                            qs = set()
                            for a in matches:
                                m = sum(i<=K and t==T+1 for i, t in zip(a, y))
                                dates = [t for i, t in zip(a, y) if K<t<=T and i>b[t]]
                                q = tuple(dates.count(t) for t in range(T+1))
                                qs.add((m, q))
                                pairs.add((m, sum(q)))
                            c = curve(book, verify=False)
                            assert pairs == region(c), (x, y, K, b, pairs, c)
                            for m in range(c.D,c.M+1):
                                orders = [tuple(accumulate(q)) for v,q in qs if v==m]
                                for side,fn in (("lo",min),("hi",max)):
                                    q = book.counts(m, side)
                                    assert (m,tuple(q)) in qs
                                    assert tuple(accumulate(q))==tuple(map(fn,zip(*orders)))
                                    envelopes+=1
                            for m in range(B[-1]+1):
                                for q in product(*(range(R[t]+1 if t>K else 1) for t in range(T+1))):
                                    assert ((m, q) in qs) == cuts(book, m, q)
                                    vectors += 1
                            count += len(matches)
                            panels += 1
                            if c.D<c.M and c.total>0:
                                sample.append((c,pairs))
    print(f'{panels} dated problems, {count} causal assignments, {vectors} exact vector tests, {envelopes} simultaneous prefix checks.')
    rng = Random(15)
    for _ in range(500):
        examples = rng.choices(sample, k=3)
        cs = [v[0] for v in examples]
        actual = {(sum(z[0] for z in g), sum(z[1] for z in g))
                  for g in product(*(x[1] for x in examples))}
        aggregate = pool(cs)
        assert actual == region(aggregate)
        for m in range(aggregate.D, aggregate.M+1):
            for j, side in enumerate(('lo', 'hi')):
                split = allocate(cs, m, side)
                assert sum(split)==m
                assert sum(c.bounds(z)[j] for c,z in zip(cs,split))==aggregate.bounds(m)[j]
    print('500 three-issue integer regions agree with direct sums.')


def region(c):
    answer=set()
    for m in range(c.D, c.M+1):
        lo, hi = c.bounds(m)
        answer.update((m,v) for v in range(lo,hi+1))
    return answer


def sharp():
    n = 0
    for H in range(1, 13):
        for N in range(1, 31):
            K = H-1
            a, r = divmod(N, H+1)
            k = 2*a+bool(r)
            B = [k+1]*(K+N+1)
            R = [0]*len(B)
            if K:
                R[K] = k
            j = K
            for i in range(k):
                B[j] = 1
                j += H if i%2 else 1
                R[j] = k+1
            c = curve(months(B, R, K, H), H)
            assert (c.D, c.M)==(0,1) and c.bounds(1)[0]-c.bounds(0)[0]==k
            n += 1
    print(f'{n} constructions attain the slope bound.')


def calendar():
    # Test the sharp construction for every monotone calendar of length <= 7.
    # Longest chain is checked independently by ending each possible chain
    # at each arc, instead of advancing by earliest admissible right endpoint.
    n=0
    for T in range(1,8):
        for K in range(T):
            for tail in multisets(range(T+1),T-K):
                b=(0,)*(K+1)+tail
                if any(b[t]>t for t in range(K+1,T+1)):
                    continue
                arcs=calendar_chain(K,b)
                k=len(arcs)
                paths={}
                for t in range(K+1,T+1):
                    for j in range(max(K,b[t]),t):
                        paths[j,t]=1+max((v for (a,d),v in paths.items()
                                         if d<=j and a<b[t]),default=0)
                assert max(paths.values(),default=0)==k
                B=[k+1]*(T+1)
                R=[0]*(T+1)
                if K:
                    R[K]=k
                start=K
                for a,t in arcs:
                    for j in range(start,a+1):
                        B[j]=1
                    R[t]=k+1
                    start=t
                if not arcs:
                    R[K+1]=1
                book=Book(tuple(B),tuple(R),K,b)
                c=curve(book)
                assert (c.D,c.M)==(0,1)
                assert c.bounds(1)[0]-c.bounds(0)[0]==k
                n+=1
    print(f'{n} moving calendars agree with chain search and attain the bound.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O.')
    exhaustive()
    sharp()
    calendar()
