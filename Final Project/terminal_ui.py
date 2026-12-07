"""Raspberry Jam terminal display: a live status panel redrawn in place.

    SPINNING: Girl Like Me - PinkPantheress / NEXT UP: Memories - David Guetta ft. Kid Cudi

            #########
        ##     ---     ##
      #   --         --  *#
     #   -   ......% ******#
    ##  -   ...ooo%%%   -  ##
     #   -   .......   -   #
      #   --         --   #
        ##     ---     ##
            #########

    VOL: 50%  BPM: 92.0  PLATTER: +1.00  FX: none

The disc turns with the music itself (33 1/3 rpm at normal speed): it stops when the
track stops or is held, spins faster with the tempo, and runs backwards when rewinding.
"""
import math
import shutil
import sys

RPM = 100 / 3              # a real record: 33 1/3 turns per minute
W, H = 25, 9               # disc size in characters (terminal cells are tall, so W ~ 2.7 x H)
RX, RY = 12, 4.4

HIDE_CURSOR, SHOW_CURSOR, CLEAR_LINE = "\x1b[?25l", "\x1b[?25h", "\x1b[K"


def disc(angle):
    """ASCII record with a stripe that marks how far it has turned."""
    cx, cy = W // 2, H // 2
    rows = []
    for y in range(H):
        row = ""
        for x in range(W):
            dx, dy = (x - cx) / RX, (y - cy) / RY
            r = math.hypot(dx, dy)
            # how far this cell is (in radians) from the stripe's direction
            off = abs((math.atan2(dy, dx) - angle + math.pi) % (2 * math.pi) - math.pi)
            if r > 1.0:
                ch = " "
            elif r > 0.88:
                ch = "#"                       # outer edge
            elif r < 0.12:
                ch = "o"                       # spindle hole
            elif r < 0.4:
                ch = "%" if off < 0.6 else "." # center label, with a mark on it
            elif off < 0.25:
                ch = "*"                       # stripe across the grooves
            elif 0.6 < r < 0.7:
                ch = "-"                       # a groove
            else:
                ch = " "
            row += ch
        rows.append(row.rstrip())
    return rows


class Panel:
    def __init__(self):
        self._lines_drawn = 0
        sys.stdout.write(HIDE_CURSOR)

    def draw(self, current, next_up, seconds, vol, bpm_text, platter, fx):
        # Screen y points down, so a growing angle turns the stripe clockwise.
        angle = seconds * RPM / 60 * 2 * math.pi
        lines = [f"SPINNING: {current} / NEXT UP: {next_up}", ""]
        lines += ["    " + row for row in disc(angle)]
        lines += ["", f"VOL: {vol:.0%}  BPM: {bpm_text}  PLATTER: {platter:+.2f}  FX: {fx or 'none'}"]

        width = shutil.get_terminal_size((100, 24)).columns
        out = []
        if self._lines_drawn:
            out.append(f"\x1b[{self._lines_drawn - 1}F")   # back to the panel's first line
        else:
            out.append("\n")
        for i, line in enumerate(lines):
            if len(line) >= width:            # a wrapped line would break the redraw
                line = line[: width - 2] + "…"
            out.append(line + CLEAR_LINE + ("\n" if i < len(lines) - 1 else ""))
        sys.stdout.write("".join(out))
        sys.stdout.flush()
        self._lines_drawn = len(lines)

    def close(self):
        sys.stdout.write("\n" + SHOW_CURSOR)
        sys.stdout.flush()
