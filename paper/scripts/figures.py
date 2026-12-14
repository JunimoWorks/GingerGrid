"""Regenerate the vector figures. Optional: pip install reportlab.
Run with --font-dir pointing at the folder with LiberationSans-{Regular,Bold}.ttf.
All printed information also has a textual interpretation in both manuscripts.
"""
import argparse
from pathlib import Path
from collections import Counter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from audit import MAPS, PLANS, PAPER, BASE,map_layers,load
from marked_tiles import draw as draw_marked_tiles
from check import shape
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--font-dir',type=Path,default=Path('/usr/share/fonts/truetype/liberation'))
args=ap.parse_args()
for key,weight in [('F','Regular'),('B','Bold')]:
    pdfmetrics.registerFont(TTFont(key,str(args.font_dir/('LiberationSans-'+weight+'.ttf')),asciiReadable=False))
out=PAPER/'figures'
out.mkdir(exist_ok=True)
T,P=map_layers(load(MAPS/'main.json'))
plan=load(PLANS/'main-pressure.json')
alt=load(PLANS/'main-yield.json')
h0,h1=load(BASE/'marks4.json')
r=load(BASE/'audit.json')
W=250
ink='#152f43'; muted='#436177'; water='#cae7e1'; sea='#006f6b'; sun='#ac4209'; sand='#f6e6bd'
grey='#dfe6e9'; bright='#fffefe'; blue='#1b5186'
def start(name,height,w=W):
    global C,H
    H=height
    C=canvas.Canvas(str(out/(name+'.pdf')),pagesize=(w,H),invariant=1,pageCompression=1,initialFontName='F')
    C.setAuthor(''); C.setTitle(name)
def text(x,y,label,s=8,col=ink,b=False):
    C.setFont('B' if b else 'F',s);C.setFillColor(HexColor(col));C.drawCentredString(x,H-y-s*.34,str(label))
def rect(x,y,w,h,fc,ec=None,lw=.4):
    C.setLineWidth(lw)
    if fc:C.setFillColor(HexColor(fc))
    if ec:C.setStrokeColor(HexColor(ec))
    C.rect(x,H-y-h,w,h,fill=int(bool(fc)),stroke=int(bool(ec)))
def line(x,y,x1,y1,col=ink,lw=.4):
    C.setStrokeColor(HexColor(col)); C.setLineWidth(lw); C.line(x,H-y,x1,H-y1)
def dot(x,y,d,c):
    C.setFillColor(HexColor(c));C.circle(x,H-y,d/2,fill=1,stroke=0)
def mark(x,y,c,s):
    if c==48:rect(x-s/2,y-s/2,s,s,ink)
    elif c==24:dot(x,y,s*1.12,sun)
    elif c==8:
        C.saveState();C.translate(x,H-y);C.rotate(45);rect(-s/2,H-s/2,s,s,blue);C.restoreState()
def mapfig(name,doc,sign=False):
    start(name,181)
    s=4.43; xx=lambda x:16+(x-53)*s; yy=lambda y:14+(y-39)*s
    cells=Counter(q for a in doc['placements'] for q in shape((a['x'],a['y']),a['kind']))
    for x,y in P:
        rect(xx(x)-s/2,yy(y)-s/2,s,s,water if (x,y) in T else sand)
    for x in range(55,104,5):
        text(xx(x),5,x,8)
        line(xx(x),10,xx(x),yy(75),muted,.16)
    for y in range(40,76,5):
        text(6,yy(y),y)
        line(12,yy(y),xx(103),yy(y),muted,.16)
    for x,y in T:
        for i,j in [(1,0),(-1,0),(0,1),(0,-1)]:
            if (x+i,y+j) not in T:
                x0=xx(x+i/2);y0=yy(y+j/2)
                line(x0-s*j/2,y0-s*i/2,x0+s*j/2,y0+s*i/2,sea,.78)
    if sign:
        for x,y,v in h0:
            if x>60:
                dot(xx(x),yy(y),5.4,blue)
        rect(xx(58),yy(62),s*4,s*5,None,ink,.65)
        for x,y,v in h0:
            if x<=60: dot(xx(x),yy(y),3.5,blue if v==1 else sun)
        # Annotated magnification in a clear corner.
        rect(14,12,59,60,bright,muted)
        for i in range(4):
            x=58+i; y=63+i
            text(31+11*i,18,x,7.3);text(20,29+11*i,y,7.3)
            for j in range(4):
                pt=(58+i,63+j)
                rect(25.5+11*i,23.5+11*j,11,11,water if pt in T else grey,bright,.45)
        for x,y,v in h0:
            if x<=60:
                u=31+11*(x-58);t=29+11*(y-63)
                dot(u,t,10.2,blue if v>0 else sun)
                line(u-3,t,u+3,t,bright,1.25)
                if v>0:line(u,t-3,u,t+3,bright,1.25)
        line(40,72,xx(60),yy(62),muted,.55)
    else:
        for (x,y),v in cells.items():
            if v>1:
                rect(xx(x)-s/2,yy(y)-s/2,s,s,'#efb08f' if v==2 else '#c8502c')
                line(xx(x)-1.9,yy(y)+1.9,xx(x)+1.9,yy(y)-1.9,sun,.48)
        for a in doc['placements']:
            x,y=a['x'],a['y'];n=len(shape((x,y),a['kind']));w=n**.5
            if n==5:
                for u,v in shape((x,y),'basic'):
                    for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
                        if (u+dx,v+dy) in shape((x,y),'basic'):continue
                        X,Y=xx(u+dx/2),yy(v+dy/2)
                        line(X-s*dy/2,Y-s*dx/2,X+s*dy/2,Y+s*dx/2,muted,.55)
                line(xx(x)-2,yy(y),xx(x)+2,yy(y),ink,1.5)
                line(xx(x),yy(y)-2,xx(x),yy(y)+2,ink,1.5)
            else:
                rect(xx(x-w/2),yy(y-w/2),w*s,w*s,None,muted,.55)
                mark(xx(x),yy(y),n-1,s*1.19)
        if 'soil' in doc:
            for x,y in doc['soil']:
                rect(xx(x)-s/2,yy(y)-s/2,s,s,'#ffbf29',ink,.38)
            # The inset shows the three soil points without covering any targets.
            rect(14,12,59,60,bright,muted)
            for i in range(4):
                text(31+11*i,18,58+i,7.3);text(20,29+11*i,63+i,7.3)
                for j in range(4):
                    pt=(58+i,63+j)
                    dose=list(pt) in doc['soil']
                    rect(25.5+11*i,23.5+11*j,11,11,'#ffbf29' if dose else water if pt in T else grey,bright,.45)
                    if dose:text(31+11*i,29+11*j,'S',8,ink,True)
            line(40,72,xx(60),yy(63),muted,.55)
    C.save()
mapfig('layout',plan)
mapfig('marks',plan,True)
mapfig('union',alt)
mapfig('soil',load(PLANS/'main-pressure-cost-soil3.json'))
start('profiles',114)
for i,variant in enumerate(r['4']['variants']):
    Y=6+38*i
    text(8,Y+13,'ABC'[i],9,ink,True)
    text(241,Y+13,[47,44,46][i],8,sea if i==0 else muted,True)
    for x,y,cap in variant:
        l=7 if cap==48 else 5
        X=123+5.9*(x-85)
        rect(X-5.9*l/2+.3,Y+(7-l)*2.2,5.9*l-.6,l*3.2,water if l==7 else '#fbe7d9',sea if l==7 else sun,.55)
        mark(X,Y+(7-l)*2.2+5.6,cap,5)
        text(X,Y+(7-l)*2.2+12.4,x,7.8,ink,True)
    line(20,Y+25,248,Y+25,muted,.55)
C.save()
start('histogram',101)
values=r['4']['histogram']
for i,(c,n) in enumerate(values.items()):
    X=12+i*22.5
    high=n*1.13
    rect(X-7,82-high,14,high,sea if i==0 else '#7094ac')
    text(X,76-high,n,8,ink,True)
    text(X,91,c,7.7,sea if i==0 else ink,i==0)
line(1,82,248,82,ink,.55)
C.save()
start('shapes',74)
for i,cap in enumerate([4,8,24,48]):
    x=[23,77,139,214][i]; s=7.25
    f=shape((0,0),['basic','quality','iridium','pressure_iridium'][i])
    for u,v in f:
        rect(x+s*(u-.5),29+s*(v-.5),s,s,water if u or v else ink,bright,.46)
    text(x,65,['B   4','Q   8','I   24','P   48'][i],9,ink,True)
C.save()
# Exact fractional counterexample. Numerals show units of one third.
m=load(MAPS/'tests'/'gap.json')
gap=load(PLANS/'gap.json')
lp=load(BASE/'gap-fraction.json')['columns_xy_capacity_numerator']
start('gap',132)
for i,origin in enumerate((21,150)):
    units=lp if i else [(v['x'],v['y'],next(k for k,s0 in {24:'iridium',8:'quality',4:'basic'}.items() if v['kind']==s0),3) for v in gap['placements']]
    for j in range(7):
        text(origin+13*j,5,j,7.6)
        text(origin-12,18+13*j,j,7.6)
        for col,ch in enumerate(m['rows'][j]):
            x=origin+13*col
            y=18+13*j
            rect(x-6.5,y-6.5,13,13,{'*':water,'+':water,'.':sand,'#':grey}[ch],bright,.55)
            if ch=='+':
                line(x-3,y,x+3,y,sea,1.0)
                line(x,y-3,x,y+3,sea,1.0)
    for x,y,c,num in units:
        X=origin+13*x;Y=18+13*y
        if c==24:dot(X,Y,11.7,sun)
        elif c==8:rect(X-5.6,Y-5.6,11.2,11.2,blue)
        else:
            C.saveState();C.translate(X,H-Y);C.rotate(45);rect(-4.5,H-4.5,9,9,ink);C.restoreState()
        text(X,Y,num,8,bright,True)
    text(origin+39,119,['(a)   IP     L = 36','(b)   LP     L = 32'][i],9,ink,True)
C.save()

draw_marked_tiles(args.font_dir)
