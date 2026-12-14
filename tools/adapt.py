"""Build a new input by applying a local survey or excluding occupied coordinates."""
import argparse
import json
from pathlib import Path
from check import load,decode,require

def adapt(m,survey=None,block=(),reserve=(),allow_extra=False):
    T,P=decode(m)
    x0,y0=m["origin"]
    rows=m['rows']
    window={(x,y) for y in range(y0,y0+len(rows)) for x in range(x0,x0+len(rows[0]))}
    if survey:
        t,p=decode(survey)
        u,v=survey['origin']
        require(u<=x0 and v<=y0 and u+len(survey['rows'][0])>=x0+len(rows[0])
                and v+len(survey['rows'])>=y0+len(rows),'incomplete survey extent')
        print("Missing crop sites:",sorted(T-t))
        print("Crop sites outside reference within window:",sorted(t&window-T))
        print("Lost centers:",sorted(P-p))
        T &= t
        P = (p&window) if allow_extra else (P&p)
    require((set(block)|set(reserve))<=window,"coordinate outside window")
    P-=set(reserve)|set(block)
    T-=set(block)
    require(T,"no remaining targets")
    def symbol(q):
        return ('*' if q in P else '+') if q in T else ('.' if q in P else '#')
    return dict(schema=m['schema'],name="adapted",origin=[x0,y0],notes="Derived from "+m["name"],
        rows=[''.join(symbol((x0+i,y0+j)) for i in range(len(line))) for j,line in enumerate(rows)])

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("map",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--survey",type=Path)
    ap.add_argument("--block",type=int,nargs=2,action="append",default=[],metavar=("X","Y"))
    ap.add_argument("--reserve",type=int,nargs=2,action="append",default=[],metavar=("X","Y"))
    ap.add_argument("--all-survey-sites",action="store_true")
    args=ap.parse_args()
    require(not args.all_survey_sites or args.survey,"survey required")
    require(args.out.resolve() not in [p.resolve() for p in (args.map,args.survey) if p],"use a different output file")
    d=adapt(load(args.map),load(args.survey) if args.survey else None,
            list(map(tuple,args.block)),list(map(tuple,args.reserve)),args.all_survey_sites)
    args.out.write_text(json.dumps(d,indent=2)+"\n",encoding="utf8")
