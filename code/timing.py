"""Enumerate actual within-month dates and hypothetical maturity choices.

Small ledgers use integer months 1,...,4. The two within-month instants are
before and after a scheduled date. This is a check against the calendar and
completion bounds, independent of the large-sample aggregation.
"""
from fractions import Fraction
from itertools import combinations_with_replacement as ordered, product
from frontier import Book, months
from check import match


def books(T=4):
    for n in range(1,5):
        for births in ordered(range(1,T+1),n):
            for ends in ordered(range(1,T+2),n):
                if any(i>t for i,t in zip(births,ends)):
                    continue
                B=tuple(sum(i<=j<t for i,t in zip(births,ends)) for j in range(T+1))
                R=tuple(ends.count(t) for t in range(T+1))
                yield B,R,ends,list(match(births,ends))


def exposure(coupons,i,t):
    # Each matched lot can enter before or after its month's scheduled date,
    # and leave before or after its exit month's. At equal instants, enter first.
    vals=[sum(a<d<b for d in coupons)
          for a,b in product((3*i-1,3*i+1),(3*t-1,3*t+1)) if a<=b]
    assert vals
    return min(vals),max(vals)


def calendar(T=4):
    tests=0
    for mask in product((0,1),repeat=T):
        due=[i+1 for i,x in enumerate(mask) if x]
        limits={(i,t):exposure([3*k for k in due],i,t)
                for i in range(1,T+1) for t in range(i,T+1)}
        for r in (1,2,3):
            def threshold(t,delay):
                paid=[d for d in due if d<=t-delay]
                return paid[-r]-delay if len(paid)>=r else 0
            b=tuple(threshold(t,0) for t in range(T+1))
            a=tuple(threshold(t,1) for t in range(T+1))
            for B,R,y,histories in books(T):
                direct_lo=min(sum(limits[i,t][1]<r for i,t in zip(x,y) if t<=T)
                              for x in histories)
                direct_hi=max(sum(limits[i,t][0]<r for i,t in zip(x,y) if t<=T)
                              for x in histories)
                assert direct_lo==sum(Book(B,R,0,b).counts(0,'lo'))
                assert direct_hi==sum(Book(B,R,0,a).counts(0,'hi'))
                tests+=1
    return tests


def completion(T=4):
    tests=0
    for B,R,y,histories in books(T):
        for K in range(T):
            V=sum(R[K+1:])
            if not V:
                continue
            for h in range(1,K+2):
                best=Fraction(1)
                decisions=list(product((0,1),repeat=B[-1]))
                for x in histories:
                    short=sum(t-i<h for i,t in zip(x,y) if K<t<=T)
                    held=[i for i,t in zip(x,y) if t==T+1]
                    for d in decisions:
                        new=sum(u for i,u in zip(held,d) if T+1-i<h)
                        best=min(best,Fraction(short+new,V+sum(d)))
                z=months(B+(0,),R+(B[-1],),K,h)
                q=z.counts(0,'lo')
                assert Fraction(sum(q[:-1]),V+B[-1]-q[-1])==best
                tests+=1
    return tests


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O.')
    print(calendar(),'coupon cases agree with within-month timing enumeration.')
    print(completion(),'maturity cases agree with direct fraction minimization.')
