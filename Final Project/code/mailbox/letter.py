"""Turn a camera photo of a handwritten card into a clean black-and-white print.

    python -m mailbox.letter photo.jpg out.png     try the settings on one photo
"""
from __future__ import annotations

import argparse

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from . import config


def _otsu(a: np.ndarray) -> float:
    """Threshold that best splits the pixel values into a dark and a bright group."""
    hist = np.bincount(a.astype(np.uint8).ravel(), minlength=256).astype(float)
    total, levels = hist.sum(), np.arange(256)
    w0 = np.cumsum(hist)
    w1 = total - w0
    sum0 = np.cumsum(hist * levels)
    with np.errstate(divide="ignore", invalid="ignore"):
        m0 = sum0 / w0
        m1 = (sum0[-1] - sum0) / w1
        between = np.nan_to_num(w0 * w1 * (m0 - m1) ** 2)
    return float(np.argmax(between))


def _longest_run(flags: np.ndarray) -> tuple[int, int]:
    best, start = None, None
    for i, on in enumerate(list(flags) + [False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            if best is None or i - start > best[1] - best[0]:
                best = (start, i)
            start = None
    return best or (0, len(flags))


def find_card(gray: Image.Image) -> tuple[int, int, int, int]:
    """Bounding box of the card: the big bright region against the darker box."""
    scale = max(1, max(gray.size) // 200)
    a = np.asarray(gray.resize((gray.width // scale, gray.height // scale)), float)
    bright = a > _otsu(a)
    cols, rows = bright.sum(axis=0), bright.sum(axis=1)
    x0, x1 = _longest_run(cols > cols.max() / 2)
    y0, y1 = _longest_run(rows > rows.max() / 2)
    covered = (x1 - x0) * (y1 - y0) / a.size
    if not 0.15 < covered < 0.97:  # no clear card, or it already fills the frame
        return (0, 0, *gray.size)
    inset_x, inset_y = (x1 - x0) * 0.02, (y1 - y0) * 0.02  # keep the card's edge out
    return (int((x0 + inset_x) * scale), int((y0 + inset_y) * scale),
            int((x1 - inset_x) * scale), int((y1 - inset_y) * scale))


def to_gray(photo: Image.Image) -> Image.Image:
    """Grey version in which coloured ink is dark too.

    Plain brightness makes red or yellow marker pale. The darkest colour
    channel makes any ink dark but turns light colours black, so use the
    average of the two.
    """
    rgb = np.asarray(photo.convert("RGB"), float)
    luma = rgb @ np.array([0.299, 0.587, 0.114])
    return Image.fromarray(((luma + rgb.min(axis=2)) / 2).astype(np.uint8))


def _small(gray: Image.Image):
    """A copy about 300 px across, and the factor it was shrunk by."""
    scale = max(1, max(gray.size) // 300)
    return gray.resize((max(1, gray.width // scale), max(1, gray.height // scale))), scale


def _paper_mask(small: Image.Image) -> np.ndarray:
    """True where a ~300 px image shows paper (pen strokes count as paper)."""
    a = np.asarray(small, float)
    # "bright" is judged against the brightest paper nearby, so a dimly lit
    # corner of the card still counts, while the dark box around it does not
    nearby = np.asarray(small.filter(ImageFilter.MaxFilter(61)).filter(ImageFilter.GaussianBlur(10)), float)
    card = (a > 0.55 * nearby) & (a > 0.5 * _otsu(a))
    mask = Image.fromarray((card * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(5))
    return np.asarray(mask) > 0


def find_background(gray: Image.Image) -> Image.Image:
    """Mask (255) of everything around the paper: desk, hands, the dark box.

    Only dark regions that reach the edge of the picture count, so a
    filled-in drawing in the middle of the page is left alone.
    """
    small, _ = _small(gray)
    paper = Image.fromarray(np.where(_paper_mask(small), 255, 0).astype(np.uint8))
    padded = ImageOps.expand(paper, 1, 0)
    ImageDraw.floodfill(padded, (0, 0), 128)
    outside = np.asarray(padded)[1:-1, 1:-1] == 128
    grown = Image.fromarray((outside * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    return grown.resize(gray.size)


def deskew(gray: Image.Image) -> Image.Image:
    """Turn a lighting-corrected page by up to 15 degrees so the lines of writing run straight.

    Straight lines of writing give a sharply striped row-by-row ink count, so
    the best angle is the one with the most uneven count.
    """
    small, _ = _small(gray)
    dark = np.asarray(small) < PAPER_WHITE - 35
    edge = max(2, round(0.05 * min(dark.shape)))  # the page's own edges are straight lines too:
    inner = np.zeros_like(dark)                   # leave them out, or they outvote the writing
    inner[edge:-edge, edge:-edge] = dark[edge:-edge, edge:-edge]
    ink = Image.fromarray((inner * 255).astype(np.uint8))

    def stripiness(angle):
        turned = np.asarray(ink.rotate(angle), float)
        return max(turned.sum(axis=1).var(), turned.sum(axis=0).var())

    angles = np.arange(-15, 15.5, 0.5)
    scores = [stripiness(angle) for angle in angles]
    best = float(angles[int(np.argmax(scores))])
    if abs(best) < 1 or max(scores) < 1.1 * stripiness(0):
        return gray
    return gray.rotate(best, Image.BICUBIC, expand=True, fillcolor=255)


def _ink(page: Image.Image, across: int = 600) -> np.ndarray:
    """True where a lighting-corrected page has ink, on a copy `across` px on its long side.

    A band along each edge is left out: page edges and crop leftovers live there.
    """
    s = across / max(page.size)
    small = page.resize((max(1, round(page.width * s)), max(1, round(page.height * s))))
    dark = np.asarray(small) < PAPER_WHITE - 35
    edge = max(2, round(0.04 * min(dark.shape)))
    inner = np.zeros_like(dark)
    inner[edge:-edge, edge:-edge] = dark[edge:-edge, edge:-edge]
    return inner


def right_way_up(ink: np.ndarray) -> float:
    """Guess whether writing in horizontal lines is the right way up (> 0) or upside down (< 0).

    Two weak cues, added together. Lines of a letter start at a straight left
    margin and end raggedly. And more letters reach above a line of writing
    (b d f h k l t, capitals) than hang below it (g j p q y). Neither reads
    the text, so this is a best guess: near zero means "cannot tell".
    """
    profile = np.convolve(ink.sum(axis=1).astype(float), np.ones(3) / 3, "same")
    in_line = np.append(profile > 0.12 * profile.max(), False)
    above = below = 0.0
    starts, ends, y0 = [], [], None
    for y, on in enumerate(in_line):
        if on and y0 is None:
            y0 = y
        elif not on and y0 is not None:
            if y - y0 >= 6:
                line = profile[y0:y]
                core = np.nonzero(line > 0.5 * line.max())[0]
                above += line[:core[0]].sum()
                below += line[core[-1] + 1:].sum()
                xs = np.nonzero(ink[y0:y].any(axis=0))[0]
                starts.append(xs[0])
                ends.append(xs[-1])
            y0 = None
    tails = (above - below) / max(above + below, 1)
    margin = 0.0
    if len(starts) >= 3:
        spread = lambda v: float(np.median(np.abs(np.array(v) - np.median(v))))
        margin = (spread(ends) - spread(starts)) / max(spread(ends) + spread(starts), 1)
    return margin + 0.5 * tails


def upright(page: Image.Image) -> Image.Image:
    """Turn a clean page so its writing reads normally: lines level, right way up."""
    ink = _ink(page)
    if ink.sum(axis=0).var() > ink.sum(axis=1).var():  # the lines of writing run up and down
        page = page.rotate(90, expand=True)
        ink = np.rot90(ink)
    return page.rotate(180) if right_way_up(ink) < -0.1 else page


def find_corners(gray: Image.Image):
    """The card's four corners (top-left, top-right, bottom-right, bottom-left).

    Returns None unless the bright region really is one four-sided shape, so a
    cluttered scene falls back to the plain bounding-box crop.
    """
    small, scale = _small(gray)
    a = np.asarray(small, float)
    bright = _paper_mask(small)
    cols, rows = bright.sum(axis=0), bright.sum(axis=1)
    # a low bar here: on a tilted card the rows through a corner hold very little card
    x0, x1 = _longest_run(cols > cols.max() * 0.05)
    y0, y1 = _longest_run(rows > rows.max() * 0.05)
    region = np.zeros_like(bright)
    region[y0:y1, x0:x1] = bright[y0:y1, x0:x1]
    ys, xs = np.nonzero(region)
    if len(xs) < 50:
        return None
    pick = lambda score: (float(xs[score.argmax()]), float(ys[score.argmax()]))
    quad = [pick(-(xs + ys)), pick(xs - ys), pick(xs + ys), pick(ys - xs)]
    px, py = np.array(quad).T
    area = abs(np.dot(px, np.roll(py, -1)) - np.dot(py, np.roll(px, -1))) / 2
    if not 0.15 < area / a.size < 0.97 or not 0.9 < len(xs) / max(area, 1) < 1.1:
        return None
    cx, cy = px.mean(), py.mean()
    # a card is an island: the band just outside its edges must be in view and dark
    grown = [(cx + (x - cx) * 1.08, cy + (y - cy) * 1.08) for x, y in quad]
    band = Image.new("L", small.size, 0)
    ImageDraw.Draw(band).polygon(grown, fill=255)
    ImageDraw.Draw(band).polygon(quad, fill=0)
    band = np.asarray(band) > 0
    if band.sum() < 0.6 * area * (1.08 ** 2 - 1) or bright[band].mean() > 0.25:
        return None
    # pull the corners in 3% to keep the card's edge out
    return [((x + (cx - x) * 0.03) * scale, (y + (cy - y) * 0.03) * scale) for x, y in quad]


def straighten(gray: Image.Image, corners) -> Image.Image:
    """Warp the four-cornered card to a flat, upright rectangle."""
    (tl, tr, br, bl), dist = corners, lambda p, q: float(np.hypot(p[0] - q[0], p[1] - q[1]))
    w = round((dist(tl, tr) + dist(bl, br)) / 2)
    h = round((dist(tl, bl) + dist(tr, br)) / 2)
    rows = []
    for (x, y), (X, Y) in zip([(0, 0), (w, 0), (w, h), (0, h)], corners):
        rows.append([x, y, 1, 0, 0, 0, -X * x, -X * y])
        rows.append([0, 0, 0, x, y, 1, -Y * x, -Y * y])
    coeffs = np.linalg.solve(np.array(rows, float), np.array(corners, float).ravel())
    return gray.transform((w, h), Image.PERSPECTIVE, tuple(coeffs), Image.BICUBIC)


def trim_to_ink(gray: Image.Image, margin: float = 0.04, max_zoom: float = 2.0) -> Image.Image:
    """Crop the lighting-corrected card to what was written or drawn on it.

    Empty paper along the length is cut off; across the width the writing is
    allowed to grow, but by no more than `max_zoom` so a small doodle is not
    blown up to fill the page.
    """
    ink = np.asarray(gray) < PAPER_WHITE - 35
    cols, rows = np.nonzero(ink.sum(axis=0) >= 3)[0], np.nonzero(ink.sum(axis=1) >= 3)[0]
    if not len(cols) or not len(rows):
        return gray
    pad = margin * gray.width
    x0, x1 = cols[0] - pad, cols[-1] + 1 + pad
    short = gray.width / max_zoom - (x1 - x0)
    if short > 0:
        x0, x1 = x0 - short / 2, x1 + short / 2
    x0, x1 = max(0, x0 - max(0, x1 - gray.width)), min(gray.width, x1 + max(0, -x0))
    y0, y1 = max(0, rows[0] - pad), min(gray.height, rows[-1] + 1 + pad)
    return gray.crop((int(x0), int(y0), int(x1), int(y1)))


def flatten_light(gray: Image.Image, background: Image.Image | None = None) -> Image.Image:
    """Divide out uneven lighting so the paper is white everywhere.

    The paper brightness is modelled as one smooth surface across the whole
    card, fitted to the paper and ignoring ink (and `background`, if given).
    A local estimate would be simpler, but it mistakes large filled-in
    drawings for shadow and erases them.
    """
    size = (max(8, gray.width // 16), max(8, gray.height // 16))
    z = np.asarray(gray.resize(size, Image.BOX), float)
    h, w = z.shape
    yy, xx = np.mgrid[0:h, 0:w]
    x, y = xx.ravel() / w - 0.5, yy.ravel() / h - 0.5
    terms = np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], axis=1)
    values, keep = z.ravel(), np.ones(z.size, bool)
    if background is not None:
        on_paper = np.asarray(background.resize(size)).ravel() < 128
        if on_paper.sum() > z.size * 0.1:
            keep = on_paper
    for _ in range(5):
        coef = np.linalg.lstsq(terms[keep], values[keep], rcond=None)[0]
        fit = terms @ coef
        above = keep & (values > fit * 0.96)  # drop ink and fills, keep paper, fit again
        if above.sum() < z.size * 0.1:
            break
        keep = above
    paper = Image.fromarray(fit.reshape(h, w).astype(np.float32)).resize(gray.size, Image.BILINEAR)
    flat = np.asarray(gray, float) / np.maximum(np.asarray(paper), 1) * 255
    return Image.fromarray(np.clip(flat, 0, 255).astype(np.uint8))


PAPER_WHITE = 235  # after lighting correction, anything this bright is bare paper
SOLID_BLACK = 140  # ...and any area darker than this prints solid rather than as dots
AREA_SIZE = 13     # dots; grey narrower than this is a pen stroke, not shading (about 3 mm on a 4 in card)


def to_print(gray: Image.Image, contrast: float, shading: bool) -> Image.Image:
    """Grey image at print size -> 1-bit. Ink goes solid black, paper white.

    A dot is ink if it is clearly darker than its neighbourhood, not darker
    than one cutoff for the whole card: that keeps faint thin strokes and still
    leaves the gaps inside dense, blurry writing open, which is what makes
    words readable.

    With `shading`, wide areas of in-between grey (pencil shading, coloured
    fills) are printed as dot patterns so drawings keep their tones. Grey that
    is only as wide as a pen stroke is ink seen through lens blur, so it is
    left to the ink test and text stays solid.
    """
    a = np.asarray(gray, float)
    nearby = np.asarray(gray.filter(ImageFilter.BoxBlur(8)), float)
    # what the page would look like with every narrow dark mark painted out
    without_strokes = np.asarray(gray.filter(ImageFilter.MaxFilter(AREA_SIZE))
                                 .filter(ImageFilter.MinFilter(AREA_SIZE)), float)
    stroke = (a < nearby - contrast) & (a < without_strokes - contrast) & (a < PAPER_WHITE)
    solid = SOLID_BLACK if shading else 160  # without shading, mid-grey fills print black
    ink = (a < solid) | stroke
    tones = np.where(ink, 0, 255).astype(np.uint8)
    if shading:
        grey = (a >= SOLID_BLACK) & (a < PAPER_WHITE)
        mid = Image.fromarray((grey * 255).astype(np.uint8))
        area = np.asarray(mid.filter(ImageFilter.MinFilter(AREA_SIZE))
                          .filter(ImageFilter.MaxFilter(AREA_SIZE))) > 0
        tones = np.where(area & grey & ~ink, a, tones).astype(np.uint8)
    return Image.fromarray(tones).convert("1")  # Floyd-Steinberg dither on the greys


def process(photo: Image.Image, opts: dict, width: int = 384, as_read: bool = False) -> Image.Image:
    """Photo of a card -> 1-bit image for the printer, or the upright preview with `as_read`."""
    return process_pair(photo, opts, width)[1 if as_read else 0]


def process_pair(photo: Image.Image, opts: dict, width: int = 384):
    """Photo of a card -> (strip, preview), both 1-bit.

    `strip` goes to the printer, `width` dots wide. Writing that is wider than
    it is tall is turned to run along the paper strip, where it can be twice
    the size. `preview` is the same picture turned back the way a person reads it.
    """
    gray = to_gray(ImageOps.exif_transpose(photo))
    if opts["mirror"]:
        gray = ImageOps.mirror(gray)
    if opts["rotate"]:
        gray = gray.rotate(-opts["rotate"], expand=True)
    gray.thumbnail((2400, 2400))
    crop, background = opts["crop"], None
    if crop == "auto":
        corners = find_corners(gray)
        if corners:
            gray = straighten(gray, corners)
        else:  # the page's corners are not all in view: crop roughly, then clean up
            gray = gray.crop(find_card(gray))
            background = find_background(gray)
    elif crop != "none":
        left, top, right, bottom = crop
        gray = gray.crop((int(left * gray.width), int(top * gray.height),
                          int(right * gray.width), int(bottom * gray.height)))
    gray = flatten_light(gray, background)
    if background is not None:
        gray = deskew(Image.composite(Image.new("L", gray.size, 255), gray, background))
    if opts["orientation"] == "auto":
        gray = upright(gray)
    # the page now reads normally; lay it along the strip if its writing is wider than tall
    ys, xs = np.nonzero(_ink(gray))
    wide = (np.ptp(xs) > np.ptp(ys)) if len(xs) else gray.width > gray.height
    if wide:
        gray = gray.rotate(90, expand=True)
    if opts["trim"]:
        gray = trim_to_ink(gray)
    if opts["sharpen"]:
        radius = max(1.0, gray.width / 250)  # scaled to the photo, to undo lens blur
        gray = gray.filter(ImageFilter.UnsharpMask(radius=radius, percent=opts["sharpen"], threshold=2))
    height = max(1, round(gray.height * width / gray.width))
    if opts["bolden"]:
        # shrinking averages thin strokes away; thicken them at 2x size first
        gray = gray.resize((2 * width, 2 * height), Image.LANCZOS).filter(ImageFilter.MinFilter(3))
    gray = gray.resize((width, height), Image.LANCZOS)
    bw = to_print(gray, opts["contrast"], opts["shading"])
    return bw, (bw.rotate(-90, expand=True) if wide else bw)


def photo_problem(photo: Image.Image) -> str | None:
    """Why a camera photo is unusable before any clean-up, or None if it is fine.

    Washed-out photos come from exposure left too high (by another program, or
    a light shining into the lens); black ones from the light being off or the
    lens being covered. Either would otherwise print as a strip of nothing.
    """
    small = ImageOps.exif_transpose(photo).convert("L")
    small.thumbnail((400, 400))
    a = np.asarray(small, float)
    if (a > 245).mean() > 0.6:
        return "the photo is washed out (almost all white): check the camera's exposure settings"
    if a.mean() < 30 or a.std() < 4:
        return "the photo is almost black or blank: is the light on and the lens uncovered?"
    return None


def problem(strip: Image.Image, opts: dict) -> str | None:
    """Why this strip should not be sent, or None if it looks like a letter."""
    if strip.height > opts["max_aspect"] * strip.width:
        return f"this does not look like a card ({strip.height / 8:.0f} mm long after cropping)"
    if ink_fraction(strip) < opts["min_ink"]:
        return "the photo looks blank: no card, or nothing written on it"
    return None


def ink_fraction(bw: Image.Image) -> float:
    """Share of black pixels; near zero means there was no letter in the photo."""
    return float((np.asarray(bw.convert("L")) < 128).mean())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config")
    ap.add_argument("photo")
    ap.add_argument("out")
    args = ap.parse_args()
    cfg = config.load(args.config)
    photo, width = Image.open(args.photo), cfg["printer"]["width"]
    if photo_problem(photo):
        print(f"would not be sent: {photo_problem(photo)}")
    bw, preview = process_pair(photo, cfg["letter"], width)
    preview.save(args.out)
    print(f"{args.out}: preview, turned the way it reads. Prints {bw.width / 8:.0f} mm wide "
          f"x {bw.height / 8:.0f} mm long, ink {ink_fraction(bw):.1%}")
    if problem(bw, cfg["letter"]):
        print(f"would not be sent: {problem(bw, cfg['letter'])}")


if __name__ == "__main__":
    main()
