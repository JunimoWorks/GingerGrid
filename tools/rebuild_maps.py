"""Reproduce the reference masks from fixed third-party inputs. Never exports art."""
import argparse
import hashlib
import json
import urllib.request
from pathlib import Path
from PIL import Image

REV = "f6c8dd5fba513d78b95d491a8aa77d6532c55ee6"
BASE = f"https://raw.githubusercontent.com/hpeinar/stardewplanner/{REV}/public/planner/js/data/layer-information/ginger_island_"
FILES = {
    "old_tillable.json": (BASE+"tillable.json", "9dc9c3f5b441d8339ee89179509d50e6a5352284469fefbd729847229d07a94c"),
    "old_accessible.json": (BASE+"accessible.json", "451a73363f31e152a928d087c377529aba902c29cd0452c6de40be4d54979009"),
    "ginger.webp": ("https://cdn.source.gs/stardew-valley/img/map-maps-island-w-4dc1d0.webp",
                    "e46d2d1589aff80a8d588af25dfc92edea7b817d72ab6430c3e941272fa95ca3"),
}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def load(cache, name):
    p = cache / name
    url, digest = FILES[name]
    if not p.exists():
        payload = urllib.request.urlopen(url, timeout=45).read()
        require(hashlib.sha256(payload).hexdigest() == digest, f"changed upstream: {url}")
        p.write_bytes(payload)
    require(hashlib.sha256(p.read_bytes()).hexdigest() == digest, f"bad SHA256: {p}")
    return p

def component(T, start):
    q, seen = [start], {start}
    require(start in T, "seed missing")
    for x,y in q:
        for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
            if p in T and p not in seen:
                q.append(p)
                seen.add(p)
    return seen

def near(T,r=3):
    return {(x+i,y+j) for x,y in T for i in range(-r,r+1) for j in range(-r,r+1)}

def build(cache, out):
    def layer(k,v):
        j = json.loads(load(cache, f"old_{k}.json").read_bytes())
        return {tuple(map(int,s.split(","))) for s in j[k+"."+v]["Tiles"]}
    till, clear = layer('tillable','tillable'), layer('accessible','clear')
    img = Image.open(load(cache,"ginger.webp")).convert("RGB")
    require(img.size==(1760,1760), "wrong scale")
    def pixels(p):
        x,y=p
        return img.crop((16*x,16*y,16*x+16,16*y+16))
    def blue(p):
        rgb=pixels(p).tobytes()
        return sum(r<100 and g>60 and b>95 for r,g,b in zip(rgb[::3],rgb[1::3],rgb[2::3]))

    T = component(till,(81,56))
    require(len(T)==777 and T<=clear, "unexpected connected component")
    # The old 'clear' layer includes open water. Exclude bridge and forest as well.
    U = near(T)
    bridges = {(x,51) for x in range(64,68)} | {(x,60) for x in range(58,62)}
    wet = {p for p in clear & U if blue(p)>100}
    P = ((U & clear) - wet - bridges) - {(100,66),(100,68)}
    # Third ring now includes the farmhouse façade and forest margin.
    P -= {(x,y) for x,y in P if (74<=x<=80 and y<=40) or (x>=101 and y>=43)}
    require(T<=P and len(P & near(T,2))==998, "unexpected main mask")
    # Synthetic supersets only used for upper bounds. Ignore the house, southern
    # obstacles, etc. Keep the river and the impassable eastern forest excluded.
    left = {y:min(x for x,b in T if y==b) for y in range(43,70)}
    loose = U - {(x,y) for x,y in U if (x>=99 and 61<=y<=66)
                 or (y in left and x<left[y] and x<=70) or (x<=55 and y>=70)}
    require(P<=loose, "invalid superset")
    def dump(name,t,p,note):
        x0,y0 = min(x for x,y in t)-3,min(y for x,y in t)-3
        x1,y1 = max(x for x,y in t)+3,max(y for x,y in t)+3
        def symbol(q):
            return ('*' if q in p else '+') if q in t else ('.' if q in p else '#')
        obj=dict(schema="gingergrid.map.v1",name=name,origin=[x0,y0],notes=note,
                 rows=[''.join(symbol((x,y)) for x in range(x0,x1+1)) for y in range(y0,y1+1)])
        (out/(name+'.json')).write_text(json.dumps(obj,indent=2)+"\n",encoding='utf8')
        print(f"{name:18s} crops={len(t):4d} sites={len(p):4d}")
    dump("main",T,P,"Reconstructed 1.6.x reference. Bridges reserved. No inventory limits.")
    dump("door-clear",T,P-{(77,y) for y in range(41,44)},"Reserve the three sites in front of the house.")
    dump("inside-only",T,T,"Counterfactual: only allow centers on farmland.")
    dump("bound-land",T,loose,"Synthetic upper bound only. Not a playable mask.")
    dump("bound-bridges",T,loose | (bridges&U),"Synthetic upper bound only. Also admit bridge sites.")
    # Supplement. Tile appearance checks belong to reconstruction, not the solver.
    patterns = {pixels(p).tobytes() for p in T}
    west = {p for p in till-T if 29<=p[0]<=65 and 42<=p[1]<70 and pixels(p).tobytes() in patterns}
    north = {(39,24),(88,14)} | {p for p in till if 72<=p[0]<=74 and 13<=p[1]<=14}
    require(len(west)==93 and len(north)==7, "unexpected west/north count")
    more = west|north
    extra = {p for p in (near(more)&clear)-bridges-U if blue(p)<25}
    require(more<=extra, "unexpected missing tile")
    dump("extended",T|more,P|extra,"Exploratory. Main + 93 west + 7 north. Two suspension-bridge tiles unresolved.")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache",type=Path,default=Path("sources"))
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    for d in (args.cache,args.out):
        d.mkdir(exist_ok=True,parents=True)
    build(args.cache,args.out)
