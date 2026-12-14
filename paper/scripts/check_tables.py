from pathlib import Path
from audit import MAPS, PLANS, PAPER, BASE, load, map_layers, require
from check import alignment,layout_key,layouts,verify
from collections import Counter
def parsed(name):
 s=(PAPER/'tables'/(name+'.tex')).read_text(encoding='utf-8')
 for row in s.split(r'\midrule')[1].split(r'\bottomrule')[0].strip().splitlines():
    yield [v.strip() for v in row.strip().rstrip('\\').split('&')]
def numbers(a):
 for part in a.split(','):
  if not part or 'varnothing' in part:continue
  if '--' in part:
    x,y=part.split('--')
    yield from range(int(x),int(y)+1)
  else: yield int(part)
a=set()
b=set()
for y,tt,pp in parsed('map'):
 for j in numbers(y):
    a.update((x,j)for x in numbers(tt))
    b.update((x,j)for x in numbers(pp))
require((a,b)==map_layers(load(MAPS/'main.json')), "terrain differs")
h=[[(60,65,-1)],[(95,66,-1)]]
for row in parsed('marks'):
 for i in [0,1]:
    for y in numbers(row[2*i]):
        h[i].extend((x,y,1)for x in numbers(row[2*i+1]))
for i,k in enumerate(load(BASE/'marks4.json')):
 require(Counter(map(tuple,k))==Counter(h[i]), "signed weights differ")
t={(x,int(y),dict(P='pressure_iridium',I='iridium',Q='quality')[c]) for y,c,xs,_ in parsed('coords') for x in numbers(xs)}
results=PLANS
for y,_,_,total in parsed('coords'):
    devices = load(results/'main-pressure.json')['placements']
    require(sum(s['waters'] for s in devices if s['y']==int(y))==int(total), 'row yield differs')
require(t=={(p['x'],p['y'],p['kind'])for p in load(results/'main-pressure.json')['placements']},"coordinates differ")
def ranking(plan):
    verify(plan,strict=True)
    a=plan["optimality"]["alignment"]
    return [a["before"],a["value"],a["optimal"]]
from baseline import paper_plan
old=paper_plan(results/'main-pressure.json')
scores=[sum(alignment(key)) for key in sorted(layout_key(d)for d in layouts(old))]
require(scores==[47,44,46],"north-edge alignment scores differ")
def data_rows(table):
    content=(PAPER/'tables'/(table+'.tex')).read_text(encoding="utf-8")
    for line in content.split(r'\midrule',1)[1].split(r'\bottomrule')[0].strip().splitlines():
        if '&' in line:
            yield [v.strip() for v in line.split(r'\\')[0].split('&')]
modes=("main","main-cost","main-pressure","main-pressure-cost","main-yield","main-yield-cost")
rows=list(data_rows("cost"))
require(len(rows)==len(modes),"cost row count")
for row,key in zip(rows,modes):
    plan=load(results/(key+".json"))
    summary=plan["summary"]
    kinds=[summary['by_kind'][k] for k in ("basic","quality","iridium","pressure_iridium")]
    require(list(numbers(row[1]))==kinds and ('{Cost}' in row[0])==plan['rules']['min_cost'],key)
    require(list(map(int,row[2:]))==[summary[k]for k in ("watered_crops","cost","sprinklers","waste")]+ranking(plan),key)
proofs=[stage for key in modes[::2] for stage in load(results/(key+".json"))["optimality"]["stages"]]
rows=list(data_rows("dual"))
require(len(rows)==len(proofs),"dual row count")
for row,stage in zip(rows,proofs):
    num=int(row[2].strip('$').replace(r'\,',''))
    require(num==stage['dual']['upper_numerator'] and int(row[3].strip('$'))==stage['value'],"bounds differ")
print("Terrain, signed weights, locations, cost comparisons and dual bounds agree.")
rows=list(data_rows("soil"))
require(len(rows)==8,"soil row count")
seen=set()
for types,mode,n,r,w,b,m,k,l,before,score,ties in rows:
    require(mode in ("$m$","$K$") and types in ("3","4") and n in ("3","5"),'table conditions')
    key="main"+("-pressure" if types=="4" else "")+("-cost" if mode=="$K$" else "")+"-soil"+n
    seen.add(key)
    plan=load(results/(key+".json"))
    s=plan["summary"]
    require([s[v] for v in ('soil_used','watered_crops','effective_crops','sprinklers','cost','waste')]==list(map(int,[r,w,b,m,k,l])),key)
    require(list(map(int,(before,score,ties)))==ranking(plan),key)
require(len(seen)==8,"duplicate soil experiment")
print("All eight soil rows agree with the checked plans.")
