# raw boxes.py SVG -> laser file for the Maker Lab Trotec profile
# ("Maker LAB Cardboard 3mm (new)": RED = Cut, BLACK = Score)
import re, subprocess, sys
raw, out = sys.argv[1], sys.argv[2]
s = open(raw).read()
# move the title 7 mm down so the over-the-top lid doesn't cover it
s = re.sub(r'([\d.]+) ([\d.]+) \)">THE ERA PHONOGRAPH',
           lambda m: f'{m.group(1)} {float(m.group(2)) + 7:.3f} )">THE ERA PHONOGRAPH', s)
open(out + ".tmp", "w").write(s)
subprocess.run(["python3", "/home/claude/gen/text2path.py", out + ".tmp", out], check=True)
s = open(out).read()
s = s.replace('fill:rgb(255,0,0);stroke:none', 'fill:none;stroke:rgb(0,0,0);stroke-width:0.1')  # text outlines -> score
s = s.replace('stroke="rgb(0,255,0)"', 'stroke="ETCH"')          # tick marks
s = s.replace('stroke="rgb(0,0,255)"', 'stroke="rgb(255,0,0)"')   # cuts -> red
s = s.replace('stroke="rgb(0,0,0)"', 'stroke="rgb(255,0,0)"')
s = s.replace('stroke="ETCH"', 'stroke="rgb(0,0,0)"')
open(out, "w").write(s)
import os; os.remove(out + ".tmp")
