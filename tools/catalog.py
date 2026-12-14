"""Read checked plans once. Both the viewer and the CSV tables use these records."""
from collections import Counter
from pathlib import Path
from baseline import paper_plan, snapshots
from check import (alignment, COST_ORDER, costs, decode, layout_key, layouts,
                   load, require, rules, shape, verify)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ARCHIVE = "main-pressure-189"
LABELS = {"pressure_iridium": "加压铱制", "iridium": "普通铱制",
          "quality": "优质", "basic": "初级", "soil": "顶级保湿土壤"}
TITLES = {"main":"姜岛主农田", "door-clear":"姜岛主农田（门前留空的备选布局）", "inside-only":"只在耕地上放洒水器",
          "extended":"主农田、西岸和北部", "bound-land":"增加田边可放设备的位置",
          "bound-bridges":"允许放在桥上", "gap":"7 × 7 测试地图", ARCHIVE:"24 台的 189 种摆法"}
DOOR = ((77,41),(77,42),(77,43))


def map_title(name):
    bits = name.split("-")
    if len(bits) == 3 and bits[0] == "omit":
        return f"预留 ({bits[1]}, {bits[2]})"
    return TITLES.get(name, name)


def variant_name(i):
    """Use the same names for ties as the standalone drawings."""
    return (variant_name(i//26-1) if i >= 26 else "") + chr(65+i%26)


def variants(d, strict=False, expected=None):
    verify(d, expected=expected, strict=strict)
    plans = sorted(layouts(d), key=layout_key)
    fixed = set.intersection(*(set(layout_key(v)) for v in plans))
    for i, v in enumerate(plans):
        v["variant"] = variant_name(i) if len(plans) > 1 else ""
        v["common"] = fixed if len(plans) > 1 else set()
        yield v


def make_case(plan, fixed):
    s = plan["summary"]
    price = costs(plan)
    items = []
    for a in plan["placements"]:
        x, y, k = a["x"], a["y"], a["kind"]
        items.append([x,y,k,a["waters"],a.get("reaches",a["waters"]),price[k],
                      (x,y,k) not in fixed, a["on_crop"]])
    for x,y in plan.get("soil", []):
        items.append([x,y,"soil",1,0,10,(x,y,"soil") not in fixed,True])
    water = s["watered_crops"]
    h,v=alignment(layout_key(plan))
    return dict(pairs=h+v,h=h,v=v,label=plan["variant"], items=items, watered=water, crops=water+len(plan.get("soil",[])),
                doses=len(plan.get("soil",[])), count=s["sprinklers"], waste=s["waste"],
                overlap=s["overlap"], repeated=s.get("overlap_tiles",0),
                occupied=s["on_crop"], dry=s["unwatered"], field=s["plantable"],
                fee=sum(item[5] for item in items), kinds=s["by_kind"])


def group_for(doc, name, strict=False, expected=None):
    plans = list(variants(doc,strict,expected))
    pressure, union = rules(doc)
    r = doc.get("rules", {})
    m = doc["map"]["name"]
    opt = r.get("min_cost",False)
    cap = r.get("max_soil",0)
    prices = list(costs(doc).values())
    fixed = plans[0]["common"] if len(plans)>1 else set(layout_key(plans[0]))
    strategy = "成本最低" if opt else "台数最少"
    title = ("可用加压喷头" if pressure else "不用加压喷头") + " · " + strategy
    if union:
        title = ("加压，允许重叠" if pressure else "不加压，允许重叠") + " · " + strategy
    if prices != [1,2,4,8]:
        if pressure and prices[:3] == [1,2,4]:
            title = f"加压型每台 {prices[-1]} 点 · 成本最低"
        else:
            title += "（自定单价）"
    # Large uint64 limits must survive conversion to JavaScript without rounding.
    group = dict(id=name, map=m, area=m, title=title, scope=map_title(m), cap=str(cap),
                 pressure=pressure, union=union, opt=opt, prices=prices, archive=False,
                 complete=doc.get("enumeration",{}).get("complete",False),
                 cases=[make_case(p,fixed) for p in plans])
    if "alignment" in doc.get("optimality",{}):
        group["alignment"]=doc["optimality"]["alignment"]
    return group


def archive_group(archive, ref):
    """Rebuild each layout from typed centers. Recheck scores before publishing it."""
    require(archive["schema"]=="gingergrid.archive.v1" and archive["map"]=="main"
            and archive["pressure"] and archive["overlap"]==0,"wrong archive settings")
    entries = archive["layouts"]
    T,P = decode(ref["map"])
    keys = [set(layout_key(part)) for part in entries]
    require(len(entries)==len(set(map(frozenset, keys)))==189,"wrong archive size")
    fixed = set.intersection(*keys)
    best = {layout_key(v) for v in layouts(ref)}
    seen = set()
    cases = []
    for i,part in enumerate(entries):
        occupied, hits, water, capacity = 0,set(),0,0
        counts = Counter()
        points = []
        for a in part["placements"]:
            p = (a["x"],a["y"])
            k = a["kind"]
            F = shape(p,k)
            require(k in COST_ORDER and p in P and not F.intersection(hits),"invalid archive placement")
            hits.update(F)
            w = len((F-{p}) & T)
            require(w>0,"empty archive device")
            water += w
            capacity += len(F)-1
            counts[k] += 1
            occupied += int(p in T)
            points.append(dict(a,waters=w,on_crop=p in T))
        require(archive["watered_crops"]==water==762 and len(points)==archive["sprinklers"]==24
                and part["waste"]==capacity-water,"incorrect archive totals")
        key = layout_key(part)
        require(part["optimal"]==(part["waste"]==302),"archive ranking")
        s = dict(watered_crops=water,sprinklers=len(points),waste=capacity-water,overlap=0,
                 on_crop=occupied,unwatered=len(T-hits),plantable=len(T),by_kind=dict(counts))
        case = make_case(dict(summary=s,placements=points,variant=str(i+1)),fixed)
        case["leastWaste"]=part["optimal"]
        case["best"]=part["optimal"] and case["pairs"]==ref["optimality"]["alignment"]["value"]
        if case["best"]: seen.add(key)
        cases.append(case)
    require(seen==best,"archive missing optima")
    return dict(id=ARCHIVE,map="main",area=ARCHIVE,title="按浪费次数从少到多排列",
                scope=TITLES[ARCHIVE],cap="0",pressure=True,union=False,opt=False,
                prices=list(costs(ref).values()),archive=True,complete=True,cases=cases)


def order(g):
    areas = ["main","door-clear","inside-only","extended",ARCHIVE,"bound-land","bound-bridges"]
    rank = areas.index(g["area"]) if g["area"] in areas else 9 if g["area"]=="gap" else 8
    return (int(g["cap"]),rank,g["area"],g["prices"]!=[1,2,4,8],g["union"],
            not g["pressure"],g["opt"],g["prices"])


def read_catalog(folder=RESULTS):
    groups, maps = [], {}
    for path in sorted((folder/"plans").glob("*.json")):
        d = load(path)
        m = d["map"]["name"]
        if m not in maps:
            sub = "tests" if m.startswith("omit-") or m=="gap" else ""
            maps[m] = load(ROOT/"data"/sub/(m+".json"))
        group=group_for(d,path.stem,strict=m!="gap",expected=maps[m])
        # Keep the complete earlier sets accessible without mixing them into
        # today's optimum count. The snapshot contains no duplicated proofs.
        a=group.get("alignment")
        old=snapshots().get(path.stem)
        if a and old and old["complete"] and a["before"]>a["optimal"] and len(old["cases"])==a["before"]:
            prev=paper_plan(path)
            if {layout_key(p) for p in layouts(d)}<={layout_key(p) for p in layouts(prev)}:
                earlier=group_for(prev,path.stem)
                if sorted(Counter(c["pairs"] for c in earlier["cases"]).items())==[tuple(b) for b in a["histogram"]]:
                    group["earlier"]=earlier["cases"]
        groups.append(group)
    require(groups,"no plans")
    # Only equipment permissions differ on this archived test map.
    if "door-clear" in maps:
        t,p=decode(maps["main"])
        require(decode(maps["door-clear"])==(t,p-set(DOOR)) and set(DOOR)<=p,
                "the map does not match the three entrance markers")
    archive = folder/"verification"/(ARCHIVE+".json")
    groups.append(archive_group(load(archive),load(folder/"plans"/"main-pressure.json")))
    return dict(maps=maps, groups=sorted(groups,key=order))

