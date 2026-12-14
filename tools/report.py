"""Rebuild the offline comparison, coordinate tables and optional diagrams."""
import argparse
import base64
import csv
import json
from pathlib import Path
from catalog import (LABELS, RESULTS, COST_ORDER, DOOR, group_for, read_catalog)
from check import load

WEB = Path(__file__).with_name('web')


def write_html(catalog, path, selected=0, *, embed_papers=False):
    """Inline the map, styles and behavior. Direct file:// access needs no server."""
    data = dict(catalog, selected=selected, doorTiles=DOOR)
    if embed_papers:
        pdf_dir = RESULTS.parent / 'paper' / 'build'
        data['papers'] = {
            lang: base64.b64encode((pdf_dir / f'GingerGrid-{lang}.pdf').read_bytes()).decode('ascii')
            for lang in ('zh', 'en')
        }
    # The archived entrance test with a nozzle duplicates a main-field layout.
    # Keep old links usable without listing the same placement twice.
    entries = {g["id"]: g for g in catalog["groups"]}
    if "door-clear-pressure" in entries:
        old = entries.pop("door-clear-pressure")
        def positions(case):
            return sorted(item[:3] for item in case["items"])
        matches = [i for i, case in enumerate(entries["main-pressure"]["cases"])
                   if positions(case) == positions(old["cases"][0])]
        if len(matches)!=1:
            raise ValueError("No unique main-field match for the archived entrance test")
        data.update(groups=list(entries.values()), entrance_index=matches[0])
    # Preserve exact counts for very large custom instances in JavaScript.
    def count_for_browser(n):
        return n if n < 2**53 else str(n)
    for group in data["groups"]:
        if "alignment" not in group: continue
        a=group["alignment"]
        if a["before"]>=2**53:
            a["before"]=count_for_browser(a["before"])
            a["optimal"]=count_for_browser(a["optimal"])
            a["histogram"]=[[score,count_for_browser(n)] for score,n in a["histogram"]]
    payload = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    page = (WEB/'page.html.in').read_text(encoding='utf-8')
    page = page.replace('/*STYLE*/',(WEB/'style.css').read_text(encoding='utf-8'))
    page = page.replace('/*APP*/',(WEB/'app.js').read_text(encoding='utf-8'))
    page = page.replace('<!--DATA-->',payload)
    path.write_text(page,encoding='utf-8')


def single(doc,path,selected):
    group = group_for(doc,'custom')
    write_html(dict(maps={group['map']:doc['map']},groups=[group]),path,selected)


def write_tables(data,folder):
    folder.mkdir(parents=True,exist_ok=True)
    def create(name):
        return (folder/name).open('w',encoding="utf-8-sig",newline="")
    with create("comparison.csv") as a,create("placements.csv") as b:
        scores,coords = csv.writer(a),csv.writer(b)
        prefix = ["文件名","地图或实验","方案","布局"]
        scores.writerow(prefix+["土壤上限","实际用土","洒水器浇水格数","作物总格数","耕地总数","设备占地","缺水格数",
                     "初级","优质","普通铱制","加压铱制","设备总数","设备成本","土壤成本","总成本",
                     "重叠次数","浪费次数","横向对齐对数","纵向对齐对数","总对数","筛选前布局数","最终并列数","结果说明"])
        coords.writerow(prefix+["编号","类型","X","Y","田内或田外","计入作物格数","成本","位置或型号在组内有变化"])
        for g in data['groups']:
            for s in g['cases']:
                row=[g["id"],g["scope"],g["title"],s["label"] or "1"]
                note="已列出所有最优布局" if g["complete"] else "仅保存一个最优布局"
                if g['archive']:
                    note="浪费最少且对齐最多" if s["best"] else "浪费最少" if s["leastWaste"] else "台数最少，浪费较多"
                alignment=g.get("alignment",{})
                scores.writerow(row+[g["cap"],s["doses"],s["watered"],s["crops"],s["field"],s["occupied"],s["dry"],
                    *[s["kinds"].get(k,0) for k in COST_ORDER],s["count"],s["fee"]-10*s["doses"],
                    10*s["doses"],s["fee"],s["overlap"],s["waste"],s["h"],s["v"],s["pairs"],
                    alignment.get("before",""),alignment.get("optimal",""),note])
                for i,(x,y,k,w,_,fee,var,inside) in enumerate(s["items"],1):
                    ident=i if k!="soil" else f"S{i-s['count']}"
                    coords.writerow(row+[ident,LABELS[k],x,y,"田内" if inside else "田外",
                                         w,fee,("是" if var else "否") if len(g['cases'])>1 else ""])


def figures(folder,groups):
    import resvg_py
    from draw import plan_svg,variants
    dest=folder/'figures'
    dest.mkdir(exist_ok=True)
    def plot(base,svg):
        base.with_suffix('.png').write_bytes(resvg_py.svg_to_bytes(svg_string=svg))
    for g in groups:
        if g["archive"]:
            continue
        doc=load(folder/'plans'/(g["id"]+'.json'))
        first=next(variants(doc))
        plot(dest/g["id"],plan_svg(first))
        if g["id"] in ("main","main-pressure"):
            plot(folder/'verification'/g["id"].replace("main","witnesses"),plan_svg(doc,True))


def build(folder=RESULTS,png=False,standalone=None):
    catalog = read_catalog(folder)
    # The project links to the latest build. Portable copies embed the papers.
    write_html(catalog,folder/'compare.html',embed_papers=folder.resolve()!=RESULTS.resolve())
    if standalone is not None:
        standalone.parent.mkdir(parents=True, exist_ok=True)
        write_html(catalog,standalone,embed_papers=True)
    write_tables(catalog,folder/'tables')
    if png:
        figures(folder,catalog['groups'])
    print('Wrote',folder/'compare.html','with',len(catalog['groups']),'groups and',
          sum(len(g['cases']) for g in catalog['groups']),'entries.')


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",nargs="?",type=Path,default=RESULTS)
    parser.add_argument("--png",action="store_true",help="also export the first drawing per plan")
    parser.add_argument("--standalone",type=Path,metavar="FILE",help="also write an offline HTML file with both papers embedded")
    args=parser.parse_args()
    build(args.folder,png=args.png,standalone=args.standalone)
