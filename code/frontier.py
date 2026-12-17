"""Exact integer frontiers. Every amount, including the core m, is a count of lots.

Time 0 is an opening snapshot. R[0]=0. An exit at t>K is early when
its entry index exceeds b[t]. All recurrences work on counts, not on
individual lots. For H month-ends choose b[t]=t-H and K>=H-1.
"""
from collections import Counter, deque
from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush


@dataclass(frozen=True)
class Book:
    B: tuple
    R: tuple
    K: int
    b: tuple

    def __post_init__(self):
        assert len(self.B) == len(self.R) == len(self.b)
        assert 0 <= self.K < self.T and self.R[0] == 0
        assert min(self.B) >= 0 and min(self.R) >= 0 and min(self.X) >= 0
        assert all(0 <= self.b[i] <= i for i in self.scored)
        assert all(self.b[i] <= self.b[i+1] for i in range(self.K+1, self.T))

    @property
    def T(self):
        return len(self.B)-1

    @property
    def scored(self):
        return range(self.K+1, len(self.B))

    @property
    def X(self):
        return (self.B[0],) + tuple(self.B[i]-self.B[i-1]+self.R[i]
                                    for i in range(1, len(self.B)))

    @property
    def total(self):
        return sum(self.R[self.K+1:])

    @property
    def D(self):
        return max(0, self.B[self.K]-self.total)

    @property
    def M(self):
        return min(self.B[self.K:])

    def late_prefix(self, m):
        """Maximal cumulative late marks, including simultaneous attainability."""
        assert self.D <= m <= self.M
        v = deque()
        P = [0]
        B, R, b, K = self.B, self.R, self.b, self.K
        for i in range(1, len(B)):
            price = P[-1] + B[i-1] - (m if i>K else 0)
            while v and v[-1][1] >= price:
                v.pop()
            v.append((i-1, price))
            if i <= K:
                P.append(0)
            else:
                if b[i] == i:
                    P.append(P[-1]+R[i])
                    continue
                while v[0][0] < b[i]:
                    v.popleft()
                P.append(min(P[-1]+R[i], v[0][1]))
                assert P[-1] >= P[-2]
        return P

    def short_prefix(self):
        """Upper envelope without the extra terminal cut and its intercept."""
        B, R, b = self.B, self.R, self.b
        from itertools import accumulate
        A = list(accumulate(self.X))
        F = [0]*(self.K+1)
        best = intercept = None
        for i in self.scored:
            z = F[-1]-A[b[i]]
            best = z if best is None else min(best, z)
            # The young closing stock can bind at K+1 even when b skips K.
            z2 = F[-1]-A[min(self.K,b[i])]
            intercept = z2 if intercept is None else min(intercept, z2)
            F.append(min(F[-1]+R[i], A[i]+best))
            assert F[-1] >= F[-2]
        assert F[-1] <= A[-1]-B[-1]+intercept+self.M
        return F, A[-1]-B[-1]+intercept

    def counts(self, m, side):
        """A full dated early-exit vector at either sharp endpoint."""
        assert self.D <= m <= self.M and side in ('lo', 'hi')
        q = [0]*(self.K+1)
        if side == 'lo':
            P = self.late_prefix(m)
            q.extend(self.R[i]-P[i]+P[i-1] for i in self.scored)
        else:
            F, beta = self.short_prefix()
            cap = min(F[-1], beta+m)
            q.extend(min(F[i], cap)-min(F[i-1], cap) for i in self.scored)
        return q

    def realize(self, m, q):
        """Construct a transport plan using interval matching, then re-audit it.

        Return triples (birth, redemption, par). T+1 denotes terminal stock.
        This routine has no knowledge of the optimizing recurrences.
        """
        assert len(q) == len(self.B) and not any(q[:self.K+1])
        assert 0 <= m <= self.B[-1]
        buckets = [[] for _ in self.B]
        def job(left, right, exit_date, volume):
            assert volume >= 0
            if not volume:
                return
            assert 0 <= left <= right <= self.T
            buckets[left].append((right, exit_date, volume))
        for i in range(1, self.K+1):
            job(0, i, i, self.R[i])
        for i in self.scored:
            job(0, self.b[i], i, self.R[i]-q[i])
            job(self.b[i]+1, i, i, q[i])
        job(0, self.K, self.T+1, m)
        job(self.K+1, self.T, self.T+1, self.B[-1]-m)
        heap, plan = [], []
        for j, available in enumerate(self.X):
            for x in buckets[j]:
                heappush(heap, x)
            while available:
                assert heap
                end, exit_date, need = heappop(heap)
                assert end >= j
                amount = min(available, need)
                plan.append((j, exit_date, amount))
                available -= amount
                if need > amount:
                    heappush(heap, (end, exit_date, need-amount))
        assert not heap
        arrives = [0]*len(self.B)
        leaves = arrives.copy()
        young = arrives.copy()
        observed = retained = 0
        for i, t, amount in plan:
            assert 0 <= i <= t and amount > 0
            arrives[i] += amount
            if t == self.T+1:
                observed += amount
                retained += amount*(i <= self.K)
            else:
                leaves[t] += amount
                if t>self.K and i>self.b[t]:
                    young[t] += amount
        assert tuple(arrives) == self.X and tuple(leaves) == self.R
        assert retained == m and observed == self.B[-1] and young == list(q)
        return plan


def calendar_chain(K, b):
    """Longest sequence of stock arcs that cannot be merged in pairs."""
    arcs = []
    prev, end = -1, K
    for t in range(K+1, len(b)):
        if prev < b[t] < t:
            prev, end = max(b[t], end), t
            arcs.append((prev, t))
    return arcs


def months(B, R, K, h):
    assert h >= 1 and K >= h-1
    return Book(tuple(B), tuple(R), K, tuple(t-h for t in range(len(B))))


def slopes(value, left, right):
    """Discrete convex function. Certify linear runs using the first increment."""
    v = lru_cache(None)(value)
    segments = Counter()
    def split(a, b):
        if b <= a:
            return
        k = v(a+1)-v(a)
        assert k >= 0 and v(b)-v(a) >= k*(b-a)
        if v(b)-v(a) == k*(b-a):
            segments[k] += b-a
        else:
            m = (a+b)//2
            split(a, m)
            split(m, b)
    split(left, right)
    return segments


@dataclass
class Curve:
    total: int
    D: int
    M: int
    low: int
    high: int
    ceiling: int
    lengths: Counter

    def bounds(self, m):
        assert self.D <= m <= self.M
        c = m-self.D
        y = self.low
        for k in sorted(self.lengths):
            g = min(c, self.lengths[k])
            y += k*g
            c -= g
        z = min(self.ceiling, self.high+m-self.D)
        assert c == 0 and 0 <= y <= z <= self.total
        return y, z

    def knots(self):
        x = self.D
        grid = {x, x+self.ceiling-self.high, self.M}
        for k in sorted(self.lengths):
            x += self.lengths[k]
            grid.add(x)
        assert x == self.M and all(self.D <= z <= self.M for z in grid)
        return sorted(grid)

    def majority(self):
        if 2*self.bounds(self.M)[0] <= self.total:
            return None
        l, u = self.D, self.M
        while u>l:
            i = (l+u)//2
            if 2*self.bounds(i)[0] > self.total:
                u = i
            else:
                l = i+1
        return l


def curve(book, h=None, verify=True):
    D, M = book.D, book.M
    def value(m):
        return book.total-book.late_prefix(m)[-1]
    runs = slopes(value, D, M)
    P, beta = book.short_prefix()
    c = Curve(book.total, D, M, value(D), min(P[-1], beta+D),
              min(P[-1], beta+M), runs)
    limit = len(calendar_chain(book.K,book.b))
    assert max(runs, default=0) <= limit
    if h:
        a, r = divmod(book.T-book.K, h+1)
        assert limit == 2*a+bool(r)
    if verify:
        for m in c.knots():
            for side, n in zip(('lo', 'hi'), c.bounds(m)):
                q = book.counts(m, side)
                assert sum(q) == n
                book.realize(m, q)
    return c


def pool(curves):
    runs = Counter()
    for c in curves:
        runs.update(c.lengths)
    return Curve(*(sum(getattr(c, key) for c in curves) for key in
                   ('total', 'D', 'M', 'low', 'high', 'ceiling')), runs)


def allocate(curves, m, side):
    """Realize a pooled frontier point as issue-specific exact cores."""
    assert side in ('lo', 'hi')
    cores = [c.D for c in curves]
    left = m-sum(cores)
    jobs = []
    for j, c in enumerate(curves):
        if side == 'lo':
            jobs.extend((k, j, width) for k, width in c.lengths.items())
        else:
            one = c.ceiling-c.high
            jobs.extend([(-1, j, one), (0, j, c.M-c.D-one)])
    for _, j, width in sorted(jobs):
        x = min(width, left)
        cores[j] += x
        left -= x
    assert left == 0
    return cores
