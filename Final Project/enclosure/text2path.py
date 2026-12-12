# Replace every <text> in a boxes.py SVG with filled outline paths, so laser
# software (Ruby, etc.) shows the text exactly where it should be.
import re, sys
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

src, dst = sys.argv[1], sys.argv[2]
font = TTFont("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
gs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
upm = font["head"].unitsPerEm
from fontTools.pens.boundsPen import BoundsPen
bp = BoundsPen(gs); gs[cmap[ord("H")]].draw(bp); cap = bp.bounds[3]

def outline(s, size, x, y, anchor):
    k = size / upm
    width = sum(hmtx[cmap[ord(c)]][0] for c in s) * k
    x0 = x - width / 2 if anchor == "middle" else (x - width if anchor == "end" else x)
    base = y + cap * k            # "hanging": y is the top of the capitals
    pen = SVGPathPen(gs); cur = x0
    for c in s:
        g = cmap[ord(c)]
        gs[g].draw(TransformPen(pen, (k, 0, 0, -k, cur, base)))
        cur += hmtx[g][0] * k
    return pen.getCommands()

svg = open(src).read()
def repl(m):
    tag, txt = m.group(1), m.group(2)
    size = float(re.search(r'font-size="([\d.]+)px"', tag).group(1))
    a = re.search(r'text-anchor="(\w+)"', tag); anchor = a.group(1) if a else "start"
    mx = re.search(r'matrix\(\s*[\d.\-]+\s+[\d.\-]+\s+[\d.\-]+\s+[\d.\-]+\s+([\d.\-]+)\s+([\d.\-]+)\s*\)', tag)
    d = outline(txt, size, float(mx.group(1)), float(mx.group(2)), anchor)
    return f'<path d="{d}" style="fill:rgb(255,0,0);stroke:none"/>'
out, n = re.subn(r'<text([^>]*)>([^<]*)</text>', repl, svg)
open(dst, "w").write(out); print("converted", n, "texts")
