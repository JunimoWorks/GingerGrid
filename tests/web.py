"""Exercise the self-contained viewer offline. Requires Playwright and Chromium."""
import argparse
import base64
import csv
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]


def exercise(page, path, temp):
    errors, external = [], []
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:external.append(r.url) if r.url.startswith(('https:','http:')) else None)
    uri=path.resolve().as_uri()
    page.goto(uri)
    click=page.click
    loc=page.locator
    inner=page.inner_text
    def group_id():
        return page.evaluate('group.id')

    assert not errors, errors
    assert group_id()=='main-pressure'
    assert loc('#controls select').count()==0
    assert loc('#choices button').count()==0
    assert '47 对' in inner('#pairs') and '横向 44' in inner('#pairs') and '纵向 3' in inner('#pairs')
    assert '3 种布局的浪费相同，其中 1 种的对齐数最高' in inner('#tie-note')
    click('#pairs')
    assert loc('.pairlist div').count()==3 and '46 对' in inner('#dialog-body')
    page.keyboard.press('Escape')
    loc('#dev0 text').hover()
    assert loc('.device.aligned').count()==page.evaluate('''()=>{
      const [x,y,k]=plan.items[0];return plan.items.filter(([u,v,t])=>k===t&&(u===x||v===y)).length-1
    }''')
    click('#earlier')
    assert group_id()=='before-main-pressure'
    assert loc('#choices button').count()==3
    assert loc('#controls [role="switch"]').count()==3
    assert loc('[data-door-row]').count()==3
    assert '空' in inner('#door-status')
    assert '19 台' in inner('#description')
    click('#choices button:nth-child(2)')
    assert page.evaluate('plan.label')=='B'
    page.select_option('#filter','changed')
    assert loc('.item:visible').count()==5
    page.select_option('#filter','all')
    click('#item0')
    click('#choices button:nth-child(3)')
    assert inner('#done')=='已完成 0 / 24'
    click('#choices button:nth-child(2)')
    assert inner('#done')=='已完成 1 / 24'
    click('#earlier')
    click('#item0')
    click('#pressure')
    assert '02 号' in inner('#door-status')
    click('#locate')
    assert page.evaluate("""()=>{
       const v=$('viewport').getBoundingClientRect();
       return [...document.querySelectorAll('[data-door-row]')].every(n=>{
           const r=n.getBoundingClientRect();
           return r.width>30 && r.top>=v.top && r.bottom<=v.bottom && r.left>=v.left && r.right<=v.right
       });
    }""")
    click('#fit')
    click('#choices button:last-child')
    assert '空' in inner('#door-status') and '44 台' in inner('#notice')
    click('#choices button:first-child')
    click('#pressure')
    assert group_id()=='main-pressure' and '1 / 24' in inner('#done')
    click('#dev0 text')
    assert inner('#done')=='已完成 0 / 24'
    click('#soil')
    assert loc('#choices button').count()==2 and '43 对' in inner('#pairs')
    click('#earlier')
    assert loc('#variant option').count()==100
    click('#next')
    assert page.evaluate('index')==1
    click('#prev')
    click('[data-cap="5"]')
    assert loc('#choices button').count()==3 and '43 对' in inner('#pairs')
    click('#earlier')
    assert loc('#variant option').count()==150
    page.select_option('#variant','149')
    click('#earlier')
    assert group_id()=='main-pressure-soil5'
    click('#cost')
    assert '3 块' in inner('#soil-info') and '199' in inner('#metrics')
    page.select_option('#filter','soil')
    assert loc('.item:visible').count()==3
    loc('.item:visible').first.click()
    click('#overlap')
    assert group_id()=='main-yield-cost-soil5' and '764' in inner('#metrics')
    assert loc('#map [fill="url(#stripe)"]').count()==38
    click('#details')
    assert '38 格' in inner('#dialog-body')
    page.keyboard.press('Escape')
    click('#overlap')
    page.reload()
    assert inner('#done')=='已完成 1 / 31'
    click('#prices')
    assert '199 点' in inner('#dialog-body')
    page.keyboard.press('Escape')
    click('#plus')
    assert page.evaluate("$('viewport').scrollHeight>$('viewport').clientHeight")
    click('#fit')
    for ext in ('csv','svg','png'):
        click('#save')
        with page.expect_download(timeout=8000) as event:
            click('#'+ext)
        f=temp/('export.'+ext)
        event.value.save_as(f)
        if ext=='png':
            assert f.read_bytes().startswith(b'\x89PNG')
        elif ext=='svg':
            a=list(ET.parse(f).iter())
            assert sum('data-i' in el.attrib for el in a)==31
            assert sum('data-door-row' in el.attrib for el in a)==3
        else:
            rows=list(csv.reader(f.read_text(encoding='utf-8-sig').splitlines()))
            assert len(rows)==32 and sum(r[-1]=='是' for r in rows)==1
    click('#reset')
    click('#confirm')
    assert '0 / 31' in inner('#done')
    click('#more')
    click('[data-area="extended"]')
    assert group_id()=='extended-pressure' and loc('#overlap').is_disabled()
    click('#pressure')
    assert group_id()=='extended'
    click('#return')
    assert group_id()=='main-pressure-cost-soil5' and loc('#soil').is_enabled()

    click('#compare')
    assert loc('#overview [data-select]').count()==16
    assert '门前' not in inner('#overview')
    click('[data-mode="plain"]')
    assert loc('#overview [data-select]').count()==12
    assert '50 次' in loc('[data-select="main-yield"]').locator('xpath=ancestor::tr').inner_text()
    click('[data-select="main-yield"]')
    assert group_id()=='main-yield'
    click('#details')
    assert '42 格' in inner('#dialog-body') and '50 次' in inner('#dialog-body')
    click('#close')
    click('#research')
    assert loc('#overview [data-select]').count()==12
    assert loc('#overview a[data-paper]').count()==2
    for lang in ('zh', 'en'):
        link=loc(f'#overview a[data-paper="{lang}"]')
        assert link.is_visible() and link.get_attribute('target')=='_blank'
        href=link.evaluate('a=>a.href')
        pdf=root/'paper'/'build'/f'GingerGrid-{lang}.pdf'
        if href.startswith('blob:'):
            encoded=link.evaluate("""async a=>{
                const file=await (await fetch(a.href)).blob();
                if(file.type!=='application/pdf')throw Error('Expected PDF');
                return new Promise((resolve,reject)=>{
                    const r=new FileReader();
                    r.onerror=reject;
                    r.onload=()=>resolve(r.result.split(',')[1]);
                    r.readAsDataURL(file);
                });
            }""")
            assert base64.b64decode(encoded)==pdf.read_bytes()
        else:
            assert urlsplit(href).scheme=='file'
            assert Path(url2pathname(urlsplit(href).path)).read_bytes()==pdf.read_bytes()
    click('[data-select="main-pressure-189"]')
    assert loc('#variant option').count()==189
    page.select_option('#variant','188')
    assert '多浪费' in inner('#notice')
    click('#return')
    click('[data-select="gap"]')
    assert not loc('[data-door]').count()
    click('#home')
    assert group_id()=='main-yield'
    page.goto(uri+'#door-clear-pressure/1')
    page.wait_for_function("group.id==='main-pressure' && plan.pairs===47")
    # Operate the actual switches for all edges of the 24-setting design.
    tested=page.evaluate("""()=>{
      const assert=(yes,msg)=>{if(!yes)throw Error(msg)};
      const grid=groups.filter(g=>player(g)&&g.map==='main');
      for(const src of grid){
        for (const btn of ['pressure','overlap','soil','cost','count',...(useSoil(src)?['cap']:[])]){
          choose(src,0,false);
          if(btn==='cap')document.querySelector('[data-cap="'+(src.cap==='3'?'5':'3')+'"]').click();
          else $(btn).click();
          const err=src.id+' button '+btn;
          assert(group.pressure===(btn==='pressure'?!src.pressure:src.pressure),err);
          assert(group.union===(btn==='overlap'?!src.union:src.union),err);
          assert(group.opt===(btn==='cost'||btn!=='count'&&src.opt),err);
          assert(btn==='soil'?useSoil(group)!==useSoil(src):btn==='cap'?group.cap!==src.cap:group.cap===src.cap,err);
        }
      }
      return new Set(grid.map(g=>[g.pressure,g.union,g.cap,g.opt].join('/'))).size;
    }""")
    assert tested==24
    total=page.evaluate("""()=>{
        let n=0;
        for(const g of [...groups,...earlierGroups])for(let i=0;i<g.cases.length;i++){
            choose(g,i,false);
            const c=g.cases[i], size=c.count+c.doses;
            let h=0,v=0;
            for(let j=0;j<c.count;j++)for(let k=0;k<j;k++){
              const [x,y,t]=c.items[j], [u,w,r]=c.items[k];
              if(t===r){h+=Number(y===w);v+=Number(x===u)}
            }
            if(h!==c.h||v!==c.v||!$('pairs').innerText.includes((h+v)+' 对'))throw Error('pair count '+g.id);
            if(document.querySelectorAll('#map .device').length!==size||
               document.querySelectorAll('.item').length!==size||
               document.querySelectorAll('[data-door-row]').length!==(g.map==='gap'?0:3)||
               document.querySelectorAll('#map [fill="url(#stripe)"]').length!==c.repeated||
               !$('metrics').innerText.includes(String(c.crops)))throw Error(g.id+'/'+i);
            n++;
        }
        return n;
    }""")
    assert total==531, total
    for width,height in ((1280,800),(1024,768),(820,1024),(390,844),(340,775)):
        page.set_viewport_size(dict(width=width,height=height))
        for name in ['main','main-pressure','main-pressure-soil5','main-yield-cost-soil5','extended','main-yield','gap']:
            page.evaluate("id=>choose(byId(id),0,false)",name)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(name,width)
            assert page.evaluate("$('map').firstElementChild.getBoundingClientRect().width>100")
        page.evaluate("()=>choose(byId('main'),0,false)")
        click('#locate')
        assert page.evaluate("""()=>{const b=$('viewport').getBoundingClientRect(),
          a=document.querySelector('[data-door-row="42"]').getBoundingClientRect();
          return a.left>=b.left && a.right<=b.right && a.top>=b.top && a.bottom<=b.bottom}"""),width
        click('#fit')
        for button in ['#compare','#research','#home']:
            click(button)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(button,width)
    assert not errors and not external,(errors,external)
    print('Browser passed:',total,'entries, 24 settings, door markers, navigation, both papers, downloads and five screen sizes.')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--chromium',type=Path)
    ap.add_argument('--page',type=Path,default=root/'results'/'compare.html')
    args=ap.parse_args()
    with sync_playwright() as w,tempfile.TemporaryDirectory() as t:
        b=w.chromium.launch(executable_path=str(args.chromium.resolve()) if args.chromium else None)
        p=b.new_page(viewport={'width':1360,'height':880})
        p.set_default_timeout(7000)
        exercise(p,args.page,Path(t))
        b.close()
