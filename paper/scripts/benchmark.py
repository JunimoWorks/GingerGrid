"""Time 3 rotations of the 4 regimes. Verification is outside the timed region."""
import argparse, json, platform, statistics, subprocess, sys, tempfile, time
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2] / 'tools'))
from check import verify, load, require

here = Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('binary',type=Path,help='built GingerGrid executable')
    p.add_argument('output',type=Path)
    args=p.parse_args()
    data=here.parent/'data'/'main.json'
    cases=[('main',[]),('main-pressure',['--pressure']),('main-yield',['--pressure','--yield-first']),('main-pressure-cost',['--pressure','--min-cost'])]
    results={k:[] for k,_ in cases}
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'test.json'
        for i in range(3):
            for k,opts in cases[i:]+cases[:i]:
                ref=load(here.parent/'results'/'plans'/(k+'.json'))
                cmd=[str(args.binary.resolve()),str(data),str(f),*opts]
                t=time.perf_counter()
                subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL)
                delta=time.perf_counter()-t
                plan=load(f)
                a,_,_=verify(plan,load(data),strict=True)
                require(ref['rules']==plan['rules'],'rule mismatch')
                require(all(a[v]==ref['summary'][v] for v in ('watered_crops','overlap','sprinklers','waste','cost','aligned_pairs')),'objectives')
                print(k,delta,flush=True)
                results[k].append(delta)
    r=dict(system=platform.system(),arch=platform.machine(),python=sys.version.split()[0],
           seconds=results,median={k:statistics.median(v) for k,v in results.items()})
    args.output.write_text(json.dumps(r,indent=2)+'\n')
if __name__=='__main__':
    main()
