"""Separate optimality check using transportation duality in integer arithmetic.

The checker sees only the monthly market, a feasible transport plan, a
direction (min/max early) and a supporting price for the terminal core.
It neither computes an age bound nor uses the stock-cut recurrences.
"""
from collections import defaultdict


def certify(B, R, K, cutoff, triples, sign, price):
    # Objective: minimize sign * early - price * core, sign is +1 or -1.
    T = len(B)-1
    src = {i: B[i]-(B[i-1] if i else 0)+R[i] for i in range(T+1)}
    dst = dict(enumerate(R))
    dst[T+1] = B[-1]
    assert min(min(src.values()), min(dst.values())) >= 0
    src = {i:w for i,w in src.items() if w}
    dst = {i:w for i,w in dst.items() if w}
    used = defaultdict(int)
    out = defaultdict(int)
    target = 0
    def cost(i,t):
        if t==T+1:
            return -price*(i<=K)
        return sign*(t>K and i>cutoff[t])

    # Origin i has nonnegative index. Destination t has index -t.
    # A feasible potential must attain equality on every positive arc.
    adj=defaultdict(list)
    for i,t,w in triples:
        assert t>0 and i<=t and w>0
        used[i]+=w
        out[t]+=w
        c=cost(i,t)
        target+=c*w
        adj[i].append((-t,c))
        adj[-t].append((i,-c))
    assert src==dict(used) and dst==dict(out)
    comp, height = {}, {}
    groups=0
    for u in adj:
        if u in comp:
            continue
        todo=[u]
        comp[u]=groups
        height[u]=0
        groups+=1
        while todo:
            a=todo.pop()
            for b,c in adj[a]:
                if b in comp:
                    assert height[b]==height[a]+c
                else:
                    height[b]=height[a]+c
                    comp[b]=comp[a]
                    todo.append(b)
    # Impose potential[-t] - potential[i] <= cost(i,t) on every admissible arc.
    tight={}
    for i in src:
        for t in dst:
            if i>t:
                continue
            edge=comp[i],comp[-t]
            w=cost(i,t)-height[-t]+height[i]
            if edge not in tight or w<tight[edge]:
                tight[edge]=w
    shift=[0]*groups
    for _ in range(groups):
        changed=False
        for (u,v), w in tight.items():
            if shift[v]>shift[u]+w:
                shift[v]=shift[u]+w
                changed=True
        if not changed:
            break
    assert all(shift[v]-shift[u]<=w for (u,v),w in tight.items())
    val={i:height[i]+shift[j] for i,j in comp.items()}
    objective=sum(val[-t]*w for t,w in dst.items())-sum(val[i]*w for i,w in src.items())
    assert objective==target
    return objective
