"""Raspberry Jam terminal display: a live status panel that fills the terminal window,
redrawn in place (header at the top, readings on the bottom line).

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

    (blank lines down to the bottom of the window)

VOLUME: 50%                      TEMPO (BPM): 92.0                      FX: none

The disc turns with the music itself (33 1/3 rpm at normal speed): it stops when the
track stops or is held, spins faster with the tempo, and runs backwards when rewinding.
Track name and the live values are orange. The disc is centered and as big as the window allows (up to DISC_MAX lines; drawn smaller here).
If it looks oval in your terminal font, adjust CELL_ASPECT.
"""
import math
import shutil
import sys

RPM = 100 / 3              # a real record: 33 1/3 turns per minute
CELL_ASPECT = 2.1          # a terminal character is about 2.1x taller than it is wide
DISC_MAX = 29              # biggest disc, in lines (it shrinks to fit shorter windows)
DISC_MIN = 9
DISC_GAP = 2               # extra blank lines between the song line and the top of the disc
TOP_LINES = 6              # header + track line + blank lines; the same space is kept below the disc

TITLE = "RASPBERRY JAM"

HIDE_CURSOR, SHOW_CURSOR, CLEAR_LINE = "\x1b[?25l", "\x1b[?25h", "\x1b[K"
ALT_SCREEN_ON, ALT_SCREEN_OFF, CLEAR_SCREEN = "\x1b[?1049h", "\x1b[?1049l", "\x1b[2J"
# Highlight color for the live values: plain yellow first (every terminal has it), then
# 256-color orange on top for terminals that support it.
ORANGE, RESET = "\x1b[33m\x1b[38;5;208m", "\x1b[0m"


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


def left_right(label_l, value_l, label_r, value_r, width):
    """One line with label_l+value_l at the left edge and label_r+value_r at the right edge.

    Returns (text, spans): spans are the (start, end) columns of the values to color.
    Only the left value (the song that's playing) is colored; add the right one's span
    (width - len(value_r), width) to color the next song too."""
    room = width - 2 - len(label_l) - len(label_r)   # at least 2 spaces between the halves
    if len(value_l) + len(value_r) > room:           # too long: shorten the values evenly
        half = room // 2
        if len(value_l) > half and len(value_r) > half:
            value_l, value_r = value_l[: half - 1] + "…", value_r[: room - half - 1] + "…"
        elif len(value_l) > half:
            value_l = value_l[: room - len(value_r) - 1] + "…"
        else:
            value_r = value_r[: room - len(value_l) - 1] + "…"
    left, right = label_l + value_l, label_r + value_r
    text = left + " " * (width - len(left) - len(right)) + right
    return text, [(len(label_l), len(left))]


def spread(items, width):
    """(label, value) items spaced evenly across the line: first at the left edge, last at
    the right edge. The middle items sit at fixed spots, so a changing value doesn't shift
    its neighbours. Returns (text, spans) like left_right()."""
    n = len(items)
    line = [" "] * width
    spans = []
    for i, (label, value) in enumerate(items):
        text = label + value
        if i == 0:
            start = 0
        elif i == n - 1:
            start = width - len(text)
        else:
            start = round(width * i / (n - 1) - len(text) / 2)
        for j, ch in enumerate(text):
            if 0 <= start + j < width:
                line[start + j] = ch
        spans.append((start + len(label), start + len(text)))
    return "".join(line), spans


def colorize(text, spans):
    """Wrap each (start, end) column span of text in the highlight color."""
    out, pos = "", 0
    for a, b in sorted(spans):
        a, b = max(a, pos), min(b, len(text))
        if a >= b:
            continue
        out += text[pos:a] + ORANGE + text[a:b] + RESET
        pos = b
    return out + text[pos:]


class Panel:
    """Draws on the terminal's alternate screen (like htop or vim): it never scrolls or
    touches your scrollback, and when the deck quits the terminal goes back to exactly
    what was there before."""

    def __init__(self):
        self._size = None
        sys.stdout.write(ALT_SCREEN_ON + HIDE_CURSOR + CLEAR_SCREEN)
        sys.stdout.flush()

    def draw(self, current, next_up, seconds, vol, bpm_text, fx):
        """Redraw the whole window: header at the top, disc in the middle, readings at the bottom."""
        # Screen y points down, so a growing angle turns the stripe clockwise.
        angle = seconds * RPM / 60 * 2 * math.pi
        width, height = shutil.get_terminal_size((100, 24))
        h = max(DISC_MIN, min(DISC_MAX, height - 2 * TOP_LINES - DISC_GAP))
        h -= 1 - h % 2                         # odd, so the spindle sits on the middle line
        bar = "#" * width                      # header bars fill the full window width

        # Each line is (text, spans to color orange).
        lines = [(bar, []), (TITLE.center(width), []), (bar, []), ("", []),
                 left_right("SPINNING: ", current, "NEXT UP: ", next_up, width), ("", [])]
        top = max(len(lines), (height - h) // 2) + DISC_GAP   # disc centered, then nudged down
        lines += [("", [])] * (top - len(lines))
        lines += [(row.center(width), []) for row in disc(angle, h)]
        lines += [("", [])] * (height - len(lines) - 1)   # push the readings to the bottom line
        lines.append(spread([("VOLUME: ", f"{vol:.0%}"), ("TEMPO (BPM): ", bpm_text),
                             ("FX: ", fx or "none")], width))

        out = []
        if (width, height) != self._size:       # window resized: wipe leftovers from the old layout
            out.append(CLEAR_SCREEN)
            self._size = (width, height)
        for i, (text, spans) in enumerate(lines[:height]):
            text = text[:width].rstrip()
            # Each line is placed at its own row (no newlines), so nothing can ever scroll.
            out.append(f"\x1b[{i + 1};1H" + colorize(text, spans))
            if len(text) < width:
                out.append(CLEAR_LINE)           # (a full-width line has nothing left to clear)
        sys.stdout.write("".join(out))
        sys.stdout.flush()

    def close(self):
        sys.stdout.write(SHOW_CURSOR + ALT_SCREEN_OFF)
        sys.stdout.flush()
