"""Independent bit-set enumeration of the last objective, without HiGHS or C++."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from math import comb
from check import (costs, decode, KINDS, layout_key, layouts, load, point,
                   prices, require, shape, verify)

popcount = getattr(int, "bit_count", lambda i: bin(i).count("1"))

def supports(doc,field,options):
    """Use only integer dual inequalities. Union eligible leaves before intersecting stages."""
    union=doc["rules"]["yield_first"]
    use_cost=doc["rules"]["min_cost"]
    price=costs(doc)
    def bound(d,j,val,path):
        gap=d["upper_numerator"]-d["scale"]*val
        if gap<0: return None
        weights=d["lock_prices"]+[-d["scale"]]
        def dot(v): return sum(x*y for x,y in zip(weights,v))
        cells=prices(d["cell_prices"])
        fees=prices(d.get("center_prices",[]))
        links=prices(d.get("link_prices",[]))
        extra=Counter()
        for (k,p,sign),v in zip(path,d.get("branch_prices",[])):
            extra[k,p]+=sign*v
        def possible(o):
            x,y,k=o
            p=x,y
            f=options[o]
            soil=k=="soil"
            a=extra[k,p]+extra[k,None]+soil*d.get("soil_price",0)
            cost=(-(10 if soil else price[k]),) if use_cost else ()
            if union:
                a+=fees.get(p,0)-sum(links.get(q,0) for q in f)
                score=(-int(not soil and p in field),-len(f))+cost+(-int(not soil),-len(f)+int(not soil))
            else:
                a+=sum(cells.get(q,0) for q in f)
                b=1 if soil else len((f-{p})&field)
                score=(b,)+cost+(-int(not soil),0 if soil else b+1-len(f))
            return a+dot(score)<=gap
        must={q for q,y in cells.items() if y>gap}
        single={q for q,y in links.items() if y>gap}
        allowed={o for o in live if possible(o)}
        if union:
            forbidden={q for o in allowed for q in options[o]
                       if links.get(q,0)+cells.get(q,0)+dot((int(q in field),1))>gap}
            allowed={o for o in allowed if not forbidden & options[o]}
        return allowed,must,single

    def leaves(t,path=()):
        if "dual" in t:
            item=bound(t["dual"],j,val,path)
            if item: yield item
            return
        p=point(t["center"]) if "center" in t else None
        for name,sign in [("le",1),("gt",-1)]:
            yield from leaves(t[name],path+((t["kind"],p,sign),))
    live=set(options)
    must=set()
    single=set()
    for j,s in enumerate(doc["optimality"]["stages"]):
        val=s["value"]
        ok,a,b=bound(s["dual"],j,val,())
        live &= ok
        must |= a
        single |= b
        if "split_proof" in s:
            eligible,required,exclusive=zip(*leaves(s["split_proof"]))
            live &= set.union(*eligible)
            must |= set.intersection(*required)
            single |= set.intersection(*exclusive)
    return live,must,single

def recount(doc,strict=True):
    s,_,_=verify(doc,strict=strict)
    goal=doc["optimality"]["alignment"]
    rules=doc["rules"]
    field,sites=decode(doc["map"])
    limit=min(len(field),rules.get("max_soil",0))
    options={}
    for p in sites:
        for k in KINDS if rules["pressure"] else KINDS[:3]:
            f=shape(p,k)
            if (f-{p})&field: options[(*p,k)]=f
    if limit: options.update({(*p,"soil"):{p} for p in field})
    live,must,single=supports(doc,field,options)
    keys=sorted(live,reverse=True)
    at=defaultdict(int)
    centers=defaultdict(int)
    soil=0
    rows=defaultdict(int)
    cols=defaultdict(int)
    for i,(x,y,k) in enumerate(keys):
        for q in options[keys[i]]: at[q]|=1<<i
        centers[x,y]|=1<<i
        if k=="soil": soil|=1<<i
        else:
            rows[k,y]|=1<<i
            cols[k,x]|=1<<i
    # Resolve ties by coordinates. Examine options in reverse lexicographic order.
    cells=sorted(must|set(at),key=lambda q:(popcount(at[q]),q))
    bits={q:1<<i for i,q in enumerate(cells)}
    choices=[at[q] for q in cells]
    need=sum(bits[q] for q in must)
    land=sum(bits[q] for q in field if q in bits)
    prices_by_type=dict(costs(doc),soil=10)
    records=[]
    for x,y,k in keys:
        f=options[x,y,k]
        hits=sum(bits[q] for q in f)
        device=int(k!="soil")
        conflict=centers[x,y]
        for q in f:
            conflict|=at[q] if not s["overlap"] or not device or q in single else at[q]&soil
        records.append((hits,conflict,device,len(f)-device,prices_by_type[k],int(device and (x,y) in field),
                        rows[k,y]|cols[k,x]))
    target=s.get("effective_crops",s["watered_crops"])
    bins=Counter()
    saved={sum(1<<keys.index(k) for k in layout_key(d)) for d in layouts(doc)}
    def visit(pool,covered,selected,n,doses,cap,cost,occupied,repeats,score):
        if (n<0 or doses<0 or cap<4*n or cap>48*n+doses or cap%4>doses or
            cost<0 and rules["min_cost"] or repeats<0 or occupied>len(field)-target):return
        if not n and not cap:
            if repeats or popcount(covered&land)-occupied!=target or (rules["min_cost"] and cost):return
            bins[score]+=1
            saved.discard(selected)
            return
        if not n:
            # All remaining actions are distinct unwatered crop tiles.
            pool &= soil
            if (cap>popcount(pool) or repeats or popcount(covered&land)-occupied+cap!=target or
                (rules["min_cost"] and cost!=10*cap)):return
            bins[score]+=comb(popcount(pool),cap)
            for mask in list(saved):
                extra=mask^selected
                if not selected&~mask and not extra&~pool and popcount(extra)==cap:
                    saved.remove(mask)
            return
        if not doses:pool &= ~soil
        pending=need&~covered
        branch=pool
        size=len(keys)+1
        while pending:
            flag=pending&-pending
            opts=pool & choices[flag.bit_length()-1]
            if not opts:return
            cnt=popcount(opts)
            if cnt<size:
                branch,size=opts,cnt
                if cnt==1:break
            pending ^= flag
        while branch:
            bit=branch&-branch
            branch ^= bit
            pool ^= bit
            hits,block,device,area,price,loss,lines=records[bit.bit_length()-1]
            visit(pool&~block,covered|hits,selected|bit,n-device,doses-1+device,cap-area,
                  cost-price,occupied+loss,repeats-popcount(covered&hits),score+popcount(selected&lines))
    visit((1<<len(keys))-1,0,0,s["sprinklers"],limit,target+s["waste"],s["cost"],0,s["overlap"],0)
    require(not saved and sorted(bins.items())==[tuple(pair) for pair in goal["histogram"]],
            "alignment search does not match the published layouts or score histogram")
    return sum(bins.values()),max(bins),bins[max(bins)]

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plans",nargs="+",type=Path,help="plan files or a directory of farm plans (excludes gap.json)")
    ap.add_argument("--fixed-prefix",action="store_true",help="only check alignment conditional on earlier values")
    args=ap.parse_args()
    files=[]
    for path in args.plans:
        if path.is_dir():
            files.extend(f for f in sorted(path.glob("*.json")) if f.name!="gap.json")
        else:
            files.append(path)
    require(files,"no plan files")
    for path in files:
        before,score,count=recount(load(path),not args.fixed_prefix)
        print(f"{path.stem}: {before} layouts, {score} pairs, {count} final ties",flush=True)
