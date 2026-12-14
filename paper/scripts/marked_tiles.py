#!/usr/bin/env python3
"""Draw the 14 disjoint neighborhoods from the article's own tables."""
from pathlib import Path
import argparse
import re

PAPER = Path(__file__).resolve().parents[1]


def rows(name):
    raw = (PAPER/'tables'/f'{name}.tex').read_text(encoding='utf8')
    body = raw.split(r'\midrule', 1)[1].split(r'\bottomrule')[0]
    for line in body.strip().splitlines():
        yield tuple(col.strip() for col in line.rstrip('\\').split('&'))


def numbers(spec):
    for part in spec.split(','):
        if not part.strip() or r'\varnothing' in part:
            continue
        ends = list(map(int, part.strip().split('--')))
        yield from range(ends[0], ends[-1]+1)


def terrain():
    field, sites = set(), set()
    for yy, a, b in rows('map'):
        for y in numbers(yy):
            field.update((x, y) for x in numbers(a))
            sites.update((x, y) for x in numbers(b))
    return field, sites


def marks():
    data = (PAPER/'tables'/'targets.tex').read_text(encoding='utf8')
    return [(int(x), int(y)) for x,y in re.findall(r'\((\d+),(\d+)\)', data)]


def draw(font):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    pdfmetrics.registerFont(TTFont('L', str(font/'LiberationSans-Regular.ttf'), asciiReadable=False))
    c = Canvas(str(PAPER/'figures'/'separation.pdf'), pagesize=(250,184), invariant=True,
               initialFontName='L')
    c.setTitle('Fourteen disjoint neighborhoods')
    c.setAuthor('')
    T,P = terrain()
    dark, edge, dot = '#183d4d','#08645f','#bc4a13'
    def square(x,y,size,fill,outline=None,lw=.35):
        c.setLineWidth(lw)
        if fill:
            c.setFillColor(HexColor(fill))
        if outline:
            c.setStrokeColor(HexColor(outline))
        c.rect(x-size/2,184-y-size/2,size,size,stroke=int(bool(outline)),fill=int(bool(fill)))
    def label(x,y,s,size=7):
        c.setFillColor(HexColor(dark))
        c.setFont('L',size)
        c.drawCentredString(x,184-y-size*.34,str(s))
    def point(x,y,r):
        c.setFillColor(HexColor(dot))
        c.setStrokeColor(HexColor('#ffffff'))
        c.setLineWidth(.48)
        c.circle(x,184-y,r,fill=1,stroke=1)
    def color(p):
        return '#cce5de' if p in T else '#f4deb0' if p in P else '#d9dfe2'
    u=4.47
    X=lambda x: 17+(x-53)*u
    Y=lambda y: 14+(y-39)*u
    for x,y in sorted(P):
        square(X(x),Y(y),u,color((x,y)),'#ffffff',.16)
    for x in range(55,104,5):
        label(X(x),5,x)
    for y in range(40,76,5):
        label(6,Y(y),y)
    for x,y in marks():
        square(X(x),Y(y),7*u-.6,None,edge,.77)
        point(X(x),Y(y),2.55)
    # The four unavailable cells in the inset are outside P, not exterior sites.
    v=6.95
    for i in range(7):
        a=70+i
        if i in (0,3,6):
            label(29+i*v,16,a,7)
            label(19,24+i*v,43+i,7)
        for j in range(7):
            square(29+i*v,24+j*v,v,color((a,43+j)),'#ffffff',.52)
    square(29+3*v,24+3*v,v*7,None,edge,.8)
    point(29+3*v,24+3*v,3.25)
    c.setStrokeColor(HexColor(edge))
    c.setLineWidth(.65)
    c.setDash([1.4,1.4])
    c.line(74,184-21, X(69.5),184-Y(42.5))
    c.line(74,184-69, X(69.5),184-Y(49.5))
    c.save()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--font-dir',type=Path,default=Path('/usr/share/fonts/truetype/liberation'))
    draw(ap.parse_args().font_dir)
