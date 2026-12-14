"""Independently enumerate zero-overlap optima from integer dual inequalities."""
from collections import Counter, defaultdict
import argparse
from pathlib import Path
from check import (alignment, KINDS, decode, load, costs, shape, layout_key, layouts, prices,
                   rules, verify, require)

def recount(doc, reverse=False):
    summary, _, _ = verify(doc, strict=True)
    pressure, union = rules(doc)
    require(not union, "this enumerator only handles the disjoint packing model")
    require(doc["enumeration"]["complete"], "run gingergrid with --all-optima first")
    targets, sites = decode(doc["map"])
    stages = doc["optimality"]["stages"]
    use_cost = doc["rules"]["min_cost"]
    price = costs(doc)
    limit=min(len(targets),doc["rules"].get("max_soil",0))
    bounds = []
    must = set()
    for s in stages:
        d = s["dual"]
        gap = d["upper_numerator"] - s["value"]*d["scale"]
        y = prices(d["cell_prices"])
        must.update(q for q in y if y[q] > gap)
        bounds.append((gap, y, d["lock_prices"], d["scale"],d.get("soil_price",0)))

    # At each optimum all slacks and unused prices together equal the gap.
    # These tests can keep extra choices but cannot remove a tied optimum.
    pool = {}
    at = defaultdict(set)
    enabled=KINDS if pressure else KINDS[:3]
    for p in (sites|targets if limit else sites):
        group=enabled if p in sites else ()
        if limit and p in targets: group+=("soil",)
        for k in group:
            f = {p} if k=="soil" else shape(p,k)
            b = 1 if k=="soil" else len((f-{p}) & targets)
            if not b:
                continue
            a = ((1,)+((-10,) if use_cost else ())+(0,0) if k=="soil" else
                 (b,) + ((-price[k],) if use_cost else ()) + (-1,1+b-len(f)))
            for j,(gap,y,locks,scale,soil_price) in enumerate(bounds):
                slack = sum(y.get(q,0) for q in f) + sum(v*z for v,z in zip(locks,a)) - scale*a[j]+soil_price*(k=="soil")
                if slack > gap:
                    break
            else:
                key = (*p,k)
                pool[key] = (f,a)
                for q in f:
                    at[q].add(key)

    conflicts = {i:set.union(*(at[q] for q in pool[i][0])) for i in pool}
    found = set()
    soil_keys={k for k in pool if k[2]=="soil"}
    def dfs(left, need, remaining, chosen, unused):
        b, n = remaining[0], -remaining[-2]
        if b == 0:
            if not need and not any(remaining):
                found.add(tuple(sorted(chosen)))
            return
        if n > len(left) or b < n or b > 48*n+unused or unused<0 or any(z>0 for z in remaining[1:]):
            return
        if unused==0: left=left-soil_keys
        if n==0: left=left & soil_keys
        # If no required cell remains, enumerate optional subsets once each.
        if need:
            q = min(need,key=lambda v:(len(at[v]&left),v))
            branch = at[q] & left
        else:
            branch = left
        available = left.copy()
        for i in sorted(branch,reverse=reverse):
            f,a = pool[i]
            available.remove(i)
            dfs(available-conflicts[i], need-f, tuple(x-y for x,y in zip(remaining,a)),chosen+[i],unused-(i in soil_keys))
    dfs(set(pool), must, tuple(s["value"] for s in stages), [], limit)
    if "alignment" in doc["optimality"]:
        scores={k:sum(alignment(k)) for k in found}
        hist=Counter(scores.values())
        require(sorted(hist.items())==[tuple(t) for t in doc["optimality"]["alignment"]["histogram"]],
                "wrong distribution of pair counts")
        peak=max(hist)
        found={k for k,v in scores.items() if v==peak}
    saved = {layout_key(v) for v in layouts(doc)}
    require(saved == found, f"wrong set of optima: {len(found-saved)} missing, {len(saved-found)} extra")
    common = set.intersection(*(set(z) for z in found))
    return dict(layouts=len(found),common=sum(k[2]!="soil" for k in common),retained=len(pool),
                movable=[sorted(set(z)-common) for z in sorted(found)])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path,nargs="+")
    parser.add_argument("--reverse",action="store_true")
    args = parser.parse_args()
    for f in args.plan:
        r = recount(load(f),args.reverse)
        print(f.name, r["layouts"], "optima,", r["common"], "common devices")
