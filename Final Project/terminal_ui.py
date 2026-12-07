"""Raspberry Jam terminal display: a live status panel redrawn in place,
centered in the terminal window.

#######################################################################
                            RASPBERRY JAM
#######################################################################

SPINNING: Girl Like Me - PinkPantheress      NEXT UP: Memories - David Guetta ft. Kid Cudi

                      #########
                   ##           ##
                 ##   --     --   ##
                #   -    ...    -   #
               ##  -  .........  -  ##
               ##  -  ...ooo...  -  ##
               ##  -  ....%%%..  -  ##
                #   -    %%%    -   #
                 ##   --  ***--   ##
                   ##     ****  ##
                      #########

         VOL: 50%  BPM: 92.0  PLATTER: +1.00  FX: none

The disc turns with the music itself (33 1/3 rpm at normal speed): it stops when the
track stops or is held, spins faster with the tempo, and runs backwards when rewinding.
The disc is as big as the window allows (up to DISC_MAX lines; drawn smaller here).
If it looks oval in your terminal font, adjust CELL_ASPECT.
"""
import math
import shutil
import sys

RPM = 100 / 3              # a real record: 33 1/3 turns per minute
CELL_ASPECT = 2.1          # a terminal character is about 2.1x taller than it is wide
DISC_MAX = 25              # biggest disc, in lines (it shrinks to fit shorter windows)
DISC_MIN = 9
OTHER_LINES = 9            # header, track line, readings, and blank lines around the disc

TITLE = "RASPBERRY JAM"

HIDE_CURSOR, SHOW_CURSOR, CLEAR_LINE = "\x1b[?25l", "\x1b[?25h", "\x1b[K"


def disc(angle, h):
    """ASCII record, h lines tall, with a stripe that marks how far it has turned."""
    ry = h / 2 - 0.1           # radius in lines (just under half, so the top/bottom rows show the rim)
    rx = ry * CELL_ASPECT      # same radius in characters: wider, so it looks round on screen
    w = 2 * int(rx) + 3
    cx, cy = w // 2, h // 2
    rim = 1 - 1.2 / h          # rim about one line thick at any size
    rows = []
    for y in range(h):
        row = ""
        for x in range(w):
            dx, dy = (x - cx) / rx, (y - cy) / ry
            r = math.hypot(dx, dy)
            # how far this cell is (in radians) from the stripe's direction
            off = abs((math.atan2(dy, dx) - angle + math.pi) % (2 * math.pi) - math.pi)
            if r > 1.0:
                ch = " "
            elif r > rim:
                ch = "#"                       # outer edge
            elif r < 0.08:
                ch = "o"                       # spindle hole
            elif r < 0.33:
                ch = "%" if off < 0.35 else "." # center label, with a mark on it
            elif off < 0.06 / r:
                ch = "*"                       # stripe across the grooves (same width all the way out)
            elif any(abs(r - g) < 0.025 for g in (0.45, 0.6, 0.75)):
                ch = "-"                       # grooves
            else:
                ch = " "
            row += ch
        rows.append(row)
    return rows


def left_right(left, right, width):
    """One line with `left` at the left edge and `right` at the right edge."""
    room = width - 3                       # at least 2 spaces between them
    if len(left) + len(right) > room:      # too long: shorten both evenly
        half = room // 2
        if len(left) > half and len(right) > half:
            left, right = left[: half - 1] + "…", right[: room - half - 1] + "…"
        elif len(left) > half:
            left = left[: room - len(right) - 1] + "…"
        else:
            right = right[: room - len(left) - 1] + "…"
    return left + " " * (width - 1 - len(left) - len(right)) + right


class Panel:
    def __init__(self):
        self._lines_drawn = 0
        sys.stdout.write(HIDE_CURSOR)

    def draw(self, current, next_up, seconds, vol, bpm_text, platter, fx):
        # Screen y points down, so a growing angle turns the stripe clockwise.
        angle = seconds * RPM / 60 * 2 * math.pi
        width, height = shutil.get_terminal_size((100, 24))
        h = max(DISC_MIN, min(DISC_MAX, height - OTHER_LINES))
        h -= 1 - h % 2                         # odd, so the spindle sits on the middle line
        bar = "#" * (width - 1)   # header bars span the whole window (minus 1 so they don't wrap)
        lines = [bar, TITLE, bar, "",
                 left_right(f"SPINNING: {current}", f"NEXT UP: {next_up}", width), ""]
        lines += disc(angle, h)
        lines += ["", f"VOL: {vol:.0%}  BPM: {bpm_text}  PLATTER: {platter:+.2f}  FX: {fx or 'none'}"]

        out = []
        if self._lines_drawn:
            out.append(f"\x1b[{self._lines_drawn - 1}F")   # back to the panel's first line
        else:
            out.append("\n")
        for i, line in enumerate(lines):
            if len(line) >= width:            # a wrapped line would break the redraw
                line = line[: width - 2] + "…"
            line = line.center(width - 1).rstrip()   # every disc row is the same width, so it stays round
            out.append(line + CLEAR_LINE + ("\n" if i < len(lines) - 1 else ""))
        sys.stdout.write("".join(out))
        sys.stdout.flush()
        self._lines_drawn = len(lines)

    def close(self):
        sys.stdout.write("\n" + SHOW_CURSOR)
        sys.stdout.flush()
