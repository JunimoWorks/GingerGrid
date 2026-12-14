#!/usr/bin/env python3
"""Independent exact-cover recount, signed-mark proof, comparison and LP audit.
Run from any directory with Python 3.9+. No external package, no solver.
"""
import argparse
from collections import Counter
from pathlib import Path
import hashlib
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / 'tools'))
from check import verify, load, require
from baseline import paper_plan

PAPER = Path(__file__).resolve().parents[1]
ROOT = PAPER.parent
MAPS = ROOT/'data'
BASE = ROOT/'results'/'verification'
PLANS = ROOT/'results'/'plans'
KIND = {4:'basic',8:'quality',24:'iridium',48:'pressure_iridium'}
TARGETS = {3:(749,43,251),4:(762,24,302)}
# Fixed problem definitions. SHA values are independent of line endings.
MAIN_SHA = '4df378c172fe009cd69e184ccab37c5e388f6238282d719d5b33fdc44a4f89bd'

def key(q):
    return q[1],q[0]

def map_layers(m):
    x,y=m['origin']
    a={(x+i,y+j):v for j,row in enumerate(m['rows']) for i,v in enumerate(row)}
    return ({p for p,v in a.items() if v in '*+'},{p for p,v in a.items() if v in '*.'})

def candidates(t,p,k):
    """Columns indexed by capacity and center. Use explicit geometric masks."""
    offsets={4:{(0,0),(1,0),(-1,0),(0,1),(0,-1)}}
    for r in range(1,k):
        offsets[(2*r+1)**2-1]={(i,j) for i in range(-r,r+1) for j in range(-r,r+1)}
    for x,y in sorted(p,key=key):
        for c,off in offsets.items():
            f=frozenset((x+i,y+j) for i,j in off)
            gain=len(t & f)-int((x,y) in t)
            if gain:
                yield (x,y,c), f, gain

def evaluate(rows,t):
    u=set()
    n=b=c=0
    for (x,y,cap),f,g in rows:
        require(u.isdisjoint(f),'overlap')
        u.update(f)
        require(len(f)==cap+1 and g==len((t & f)-{(x,y)}),'bad footprint')
        n+=1
        b+=g
        c+=cap
    return b,n,c-b

def baselines(a,t,k):
    # All nonempty placements on a uniform lattice, then fill unoccupied space.
    w=2*k-1
    order=sorted(a,key=lambda v:(-v[2],v[0][2]-v[2],v[0][1],v[0][0],v[0][2]))
    grid,extended=[],[]
    for i in range(w):
        for j in range(w):
            take=[v for v in a if v[0][2]==w*w-1 and (v[0][0]%w,v[0][1]%w)==(i,j)]
            grid.append(evaluate(take,t))
            u=set().union(*(v[1] for v in take))
            for v in order:
                if v[1].isdisjoint(u):
                    take.append(v)
                    u.update(v[1])
            extended.append(evaluate(take,t))
    return [min(s,key=lambda z:(-z[0],z[1],z[2])) for s in (grid,extended)]

def prove(t,p,k,reverse=False,archive=None):
    a=list(candidates(t,p,k))
    b,n,w=TARGETS[k]
    domain=set().union(*(v[1] for v in a))
    stats=dict(columns=len(a),rows=len(domain),nonzeros=sum(len(v[1])for v in a))
    stats['baseline']=baselines(a,t,k)
    hlist=load(BASE/f'marks{k}.json')
    require(len(hlist)==2,'two certificates required')
    must=set()
    pool=set(range(len(a)))
    stats['marks']=[]
    for j,h in enumerate(hlist):
        mark={(x,y):v for x,y,v in h}
        require(len(mark)==len(h) and mark.keys()<=domain,'mark domain')
        require(all(type(v)==int and v<=int(q in t) for q,v in mark.items()),'price sign')
        require(sum(mark.values())==len(t)-b+j*n,'mark sum')
        tight=set()
        for i,((x,y,c),f,_) in enumerate(a):
            z=sum(mark.get(q,0) for q in f)
            rhs=int((x,y) in t)+j
            require(z<=rhs,'signed inequality')
            if z==rhs:
                tight.add(i)
        pool &= tight
        must.update(q for q in domain if mark.get(q,0)<int(q in t))
        stats['marks'].append([len(mark),sum(mark.values()),len(pool)])
    idx={q:set() for q in domain}
    for i in pool:
        for q in a[i][1]:
            idx[q].add(i)
    # Simultaneous rounds: every option reaching any common cell must
    # also reach the mandatory cell, or it collides with its future cover.
    trace=[]
    while True:
        trace.append([len(pool),len(must)])
        bad,add=set(),set()
        for q in must:
            v=pool & idx[q]
            require(v,'uncoverable mandatory cell')
            common=frozenset.intersection(*(a[i][1] for i in v))
            add.update(common)
            for r in common:
                bad.update((pool & idx[r])-v)
        if not bad and add<=must:
            break
        pool-=bad
        must.update(add)
    stats['trace']=trace
    # Generalized exact cover: optional cells participate in conflicts.
    covers={q:idx[q]&pool for q in domain}
    clashes={i:set.union(*(covers[q] for q in a[i][1])) for i in pool}
    hist=Counter()
    winners=[]
    seen=set()
    def dfs(left,need,taken):
        if not need:
            # Both equality certificates are now saturated. With finite
            # positive candidate gains no further column can be inserted.
            require(not left,'a nonempty optional extension was overlooked')
            s=evaluate([a[i] for i in taken],t)
            require(s[:2]==(b,n) and s[2]>=w,'bad leaf score')
            z=tuple(sorted(a[i][0] for i in taken))
            require(z not in seen,'duplicate assignment')
            seen.add(z)
            hist[b+s[2]]+=1
            if s[2]==w:
                winners.append(set(z))
            return
        q=min(need,key=lambda q:(len(covers[q] & left),-q[1] if reverse else q[1],-q[0] if reverse else q[0]))
        for i in sorted(covers[q]&left,reverse=reverse):
            dfs(left-clashes[i],need-a[i][1],taken+[i])
    dfs(pool,must,[])
    require(winners,'matching solution absent')
    ref=paper_plan(PLANS/('main-pressure.json' if k==4 else 'main.json'))
    lookup={v:k for k,v in KIND.items()}
    sol={(v['x'],v['y'],lookup[v['kind']]) for v in ref['placements']}
    require(sol in winners,'published solution missing')
    from check import layouts
    included=[{(v['x'],v['y'],lookup[v['kind']]) for v in plan['placements']} for plan in layouts(ref)]
    require(len(included)==len(winners) and all(winner in included for winner in winners),'published set of optima')
    if k==4 and archive:
        entries=[]
        for z in sorted(seen,key=lambda v:(sum(a[2] for a in v),v)):
            waste=sum(a[2] for a in z)-b
            entries.append(dict(waste=waste,optimal=waste==w,
                placements=[dict(x=x,y=y,kind=KIND[c]) for x,y,c in sorted(z,key=lambda a:(a[1],a[0]))]))
        payload=dict(schema="gingergrid.archive.v1",map="main",pressure=True,overlap=0,
                     watered_crops=b,sprinklers=n,layouts=entries)
        archive.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    stable=set.intersection(*winners)
    stats.update(histogram=dict(sorted(hist.items())),count=len(seen),optima=len(winners),
                 fixed=sorted(stable),variants=sorted(sorted(s-stable) for s in winners))
    return stats

def check_gap():
    m=load(MAPS/'tests'/'gap.json')
    t,p=map_layers(m)
    a=list(candidates(t,p,3))
    plan=paper_plan(PLANS/'gap.json')
    data=load(BASE/'gap-fraction.json')
    s=data['denominator']
    z={(x,y,c):num for x,y,c,num in data['columns_xy_capacity_numerator']}
    require(s==3 and all(type(v)==int and 0<v<=s for v in z.values()),'control weights')
    require(z.keys()<={k for k,_,_ in a},'control domain')
    d=Counter()
    b=n=l=0
    for k,f,g in a:
        v=z.get(k,0)
        for q in f:
            d[q]+=v
        b+=v*g
        n+=v
        l+=v*(k[2]-g)
    require(max(d.values())<=s and (b,n,l)==(28*s,4*s,32*s),'control feasibility')
    stats,tight,_=verify(plan,m)
    require(tight==[True,True,False],'expected integrality gap')
    dual=plan['optimality']['stages'][2]['dual']
    require(dual['upper_numerator']==-32*dual['scale'],'LP bound')
    # The first two integer objectives are certified. Enumerate each
    # nonconflicting four-element set exactly once to settle the last.
    def visit(i,occ,gain,left,cost):
        if not left:
            if gain==28:
                yield cost
            return
        for j in range(i,len(a)-left+1):
            k,f,g=a[j]
            if f.isdisjoint(occ):
                yield from visit(j+1,occ|f,gain+g,left-1,cost+k[2]-g)
    require(min(visit(0,set(),0,4,0))==stats['waste']==36,'wrong integer value')
    print('Control: LP waste = 32 with denominator 3, integer waste = 36.')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,help='optional path for a fresh machine-readable report')
    ap.add_argument('--reverse',action='store_true',help='reverse tie and branch order')
    ap.add_argument('--archive',type=Path,help='export the 189 layouts before minimizing waste')
    global PLANS
    ap.add_argument('--plans',type=Path,default=PLANS,help='optional directory of recomputed plans')
    opts=ap.parse_args()
    PLANS=opts.plans
    check_gap()
    m=load(MAPS/'main.json')
    require(hashlib.sha256(json.dumps(m,sort_keys=True).encode()).hexdigest()==MAIN_SHA,'main instance changed')
    t,p=map_layers(m)
    require((len(t),len(p))==(777,1080),'size')
    out={k:prove(t,p,k,opts.reverse,opts.archive) for k in (3,4)}
    for k,r in out.items():
        print(k,{s:v for s,v in r.items() if s not in ('fixed','variants')})
        print('fixed',len(r['fixed']),'remaining choices',r['variants'])
    inside=map_layers(load(MAPS/'inside-only.json'))
    require(inside==(t,t),'inside-only map')
    last=set()
    for name in ['door-clear','main','bound-land','bound-bridges']:
        crops,centers=map_layers(load(MAPS/(name+'.json')))
        require(crops==t and last<centers,'nonnested sites')
        last=centers
    checks=0
    scores={}
    for name in ['main','door-clear','inside-only','bound-land','bound-bridges','extended']:
        data=load(MAPS/(name+'.json'))
        for tag in ['', '-pressure']+(['-yield'] if name=='main' else []):
            plan=paper_plan(PLANS/(name+tag+'.json'))
            require((plan['rules']['pressure'],plan['rules']['yield_first'],plan['rules']['min_cost'])==(bool(tag),tag=='-yield',False),'switches')
            summary,tight,_=verify(plan,data,strict=True)
            checks+=len(tight)
            scores[name+tag]=[summary[v] for v in ('watered_crops','overlap','sprinklers','waste')]
    require(checks==40 and scores['main-yield']==[763,50,25,397],'proof regression')
    arms=out[4]['variants']
    common={(x,y)for x,y,c in out[4]['fixed']}-t
    choices=[{(x,y)for x,y,c in arm} for arm in arms]
    require(common=={(59,70),(95,68),(99,49),(100,56)} and len(set.union(common,*choices)-t)==19,'deletion identity')
    for x,y in sorted(common):
        name=f'omit-{x}-{y}'
        data=load(MAPS/'tests'/(name+'.json'))
        require(map_layers(data)==(t,p-{(x,y)}),'wrong site deletion')
        doc=paper_plan(PLANS/(name+'.json'))
        require(doc['rules']['pressure'] and not doc['rules']['yield_first'] and not doc['rules'].get('min_cost',False),'obstruction rule')
        stats,tight,_=verify(doc,data,strict=True)
        checks+=len(tight)
        scores[name]=[stats[v] for v in ('watered_crops','overlap','sprinklers','waste')]
        require(scores[name]==([762,0,24,318] if x==95 else [762,0,25,302]),'obstruction score')
    require(checks==52,'stages')
    from ties import recount
    from check import layouts,layout_key
    expected={'main-cost':(False,False,8,749,0,166,44,227),
              'main-pressure-cost':(True,False,8,762,0,171,28,242),
              'main-yield-cost':(True,True,8,763,50,184,28,325),
              'main-price5':(True,False,5,762,0,113,24,306),
              'main-price16':(True,False,16,762,0,300,30,246)}
    for case,(pressure,union,price,*vals) in expected.items():
        doc=paper_plan(PLANS/(case+'.json'))
        require(doc['rules']==dict(pressure=pressure,yield_first=union,min_cost=True,costs=[1,2,4,price]),'cost settings')
        stats,tight,_=verify(doc,m,strict=True)
        checks+=len(tight)
        scores[case]=[stats[v] for v in ('watered_crops','overlap','cost','sprinklers','waste')]
        require(scores[case]==vals,case)
    out['cost_ties']={}
    for case,expected_count in [('main-cost',(4,34)),('main-pressure-cost',(4,26))]:
        doc=paper_plan(PLANS/(case+'.json'))
        rec=recount(doc,opts.reverse)
        require((rec['layouts'],rec['common'])==expected_count,'cost ties')
        out['cost_ties'][case]=rec
    require(checks==73,'extended stage count')
    # (effective, watered, doses, total price, devices, waste, saved)
    soil_cases={
        'main-soil3':(749,746,3,192,42,214,1),
        'main-soil5':(750,745,5,216,43,239,1),
        'main-cost-soil3':(749,749,0,166,44,227,1),
        'main-cost-soil5':(750,746,4,208,44,246,1),
        'main-pressure-soil3':(763,760,3,206,25,288,100),
        'main-pressure-soil5':(763,758,5,224,24,282,150),
        'main-pressure-cost-soil3':(763,760,3,199,28,228,2),
        'main-pressure-cost-soil5':(763,760,3,199,28,228,2)}
    out['soil_ties']={}
    out['branch_leaves']={}
    def leaves(d):
        return 1 if 'dual' in d else leaves(d['le'])+leaves(d['gt'])
    keys=[]
    for name,expected in soil_cases.items():
        d=paper_plan(PLANS/(name+'.json'))
        pressure='pressure' in name
        require(d["rules"]==dict(pressure=pressure,yield_first=False,min_cost='cost' in name,
                costs=[1,2,4,8],max_soil=int(name[-1]),soil_cost=10),name)
        s,tight,_=verify(d,m,strict=True)
        checks+=len(tight)
        scores[name]=[s[k] for k in ('effective_crops','watered_crops','soil_used','cost','sprinklers','waste')]
        require(tuple(scores[name])==expected[:-1] and not s['overlap'],name+' scores')
        require(d["enumeration"]==dict(complete=pressure,saved=expected[-1]),name+' enumeration')
        if pressure:
            r=recount(d,opts.reverse)
            out['soil_ties'][name]={k:r[k] for k in ('layouts','common','retained')}
            require(r['layouts']==expected[-1],name+' ties')
            if 'cost' in name:
                keys.append(set(map(layout_key,layouts(d))))
                require({tuple(a) for a in d["soil"]}=={(60,64),(59,65),(60,65)},'soil coordinates')
        for st in d['optimality']['stages']:
            if 'split_proof' in st:
                out['branch_leaves'][name+' '+st['objective']]=leaves(st['split_proof'])
    require(keys[0]==keys[1] and checks==101,'extended checks')
    # Holding all dual variables fixed, only the budget coefficient in
    # the right-hand side changes. The stage-2 test fixes B=763.
    def predict(case,j,cap):
        plan=paper_plan(PLANS/(case+'.json'))
        dual=plan['optimality']['stages'][j]['dual']
        return (dual['upper_numerator']+dual['soil_price']*(cap-plan['rules']['max_soil']))//dual['scale']
    require(predict('main-pressure-soil3',0,2)==762 and
            predict('main-pressure-soil5',0,9)==763 and
            predict('main-pressure-soil5',1,4)==-25 and
            predict('main-soil3',0,3)==749,'budget bounds')
    out['soil_thresholds']={'pressure_763':3,'pressure_763_at_24_devices':5,
                            'standard_750':4,'pressure_763_proven_interval':[3,9]}
    print('Exact integer checks:',checks,'tight stages for',len(scores),'plans.')
    out['scores']=scores
    if opts.out:
        opts.out.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    main()
