# Era Phonograph enclosure: a slim radio-style box (ABox) with a front panel
# that has a speaker grille, screen window, slider slot, knob hole and
# engraved text. Run with boxes.py on the path:
#   PYTHONPATH=boxespy python3 gen/era_radio.py out.svg [thickness]
import math, sys
from boxes import Color
from boxes.generators.abox import ABox

W, H, D = 200, 140, 80          # outside width, height, depth (mm)

class EraRadio(ABox):
    def front(self):
        # speaker grille: hex grid of small holes inside a circle
        cx, cy, R, r, pitch = 52, 62, 38, 2.4, 7.0
        rows = int(R * 2 / (pitch * 0.866)) + 2
        for j in range(-rows, rows + 1):
            y = cy + j * pitch * 0.866
            off = (pitch / 2) if j % 2 else 0
            for i in range(-12, 13):
                x = cx + i * pitch + off
                if math.hypot(x - cx, y - cy) <= R - r:
                    self.hole(x, y, r)
        # screen window for the Mini PiTFT (active area ~25 x 15 mm)
        self.rectangularHole(148, 90, 28, 17, r=1.5)
        # tuning band: slot for the NeoSlider knob
        self.rectangularHole(148, 52, 64, 6, r=3)
        # volume / pause knob (rotary encoder shaft)
        self.hole(148, 22, d=7.5)
        # engraved text and tuning marks
        self.text("THE ERA PHONOGRAPH", W / 2 - self.thickness, H - 2 * self.thickness - 12,
                  align="center", fontsize=9, color=Color.ETCHING)
        self.text("1905", 118, 60, align="center", fontsize=4.5, color=Color.ETCHING)
        self.text("2026", 178, 60, align="center", fontsize=4.5, color=Color.ETCHING)
        self.text("VOLUME  /  PRESS TO PAUSE", 148, 9, align="center", fontsize=3.5, color=Color.ETCHING)
        with self.saved_context():
            self.set_source_color(Color.ETCHING)
            for k in range(9):
                x = 118 + k * 60 / 8
                self.moveTo(x, 44, 90)
                self.edge(3 if k % 2 else 4.5)
                self.moveTo(0, 0, 180)
                self.edge(3 if k % 2 else 4.5)
                self.moveTo(0, 0, 90)
                self.moveTo(-x, -44, 0)
            self.ctx.stroke()

    def back(self):
        # two cable openings at the bottom: USB-C power, and a spare one
        self.rectangularHole(35, 16, 36, 16, r=4)
        self.rectangularHole(W - 2 * self.thickness - 35, 16, 36, 16, r=4)
        # vent slots near the top so the Pi 5 doesn't overheat (also looks like an old radio back)
        for k in range(7):
            self.rectangularHole(46 + k * 16, H - 2 * self.thickness - 30, 5, 34, r=2.5)

    def side(self):
        # small hole in the middle of each side, for a cable or a strap
        self.hole(self.y / 2, 20, d=10)

    def render(self):
        x, y, h = self.x, self.y, self.h
        b = self.edges.get(self.bottom_edge, self.edges["F"])
        if self.outside:
            self.x = x = self.adjustSize(x, "F", "F")
            self.y = y = self.adjustSize(y)
            self.h = h = self.adjustSize(h, b, "e")
        with self.saved_context():
            self.rectangularWall(x, h, [b, "F", "e", "F"], ignore_widths=[1, 6],
                                 callback=[self.front], move="up", label="front")
            self.rectangularWall(x, h, [b, "F", "e", "F"], ignore_widths=[1, 6],
                                 callback=[self.back], move="up", label="back")
            self.rectangularWall(x, y, "ffff", move="up", label="bottom")
            self.lid(x, y)
        self.rectangularWall(x, h, [b, "F", "e", "F"], ignore_widths=[1, 6], move="right only")
        self.rectangularWall(y, h, [b, "f", "e", "f"], ignore_widths=[1, 6],
                             callback=[self.side], move="up", label="left")
        self.rectangularWall(y, h, [b, "f", "e", "f"], ignore_widths=[1, 6],
                             callback=[self.side], move="up", label="right")

if __name__ == "__main__":
    out = sys.argv[1]
    t = sys.argv[2] if len(sys.argv) > 2 else "4"
    b = EraRadio()
    b.parseArgs(["--x", str(W), "--y", str(D), "--h", str(H), "--outside", "1",
                 "--thickness", t, "--burn", "0.2", "--labels", "0", "--reference", "0",
                 "--FingerJoint_finger", "3", "--FingerJoint_space", "3",
                 "--Lid_style", "overthetop", "--Lid_handle", "none", "--output", out])
    b.open(); b.render(); data = b.close()
    with open(out, 'wb') as f:
        f.write(data.getvalue() if hasattr(data, 'getvalue') else data)
