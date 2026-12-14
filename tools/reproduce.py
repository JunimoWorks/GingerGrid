"""Re-solve the published scenarios and compare objectives and all saved ties."""
import argparse
import sys
import subprocess
import time
from pathlib import Path
from check import load, verify, require, layouts, layout_key
from shutil import copyfile

def experiments(path):
    if path.stem.startswith("omit-"):
        return [("",["--pressure","--all-optima"])]
    if path.stem=="gap":
        return [("",["--all-optima"])]
    modes = [("",[]),("-pressure",["--pressure"])]
    if path.stem=="main":
        modes += [("-cost",["--min-cost"]),
                  ("-pressure-cost",["--pressure","--min-cost"]),
                  ("-yield",["--pressure","--yield-first"]),
                  ("-yield-cost",["--pressure","--yield-first","--min-cost"])]
        modes.extend([("-plain-yield",["--yield-first"]),
                      ("-plain-yield-cost",["--yield-first","--min-cost"])])
        base=modes.copy()
        modes.extend([("-price5",["--pressure","--costs","1,2,4,5"]),
                      ("-price16",["--pressure","--costs","1,2,4,16"])])
        for n in (3,5):
            modes.extend((tag+f"-soil{n}",opts+["--max-soil",str(n)]) for tag,opts in base)
    # Tens of thousands of ties on the extended map. Save a representative
    # and a complete score distribution. --all-optima can export them all.
    if path.stem=="extended": return modes
    return [(tag,opts+["--all-optima"]) for tag,opts in modes]

def run(exe,out,png,plans_only=False):
    root=Path(__file__).resolve().parents[1]
    require(not out.exists() or (out.is_dir() and not any(out.iterdir())),"use a new or empty output directory")
    plans=out/"plans"
    proof=out/"verification"
    for folder in (plans,proof):
        folder.mkdir(parents=True)
    for filename in ["before-alignment.json","marks3.json","marks4.json","gap-fraction.json"]:
        copyfile(root/"results"/"verification"/filename,proof/filename)
    for path in sorted((root/"data").rglob("*.json")):
        expected=load(path)
        for tag,switches in experiments(path):
            name=path.stem+tag
            dest=plans/(name+".json")
            ref=load(root/"results"/"plans"/dest.name)
            a,_,_=verify(ref,expected,strict=name!="gap")
            t0=time.perf_counter()
            subprocess.run([str(exe.resolve()),str(path),str(dest),*switches],check=True,stdout=subprocess.DEVNULL)
            dt=time.perf_counter()-t0
            doc=load(dest)
            b,_,_=verify(doc,expected,strict=name!="gap")
            require(doc["rules"]==ref["rules"] and doc["enumeration"]==ref["enumeration"],name+" policy")
            fields=["overlap","effective_crops" if "soil" in doc else "watered_crops","sprinklers","waste"]
            if doc["rules"]["min_cost"]:
                fields.append("cost")
            require(all(a[k]==b[k] for k in fields),name+" objectives")
            require(doc["optimality"]["alignment"]==ref["optimality"]["alignment"],name+" alignment")
            if doc["enumeration"]["complete"]:
                require({layout_key(v) for v in layouts(ref)}=={layout_key(v) for v in layouts(doc)},name+" optima")
            print(f'{name:23s} {dt:6.2f}s    crops {b.get("effective_crops",b["watered_crops"])}    overlap {b["overlap"]}    devices {b["sprinklers"]}    cost {b["cost"]}    waste {b["waste"]}    pairs {b["aligned_pairs"]}',flush=True)
    require({p.name for p in plans.glob("*.json")} ==
            {p.name for p in (root/"results"/"plans").glob("*.json")},"missing plans")
    subprocess.run([sys.executable,str(root/"paper"/"scripts"/"audit.py"),
                    "--plans",str(plans),"--out",str(proof/"audit.json"),
                    "--archive",str(proof/"main-pressure-189.json")],check=True)
    if not plans_only:
        from report import build
        build(out,png=png)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("executable",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--png",action="store_true")
    ap.add_argument("--plans-only", action="store_true",help="omit diagrams, HTML and CSV files")
    a=ap.parse_args()
    run(a.executable,a.out,a.png,a.plans_only)
