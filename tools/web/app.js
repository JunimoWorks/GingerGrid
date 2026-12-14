'use strict';
const $ = id => document.getElementById(id);
const {maps,groups,selected,entrance_index,doorTiles,papers}=JSON.parse($('dataset').textContent);
const paperURLs = new Map();
const paths={
  external:'M14 4h6v6m0-6L10 14M10 5H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-5',
  house:'M3 11L12 3L21 11M5 10V21H19V10M10 21V14H14V21',
  tune:'M4 6h4m4 0h8M4 18h8m4 0h4M12 6a2 2 0 1 1-4 0a2 2 0 1 1 4 0M16 18a2 2 0 1 1-4 0a2 2 0 1 1 4 0', 
  table:'M3 4h18v16H3zM3 10h18M10 10v10M3 15h18',
  help:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM9 9a3 3 0 1 1 4 3c-1 .3-1 1-1 2M12 17h.01',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5', plus:'M12 5v14M5 12h14',
  minus:'M5 12h14',right:'m9 5 7 7-7 7',left:'m15 5-7 7 7 7',close:'M5 5l14 14M5 19 19 5',
  leaf:'M12 21v-5Q12 6 21 4q1 10-9 10M12 17Q3 18 3 8q9 0 9 9', 
  tap:'M9 18h6v3H9zM12 18v-5M9 13h6M2 11c2-6 6-6 10 0 4-6 8-6 10 0M12 7V4M4 15v1M20 15v1',
  soil:'m2 8 10-5 10 5-10 5-10-5ZM2 12l10 5 10-5M2 16l10 5 10-5',
  money:'M3 7a9 4 0 1 0 18 0 9 4 0 1 0-18 0ZM3 7v10a9 4 0 0 0 18 0V7M3 12a9 4 0 0 0 18 0',
  overlap:'M3 3h12v12H3zM9 9h12v12H9z',
  drop:'M12 2C7 9 5 11 5 15a7 7 0 0 0 14 0c0-4-2-6-7-13ZM9 15l2 2',
  pin:'M12 22S4 14 4 9a8 8 0 0 1 16 0c0 5-8 13-8 13ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
};
function icon(name,size=17){
  return `<svg aria-hidden="true" viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.8"><path d="${paths[name]}"/></svg>`;
}
document.querySelectorAll('[data-icon]').forEach(node=>node.innerHTML=icon(node.dataset.icon));
const labels={pressure_iridium:'加压铱制',iridium:'普通铱制',quality:'优质',basic:'初级',soil:'顶级保湿土壤'};
const colors={pressure_iridium:'#61469a',iridium:'#12628f',quality:'#b54b16',basic:'#374c52',soil:'#955700'};
const coord=(x,y)=>`(${x}, ${y})`;

const useSoil=g=>g.cap!=='0';
const idFor=(i,c)=>i<c.count?String(i+1).padStart(2,'0'):'S'+(i-c.count+1);
const esc=str=>String(str).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const single=groups.length===1;
const earlierGroups=groups.filter(g=>g.earlier).map(g=>({...g,
  id:'before-'+g.id,source:g.id,cases:g.earlier,earlier:null}));
const byId=id=>groups.find(g=>g.id===id)||earlierGroups.find(g=>g.id===id);
const player=g=>!g.archive && ['main','inside-only','extended'].includes(g.map) &&
  g.prices.join(',')==='1,2,4,8';
const original=g=>!single && g.id==='door-clear'?byId('main'):g;
const rootGroup=single?groups[0]:byId('main-pressure');
const homeGroup=()=>original(group);

const entrance=g=>g.map!=='gap' && doorTiles.every(([x,y])=>{
  const {origin:[x0,y0],rows}=maps[g.map];
  return !!rows[y-y0]?.[x-x0];
});
function atDoor(c) {
  return c.items.map(([x,y,k],i)=>({x,y,k,i})).filter(a=>a.k!=='soil' &&
    doorTiles.some(([x,y])=>x===a.x && y===a.y));
}
const sameChoices=(g,pressure,union,opt,cap)=>g.pressure===pressure && g.union===union &&
  g.opt===opt && g.cap===cap;
const findPlan=(area,pressure,union,opt,cap)=>groups.find(g=>player(g) && g.map===area &&
  sameChoices(g,pressure,union,opt,cap));
const temporary=new Map(), lastVariant=new Map();
let group,plan,index,zoom=1,currentHot=null,completed,storageKey,mapSize,spotInfo,defaultHint;
let lastHome=rootGroup, lastCap='3', tab='home', compareSoil=false, beforeSpecial=null;
function options(id,rows,value){
  const select=$(id);
  select.replaceChildren(...rows.map(([label,key])=>new Option(label,key)));
  select.value=String(value);
  select.disabled=rows.length===1;
}
function selectTab(name){
  tab=name;
  for(const b of $('tabs').children){
    if(b.dataset.page===name)b.setAttribute('aria-current','page');
    else b.removeAttribute('aria-current');
  }
}
function setHash(s){
  try{history.replaceState(null,'','#'+s)}catch{}
}
function choose(g,i,updateURL=true){
  if(!g)throw Error('该组合没有对应的布局');
  const same=g===group, oldFilter=same?$('filter').value:'all';
  if(!group || maps[g.map].origin.join()!==maps[group.map].origin.join())zoom=1;
  group=g;
  index=i??lastVariant.get(g.id)??0;
  if(!Number.isInteger(index)||!g.cases[index])index=0;
  lastVariant.set(g.id,index);
  plan=g.cases[index];
  const standard=homeGroup();
  const regular=!single && player(standard);
  if(regular) {
    lastHome=g;
    if(useSoil(g))lastCap=g.cap;
  }
  $('overview').hidden=true;
  $('planner').hidden=false;
  $('save').hidden=false;
  $('tabs').hidden=single;
  $('controls').hidden=!regular;
  selectTab(regular||single?'home':'research');
  const extra=g!==standard;
  if(updateURL)setHash(extra?'main/extra':g.id+'/'+(plan.label||'1'));
  if(regular){
    const limited=standard.map!=='main';
    for(const [id,value] of [['pressure',g.pressure],['soil',useSoil(g)],['overlap',g.union]]){
      $(id).setAttribute('aria-checked',String(value));
      $(id).disabled=limited && id!=='pressure';
    }
    $('cost').disabled=limited;
    $('limits').hidden=!useSoil(g);
    $('limits').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.cap===g.cap)));
    $('count').setAttribute('aria-pressed',String(!g.opt));
    $('cost').setAttribute('aria-pressed',String(g.opt));
    $('more').classList.toggle('active',limited);
  }
  $('context').hidden=regular && standard.map==='main';
  $('scope').textContent=regular?g.scope:scopeTitle(g);
  $('return').hidden=single;
  $('return').textContent=regular?'返回主农田':'返回研究结果';
  $('return').onclick=()=>regular?choose(beforeSpecial||findPlan('main',g.pressure,false,false,'0')):openOverview('research');
  renderVariants(standard);
  describe();showCounts();restore();buildMap();buildList(oldFilter);
  document.title=`${standard.scope} · ${useSoil(g)?'最多用 '+g.cap+' 块土壤':'只用洒水器'} · GingerGrid`;
}
function scopeTitle(g){
  return g.archive?'24 台洒水器的 189 种摆法':g.scope+' · '+g.title;
}
function renderVariants(g){
  const total=g.cases.length, extra=g!==group;
  const more=!single && g.id==='main' && byId('door-clear');
  const caption=g.source?'筛选前的布局':g.archive?'候选布局':total===1?'农场布局':g.complete?`${total} 种最优布局`:`${total} 种布局`;
  $('layout-title').textContent=extra?'其他摆法':caption;
  $('choices').replaceChildren();
  $('stepper').hidden=total<=6;
  if(total<=6)$('variant').replaceChildren();
  if(total>6){
    options('variant',g.cases.map((c,i)=>[g.archive?`${i+1} / ${total} · 浪费 ${c.waste} 次 · 对齐 ${c.pairs} 对`:
      `${c.label}　${i+1} / ${total} · 对齐 ${c.pairs} 对`,i]),index);
    $('prev').disabled=index===0;
    $('next').disabled=index===total-1;
  }else if(total>1||more){
    function add(label,buttonTitle,selected,fn){
      const b=document.createElement('button');
      b.textContent=label;b.title=buttonTitle;b.setAttribute('aria-pressed',String(selected));
      b.setAttribute('aria-label',buttonTitle);b.onclick=fn;$('choices').append(b);
    }
    g.cases.forEach((c,j)=>add(c.label||'推荐 · '+c.count+' 台',c.label?'布局 '+c.label:'最少使用 '+c.count+' 台洒水器',!extra && j===index,()=>choose(g,j)));
    if(more)add('备选 · '+more.cases[0].count+' 台','另一个摆法，比最少台数多一台',extra,()=>choose(more));
  }
  showPairs(group,plan);
  const occupied=atDoor(plan);
  $('locate').hidden=!entrance(group);
  $('locate').classList.toggle('occupied',!!occupied.length);
  $('door-status').textContent=occupied.length?'门前放有 '+occupied.map(a=>idFor(a.i,plan)+' 号').join('、')+'洒水器':'门前三格都空着';
}
function showPairs(g,c){
  const a=g.alignment;
  $('pairs').textContent=`同型号对齐 ${c.pairs} 对　横向 ${c.h} · 纵向 ${c.v}`;
  let note='';
  if(g.archive)note=`浪费 ${c.waste} 次`;
  else if(g.source)note=c.pairs===a.value?'这份布局的对齐数最多':`比最高对齐数少 ${a.value-c.pairs} 对`;
  else if(a){
    const fmt=n=>n.toLocaleString('zh-CN');
    if(a.before===1)note='只有这一种布局能把浪费降到最低';
    else if(a.before===a.optimal)note=`${fmt(a.optimal)} 种布局对齐数相同`;
    else note=`${fmt(a.before)} 种布局的浪费相同，其中 ${fmt(a.optimal)} 种的对齐数最高`;
  }
  $('tie-note').textContent=note;
  $('earlier').hidden=!(g.earlier||g.source);
  $('earlier').textContent=g.source?'返回最优布局':'查看筛选前的布局';
  $('earlier').onclick=()=>choose(byId(g.source||'before-'+g.id));
}
function pairSummary(c){
  return `<h3>同型号洒水器共对齐 ${c.pairs} 对</h3>
    <p>横向对齐 ${c.h} 对，纵向对齐 ${c.v} 对。同行或同列的两台同型号洒水器算一对，间距不限。例如，一行里有 4 台优质洒水器，两两组合可得 6 对。</p>
    <p>装了加压喷头的铱制洒水器单独计数。土壤不参与计算。程序会先满足所选目标，再把喷水浪费降到最低，最后比较对齐数。</p>`;
}
$('pairs').onclick=()=>{
  const a=group.alignment;
  let breakdown='';
  if(a){
    const bins=a.histogram.slice().reverse().map(([score,n])=>
      `<div><span>${score} 对</span><span>${n.toLocaleString('zh-CN')} 种</span></div>`).join('');
    breakdown=`<h3>浪费最少的 ${a.before.toLocaleString('zh-CN')} 种布局</h3>
    <p>最多有 ${a.value} 对同型号洒水器排在同一行或同一列。共有 ${a.optimal.toLocaleString('zh-CN')} 种布局达到这一数值。</p>
    <div class="pairlist">${bins}</div>`;
  }
  modal('怎样计算对齐数',pairSummary(plan)+breakdown);
};
function change(fields){
  const g=homeGroup();
  const {pressure,union,opt,cap}={...g,...fields};
  const dest=findPlan(g.map,pressure,union,opt,cap);
  if(dest)choose(dest);
}
$('pressure').onclick=()=>change({pressure:!group.pressure});
$('overlap').onclick=()=>change({union:!group.union});
$('soil').onclick=()=>change({cap:useSoil(group)?'0':lastCap});
for(const b of $('limits').children)b.onclick=()=>change({cap:b.dataset.cap});
$('count').onclick=()=>{if(group.opt)change({opt:false})};
$('cost').onclick=()=>{if(!group.opt)change({opt:true})};
$('variant').onchange=e=>choose(group,Number(e.target.value));
$('prev').onclick=()=>choose(group,index-1);
$('next').onclick=()=>choose(group,index+1);
$('more').onclick=()=>{
  const items=[['main','姜岛主农田','共 777 格耕地。洒水器也可以放在田边。'],
    ['inside-only','只在耕地上放洒水器','适合准备把田边留给道路或其他设施的玩家。'],
    ['extended','主农田、西岸和北部','主农田 777 格，西岸 93 格，北部 7 格，共 877 格。']];
  modal('更多设置',`<div class="areas">${items.map(([id,t,n])=>
    `<button data-area="${id}" aria-pressed="${homeGroup().map===id}"><b>${t}</b><span>${n}</span></button>`).join('')}</div>
    <p>后两种情况仅提供不用土壤、洒水范围不重叠、台数最少的布局。可以切换加压喷头。返回主农田时恢复之前的选择。</p>`);
  document.querySelectorAll('[data-area]').forEach(b=>b.onclick=()=>{
    $('dialog').close();
    const area=b.dataset.area;
    if(area===homeGroup().map)return;
    if(homeGroup().map==='main')beforeSpecial=group;
    choose(area==='main'&&beforeSpecial?beforeSpecial:findPlan(area,group.pressure,false,false,'0'));
  });
};
function navigate(){
  const [key,label]=location.hash.slice(1).split('/');
  if(!single && ['compare','research'].includes(key)) {
    if(!group)choose(rootGroup,0,false);
    if(key==='compare')compareSoil=label==='soil';
    openOverview(key,false);return;
  }
  if(!single && (key==='main'&&label==='extra'||key==='door-clear'))return choose(byId('door-clear'),0);
  if(!single && key==='door-clear-pressure')return choose(rootGroup,entrance_index);
  const g=byId(key);
  if(!g){choose(rootGroup,selected,false);return}
  choose(g,g.cases.findIndex(c=>c.label===label),false);
}
window.addEventListener('hashchange',navigate);
$('home').onclick=()=>choose(lastHome);
$('research').onclick=()=>openOverview('research');
$('compare').onclick=()=>{
  if(tab!=='compare')compareSoil=useSoil(lastHome);
  openOverview('compare');
};
function describe(){
  const g=group,c=plan;
  let note='';
  if(g.archive)note=`这 189 种摆法都能种 762 格，有 3 种浪费最少。${c.best?'当前布局的浪费最少，同型号对齐也最多。':c.leastWaste?'当前布局浪费最少，对齐数低于 47 对。':'当前布局比它们多浪费 '+(c.waste-g.cases[0].waste)+' 次。'}`;
  else if(g.source)note='这里保留了比较对齐数之前的全部摆法。点击“返回最优布局”可查看同型号洒水器对齐最多的摆法。';
  else if(g.map.startsWith('bound-'))note='这项实验放宽了设备的放置限制。部分位置在游戏中可能无法使用。';
  else if(g.map==='gap')note='这张 7 × 7 小地图用于验证算法，不对应游戏地形。';
  else if(g.map==='extended' || g.map==='inside-only')note='这里可以切换加压喷头。土壤、重叠和成本选项仅在主农田提供。';
  else if(g.id==='door-clear')note='这份备选布局也能种 749 格，需要 44 台洒水器，比最少台数多 1 台。';
  else if(g.map.startsWith('omit-'))note=`本次计算不允许在 ${g.scope.slice(3)} 放置洒水器。`;
  else if(g.prices.join(',')!=='1,2,4,8')note='这组实验调整了设备单价，具体价格见成本明细。';
  $('notice').textContent=note;
  $('notice').hidden=!note;
  defaultHint=entrance(g)?'农舍门前是 (77, 41) 到 (77, 43) 三格。点上方的房子图标可放大查看。':'点地图上的编号，可以在清单中勾选已摆好的设备。';
  $('hint').textContent=defaultHint;
  const fixed=c.items.filter(a=>a[2]!=='soil'&&!a[6]).length;
  let desc=g.archive?'候选布局按浪费次数从少到多排列。':
    g.cases.length>1?`这些布局都能种 ${c.crops} 格，使用 ${c.count} 台洒水器。其中 ${fixed} 台的位置和型号相同。`:
    g.complete?'当前设置下只有这一种最优布局。':g.alignment?`这里展示 ${g.alignment.optimal.toLocaleString('zh-CN')} 种最优布局中的一种。`:'这里只展示一种摆法。';
  if(g.union){
    const base=findPlan('main',g.pressure,false,g.opt,g.cap);
    if(!single && base && g.map==='main'){
      const diff=c.crops-base.cases[0].crops;
      desc=(diff?`允许重叠后多种 ${diff} 格，有 ${c.repeated} 格被重复覆盖。`:'允许重叠后，最优布局仍然没有重叠。')+desc;
    }
  }
  $('description').textContent=desc;
}

function showCounts(){
  const c=plan,g=group;
  const metrics=[
    ['leaf','可种作物',c.crops,'/ '+c.field+' 格',`洒水器浇到 ${c.watered} 格，另有 ${c.doses} 格用了土壤。`],
    ['tap','洒水器',c.count,'台',`田内 ${c.occupied} 台，田外 ${c.count-c.occupied} 台`],
    ['soil','设备占地',c.occupied,'格','放了洒水器的耕地不能再种作物。'],
    ['soil','保湿土壤',c.doses,useSoil(g)?'/ '+g.cap+' 块':'块','按实际用量准备，可能会少于上限。'],
    ['money','材料成本',c.fee,'点','包括设备和土壤，点数不能换算成游戏金币。']
  ];
  $('numbers').innerHTML=metrics.map(([ic,t,n,u,h])=>`<dl class="metric" title="${h}"><dt><i data-icon="${ic}">${icon(ic,16)}</i>${t}</dt><dd>${n}<small>${u}</small></dd></dl>`).join('');
  const parts=Object.keys(colors).filter(k=>c.kinds[k]);
  const bodies=(c.kinds.iridium||0)+(c.kinds.pressure_iridium||0);
  $('stock').innerHTML=parts.map(k=>`<div class="part"><span class="mark ${k}" style="--c:${colors[k]}"></span>${labels[k]}<strong>${c.kinds[k]} 台</strong></div>`).join('')+
    (c.kinds.pressure_iridium?`<p id="supply-note">共需 ${bodies} 台铱制洒水器，其中 ${c.kinds.pressure_iridium} 台装加压喷头。</p>`:!c.count?'<p id="supply-note">这份布局不需要洒水器。</p>':'');
  $('soil-info').hidden=!useSoil(g);
  $('soil-info').innerHTML=c.doses?`<b>顶级保湿土壤 · ${c.doses} 块</b>${c.items.slice(c.count).map(a=>coord(...a)).join('　')}`:
    '洒水器已经能浇到全部作物，无需准备保湿土壤。';
  const legend=[['#9ad3b8','已浇水'],['#f3dfb8','只能放设备'],['#e8eeeb','不可用']];
  if(useSoil(g))legend.push(['#ffd16e','保湿土壤']);
  if(c.dry)legend.push(['#f3a197','缺水 '+c.dry+' 格']);
  if(c.overlap)legend.push(['repeating-linear-gradient(135deg,#fbe8d6 0 3px,#c45336 3px 5px)','重复覆盖']);
  if(entrance(g))legend.push(['#d1ecff','农舍门前']);
  $('legend').innerHTML=legend.map(([color,name])=>`<span><u class="${name==='农舍门前'?'door-key':''}" style="background:${color}"></u>${name}</span>`).join('');
}


// All coordinates in the SVG stay on the game's integer grid, including the
// part of a sprinkler footprint that extends past the supplied terrain window.
const tile=24;
function buildMap(){
  currentHot=null;
  const c=plan,m=maps[group.map],[x0,y0]=m.origin;
  let left=x0,top=y0,right=x0+m.rows[0].length-1,bottom=y0+m.rows.length-1;
  const hits=new Map(), centers=new Map(), land=new Set(), path=[];
  const key=(x,y)=>x+','+y;
  const specs=c.items.map(([x,y,k],i)=>{
    const d={basic:1,quality:1,iridium:2,pressure_iridium:3,soil:0}[k];
    left=Math.min(left,x-d);right=Math.max(right,x+d);
    top=Math.min(top,y-d);bottom=Math.max(bottom,y+d);
    centers.set(key(x,y),i);
    if(k!=='soil'){
      for(let dy=-d;dy<=d;dy++)for(let dx=-d;dx<=d;dx++){
        if(k==='basic'&&dy&&dx)continue;
        const q=key(x+dx,y+dy);
        if(!hits.has(q))hits.set(q,[]);
        hits.get(q).push(i);
      }
    }
    return d;
  });
  const W=(right-left+1)*tile,H=(bottom-top+1)*tile;
  const X=x=>(x-left)*tile,Y=y=>(y-top)*tile;
  mapSize={width:W+76,height:H+60,top,left,right,bottom};
  const svg=[`<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="农田和洒水器坐标" viewBox="-38 -30 ${W+76} ${H+60}" font-family="Segoe UI, Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="12" text-anchor="middle" fill="#38584f"><defs><pattern id="stripe" width="9" height="9" patternUnits="userSpaceOnUse"><path d="M0 9L9 0" stroke="#bf4e31" stroke-width="2.7"/></pattern></defs>`];
  const text=(x,y,label,attr='')=>`<text x="${x}" y="${y+4.3}" ${attr}>${label}</text>`;
  const tick=n=>n%5===0?'font-weight="700" fill="#204b42"':'font-weight="500"';
  for(let x=left;x<=right;x++){
    svg.push(text(X(x)+12,-15,x,tick(x)),text(X(x)+12,H+15,x,tick(x)));
  }
  const shade=['#a2d8bf','#aedfca','#94d0bb','#b6e1ca'];
  const rect=(x,y,fill)=>`<rect x="${X(x)+.42}" y="${Y(y)+.42}" width="23.16" height="23.16" fill="${fill}"/>`;
  for(let y=top;y<=bottom;y++){
    svg.push(text(-19,Y(y)+12,y,tick(y)),text(W+19,Y(y)+12,y,tick(y)));
    for(let x=left;x<=right;x++){
      const q=key(x,y),ch=m.rows[y-y0]?.[x-x0], arable=ch==='*'||ch==='+';
      const ids=hits.get(q)||[],id=centers.get(q);
      if(arable)land.add(q);
      let color=ch==='.'?'#f3dfb8':'#eaf0ec';
      if(arable)color=id>=c.count?'#ffd16e':ids.length?shade[ids[0]%4]:'#f3a197';
      svg.push(rect(x,y,color));
      if(ids.length>1)svg.push(rect(x,y,'url(#stripe)'));
    }
  }
  for(const spot of land){
    const [x,y]=spot.split(',').map(Number),u=X(x),v=Y(y);
    if(!land.has(key(x-1,y)))path.push(`M${u} ${v}v24`);
    if(!land.has(key(x+1,y)))path.push(`M${u+24} ${v}v24`);
    if(!land.has(key(x,y-1)))path.push(`M${u} ${v}h24`);
    if(!land.has(key(x,y+1)))path.push(`M${u} ${v+24}h24`);
  }
  svg.push(`<path fill="none" d="${path.join('')}" stroke="#367a60" stroke-width="2"/>`);
  if(entrance(group)){
    // This outline is purely visual. It never changes coverage or legal sites.
    const u=X(77),v=Y(41);
    svg.push(`<g data-door="true" pointer-events="none"><title>农舍门前 (77, 41) 至 (77, 43)</title>
      <path d="M${u-3} ${v-19}l15 -12 15 12v14h-11v-10h-8v10h-11z" fill="#124f94" stroke="white" stroke-width="1.4"/>
      <text x="${u+40}" y="${v-10}" font-size="19" font-weight="700" text-anchor="start" stroke="white" stroke-width="4" paint-order="stroke" fill="#164e84">农舍</text>`);
    for(const [x,y] of doorTiles){
      const tint=centers.has(key(x,y))?'none':'#d1ecff';
      svg.push(`<rect data-door-row="${y}" x="${X(x)+1}" y="${Y(y)+1}" width="22" height="22" fill="${tint}" stroke="#1465a9" stroke-width="1.4"/>`);
    }
    svg.push(`<rect x="${u-2}" y="${v-2}" width="28" height="76" rx="4" stroke="white" stroke-width="6" fill="none"/><rect x="${u-2}" y="${v-2}" width="28" height="76" rx="4" stroke="#1465a9" stroke-width="3.8" fill="none"/></g>`);
  }
  const patches={
    pressure_iridium:'<path d="M6 1H18L23 6V18L18 23H6L1 18V6Z"/>',
    iridium:'<circle cx="12" cy="12" r="11.7"/>',
    quality:'<rect x="1" y="1" width="22" height="22" rx="4"/>',
    basic:'<path d="M12 0L24 12L12 24L0 12Z"/>',
    soil:'<rect x=".8" y=".8" width="22.4" height="22.4" rx="3" stroke="#bb6b03" stroke-width="1.6"/>'
  };
  c.items.forEach(([x,y,k],i)=>{
    const r=specs[i]*tile,len=2*r+tile,color=colors[k],soil=k==='soil';
    const outline=k==='basic'?'M0 -24h24v24h24v24h-24v24H0V24H-24V0H0Z':`M${-r} ${-r}h${len}v${len}h-${len}Z`;
    svg.push(`<g id="dev${i}" data-i="${i}" class="device" transform="translate(${X(x)} ${Y(y)})">
      <path class="foot" d="${outline}" stroke="${color}" stroke-width="1.35" stroke-dasharray="5 3" stroke-opacity=".86" fill="${color}" fill-opacity="0" pointer-events="none"/>
      <circle class="halo" cx="12" cy="12" r="16" fill="none" stroke="${color}" stroke-width="2.2" visibility="hidden"/>
      <g fill="${soil?'#ffd16e':color}">${patches[k]}</g>
      ${text(12,12,soil?'土':idFor(i,c),`fill="${soil?'#6c3500':'white'}" font-size="${soil?16:i>=99?10.4:13.5}" font-weight="700"`)}
      <g class="tick" display="none"><circle cx="22" cy="1" r="7" fill="#114c38" stroke="white" stroke-width="1.6"/><path d="M19 1l2 2 4-4" fill="none" stroke="white" stroke-width="1.6"/></g>
    </g>`);
  });
  svg.push('<rect id="cursor" fill="none" width="24" height="24" stroke="#244839" stroke-width="2.2" pointer-events="none" visibility="hidden"/></svg>');
  $('map').innerHTML=svg.join('');
  spotInfo=(x,y)=>{
    const k=key(x,y),ids=hits.get(k)||[],own=centers.get(k);
    if(entrance(group)&&doorTiles.some(([a,b])=>x===a&&y===b))
      return [own,'农舍门前　'+(own!==undefined?detail(own):coord(x,y)+'　这里没有放置设备')];
    if(own!==undefined)return [own,detail(own)];
    const devs=ids.map(i=>idFor(i,c)).join('、');
    const desc=land.has(k)?(ids.length?`由 ${devs} 号洒水器浇水`:'这格耕地没有浇水'):m.rows[y-y0]?.[x-x0]==='.'?'可放洒水器，不能种作物':'不能种作物，也不能放洒水器';
    return [ids[0],coord(x,y)+'　'+desc];
  };
  fitMap();
}
function detail(i){
  const [x,y,k,w,reach,fee,,inside]=plan.items[i];
  if(k==='soil')return `${coord(x,y)}　顶级保湿土壤 · 10 点。干地施用后需先浇一次水。`;
  const actual=reach===w?'':`，其中 ${w} 格计入这台`;
  return `${idFor(i,plan)} 号 · ${labels[k]}洒水器　${coord(x,y)}　${inside?'田内':'田外'} · 浇到 ${reach} 格${actual} · ${fee} 点`;
}
function hot(i,hint){
  if(i!==currentHot){
    for(const prefix of ['dev','item']){
      $(prefix+currentHot)?.classList.remove('hot');
      $(prefix+i)?.classList.add('hot');
    }
    $('map').querySelectorAll('.aligned').forEach(n=>n.classList.remove('aligned'));
    if(plan.items[i] && plan.items[i][2]!=='soil'){
      const [x,y,k]=plan.items[i];
      plan.items.forEach(([u,v,type],j)=>{
        if(j!==i && type===k && (u===x||v===y))$('dev'+j).classList.add('aligned');
      });
    }
    currentHot=i;
  }
  $('hint').textContent=hint||defaultHint;
}
function fitMap(){
  if(!mapSize)return;
  const vp=$('viewport'),svg=$('map').firstElementChild;
  const {width,height}=mapSize;
  const small=matchMedia('(max-width:970px)').matches;
  if(!small)vp.style.height='';
  const sx=(vp.scrollLeft+vp.clientWidth/2)/(vp.scrollWidth||1);
  const sy=(vp.scrollTop+vp.clientHeight/2)/(vp.scrollHeight||1);
  const scale=Math.min((vp.clientWidth-2)/width,small?Infinity:(vp.clientHeight-2)/height)*zoom;
  const w=Math.max(1,Math.floor(width*scale)),h=Math.max(1,Math.floor(height*scale));
  if(small)vp.style.height=Math.min(h+2,Math.max(380,innerHeight*.72))+'px';
  else vp.style.height='';
  svg.style.width=w+'px';svg.style.height=h+'px';
  $('map').style.width=w+'px';$('map').style.height=h+'px';
  vp.scrollLeft=vp.scrollWidth*sx-vp.clientWidth/2;
  vp.scrollTop=vp.scrollHeight*sy-vp.clientHeight/2;
  $('minus').disabled=zoom<=1;
  $('plus').disabled=zoom>=5;
  $('fit').textContent=zoom===1?'全图':'还原';
}
$('locate').onclick=()=>{
  const vp=$('viewport');
  zoom=4;fitMap();
  const marker=$('map').querySelector('[data-door-row="42"]').getBoundingClientRect(), box=vp.getBoundingClientRect();
  vp.scrollLeft+=marker.left+marker.width/2-box.left-box.width/2;
  vp.scrollTop+=marker.top+marker.height/2-box.top-box.height/2;
  $('hint').textContent='蓝框标出农舍门前的三格。点“还原”回到全图。';
};
$('plus').onclick=()=>{zoom=Math.min(5,zoom*1.45);fitMap()};
$('minus').onclick=()=>{zoom=Math.max(1,zoom/1.45);fitMap()};
$('fit').onclick=()=>{zoom=1;clearHot();fitMap()};
window.addEventListener('resize',fitMap);
$('map').addEventListener('pointermove',e=>{
  const svg=$('map').firstElementChild;
  const pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
  const a=Math.floor(pt.x/tile),b=Math.floor(pt.y/tile);
  const x=a+mapSize.left,y=b+mapSize.top;
  if(a<0||b<0||x>mapSize.right||y>mapSize.bottom){clearHot();return}
  const el=$('cursor');
  el.setAttribute('x',a*tile);el.setAttribute('y',b*tile);el.setAttribute('visibility','visible');
  hot(...spotInfo(x,y));
});
function clearHot(){if($('cursor'))$('cursor').setAttribute('visibility','hidden');hot(null)}
$('map').onpointerleave=clearHot;
$('map').onclick=e=>{
  const elem=e.target.closest('[data-i]');
  if(elem)toggle(Number(elem.dataset.i));
};


// Keep a separate checklist for each set of coordinates in each scenario.
function restore(){
  storageKey='gg16:'+group.id+':'+(plan.label||1);
  let saved=temporary.get(storageKey);
  try{saved=JSON.parse(localStorage.getItem(storageKey))||saved}catch{}
  completed=new Set();
  if(Array.isArray(saved)){
    const checked=new Set(saved);
    plan.items.forEach((item,i)=>{if(checked.has(item.slice(0,3).join('/')))completed.add(i)});
  }
}
function buildList(filter){
  const n=plan.items.filter(item=>item[6]).length;
  const filters=[['全部位置','all'],['还没完成','left']];
  if(n)filters.push([`只看有变化的位置（${n} 处）`,'changed']);
  if(plan.doses)filters.push(['只看土壤','soil']);
  options('filter',filters,filters.some(pair=>pair[1]===filter)?filter:'all');
  $('items').replaceChildren();
  plan.items.forEach(([x,y,k],i)=>{
    const btn=document.createElement('button');
    btn.className='item';btn.id='item'+i;btn.title=detail(i);
    btn.innerHTML=`<span class="id" style="--c:${colors[k]}">${idFor(i,plan)}</span><span class="name">${k==='soil'?'保湿土壤':labels[k]}</span><span class="xy">${coord(x,y)}</span><span class="box"></span>`;
    btn.onmouseenter=btn.onfocus=()=>hot(i,detail(i));
    btn.onmouseleave=btn.onblur=()=>hot(null);
    btn.onclick=()=>toggle(i);
    $('items').append(btn);
  });
  const empty=document.createElement('p');
  empty.id='empty';empty.textContent=plan.items.length?'这份布局已经全部完成。':'这份布局没有需要摆放的物品。';
  $('items').append(empty);
  $('items').scrollTop=0;
  refresh();
}
function refresh(){
  const filter=$('filter').value;
  let visible=0;
  plan.items.forEach((item,i)=>{
    const el=$('item'+i),dev=$('dev'+i),done=completed.has(i);
    const hide=(filter==='changed'&&!item[6])||(filter==='soil'&&item[2]!=='soil')||(filter==='left'&&done);
    el.hidden=hide;
    if(!hide)visible++;
    el.classList.toggle('checked',done);
    el.setAttribute('aria-pressed',String(done));
    dev.classList.toggle('checked',done);
    dev.classList.toggle('dim',hide);
  });
  $('empty').hidden=visible>0;
  $('done').textContent=`已完成 ${completed.size} / ${plan.items.length}`;
  $('progress').max=plan.items.length||1;$('progress').value=completed.size;
  $('reset').disabled=!completed.size;
  const saved=Array.from(completed,i=>plan.items[i].slice(0,3).join('/'));
  temporary.set(storageKey,saved);
  let persisted=true;
  try{
    if(saved.length)localStorage.setItem(storageKey,JSON.stringify(saved));
    else localStorage.removeItem(storageKey);
  }catch{persisted=false}
  $('storage').textContent=filter==='changed'?'只显示与同组其他布局不同的位置或型号。':
    !persisted?'当前浏览器只会在本次打开时记住进度。':
    completed.size?'勾选进度已保存在当前浏览器中。':'点击图上的编号或清单，可勾选已摆好的位置。';
}
function toggle(i){
  if(completed.has(i))completed.delete(i);else completed.add(i);
  clearHot();refresh();
}
$('filter').onchange=()=>{clearHot();refresh();$('items').scrollTop=0};
function modal(title,html,wide=false){
  $('dialog-title').textContent=title;
  $('dialog').classList.toggle('wide',wide);
  $('dialog-body').innerHTML=html;
  $('dialog').showModal();$('dialog').scrollTop=0;
}
$('close').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{
  if(e.target!==$('dialog'))return;
  const r=e.target.getBoundingClientRect();
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$('dialog').close();
};
$('reset').onclick=()=>{
  modal('清空这份布局的勾选？',`<p>将清除当前布局的 ${completed.size} 条勾选记录，其他布局保持不变。</p><div class="actionrow"><button id="cancel">取消</button><button id="confirm" class="primary">清空勾选</button></div>`);
  $('cancel').onclick=()=>$('dialog').close();
  $('confirm').onclick=()=>{completed.clear();refresh();$('dialog').close()};
};
$('prices').onclick=()=>{
  const kinds=['basic','quality','iridium','pressure_iridium'];
  if(useSoil(group))kinds.push('soil');
  const rows=kinds.map((k,i)=>{
    const n=k==='soil'?plan.doses:(plan.kinds[k]||0),price=k==='soil'?10:group.prices[i];
    return `<tr><td>${labels[k]}</td><td>${price}</td><td>${n}</td><td>${price*n}</td></tr>`;
  }).join('');
  modal('成本明细',`<p>点数用来比较不同方案的用料，不代表游戏中的金币。加压铱制洒水器的单价已包含机身和喷头。</p>
    <table class="prices"><thead><tr><th>物品</th><th>单价</th><th>数量</th><th>小计</th></tr></thead><tbody>${rows}
    <tr><td>总成本</td><td colspan="3"><b>${plan.fee} 点</b></td></tr></tbody></table>
    <p>${plan.watered} 格作物由洒水器浇水${useSoil(group)?'，另有 '+plan.doses+' 格用了顶级保湿土壤':''}。${plan.occupied} 格耕地放了设备，${plan.dry} 格缺水。</p>`);
};
function openOverview(name,updateURL=true){
  if(single)return;
  const research=name==='research';
  selectTab(name);
  if(updateURL)setHash(name+(research?'':compareSoil?'/soil':'/plain'));
  $('planner').hidden=true;$('overview').hidden=false;$('save').hidden=true;
  document.title=(research?'研究结果':'方案对比')+' · GingerGrid';
  function row(g){
    const c=g.cases[0];
    const span=k=>{
      const vals=g.cases.map(a=>a[k]),lo=Math.min(...vals),hi=Math.max(...vals);
      return lo===hi?lo:lo+' 至 '+hi;
    };
    const current=(g===group);
    const button=`<button data-select="${g.id}" class="${current?'chosen':''}">${current?'当前布局':'查看布局'}${icon('right',14)}</button>`;
    const parts=research?[g.archive?'按浪费次数排列':g.map==='main'?'加压铱制每台 '+g.prices[3]+' 点':g.scope,
      g.pressure?'可用':'不用']:[
      g.pressure?'可用':'不用',g.union?'允许':'禁止',g.opt?'成本最低':'台数最少',...(useSoil(g)?[span('doses')+' 块']:[])];
    const values=[...parts,`<b>${c.crops} 格</b>`,c.count+' 台',span('fee')+' 点',c.overlap+' 次'];
    values.push(span('waste')+' 次',span('pairs')+' 对');
    if(!research)values.push(g.alignment.optimal.toLocaleString('zh-CN')+' 种');
    return `<tr class="${current?'selected':''}">${values.map(v=>`<td>${v}</td>`).join('')}<td>${button}</td></tr>`;
  }
  function table(title,items,hint=''){
    if(!items.length)return '';
    const heads=research?['实验条件','加压喷头']:['加压喷头','范围重叠','优先目标',...(useSoil(items[0])?['实际用土']:[])];
    heads.push('可种作物','洒水器','材料成本','重复覆盖');
    heads.push('浪费','同型号对齐');
    if(!research)heads.push('最优布局');
    return `<section class="table-section"><h3>${title}</h3>${hint?'<p>'+hint+'</p>':''}
      <div class="table-wrap"><table><thead><tr>${heads.map(h=>'<th>'+h+'</th>').join('')}<th aria-label="查看"></th></tr></thead>
      <tbody>${items.map(row).join('')}</tbody></table></div></section>`;
  }
  if(research){
    const sets=groups.filter(g=>!player(g));
    $('overview').innerHTML=`<div class="table-title"><h2>研究结果</h2>
    <div class="paper-links" role="group" aria-label="阅读论文">
      <a data-paper="zh" href="../paper/build/GingerGrid-zh.pdf" type="application/pdf" hreflang="zh" target="_blank" rel="noopener">中文论文 <span>PDF</span>${icon('external',15)}</a>
      <a data-paper="en" href="../paper/build/GingerGrid-en.pdf" type="application/pdf" hreflang="en" target="_blank" rel="noopener">英文论文 <span>PDF</span>${icon('external',15)}</a>
    </div></div>
    <p>下表比较不同价格和摆放条件下的布局。论文介绍了求解方法，并给出了最优性证明。</p>
    ${table('同样用 24 台洒水器，可以怎么摆？',sets.filter(g=>g.archive),'189 种布局都能种 762 格，其中有 3 种的浪费最少。再比较同型号的对齐数，只有一种达到 47 对。')}
    ${table('加压喷头的价格会影响选择吗？',sets.filter(g=>g.map==='main'&&!g.archive),'初级、优质、铱制的成本分别为 1、2、4 点。调整加压铱制的单价，再比较最低总成本。')}
    ${table('田边有一格不能放设备，会少种几格？',sets.filter(g=>g.map.startsWith('omit-')),'每次只禁用一个田外位置。允许加压，禁止重叠，不用保湿土壤。')}
    ${table('如果放宽地图限制，最多能种多少格？',sets.filter(g=>g.map.startsWith('bound-')),'第一组增加了可以摆放设备的陆地，第二组又增加了八格桥面。部分位置在游戏中可能无法摆放。')}
    ${table('小地图验证',sets.filter(g=>g.map==='gap'),'在这张 7 × 7 地图上，允许按比例使用设备时最少浪费 32 次，实际摆放整台设备时至少浪费 36 次。')}
    <p>同一格被三台洒水器覆盖，计两次重复覆盖。浪费次数等于总喷水次数减去实际浇到的作物格数。</p>`;
    if(papers)for(const link of $('overview').querySelectorAll('[data-paper]')){
      const key=link.dataset.paper;
      if(!paperURLs.has(key)){
        const pdf=Uint8Array.from(atob(papers[key]),c=>c.charCodeAt(0));
        paperURLs.set(key,URL.createObjectURL(new Blob([pdf],{type:'application/pdf'})));
      }
      link.href=paperURLs.get(key);
    }
  }else{
    const standard=groups.filter(g=>player(g)&&g.map==='main'&&useSoil(g)===compareSoil);
    const caps=compareSoil?['3','5']:['0'];
    $('overview').innerHTML=`<div class="table-title"><h2>方案对比</h2><div class="segments" aria-label="选择灌溉方式" role="group">
      <button data-mode="plain" aria-pressed="${!compareSoil}">只用洒水器</button><button data-mode="soil" aria-pressed="${compareSoil}">可用保湿土壤</button></div></div>
      <p>先看“可种作物”一列，再比较需要多少洒水器和材料。允许重叠时，作物格数相同的方案会优先减少重复覆盖。</p>
      ${caps.map(cap=>table('姜岛主农田'+(compareSoil?' · 最多用 '+cap+' 块土壤':''),
        standard.filter(g=>g.cap===cap).sort((a,b)=>b.pressure-a.pressure||a.union-b.union||a.opt-b.opt))).join('')}
      ${compareSoil?'':
        ['inside-only','extended'].map(m=>table(byId(m).scope,groups.filter(g=>g.map===m))).join('')}
      <p>同一格被三台洒水器覆盖，计两次重复覆盖。材料成本用点数表示。程序只在所选目标和浪费次数都相同时比较对齐数。</p>`;
    $('overview').querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{
      compareSoil=b.dataset.mode==='soil';openOverview('compare');
    });
  }
  $('overview').querySelectorAll('[data-select]').forEach(b=>b.onclick=()=>{
    const dest=byId(b.dataset.select);
    if(player(homeGroup())&&homeGroup().map==='main'&&dest.map!=='main')beforeSpecial=group;
    choose(dest);
    window.scrollTo(0,0);
  });
}
$('guide').onclick=()=>modal('怎么看图',`
  ${single?'':`<h3>先选设备和土壤</h3>
  <p>没有加压喷头时，关闭“使用加压喷头”。如果手里有顶级保湿土壤，打开相应开关，选择最多用 3 块或 5 块。清单会列出实际用量和位置。在干地上施用后，记得浇一次水。</p>
  <p>打开“允许洒水范围重叠”，有时可以多种一格作物。程序先让作物尽可能多，再尽量减少重复覆盖。</p><p>如果想少摆设备，选“台数最少”。如果愿意多摆几台普通设备来节省材料，选“成本最低”。点击“成本明细”查看各项花费。</p>`}
  <h3>找到农舍和田界</h3>
  <p>蓝框标出农舍门前的三格。点击房子图标可放大查看。框内有编号，就表示该位置放了洒水器。想留出过道时，可先看看其他摆法。</p>
  <p>主农田最上面一行只有两格，左格是 (98, 42)。横坐标向右增加，纵坐标向下增加。实线是耕地边界，虚线围出每台洒水器的范围，斜线标出重复覆盖的位置。</p>
  <h3>选择摆法</h3>
  <p>如果有多种布局，点击字母或箭头切换。清单可筛选出位置或型号有变化的物品。标有“备选”的摆法需要多用一台洒水器，没有计入最优布局的数量。</p>
  <p>点地图上方的对齐数，可以查看得分分布。把鼠标移到洒水器上，图中会标出和它对齐的同型号洒水器。</p>
  <h3>记录摆放进度</h3>
  <p>点地图上的编号或清单就能打勾，再点一次可取消。每份布局分别保存进度。更换文件位置或浏览器可能丢失进度，可以导出坐标表备份。</p>`);
$('details').onclick=()=>{
  const c=plan;
  modal('布局统计',`<h3>哪些地块能种作物</h3><p>共 ${c.field} 格耕地。洒水器浇到 ${c.watered} 格作物，另有 ${c.doses} 格使用保湿土壤。设备占了 ${c.occupied} 格，还有 ${c.dry} 格缺水。</p>
    <h3>洒水范围重叠</h3><p>有 ${c.repeated} 格落在多台设备的范围内，合计重叠 ${c.overlap} 次。计算范围包含设备中心和田外的格子。同一格被三台设备覆盖，算两次重叠。</p>
    <h3>浪费的喷水次数</h3><p>所有洒水器共喷水 ${c.waste+c.watered} 次，实际浇到 ${c.watered} 格作物。其余 ${c.waste} 次喷到了田外、设备上或已浇过的地块。</p>${pairSummary(c)}`);
};

function download(blob,suffix){
  const url=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=url;a.download=group.id+'-'+(plan.label||1)+suffix;
  document.body.appendChild(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
function exportMap(){
  const svg=$('map').firstElementChild.cloneNode(true);
  svg.querySelector('#cursor').remove();
  svg.querySelectorAll('.halo,.tick').forEach(n=>n.remove());
  svg.querySelectorAll('[id]').forEach(n=>{if(n.id!=='stripe')n.removeAttribute('id')});
  svg.removeAttribute('style');
  const width=Math.max(1000,mapSize.width),height=mapSize.height+158;
  svg.setAttribute('viewBox',[-38-(width-mapSize.width)/2,-115,width,height].join(' '));
  svg.setAttribute('width',width*2);svg.setAttribute('height',height*2);
  const mid=mapSize.width/2-38;
  const meta=`${group.map==='door-clear'?'姜岛主农田 · 备选布局':group.scope}　${group.source?group.title+' · 筛选前':group.archive?'24 台候选布局':group.map==='door-clear'?'不用加压喷头':group.title}${useSoil(group)?' · 最多 '+group.cap+' 块土壤':''}　${plan.label?'布局 '+plan.label:''}`;
  const stats=`可种 ${plan.crops} 格　洒水器 ${plan.count} 台　保湿土壤 ${plan.doses} 块　总成本 ${plan.fee} 点　重叠 ${plan.overlap} 次　浪费 ${plan.waste} 次　对齐 ${plan.pairs} 对（横 ${plan.h} · 纵 ${plan.v}）`;
  const key=Object.keys(labels).filter(k=>plan.kinds[k]).map(k=>labels[k]+' '+plan.kinds[k]+' 台').join('　　 ');
  svg.insertAdjacentHTML('afterbegin',`<rect x="${mid-width/2}" y="-115" width="${width}" height="${height}" fill="white"/>
    <text x="${mid}" y="-79" font-size="24" font-weight="bold" fill="#164a3c">${esc(meta)}</text>
    <text x="${mid}" y="-48" font-size="18">${stats}</text>
    <text x="${mid}" y="${mapSize.height+2}" font-size="17" font-weight="bold">${key}</text>
    <text x="${mid}" y="${mapSize.height+28}" font-size="15">GingerGrid　　虚线表示洒水范围，数字对应清单中的编号。${plan.doses?'橙色格需要施用保湿土壤。':''}</text>`);
  return new Blob([new XMLSerializer().serializeToString(svg)],{type:'image/svg+xml;charset=utf-8'});
}
function exportCSV(){
  const rows=[['编号','物品','横坐标','纵坐标','计入的作物格数','成本（点）','已完成']];
  plan.items.forEach(([x,y,k,w,,fee],i)=>rows.push([idFor(i,plan),labels[k],x,y,w,fee,completed.has(i)?'是':'否']));
  download(new Blob(['\uFEFF'+rows.map(row=>row.join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}),'.csv');
}
function exportPNG(){
  const url=URL.createObjectURL(exportMap()),im=new Image();
  const fail=()=>{URL.revokeObjectURL(url);$('export-hint').textContent='当前浏览器无法生成 PNG。可以改用 SVG 矢量图。'};
  im.onload=()=>{
    try{
      const canvas=document.createElement('canvas');
      const factor=Math.min(1,8192/Math.max(im.width,im.height));
      canvas.width=im.width*factor;canvas.height=im.height*factor;
      canvas.getContext('2d').drawImage(im,0,0,canvas.width,canvas.height);
      URL.revokeObjectURL(url);
      canvas.toBlob(blob=>{if(blob){download(blob,'.png');$('dialog').close()}else fail()},'image/png');
    }catch{fail()}
  };
  im.onerror=fail;im.src=url;
}
$('save').onclick=()=>{
  modal('导出当前布局',`<p>${group.map==='door-clear'?'姜岛主农田 · 备选布局':esc(scopeTitle(group))}${plan.label?' · 布局 '+plan.label:''}</p>
  <div class="downloads">
    <button id="png">${icon('download')} 布局图（PNG）</button>
    <button id="svg">${icon('download')} 矢量图（SVG）</button>
    <button id="csv">${icon('table')} 坐标和勾选进度（CSV）</button></div>
    <p id="export-hint">图片包含完整地图，不受当前缩放比例和清单筛选的影响。</p>`);
  $('csv').onclick=()=>{exportCSV();$('dialog').close()};
  $('svg').onclick=()=>{download(exportMap(),'.svg');$('dialog').close()};
  $('png').onclick=exportPNG;
};
navigate();

