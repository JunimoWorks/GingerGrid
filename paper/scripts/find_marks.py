"""Optional discovery step. The supplied proofs can be checked without SciPy.
Usage: python find_marks.py output_dir [--types 3|4]
"""
import argparse
from pathlib import Path
import json
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, hstack, vstack
from audit import MAPS, PLANS, PAPER, BASE, TARGETS, candidates, load, map_layers, require

def search(k, out):
    t,p=map_layers(load(MAPS/'main.json'))
    a=list(candidates(t,p,k))
    q=sorted(set().union(*(f for _,f,_ in a)))
    m=len(q)
    idx=dict(zip(q,range(m)))
    i,l=zip(*[(r,idx[v]) for r,(_,f,_) in enumerate(a) for v in f])
    mat=coo_matrix((np.ones(len(i)),(i,l)),shape=(len(a),m)).tocsr()
    one=np.ones(m)
    mat=vstack([mat,-one])
    # h = positive part - negative part. Limit negative weights to 2
    # for this search only. Equality of the signed total is the last row.
    A=hstack([mat,-mat])
    ub=np.r_[[int(v in t) for v in q],2*one]
    b,n,_=TARGETS[k]
    result=[]
    for j in (0,1):
        total=len(t)-b+j*n
        rhs=np.r_[[int((x,y) in t)+j for (x,y,c),_,_ in a],-total]
        lb=np.full(len(rhs),-np.inf)
        lb[-1]=-total
        sol=milp(np.r_[0*one,one],integrality=1,bounds=Bounds(0,ub),
                 constraints=LinearConstraint(A,lb,rhs),options={'mip_rel_gap':0.0})
        if not sol.success:
            raise RuntimeError(sol.message)
        marks={v:round(float(w)) for v,w in zip(q,sol.x[:m]-sol.x[m:])}
        require(sum(marks.values())==total,'total mismatch')
        require(all(w<=int(v in t) for v,w in marks.items()),'weight bound')
        for (x,y,c),f,_ in a:
            require(sum(marks[v] for v in f)<=int((x,y) in t)+j,'mark inequality')
        result.append([[x,y,w] for (x,y),w in marks.items() if w])
        print('stage',j,'sum',total,'support',len(result[-1]),'negative mass',sol.fun)
    out.mkdir(parents=True,exist_ok=True)
    (out/f'new-marks{k}.json').write_text(json.dumps(result)+'\n',encoding='utf-8')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path)
    ap.add_argument('--types',type=int,choices=(3,4),default=4)
    args=ap.parse_args()
    search(args.types,args.directory)
