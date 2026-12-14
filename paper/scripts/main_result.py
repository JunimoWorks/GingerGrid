#!/usr/bin/env python3
"""Check the two crop bounds from the typeset data. Pass --lp to solve Eq. (10).

The default proof needs only the Python standard library and the source tables.
No optimizer outputs, weights outside the article, or saved plans are used.
"""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from marked_tiles import rows, numbers, terrain, marks


def check(test, message):
    if not test:
        raise ValueError(message)


def shapes(sites, field):
    for x, y in sorted(sites, key=lambda p:(p[1],p[0])):
        for k, radius in [('P',3), ('I',2), ('Q',1), ('B',1)]:
            f = {(x+i,y+j) for i in range(-radius,radius+1)
                           for j in range(-radius,radius+1) if k!='B' or not i or not j}
            gain = len((f & field)-{(x,y)})
            if gain:
                yield (x,y,k), (f,gain)


def check_placements(a, field, selected, disjoint=True):
    tiles = Counter()
    for k in selected:
        tiles.update(a[k][0])
    centers = {(x,y) for x,y,_ in selected}
    check(len(centers)==len(selected), 'two devices share one center')
    if disjoint:
        check(max(tiles.values())==1, 'overlapping footprints')
    return len((field & set(tiles))-centers),sum(tiles.values())-len(tiles)


def check_weights(a,field):
    # The columns of Table IV contain the positive weights. The caption
    # specifies a single negative entry for each assignment.
    h = [{(60,65):-1},{(95,66):-1}]
    for row in rows('marks'):
        for j in (0,1):
            for y in numbers(row[2*j]):
                for x in numbers(row[2*j+1]):
                    check((x,y) not in h[j], 'duplicate weight')
                    h[j][x,y]=1
    for j,w in enumerate(h):
        check(all(v<=int(q in field) for q,v in w.items()), 'invalid tile weight')
        check(max(sum(w.get(q,0) for q in f)-int((x,y) in field)
                  for (x,y,k),(f,b) in a.items())==j, 'invalid footprint bound')
    d,dm=(sum(w.values()) for w in h)
    return len(field)-d,dm-d


def lp(a,field):
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import csc_matrix
    idx={}
    indices=[]
    start=[0]
    gain=[]
    for f,b in a.values():
        indices.extend(idx.setdefault(q,len(idx)) for q in sorted(f))
        start.append(len(indices))
        gain.append(b)
    M=csc_matrix((np.ones(len(indices)),indices,start),shape=(len(idx),len(a)))
    check(M.shape==(1649,3836) and M.nnz==90216, 'matrix dimensions')
    # The objective vector contains only individual crop counts.
    # No constraint fixes either the yield or the number of sprinklers.
    res=linprog(-np.array(gain), A_ub=M, b_ub=np.ones(len(idx)),
                bounds=(0,None),method='highs')
    check(res.success,res.message)
    print(f'First LP: {-res.fun:.10g}, {M.shape[0]} rows, {M.shape[1]} columns, {M.nnz} nonzeros')
    check(abs(-res.fun-762)<1e-6, 'LP optimum')
    # Different LP optima can have different integrality properties.
    if np.max(np.abs(res.x-np.rint(res.x)))<=1e-7:
        selected=[key for key,v in zip(a,res.x) if v>.5]
        check(check_placements(a,field,selected)==(762,0),'LP placement')
        print('The returned solution is integral and its footprints water 762 distinct crops.')
    else:
        print('This LP optimum is fractional. Table III attains its objective with a binary layout.')


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--lp',action='store_true',help='also solve the first LP using SciPy and HiGHS')
    args=parser.parse_args()
    T,P=terrain()
    a=dict(shapes(P,T))
    check((len(T),len(P),len(a))==(777,1080,3836), 'Table I')
    if args.lp:
        lp(a,T)
    selected=[]
    counts=[]
    for y,k,xs,expected in rows('coords'):
        group=[(x,int(y),k) for x in numbers(xs)]
        total=sum(a[key][1] for key in group)
        check(total==int(expected), 'invalid Table III row '+y)
        counts.append(total)
        selected+=group
    B,m=check_weights(a,T)
    W,O=check_placements(a,T,selected)
    check((W,O,len(selected),sum(counts))==(B,0,m,B),'disjoint solution')
    print('Table III:',counts,'sum =',B,'sprinklers =',m)
    print('Table IV: disjoint upper bound =',B,'count lower bound at that yield =',m)
    J=marks()
    check(set(J)<=T and len(set(J))==len(J)==14, 'invalid marked tiles')
    dist=lambda q,p:max(abs(q[0]-p[0]),abs(q[1]-p[1]))
    outside=min(dist(q,p) for q in J for p in P-T)
    apart=min(dist(q,p) for q,p in combinations(J,2))
    check(outside>=4 and apart>=7,'the marked squares do not prove the claimed bound')
    # Construct the placement in the overlap figure independently of the solver.
    centers={46:[71,78,85,92,99],53:[68,75,82,89,96],60:[64,71,78,85,92,99],
             67:[63,70,77,84,91,98],68:[61],70:[58]}
    selected=[(x,y,'P') for y,xs in centers.items() for x in xs]+[(98,41,'Q')]
    W,O=check_placements(a,T,selected,False)
    check((W,O,len(selected))==(len(T)-len(J),50,25),'overlap solution')
    print('Min. distances to exterior sites and between marked tiles:',outside,apart)
    print('Overlap: upper bound =',len(T)-len(J),'attained =',W,'repeated incidences =',O)


if __name__=='__main__':
    main()
