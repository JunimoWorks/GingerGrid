"""Compare complete typed layouts, soil coordinates and priorities to brute force."""
from itertools import product,combinations
from pathlib import Path
import subprocess as sp
import sys, json, tempfile, random, copy
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from check import COST_ORDER, decode, layout_key, layouts, load, verify, require

def enumerate_direct(m,cap,pressure,overlap,prices):
    t,p=decode(m)
    best=None
    solutions=set()
    # Try every device at every legal location, including dry and useless choices.
    for choice in product(range(-1,4 if pressure else 3),repeat=len(p)):
        used=set()
        centers=set()
        placed=[]
        area=total=0
        for (x,y),k in zip(sorted(p),choice):
            if k<0:continue
            f={(x+i,y+j) for i in range(-3,4) for j in range(-3,4)
               if (abs(i)+abs(j)<=1 if not k else max(abs(i),abs(j))<=k)}
            area+=len(f)
            used.update(f)
            centers.add((x,y))
            placed.append((x,y,COST_ORDER[k]))
            if prices:total+=prices[k]
        repeat=area-len(used)
        if repeat and not overlap:continue
        water=len((t & used)-centers)
        # Any available dose on an unserved crop strictly improves coverage.
        take=min(cap,len(t-used))
        waste=area-len(centers)-water
        aligned=sum(k==l and (x==u or y==v) for (x,y,k),(u,v,l) in combinations(placed,2))
        value=(water+take,-repeat,-(total+10*take if prices else 0),-len(centers),-waste,aligned)
        if best is None or value>best:best=value;solutions.clear()
        if value==best:
            for soil in combinations(sorted(t-used),take):
                solutions.add(tuple(sorted(placed+[(x,y,"soil")for x,y in soil])))
    return solutions

def fixture(rows):
    return dict(schema="gingergrid.map.v1",origin=[-1,42],name="test",rows=rows)

def main():
    exe=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as dest:
        src=Path(dest)/'grid.json';plan=Path(dest)/'plan.json'
        def run(m,args,ok=True):
            src.write_text(json.dumps(m))
            p=sp.run([exe,src,plan,*args],capture_output=True,text=True,timeout=40)
            require((p.returncode==0)==ok,str(args)+p.stderr)
            if ok:return load(plan)
        cases=[['+'],['*'],['+++'],['.+++'],['++*++'],['.##++##.'],['++#+','.*+.'],['.*..','+#++']]
        rng=random.Random(173)
        for _ in range(10):
            chars=list('+'+''.join(rng.choice('+#+') for _ in range(11)))
            for i in rng.sample(range(1,12),3):chars[i]=rng.choice('.*')
            cases.append([''.join(chars[j:j+4])for j in range(0,12,4)])
        for i,rows in enumerate(cases):
            m=fixture(rows)
            for pressure,union,custom in product([False,True],repeat=3):
                cap=[1,2,3,5,999][(i+union+pressure)%5]
                price=[2,4,6,13]if custom else None
                opts=['--max-soil',str(cap),'--all-optima']
                if pressure:opts.append('--pressure')
                if union:opts.append('--yield-first')
                if custom:opts+=['--costs','2,4,6,13']
                doc=run(m,opts)
                verify(doc,m)
                want=enumerate_direct(m,cap,pressure,union,price)
                got={layout_key(v)for v in layouts(doc)}
                require(want==got and doc['enumeration']==dict(complete=True,saved=len(want)),str((rows,opts,len(got),len(want))))
        # 601,080,390 ties fit in one score bin. Do not iterate over them.
        from alignment import recount
        bed=fixture(['+'*32])
        for args in ([],['--pressure','--min-cost','--yield-first']):
            result=run(bed,args+['--max-soil','16'])
            require(recount(result)==(601080390,0,601080390),"soil-only count")
        all_beds=run(bed,['--max-soil','30','--all-optima'])
        require(len(all_beds['alternatives'])==495 and recount(all_beds)==(496,0,496),"soil subsets")
        m=fixture(['.++','+++'])
        require(run(m,[])==run(m,['--max-soil','0']),'zero cap regression')
        require(run(m,['--max-soil=3'])==run(m,['--max-soil','3']),'inline cap')
        for args in (['--max-soil'],['--max-soil','-1'],['--max-soil='],['--max-soil=1.5'],['--max-soil','3','--max-soil=4'],['--max-soil=1x']):
            run(m,args,False)
        for key in ('cap','count','price','coord','dup','multiplier','alt'):
            d=run(fixture(['+++']),['--max-soil','2','--min-cost','--all-optima'])
            if key=='cap':d['rules']['max_soil']=1
            if key=='count':d['summary']['effective_crops']=3
            if key=='price':d['rules']['soil_cost']=9
            if key=='coord':d['soil'][0]=[99,99]
            if key=='dup':d['soil'][0]=d['soil'][1]
            if key=='multiplier':d['optimality']['stages'][0]['dual']['soil_price']+=1
            if key=='alt':d['alternatives'][0]['soil'].clear()
            try:verify(d,strict=True)
            except ValueError:continue
            raise AssertionError('undetected '+key)
        # The shipped five-dose standard solution needs nontrivial splits.
        proof=load(root/'results'/'plans'/'main-cost-soil5.json')
        verify(proof,strict=True)
        for problem in ('missing','bound','weight','cut'):
            bad=copy.deepcopy(proof)
            stage=bad['optimality']['stages'][1]
            node=stage['split_proof']
            if problem=='missing':
                del stage['split_proof']
            elif problem=='cut':
                node['threshold']+=1
            else:
                while 'dual' not in node:
                    node=node['le']
                if problem=='weight':
                    node['dual']['branch_prices'][0]=-1
                else:
                    node['dual']['upper_numerator']+=1
            try: verify(bad,strict=True)
            except ValueError: continue
            raise AssertionError('split mutation was accepted: '+problem)
        # A union proof has signed linking rows as well as branch prices.
        combined=load(root/'results'/'plans'/'main-plain-yield-soil5.json')
        verify(combined,strict=True)
        leaf=combined['optimality']['stages'][-1]['split_proof']
        while 'dual' not in leaf:
            leaf=leaf['le']
        leaf['dual']['branch_prices'][0]=-1
        try: verify(combined,strict=True)
        except ValueError: pass
        else: raise AssertionError('invalid union branch multiplier accepted')
        print(len(cases)*8,'soil and sprinkler enumerations verified, including union mode.')
if __name__=='__main__':main()
