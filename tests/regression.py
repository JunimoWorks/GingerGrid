"""Differential checks with a tiny, independent exhaustive placement oracle."""
import copy
from itertools import combinations,product
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from check import load, verify, decode, require, layout_key, layouts, COST_ORDER
from ties import recount

exe=Path(sys.argv[1]).resolve()

def all_best(m,pressure,union,price):
    # Independent oracle. Include every site, every type, and the empty choice.
    t,p=decode(m)
    options=[]
    for x,y in sorted(p):
        row=[None]
        for r in range(4 if pressure else 3):
            tiles={(x+i,y+j) for i in range(-3,4) for j in range(-3,4)
                   if (max(abs(i),abs(j))<=r if r else abs(i)+abs(j)<=1)}
            row.append(((x,y,COST_ORDER[r]),tiles,price[r] if price else 0))
        options.append(row)
    best=None
    sols=set()
    for combo in product(*options):
        picks=[opt for opt in combo if opt]
        centers={key[:2] for key,_,_ in picks}
        footprint=set().union(*(f for _,f,_ in picks))
        area=sum(len(f) for _,f,_ in picks)
        overlap=area-len(footprint)
        if not union and overlap:continue
        benefit=len((t & footprint)-centers)
        aligned=sum(k==l and (x==u or y==v) for (x,y,k),(u,v,l) in combinations([p[0] for p in picks],2))
        score=(benefit,-overlap,-sum(k for _,_,k in picks),-len(picks),benefit-area+len(picks),aligned)
        if best is None or score>best:
            best=score
            sols.clear()
        if score==best:
            sols.add(tuple(sorted(key for key,_,_ in picks)))
    return sols

def brute(m,pressure=False,union=False):
    T,P=decode(m)
    sites=sorted(P)
    # Build choices by site, deliberately including useless sprinklers.
    choices=[]
    for x,y in sites:
        opts=[]
        for r in range(4 if pressure else 3):
            F={(x+i,y+j) for i in range(-3,4) for j in range(-3,4)
               if (abs(i)+abs(j)<=1 if r==0 else max(abs(i),abs(j))<=r)}
            opts.append(F)
        choices.append(opts)
    def go(i,used,centers,area):
        if i==len(sites):
            crop=(used& T)-centers
            return (len(crop),len(used)-area,-len(centers),len(crop)+len(centers)-area)
        best=go(i+1,used,centers,area)
        for F in choices[i]:
            if union or F.isdisjoint(used):
                best=max(best,go(i+1,used|F,centers|{sites[i]},area+len(F)))
        return best
    return go(0,set(),set(),0)

def run(m,ok=True,flags=()):
    src.write_text(json.dumps(m))
    p=subprocess.run([exe,src,out,*flags],capture_output=True,text=True,timeout=100)
    require((p.returncode==0)==ok,f"unexpected status {p.returncode} {p.stderr}")
    if ok:
        return load(out)

def reject(bad):
    try: verify(bad,strict=True)
    except ValueError: return
    raise AssertionError("tamper not detected")

def fixture(*rows):
    return dict(schema="gingergrid.map.v1",name="tiny",origin=[-2,73],rows=list(rows))

with tempfile.TemporaryDirectory() as d:
    src,out=Path(d)/'in.json',Path(d)/'out.json'
    cases=[fixture('*'),fixture('+++'),fixture('.+'),fixture('.#+'),fixture('+.','++'),
           fixture('+#+','#.#','+#+'),fixture('++*++'),fixture('.*#*.'),fixture('..*.','*#+.')]
    rng=random.Random(1401)
    for _ in range(48):
        a=list('+'+''.join(rng.choice('##+.*') for _ in range(11)))
        rng.shuffle(a)
        cases.append(fixture(*[''.join(a[i:i+4]) for i in range(0,12,4)]))
    def check_case(m,pressure=False,union=False):
        switches=(["--pressure"] if pressure else [])+(["--yield-first"] if union else [])
        plan=run(m,flags=switches)
        a,_,_=verify(plan,m)
        require(plan["rules"]==dict(pressure=pressure,yield_first=union,min_cost=False,costs=[1,2,4,8]),"switch mismatch")
        got=(a["watered_crops"],-a["overlap"],-a["sprinklers"],-a["waste"])
        want=brute(m,pressure,union)
        require(got==want,str((m,switches,got,want)))
        return plan
    for m in cases:
        check_case(m)
    # Small enough to enumerate every subset, including overlaps and empty sites.
    small=[fixture("+++"),fixture("*##+"),fixture(".##+##."),fixture("+..+..+"),fixture(".+###.+###.+")]
    for _ in range(19):
        a=list('+'+''.join(rng.choice('#+') for _ in range(23)))
        for i in rng.sample(range(1,24),rng.randint(1,5)):
            a[i]=rng.choice('.*')
        small.append(fixture(*[''.join(a[i:i+8]) for i in range(0,24,8)]))
    for m in small:
        for mode in [(True,False),(False,True),(True,True)]:
            check_case(m,*mode)
    square=fixture(*(['+++++++']*3+['+++*+++']+['+++++++']*3))
    for pressure,water in ((False,24),(True,48)):
        a=check_case(square,pressure)["summary"]
        require(a["watered_crops"]==water and a["pressure_nozzles"]==int(pressure),"center or radius")
    require(run(square)==run(square,flags=["--no-pressure"]),"default changed")
    for flags in (["--no-pressure","--pressure"],["--pressure","--pressure"],["--bad"]):
        run(square,False,flags)
    for m in [fixture(''),fixture('##'),fixture('**','*'),fixture('*?'),dict(fixture('*'),origin=[1.2,2])]:
        run(m,False)
    print(f'{len(cases)+3*len(small)+2} exhaustive checks, 5 bad maps, defaults and 3 bad flags passed.')
    known={"main":(749,43,251),"door-clear":(749,44,239),"inside-only":(737,40,155),
           "extended":(848,65,504),"bound-land":(749,43,251),"bound-bridges":(749,43,215)}
    certificates=0
    for name,scores in known.items():
        m=load(root/f'data/{name}.json')
        alt={"inside-only":(753,23,207),"extended":(862,41,694)}.get(name,(762,24,302))
        for suffix,expected in [("",scores),("-pressure",alt)]:
            case=name+suffix
            doc=load(root/f'results/plans/{case}.json')
            require(doc["rules"]==dict(pressure=bool(suffix),yield_first=False,min_cost=False,costs=[1,2,4,8]),"wrong policy")
            a,flags,ub=verify(doc,m,strict=True)
            certificates+=len(flags)
            require((a['watered_crops'],a['sprinklers'],a['waste'])==expected,case)
            if name!='inside-only': require(ub==expected[0]+bool(suffix),"coverage bound")
    m=load(root/'data/main.json')
    soft=load(root/"results/plans/main-yield.json")
    a,flags,ub=verify(soft,m,strict=True)
    certificates+=len(flags)
    require((a["watered_crops"],ub,a["overlap"],a["overlap_tiles"],a["sprinklers"],a["waste"])==(763,763,50,42,25,397),"yield-first")
    for suffix,args in [("",[]),("-pressure",["--pressure"]),("-yield",["--pressure","--yield-first"])]:
        result=run(m,flags=args)
        a=verify(result,m,strict=True)[0]
        ref=load(root/f'results/plans/main{suffix}.json')["summary"]
        require(all(a[k]==ref[k] for k in ("watered_crops","overlap","sprinklers","waste")),"main regression")
    for scenario in ('bound-land','bound-bridges'):
        T,P=decode(m)
        T2,P2=decode(load(root/f'data/{scenario}.json'))
        require(T==T2 and P<P2,"not a superset")
    for field in ('duplicate','count','dual','witness','type'):
        bad=copy.deepcopy(load(root/'results/plans/main.json'))
        if field=='duplicate': bad['placements'].append(bad['placements'][0])
        if field=='count': bad['summary']['watered_crops']+=1
        if field=='dual': bad['optimality']['stages'][1]['dual']['cell_prices'].pop()
        if field=='witness': bad['optimality']['witnesses'][0]=[0,0]
        if field=='type': bad['placements'][0]['kind']='unknown'
        reject(bad)
    for field in ("switch","reaches","link","overlap"):
        bad=copy.deepcopy(soft)
        if field=="switch": bad["rules"]["pressure"]=False
        if field=="reaches": bad["placements"][0]["reaches"]+=1
        if field=="link": bad["optimality"]["stages"][0]["dual"]["link_prices"].clear()
        if field=="overlap": bad["summary"]["overlap_tiles"]+=1
        reject(bad)
    print(f'{certificates} published certificates, 3 main re-solves, site nesting and 9 corruption tests passed.')

    from adapt import adapt
    sim=adapt(m,m,block=[(71,47)],reserve=[(72,42)])
    a,b=decode(sim)
    require(a==T-{(71,47)} and b==P-{(71,47),(72,42)},"overlay")
    # This last objective has a genuine integrality gap. A loose LP
    # certificate must not be reported as proof of integer optimality.
    hard=fixture('*##*+*+', '*#+*+##', '.*#+#.*', '#*#*+*+', '+#***.*', '**.****', '##+*.**')
    plan=run(hard)
    require(brute(hard)==(28,0,-4,-36),"exhaustive MIP cross-check")
    stats,flags,_=verify(plan,hard)
    require((stats["watered_crops"],stats["sprinklers"],stats["waste"])==(28,4,36),"MIP regression")
    require(not flags[2] and plan["optimality"]["stages"][2]["method"]=="MIP","MIP fallback")
    reject(plan)
    print('Survey intersection, true MIP fallback and loose certificate checks passed.')

    checks=0
    for m in small:
        for pressure,union,price in [(True,False,[1,2,4,8]),(False,False,[2,5,7,90]),
                                      (True,True,[1,2,4,8]),(False,True,[1,6,8,20]),
                                      (True,False,None),(True,True,None)]:
            opts=["--all-optima"]+(["--pressure"] if pressure else [])+(["--yield-first"] if union else [])
            if price:
                opts+=["--min-cost"] if price==[1,2,4,8] else ["--costs",",".join(map(str,price))]
            plan=run(m,flags=opts)
            verify(plan,m)
            require(plan["enumeration"]["complete"] and plan["rules"]["min_cost"]==bool(price),"mode")
            want=all_best(m,pressure,union,price)
            require({layout_key(s) for s in layouts(plan)}==want,"wrong ties on "+str(m))
            checks+=1
    print(checks,"independent exhaustive comparisons of all tied layouts passed.")
    for v in ["","1,2","1,2,3,4,5","-1,2,3,4","1,1,1,1","0,2,4,8","1,2,5,4","1,2,3,1001","1.0,2,4,8","1,2,4,8!"]:
        run(square,False,["--costs",v])
    run(square,False,["--costs"])
    run(square,False,["--costs","1,2,3,4","--costs","1,2,3,4"])
    require(run(square,flags=["--min-cost"])==run(square,flags=["--costs","1,2,4,8"]),"price shortcut")
    m=load(root/"data/main.json")
    for suffix,gold in [("",(1,43)),("-cost",(1,44)),("-pressure",(1,24)),("-pressure-cost",(2,27))]:
        old=load(root/("results/plans/main"+suffix+".json"))
        stats=recount(old)
        require((stats["layouts"],stats["common"])==gold,"wrong tied set")
    cost=load(root/"results/plans/main-pressure-cost.json")
    for field in ("price","order","alt","dupe","cost","lock","pairs","hist","best"):
        bad=copy.deepcopy(cost)
        if field=="pairs":bad["summary"]["horizontal_pairs"]+=1
        if field=="hist":bad["optimality"]["alignment"]["histogram"][0][1]+=1
        if field=="best":bad["optimality"]["alignment"]["value"]+=1
        if field=="price":bad["rules"]["costs"][-1]=9
        if field=="order":bad["objective_order"][2:4]=reversed(bad["objective_order"][2:4])
        if field=="alt":bad["alternatives"][0]["placements"][0]["x"]+=1
        if field=="dupe":bad["alternatives"][0]={k:bad[k] for k in bad["alternatives"][0]}
        if field=="cost":bad["summary"]["cost"]-=1
        if field=="lock":bad["optimality"]["stages"][2]["dual"]["lock_prices"][1]+=3
        reject(bad)
    bad=copy.deepcopy(cost)
    bad["alternatives"].pop()
    bad["enumeration"]["saved"]-=1
    try:recount(bad)
    except ValueError:pass
    else:raise AssertionError("missing tie went unnoticed")
    print("Cost arguments, published ties, alternative corruption and deletion checks passed.")
