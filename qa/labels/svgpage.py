"""Outlines of a page of quran-ws/quran-svg, the Complex's page files converted to SVG.

The text block of such a page is in the units of the page file: points, with y up. The outer group
only scales it for the screen, so it is left out and every coordinate is read as it is written.
"""
import re

from lxml import etree

NS = "{http://www.w3.org/2000/svg}"
TOKEN = re.compile(r'[A-DF-Za-df-z]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?')
COUNT = dict(m=2, l=2, h=1, v=1, c=6, s=4)

def parse(d):
    """Path data -> list of subpaths [(cmd 'M'|'L'|'C', [points])]."""
    out, cur, at, start, prevc = [], None, (0.0, 0.0), (0.0, 0.0), None
    toks = TOKEN.findall(d); i = 0; cmd = None
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in 'Zz':
                at = start; cur = None; prevc = None
                continue
        k = cmd.lower(); n = COUNT[k]
        v = [float(x) for x in toks[i:i+n]]; i += n
        ox, oy = at if cmd.islower() else (0.0, 0.0)
        if k == 'm':
            at = (ox+v[0], oy+v[1]); start = at; cur = [('M', [at])]; out.append(cur); cmd = 'l' if cmd == 'm' else 'L'; prevc = None
            continue
        if cur is None:
            cur = [('M', [at])]; out.append(cur); start = at
        if k == 'l': at = (ox+v[0], oy+v[1]); cur.append(('L', [at])); prevc = None
        elif k == 'h': at = (ox+v[0] if cmd == 'h' else v[0], at[1]); cur.append(('L', [at])); prevc = None
        elif k == 'v': at = (at[0], oy+v[0] if cmd == 'v' else v[0]); cur.append(('L', [at])); prevc = None
        else:
            if k == 'c': p = [(ox+v[0], oy+v[1]), (ox+v[2], oy+v[3]), (ox+v[4], oy+v[5])]
            else:
                first = (2*at[0]-prevc[0], 2*at[1]-prevc[1]) if prevc else at
                p = [first, (ox+v[0], oy+v[1]), (ox+v[2], oy+v[3])]
            cur.append(('C', p)); prevc = p[1]; at = p[2]
    return [s for s in out if len(s) > 1]

def matrix(t):
    m = (1, 0, 0, 1, 0, 0)
    for name, args in re.findall(r'(\w+)\(([^)]*)\)', t or ''):
        v = [float(x) for x in re.split(r'[ ,]+', args.strip())]
        n = tuple(v) if name == 'matrix' else (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0) if name == 'translate' else (v[0], 0, 0, v[-1], 0, 0)
        a, b, c, d, e, f = n; g, h, i_, j, k, l = m
        m = (a*g+b*i_, a*h+b*j, c*g+d*i_, c*h+d*j, e*g+f*i_+k, e*h+f*j+l)
    return m

def own_matrix(el):
    """Page matrix without the outer scale to viewBox units: result is in points, y down."""
    chain = [el] + list(el.iterancestors())
    m = (1, 0, 0, 1, 0, 0)
    for e in chain:
        if e.getparent() is None or e.getparent().getparent() is None:
            break                                  # the outer viewBox group
        a, b, c, d, x, y = m; g, h, i, j, k, l = matrix(e.get('transform'))
        m = (a*g+b*i, a*h+b*j, c*g+d*i, c*h+d*j, x*g+y*i+k, x*h+y*j+l)
    return m

def apply(sub, m):
    a, b, c, d, e, f = m
    return [(cmd, [(x*a+y*c+e, -(x*b+y*d+f)) for x, y in pts]) for cmd, pts in sub]

def bbox(sub):
    xs = [p[0] for _, pts in sub for p in pts]; ys = [p[1] for _, pts in sub for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))

def union(boxes):
    b = list(boxes)
    return (min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b))


def painted(file):
    """Every outline of a page, `{commands: [points]}`, like `check.painted` for a page file."""
    out = {}
    for path in etree.parse(str(file)).getroot().iter(NS + "path"):
        if path.get("class") == "ayahPolygon" or path.getparent().get("class") == "ayah-mark-ornament":
            continue
        matrix_of_path = own_matrix(path)
        for sub in parse(path.get("d")):
            part = apply(sub, matrix_of_path)
            out.setdefault("".join(command for command, _ in part), []).append(
                [point for _, points in part for point in points])
    return out
