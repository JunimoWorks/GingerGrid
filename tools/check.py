"""Verify feasibility and LP certificates with Python integers, without a solver."""
import argparse
import json
from collections import Counter
from pathlib import Path

KINDS=("iridium","quality","basic","pressure_iridium")
UNION_OBJECTIVES=["watered_crops","negative_overlap","negative_count","negative_capacity"]
ORDER=["min_overlap","max_watered_crops","min_sprinklers","min_waste"]
OBJECTIVES=["watered_crops","negative_count","negative_waste"]

def require(ok,message):
    if not ok:
        raise ValueError(message)

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def integer(x):
    require(type(x) is int, f"integer required: {x!r}")
    return x

def point(pair):
    x,y=pair
    return integer(x),integer(y)

def decode(m):
    require(m["schema"]=="gingergrid.map.v1" and isinstance(m["name"],str),"map version")
    x0,y0=point(m["origin"])
    T,P=set(),set()
    rows=m["rows"]
    require(isinstance(rows,list) and 1<=len(rows)<=512 and 1<=len(rows[0])<=512,"size")
    for y,line in enumerate(rows,y0):
        require(isinstance(line,str) and len(line)==len(rows[0]) and set(line)<=set("+*#."),"invalid row")
        for x,c in enumerate(line,x0):
            if c in "+*": T.add((x,y))
            if c in ".*": P.add((x,y))
    require(T,"empty crop layer")
    return T,P

def shape(p,kind):
    x,y=p
    if kind=="basic":
        return {p,(x+1,y),(x-1,y),(x,y+1),(x,y-1)}
    require(kind in KINDS,"unknown kind")
    r={"quality":1,"iridium":2,"pressure_iridium":3}[kind]
    return {(a,b) for a in range(x-r,x+r+1) for b in range(y-r,y+r+1)}

COST_ORDER=("basic","quality","iridium","pressure_iridium")

def costs(doc):
    return dict(zip(COST_ORDER,doc.get("rules",{}).get("costs",[1,2,4,8])))

def layout_key(plan):
    choices=[(a["x"],a["y"],a["kind"]) for a in plan["placements"]]
    choices.extend((x,y,"soil") for x,y in plan.get("soil",[]))
    return tuple(sorted(choices))

def alignment(key):
    """Unordered pairs, in the same row or column and of the same type."""
    def pairs(axis):
        freq=Counter((k,p[axis]) for *p,k in key if k!="soil")
        return sum(n*(n-1)//2 for n in freq.values())
    return pairs(1),pairs(0)

def layouts(doc):
    """Produce ordinary, single-plan documents sharing one proof."""
    for part in [None]+doc.get("alternatives",[]):
        single=dict(doc)
        if part is not None:
            require(set(part)==({"summary","placements","dry","occupied"}|({"soil"} if "soil" in doc else set())),"wrong alternative fields")
            single.update(part)
        if "alternatives" in doc:
            single.update(alternatives=[],enumeration={"complete":False,"saved":1})
        yield single

def columns(T,P,enabled,price=None):
    for p in P:
        for k in enabled:
            F=shape(p,k)
            b=len((F-{p})&T)
            if b:
                yield p,F,(b,)+((-price[k],) if price else ())+(-1,b+1-len(F))

def prices(table):
    out={}
    for x,y,v in table:
        p=point((x,y))
        require(p not in out and integer(v)>0,"duplicate/negative price")
        out[p]=v
    return out

def verify_bound(d,cols,values,j,T,union,limit,path=()):
    """Verify a scaled dual. Split rows use the signs of <= inequalities."""
    scale=integer(d["scale"])
    locks=list(map(integer,d["lock_prices"]))
    require(scale>0 and len(locks)==j,"dual shape")
    cell=prices(d["cell_prices"])
    budget=integer(d["soil_price"]) if limit else 0
    require(budget>=0,"negative soil budget price")
    def bound_for(a):
        return scale*a[j]-sum(v*c for v,c in zip(locks,a))
    ub=sum(cell.values())+sum(mult*v for mult,v in zip(locks,values))+budget*limit
    multipliers=list(map(integer,d.get("branch_prices",[])))
    require(len(path)==len(multipliers) and all(v>=0 for v in multipliers),"split prices")
    # For each split, every integer layout belongs to exactly one child.
    terms=Counter()
    for (kind,pos,sign,rhs),v in zip(path,multipliers):
        ub+=rhs*v
        terms[kind,pos]+=sign*v
    bysize={1:"soil",5:"basic",9:"quality",25:"iridium",49:"pressure_iridium"}
    if union:
        link=prices(d["link_prices"])
        center=prices(d["center_prices"])
        ub+=sum(center.values())
        domain=set()
        for p,F,a in cols:
            domain.update(F)
            soil=len(F)==1
            lhs=center.get(p,0)-sum(link.get(q,0) for q in F)+budget*soil
            k=bysize[len(F)]
            lhs+=terms[k,None]+terms[k,p]
            score=(-int(not soil and p in T),-len(F))+a[1:-2]+((0,-1) if soil else (-1,1-len(F)))
            require(lhs>=bound_for(score),"device inequality")
        for q in domain:
            require(link.get(q,0)+cell.get(q,0)>=bound_for((int(q in T),1)+(0,)*(len(values)-2)),"union inequality")
    else:
        for p,F,a in cols:
            k=bysize[len(F)]
            lhs=sum(cell.get(q,0) for q in F)+terms[k,None]+terms[k,p]+budget*(k=="soil")
            require(lhs>=bound_for(a),"dual inequality failed")
    require(integer(d["upper_numerator"])==ub,"dual numerator")
    return ub//scale

def check_dual(stage,cols,values,j,T,union,min_cost,limit):
    names=(UNION_OBJECTIVES if union else OBJECTIVES).copy()
    if limit:
        names[0]="effective_crops"
        if union:names[-1]="negative_capacity_plus_soil"
    if min_cost: names.insert(2 if union else 1,"negative_cost")
    require(stage["objective"]==names[j] and integer(stage["value"])==values[j],"stage objective")
    d=stage["dual"]
    ub=verify_bound(d,cols,values,j,T,union,limit)
    require(ub>=values[j] and (ub==values[j]) is d["tight"],"invalid root bound")
    if "split_proof" not in stage:
        return ub==values[j]
    require(limit and not d["tight"],"unexpected split proof")
    def visit(node,path):
        if "dual" in node:
            require(path and set(node)=={"dual"},"invalid split leaf")
            require(verify_bound(node["dual"],cols,values,j,T,union,limit,path)<=values[j],"loose leaf")
            return
        kind=node["kind"]
        require(kind in KINDS+("soil",),"invalid branch type")
        pos=point(node["center"]) if "center" in node else None
        k=integer(node["threshold"])
        visit(node["le"],path+[(kind,pos,1,k)])
        visit(node["gt"],path+[(kind,pos,-1,-k-1)])
    visit(stage["split_proof"],[])
    return True

def pointset(rows):
    pts=set(map(point,rows))
    require(len(pts)==len(rows),"duplicate position")
    return pts

def rules(doc):
    if doc["schema"]=="gingergrid.plan.v1":
        require("rules" not in doc,"v1 has no switches")
        return False,False
    if doc["schema"] in ("gingergrid.plan.v3","gingergrid.plan.v4"):
        r=doc["rules"]
        extra=set()
        if doc["schema"]=="gingergrid.plan.v4":
            extra={"max_soil","soil_cost"}
            require(0<integer(r["max_soil"])<2**64 and integer(r["soil_cost"])==10,"invalid soil rules")
        require(set(r)=={"pressure","yield_first","min_cost","costs"}|extra,"unexpected rules")
        require(all(type(r[k]) is bool for k in ("pressure","yield_first","min_cost")),"bad switches")
        c=r["costs"]
        require(type(c) is list and len(c)==4 and all(1<=integer(v)<=1000 for v in c)
                and sorted(set(c))==c,"bad prices")
        require(r["min_cost"] or c==[1,2,4,8],"unexpected reference prices")
        return r["pressure"],r["yield_first"]
    require(doc["schema"]=="gingergrid.plan.v2","plan version")
    r=doc["rules"]
    require(set(r)=={"pressure","yield_first"} and all(type(v) is bool for v in r.values()),"bad switches")
    return r["pressure"],r["yield_first"]

def verify(doc,expected=None,strict=False,_shared=None):
    pressure,union=rules(doc)
    has_soil=doc["schema"]=="gingergrid.plan.v4"
    modern=has_soil or doc["schema"]=="gingergrid.plan.v3"
    require(("soil" in doc)==has_soil,"unexpected soil field")
    price=costs(doc)
    min_cost=doc.get("rules",{}).get("min_cost",False)
    order=ORDER.copy()
    if has_soil: order[1]="max_effective_crops"
    if union: order[0],order[1]=order[1],order[0]
    if min_cost: order.insert(2,"min_cost")
    align=doc["optimality"].get("alignment")
    if align is not None: order.append("max_aligned_pairs")
    require(doc["objective_order"]==order,"wrong objective order")
    if expected is not None:
        require(expected==doc["map"],"input map mismatch")
    T,P=decode(doc["map"])
    old=doc["schema"]=="gingergrid.plan.v1"
    allowed=KINDS if pressure else KINDS[:3]
    centers=pointset([(a["x"],a["y"]) for a in doc["placements"]])
    require(centers<=P,"forbidden site")
    visited,kinds,hits=set(),Counter(),Counter()
    for a in doc["placements"]:
        p=(a["x"],a["y"])
        require(a["kind"] in allowed,"type disabled")
        F=shape(p,a["kind"])
        reach=(T&F)-centers
        require((F-{p})&T,"zero benefit option")
        require(a["on_crop"] is (p in T),"wrong on_crop")
        require(integer(a["waters"])==len(reach-visited),"credited water count")
        if not old: require(integer(a["reaches"])==len(reach),"reached water count")
        visited.update(reach)
        kinds[a["kind"]]+=1
        hits.update(F)
    overlap=sum(hits.values())-len(hits)
    require(union or not overlap,"overlap in packing")
    soil=pointset(doc.get("soil",[]))
    limit=min(len(T),doc.get("rules",{}).get("max_soil",0))
    require(soil<=T and not soil.intersection(hits) and len(soil)<=limit,"invalid soil placement or quantity")
    dry=T-set(hits)-soil
    require(pointset(doc["dry"])==dry and pointset(doc["occupied"])==T&centers,"tile lists")
    n=len(centers)
    crops=len(visited)
    capacity=sum(hits.values())-n
    waste=capacity-crops
    cols=_shared[0] if _shared else list(columns(T,P,allowed,price if min_cost else None))
    if has_soil and not _shared:
        cols.extend((q,{q},(1,)+((-10,) if min_cost else ())+(0,0)) for q in T)
    effective=crops+len(soil)
    actual=dict(plantable=len(T),allowed_centers=len(P),candidates=len(cols)-(len(T) if has_soil else 0),
                watered_crops=crops,sprinklers=n,by_kind={k:kinds[k] for k in (KINDS[:3] if old else KINDS)},
                on_crop=len(T&centers),off_crop=len(centers-T),unwatered=len(dry),
                overlap=overlap,waste=waste,capacity=capacity)
    if not old:
        actual.update(pressure_nozzles=kinds["pressure_iridium"],
                      iridium_bodies=kinds["iridium"]+kinds["pressure_iridium"],
                      overlap_tiles=sum(v>1 for v in hits.values()))
    total=sum(kinds[k]*price[k] for k in price)
    if has_soil:
        actual.update(effective_crops=effective,soil_used=len(soil),soil_cost=10*len(soil),sprinkler_cost=total)
        total+=10*len(soil)
    if modern:
        actual["cost"]=total
        e=doc["enumeration"]
        require(type(doc["alternatives"]) is list and type(e["complete"]) is bool and
                integer(e["saved"])==1+len(doc["alternatives"]),"wrong layout count")
        require(e["complete"] or e["saved"]==1,"partial enumeration")
    else:
        require("alternatives" not in doc and "enumeration" not in doc,"legacy layout list")
    if align is not None:
        h,v=alignment(layout_key(doc))
        actual.update(horizontal_pairs=h,vertical_pairs=v,aligned_pairs=h+v)
        require(align["objective"]=="max_aligned_pairs" and align["method"]=="exhaustive"
                and integer(align["value"])==h+v,"wrong alignment value")
        bins=[(integer(i),integer(n)) for i,n in align["histogram"]]
        require(bins and all(0<=i<=len(centers)*(len(centers)-1)//2 and n>0 for i,n in bins)
                and bins==sorted(dict(bins).items()) and bins[-1]==(h+v,integer(align["optimal"]))
                and sum(n for i,n in bins)==integer(align["before"]),"invalid alignment histogram")
        require(not e["complete"] or align["optimal"]==e["saved"],"missing aligned layouts")
    require(actual==doc["summary"],"summary mismatch")
    opt=doc["optimality"]
    W=pointset(opt["witnesses"])
    require(W<=T,"witness outside field")
    largest="pressure_iridium" if pressure else "iridium"
    for p in P:
        require(len(shape(p,largest)&W)<=int(p in T),f"bad witness pair or outside center {p}")
    upper=len(T)-max(0,len(W)-limit)
    require(upper==opt["overlap_allowed_upper_bound"] and effective<=upper,"witness bound")
    values=(effective,-overlap,-n,-capacity-len(soil)) if union else (effective,-n,-waste)
    if min_cost: values=values[:-2]+(-total,)+values[-2:]
    require(len(opt["stages"])==len(values),"missing stage")
    if _shared:
        require(values==_shared[1],"alternative has different objectives")
        return actual,_shared[2],upper
    tight=[check_dual(s,cols,values,j,T,union,min_cost,limit) for j,s in enumerate(opt["stages"])]
    if strict:
        require(all(tight),"available certificates do not prove all integer stages")
    if modern and doc["alternatives"]:
        seen={layout_key(doc)}
        for alt in list(layouts(doc))[1:]:
            key=layout_key(alt)
            require(key not in seen,"duplicate alternative")
            seen.add(key)
            # Reuse the same dual bounds. All objective values must match.
            verify(alt,expected,strict,(cols,values,tight))
    return actual,tight,upper

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan",type=Path)
    ap.add_argument("--map",type=Path,help="compare against original input")
    ap.add_argument("--strict",action="store_true",help="require tight certificates for the linear stages")
    ap.add_argument("--expect-pressure",choices=["on","off"])
    ap.add_argument("--expect-cost",choices=["on","off"])
    ap.add_argument("--expect-costs",help="B,Q,I,P unit costs, enables the cost expectation")
    ap.add_argument("--expect-max-soil",type=int)
    args=ap.parse_args()
    doc=load(args.plan)
    if args.expect_max_soil is not None:
        require(doc.get("rules",{}).get("max_soil",0)==args.expect_max_soil,"wrong soil cap")
    if args.expect_pressure:
        require(rules(doc)[0]==(args.expect_pressure=="on"),"pressure rule differs from expectation")
    if args.expect_cost:
        require(doc.get("rules",{}).get("min_cost",False)==(args.expect_cost=="on"),"cost rule differs")
    if args.expect_costs:
        require(doc["rules"]["min_cost"] and doc["rules"]["costs"]==list(map(int,args.expect_costs.split(","))),"unit costs differ")
    a,t,u=verify(doc,load(args.map) if args.map else None,args.strict)
    print(json.dumps(a,indent=2))
    print("Layouts verified:",1+len(doc.get("alternatives",[])))
    print(f"Feasible. Proved linear stages: {sum(t)}/{len(t)}. Coarse witness bound with overlaps allowed: {u}.")
    if "alignment" in doc["optimality"]:
        print("Pair counts checked. Use alignment.py for an independent exhaustive recount.")
    if t and t[0]:
        print("Proved maximum crops under the selected rules:",a.get("effective_crops",a["watered_crops"]))
