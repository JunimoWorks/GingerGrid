"""Render verified plans as accurate SVG diagrams, PNG, CSV and an offline checklist."""
import argparse
import csv
from pathlib import Path
from html import escape
from collections import Counter
from check import decode, load, shape, verify, rules, costs, layout_key, require
from catalog import variants, map_title, LABELS, DOOR

DEVICE={"pressure_iridium":"#6136a1","iridium":"#055f8a","quality":"#a4500c","basic":"#435160"}
INK="#183735"
MUTED="#496461"
S=40
FONT="Noto Sans CJK SC, Microsoft YaHei, PingFang SC, sans-serif"

def text(x,y,msg,size=22,fill=INK,weight=500,align="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{align}">{escape(str(msg))}</text>')

def box(x,y,w,h,color,r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{color}"/>'

def icon(x,y,k,n="",outer=False):
    c=DEVICE[k]
    if k=="pressure_iridium":
        a=f'<path d="M{x-10} {y-19}h20l9 9v20l-9 9h-20l-9 -9v-20Z" fill="{c}"/>'
    elif k=="basic":
        a=f'<path d="M{x} {y-20}l20 20 -20 20 -20 -20Z" fill="{c}"/>'
    else:
        a=box(x-18,y-18,36,36,c,18 if k=="iridium" else 6)
    if outer:
        a+=f'<circle cx="{x+14}" cy="{y-14}" r="6" stroke="#fff" stroke-width="2" fill="#ffb224"/>'
    if n: a+=text(x,y+6,n,17,"white",700,"middle")
    return a

def plan_svg(d,proof=False):
    s,tight,ub=verify(d)
    soil=set(map(tuple,d.get("soil",[])))
    cap=d.get("rules",{}).get("max_soil",0)
    m=d["map"]
    T,P=decode(m)
    name=m["name"]
    title=map_title(name)[:18]
    pressure,union=rules(d)
    radius=3 if pressure else 2
    if pressure: title+=" · 可用喷头"
    if union: title+=" · 允许重叠"
    if not proof and d.get("variant"): title+="  "+d["variant"]
    x0,y0=m["origin"]
    cols,rows=len(m["rows"][0]),len(m["rows"])
    # Include the uncut footprints of perimeter devices and witness squares.
    domain={(x0,y0),(x0+cols-1,y0+rows-1)}
    if proof:
        for w in d["optimality"]["witnesses"]:
            domain.update(shape(tuple(w),"pressure_iridium" if pressure else "iridium"))
    else:
        for b in d["placements"]:
            domain.update(shape((b["x"],b["y"]),b["kind"]))
    xs,ys=zip(*domain)
    x0,y0=min(xs),min(ys)
    cols,rows=max(xs)-x0+1,max(ys)-y0+1
    width=max(cols*S+176,2176)
    height=rows*S+434
    ox,oy=(width-cols*S)//2,265
    xend,yend=ox+cols*S,oy+rows*S
    def xy(x,y):
        return ox+S*(x-x0),oy+S*(y-y0)
    a=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="{FONT}">',
       '<title>'+escape(title)+'</title>',box(0,0,width,height,"#fbfaf5"),
       box(0,0,width,10,"#167261"),text(70,60,"GINGERGRID   /   ISLAND WEST",22,"#136a5a",700),
       text(68,126,title+("    作物数上界" if proof else ""),min(46,1080//(len(title)+6)),INK,700)]
    witness=set(map(tuple,d["optimality"]["witnesses"]))
    amounts=[("理论上界",ub),("标记格",len(witness)),("可种植格",len(T))] if proof else [
        ("作物格数",s["watered_crops"]),("洒水器",s["sprinklers"]),("占用耕地",s["on_crop"]),
        ("缺水",s["unwatered"]),("重叠次数",s["overlap"])]
    if cap and not proof:
        amounts=[("作物总数",s["effective_crops"]),("洒水器浇水",s["watered_crops"]),
                 ("保湿土壤",len(soil)),("洒水器",s["sprinklers"]),("总成本",s["cost"])]
    for i,(label,n) in enumerate(amounts):
        x=width-160-(len(amounts)-i-1)*195
        a+=[text(x,62,label,22,MUTED,500,"middle"),text(x,124,n,49,INK if i else "#08735d",700,"middle")]
    if proof:
        a+=[text(72,194,"红点标出标记格。细框内是能触及该格的中心范围。任何合法中心最多落入一个框内。",25)]
    else:
        x=90
        for k in DEVICE:
            if k=="pressure_iridium" and not pressure: continue
            a+=[icon(x,186,k),text(x+31,195,f'{LABELS[k]}   {s["by_kind"][k]}',25,INK,600)]
            x+=242 if k.endswith("iridium") else 165
        a+=[icon(x,186,"iridium","",True),text(x+31,195,"黄点标出田外的设备",24)]
        keys=[("#86cab4","已浇水"),("#f2e1c0","仅可放设备"),("#dfe5e5","不能放置"),("#ef9783","缺水")]
        if cap: keys.append(("#ffbe52","保湿土壤"))
        elif s["overlap"]: keys.append(("#d24f36","重复覆盖"))
        for i,(c,txt) in enumerate(keys):
            x=1170+190*i
            a+=[box(x,171,30,30,c,4),text(x+43,195,txt,24)]
    a.append(box(ox-1,oy-1,cols*S+2,rows*S+2,"#c4d0cc",2))
    placements=d["placements"]
    groups={}
    hits=Counter()
    for i,b in enumerate(placements,1):
        p=b['x'],b['y']
        for q in shape(p,b["kind"]):
            groups[q]=i
            hits[q]+=1
    colors=["#a8dec8","#85cbb8","#a1d8d3","#bce3cd"]
    dry=set(map(tuple,d["dry"]))
    for y in range(y0,y0+rows):
        for x in range(x0,x0+cols):
            p=(x,y)
            px,py=xy(x,y)
            c="#e8edec"
            if p in P: c="#f5e6c9"
            if p in T:
                c="#b4dfd0" if proof else ("#ef9783" if p in dry else colors[((x//5)+(y//5))%4])
                if not proof and p in groups:
                    b=placements[groups[p]-1]
                    c=colors[((b["x"]//5)+2*(b["y"]//5))%4]
            a.append(box(px+0.7,py+0.7,S-1.4,S-1.4,c))
            if not proof and hits[p]>1:
                a.append(f'<path d="M{px+6} {py+28}l22 -22 M{px+12} {py+34}l22 -22" stroke="#d24f36" stroke-width="3" opacity=".85"/>')
    ylist={b['y'] for b in placements} if not proof else set()
    for y in range(y0,y0+rows):
        yy=xy(0,y)[1]+S//2
        for xx in (ox-39,xend+39):
            if y in ylist: a.append(box(xx-25,yy-17,50,34,"#195b53",8))
            a.append(text(xx,yy+7,y,20,"white" if y in ylist else MUTED,600,"middle"))
    for x in range(x0,x0+cols):
        xx=xy(x,0)[0]+S//2
        for yy in (oy-17,yend+36):
            a.append(text(xx,yy,x,19 if x>=100 else 20,INK if x%5==0 else MUTED,700 if x%5==0 else 400,"middle"))
    # Only draw exposed edges, so the basic nozzle is a cross instead of a box.
    def edge(points,stroke,width,dash=""):
        path=[]
        for x,y in sorted(points):
            l,t=xy(x,y)
            for dx,dy,sx,sy,hv in ((-1,0,l,t,"v"),(1,0,l+S,t,"v"),(0,-1,l,t,"h"),(0,1,l,t+S,"h")):
                if (x+dx,y+dy) not in points:
                    path.append(f'M{sx} {sy}{hv}{S}')
        return f'<path d="{"".join(path)}" stroke="{stroke}" stroke-width="{width}" {dash} fill="none"/>'
    # The original main map has a free 12 by 10 corner. Provide a quick
    # row-by-row checklist, but never conceal candidates on a modified map.
    corner={(x,y) for x in range(x0,x0+12) for y in range(y0,y0+10)}
    if (name=="main" and not proof and x0<=54 and y0<=40 and len(ylist)<=8
            and all(sum(b["y"]==y for b in placements)<=8 for y in ylist)
            and not corner.intersection(set(groups)|P|T)):
        a+=[box(ox+12,oy+12,454,374,"#fffef8",13),
            text(ox+38,oy+54,"Y",22,MUTED,700),text(ox+114,oy+54,"同一行的 X 坐标",22,MUTED,600)]
        for j,y in enumerate(sorted(ylist)):
            yy=oy+95+j*38
            a.append(text(ox+44,yy,y,23,INK,700,"middle"))
            for col,b in enumerate(sorted((p for p in placements if p['y']==y),key=lambda b:b["x"])):
                a.append(text(ox+117+col*45,yy,b["x"],22,DEVICE[b["kind"]],600,"middle"))
    a.append(edge(T,"#155343",4))
    if proof:
        for x,y in sorted(witness):
            px,py=xy(x,y)
            a+=[box(px+7,py+7,26,26,"#b54237",13),
                f'<rect x="{px-radius*S+3}" y="{py-radius*S+3}" width="{(radius*2+1)*S-6}" height="{(radius*2+1)*S-6}" rx="10" stroke="#a73c31" stroke-width="2.5" fill="none"/>']
    else:
        for i,b in enumerate(placements,1):
            p=b["x"],b["y"]
            px,py=xy(*p)
            k=b["kind"]
            nm=f'{i:02}  {LABELS[k]}  ({p[0]}, {p[1]})  计入 {b["waters"]} 格'
            a.extend([f'<g class="device" data-i="{i}" data-x="{p[0]}" data-y="{p[1]}"><title>{nm}</title>',
                      edge(shape(p,k),DEVICE[k],2.4,'stroke-dasharray="7 4"'),
                      icon(px+20,py+20,k,f"{i:02}",not b["on_crop"]),'</g>'])
        for x,y in sorted(soil):
            px,py=xy(x,y)
            a+=[box(px+1,py+1,38,38,"#ffbe52",4),text(px+20,py+27,"土",22,"#733907",700,"middle")]
    if not proof and name!="gap" and all(x0<=x<x0+cols and y0<=y<y0+rows for x,y in DOOR):
        for x,y in DOOR:
            u,v=xy(x,y)
            a.append(f'<rect x="{u}" y="{v}" width="40" height="40" fill="none" stroke="#1465a9" stroke-width="3"/>')
        u,v=xy(*DOOR[0])
        a.append(f'<rect x="{u-3}" y="{v-3}" width="46" height="126" rx="5" fill="none" stroke="#1465a9" stroke-width="5"/>')
        a.append(text(u+20,v-14,"农舍",25,"#124f94",700,"middle"))
    if proof and cap:
        note=f'标记格共 {len(witness)} 个。保湿土壤最多能补足其中 {min(cap,len(witness))} 格，因此作物数上界为 {ub} 格。'
    elif proof:
        note=f'每个标记格要么缺水，要么需要一台占用耕地的洒水器。即使允许重叠，最多也只能种 {len(T)} − {len(witness)} = {ub} 格。'
    elif union and s["overlap"]:
        note=f'红斜线标出 {s["overlap_tiles"]} 格被重复覆盖的地块。每格从第二次覆盖开始计数，共 {s["overlap"]} 次。每个作物格只计入第一台覆盖它的洒水器。'
    elif cap:
        note=f'顶级保湿土壤上限 {cap} 块，实际用 {len(soil)} 块。橙色格如未湿润，施用当天需浇一次水。虚线框包含洒水器本身。'
    elif name in ("bound-bridges","bound-land","gap"):
        note="这是用来检验算法的假设地图。游戏中的实际地形可能不允许这样摆放。"
    elif name in ("main","door-clear"):
        note="从主农田最上方的两格开始定位，左格是 (98, 42)。横坐标向右增加，纵坐标向下增加。虚线框包含洒水器本身。"
    elif name=="extended":
        note="图中包括主农田 777 格、西岸 93 格和北部 7 格。吊桥附近另有 2 格尚未确定位置。"
    else:
        note="坐标以地图左上角为原点，横向向右，纵向向下。虚线框包含洒水器本身。"
    footer="蓝框标出农舍门前三格" if not proof and name!="gap" and all(x0<=x<x0+cols and y0<=y<y0+rows for x,y in DOOR) else "每小格对应游戏中的一格地面"
    if not proof and "cost" in s:
        units=list(costs(d).values())[:4 if pressure else 3]
        if cap:
            footer+=f'       洒水器 {s["sprinkler_cost"]} 点     土壤 {s["soil_cost"]} 点     设备单价 '+ ' / '.join(map(str,units))
        else: footer+=f'       设备成本 {s["cost"]} 点      单价 '+ ' / '.join(map(str,units))
        if d["rules"]["min_cost"]: footer+="      优先降低成本"
    if not proof and "aligned_pairs" in s:
        footer+=f'       同型号对齐 {s["aligned_pairs"]} 对（横向 {s["horizontal_pairs"]}，纵向 {s["vertical_pairs"]}）'
    a.extend([text(70,yend+92,note,24,INK,500),
              text(70,yend+135,footer,19,MUTED,600),
              text(width-70,yend+135,f'已验证 {len(tight)} 项线性目标中的 {sum(tight)} 项',19,MUTED,500,"end"),'</svg>'])
    return ''.join(a)

def write_csv(d,path):
    with path.open('w',encoding="utf-8-sig",newline="") as f:
        out=csv.writer(f)
        out.writerow(["编号","类型","X","Y","占用耕地","浇到的作物格数","计入作物总数的格数","浪费次数","成本（点）"])
        for i,a in enumerate(d["placements"],1):
            out.writerow([i,LABELS[a["kind"]],a["x"],a["y"],"是" if a["on_crop"] else "否",a.get("reaches",a["waters"]),a["waters"],
                          len(shape((0,0),a["kind"]))-1-a["waters"],costs(d)[a["kind"]]])

        for i,(x,y) in enumerate(d.get("soil",[]),1):
            out.writerow([f"S{i}","顶级保湿土壤",x,y,"可种植",0,1,0,10])

def export(d,base,proof=False,png=False,html=False,variant=None):
    original=d
    options=list(variants(d))
    if variant is None:
        selected=next(v for v in options if layout_key(v)==layout_key(d))
    else:
        selected=next((v for v in options if v["variant"]==variant.upper()),None)
        require(selected is not None,"unknown layout letter")
    d=selected
    svg=plan_svg(d,proof)
    base.with_suffix(".svg").write_text(svg,encoding="utf8")
    if png:
        import resvg_py
        base.with_suffix(".png").write_bytes(resvg_py.svg_to_bytes(svg_string=svg))
    if not proof:
        write_csv(d,base.with_suffix(".csv"))
        if html:
            from report import single
            single(original,base.with_suffix(".html"),options.index(d))

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan",type=Path)
    ap.add_argument("output",type=Path,help="prefix without extension")
    ap.add_argument("--proof",action="store_true")
    ap.add_argument("--png",action="store_true")
    ap.add_argument("--html",action="store_true")
    ap.add_argument("--variant",help="letter of the tied layout to export")
    args=ap.parse_args()
    args.output.parent.mkdir(exist_ok=True,parents=True)
    export(load(args.plan),args.output,args.proof,args.png,args.html,args.variant)
