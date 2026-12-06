#!/usr/bin/env python3
"""Moving basketball hoop — diagonal USB camera, color-safe ROI scoring prototype.

Designed for a fixed camera high at the front/side of a miniature court,
looking diagonally down at a BLUE moving hoop and GREEN/YELLOW ball.

Scores are *possible baskets*, not verified 3-D passes through the rim.
The overlay tells you whether the camera sees the hoop, ball, or a crossing.

Examples:
 python3 camera_score_diagonal_fast.py --source usb --ball-color green
 python3 camera_score_diagonal_fast.py --width 320 --height 240 --fps 60
 python3 camera_score_diagonal_fast.py --width 640 --height 480 --fps 60
 python3 camera_score_diagonal_fast.py --capture-only --seconds 10
 python3 camera_score_diagonal_fast.py --masks --display-every 1
 python3 camera_score_diagonal_fast.py --video test.avi --ball-color green

Keys (in the camera window): b calibrate EMPTY background; v clear background; c calibrate & save hoop search ROI; q quit; r reset; t manually add 1 to test counter;
 w/x move scoring line up/down; a/d left/right; -/= narrow/widen scoring gate;
 s save screenshot; 1/2 adjust BLUE hue low/high; 3/4 adjust BLUE saturation
 minimum; 5/6 adjust BLUE value minimum.

Dependencies: cv2, numpy; optional paho-mqtt when using --mqtt-host.
"""

import argparse
import json
import math
import os
import time
from pathlib import Path
from datetime import datetime

import cv2
import numpy as np

FONT = cv2.FONT_HERSHEY_SIMPLEX
# Broad starting ranges: customize against real light/filament with keyboard.
# Narrower starting ranges for the new USB webcam. Tune per filament and lighting.
BALL_HSV = {
    "yellow": ((19, 110, 95), (38, 255, 255)),
    "green": ((36, 115, 90), (85, 255, 255)),
    "pink": ((145, 105, 80), (178, 255, 255)),
}


def ball_hsv_range(args):
    lo, hi = BALL_HSV[args.ball_color]
    return ((lo[0] if args.ball_h_min is None else args.ball_h_min,
             args.ball_s_min if args.ball_s_min is not None else lo[1],
             args.ball_v_min if args.ball_v_min is not None else lo[2]),
            (hi[0] if args.ball_h_max is None else args.ball_h_max, 255, 255))

K3 = np.ones((3, 3), np.uint8)
K5 = np.ones((5, 5), np.uint8)


def segment(hsv, low, high, *, rim=False):
    mask = cv2.inRange(hsv, np.array(low, np.uint8), np.array(high, np.uint8))
    # Closing reconnects small breaks in printed rim and covers isolated
    # gaps in an airless/lattice ball, without excessive erosion.
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, K5 if rim else K3)
    if rim:
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, K3)
    return mask


def blue_only_mask(frame, hsv, args):
    """Require genuinely blue pixels, not dark gray/black camera noise."""
    hsv_mask = segment(hsv,
                       (args.blue_h_min, args.blue_s_min, args.blue_v_min),
                       (args.blue_h_max, 255, 255), rim=True)
    # On this court a black backboard can have blue-ish H, but low V and
    # little blue channel dominance. True blue plastic strongly favors B.
    b, g, r = cv2.split(frame)
    bd = b.astype(np.int16)
    dominant = ((bd - r.astype(np.int16) >= args.blue_delta_red) &
                (bd - g.astype(np.int16) >= args.blue_delta_green))
    mask = cv2.bitwise_and(hsv_mask, dominant.astype(np.uint8) * 255)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, K5)
    return mask


def restrict_roi(mask, roi):
    if roi is None:
        return mask
    x, y, w, h = roi
    out = np.zeros_like(mask)
    x2 = min(mask.shape[1], x + w)
    y2 = min(mask.shape[0], y + h)
    out[y:y2, x:x2] = mask[y:y2, x:x2]
    return out


def ball_near_hoop(mask, hoop, args):
    """Ignore similarly colored static fixtures far from the basket."""
    if hoop is None:
        return np.zeros_like(mask), None
    rx, ry = ellipse_extents(hoop)
    h, w = mask.shape
    cx, cy = hoop['x'], hoop['y']
    xmin = max(0, int(cx - max(2.5 * rx, 52)))
    xmax = min(w, int(cx + max(2.5 * rx, 52)))
    ymin = max(0, int(cy - max(args.ball_above_px, 4.0 * ry)))
    ymax = min(h, int(cy + max(args.ball_below_px, 3.0 * ry)))
    crop = np.zeros_like(mask)
    crop[ymin:ymax, xmin:xmax] = mask[ymin:ymax, xmin:xmax]
    return crop, (xmin, ymin, xmax, ymax)



def detect_hoop_cropped(frame, roi, args, previous):
    """Do blue segmentation and contour searches only in the hoop travel ROI.

    Detected positions are converted back to full camera-frame coordinates.
    A missing ROI means full-frame processing until the user selects an ROI.
    """
    H, W = frame.shape[:2]
    if roi is None:
        x0, y0, x1, y1 = 0, 0, W, H
    else:
        x0, y0, rw, rh = roi
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(W, x0 + rw), min(H, y0 + rh)
    if x1 <= x0 or y1 <= y0:
        return None, None, (x0, y0, x1, y1)

    crop = frame[y0:y1, x0:x1]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = blue_only_mask(crop, hsv, args)
    prev_local = None
    if previous is not None:
        prev_local = dict(previous, x=previous['x'] - x0, y=previous['y'] - y0)
    hoop = find_hoop(mask, prev_local)
    if hoop is not None:
        hoop['x'] += x0
        hoop['y'] += y0
    return hoop, mask, (x0, y0, x1, y1)


def ball_search_bounds(hoop, args, image_shape):
    if hoop is None:
        return None
    rx, ry = ellipse_extents(hoop)
    H, W = image_shape[:2]
    cx, cy = hoop['x'], hoop['y']
    left = max(0, int(cx - max(2.5 * rx, 52)))
    right = min(W, int(cx + max(2.5 * rx, 52)))
    top = max(0, int(cy - max(args.ball_above_px, 4.0 * ry)))
    bottom = min(H, int(cy + max(args.ball_below_px, 3.0 * ry)))
    return (left, top, right, bottom) if right > left and bottom > top else None


def detect_ball_cropped(frame, reference_hoop, args, previous, static_exclusion=None):
    """Analyze only near moving rim; optionally subtract calibrated static-color pixels."""
    box = ball_search_bounds(reference_hoop, args, frame.shape)
    if box is None:
        return None, None, None
    x0, y0, x1, y1 = box
    crop = frame[y0:y1, x0:x1]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    mask = segment(hsv, *ball_hsv_range(args))
    if static_exclusion is not None and static_exclusion.shape[:2] == frame.shape[:2]:
        # Calibrated with NO ball in the court: mask out fixed green/yellow
        # reflections, logos, highlights and camera color casts.
        block = static_exclusion[y0:y1, x0:x1]
        mask = cv2.bitwise_and(mask, cv2.bitwise_not(block))
    prev_local = None
    if previous is not None:
        prev_local = dict(previous, x=previous['x'] - x0, y=previous['y'] - y0)
    ball = find_ball(mask, prev_local, min_area=args.min_ball_area,
                     max_radius=args.max_ball_radius,
                     min_circularity=args.min_ball_circularity)
    if ball is not None:
        ball['x'] += x0
        ball['y'] += y0
    return ball, mask, box


def as_full_mask(small_mask, bounds, frame_shape):
    out = np.zeros(frame_shape[:2], dtype=np.uint8)
    if small_mask is not None and bounds is not None:
        x0, y0, x1, y1 = bounds
        out[y0:y1, x0:x1] = small_mask
    return out


def load_roi(path, shape):
    if not path or not Path(path).exists():
        return None
    try:
        data = json.loads(Path(path).read_text())
        if data['image_size'] != [shape[1], shape[0]]:
            print('Ignoring saved ROI: camera resolution has changed')
            return None
        r = tuple(map(int, data['roi']))
        if len(r) == 4 and min(r[2:]) >= 5:
            print('Loaded rim ROI:', r)
            return r
    except (OSError, ValueError, KeyError, TypeError):
        print('Could not load saved ROI:', path)
    return None


def save_roi(path, roi, shape):
    if not path:
        return
    payload = {'image_size': [shape[1], shape[0]], 'roi': list(roi)}
    Path(path).write_text(json.dumps(payload, indent=2))
    print('Saved rim ROI to', path)


def find_ball(mask, previous=None, min_area=12, max_jump=260,
              max_radius=45, min_circularity=0.27):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    options = []
    for c in contours:
        area = cv2.contourArea(c)
        if area < min_area:
            continue
        (x, y), radius = cv2.minEnclosingCircle(c)
        if radius < 1.6 or radius > max_radius:
            continue
        _, _, w, h = cv2.boundingRect(c)
        aspect = w / max(h, 1)
        # Motion-blurred/lattice balls may not be perfectly round.
        if not (0.43 <= aspect <= 2.3):
            continue
        if area / max(1.0, math.pi * radius * radius) < min_circularity:
            continue
        options.append(dict(x=float(x), y=float(y), radius=float(radius), area=float(area)))
    if not options:
        return None
    if previous is not None:
        neighbors = [c for c in options if math.hypot(c['x'] - previous['x'], c['y'] - previous['y']) < max_jump]
        if neighbors:
            # Prefer the nearest continuation of a moving ball.
            return min(neighbors, key=lambda c: math.hypot(c['x'] - previous['x'], c['y'] - previous['y']))
    return max(options, key=lambda c: c['area'])


class StaticCandidateFilter:
    """Suppress a persistent false ball candidate that does not move."""
    def __init__(self, time_limit=0.38, position_tolerance=3.0):
        self.anchor = None
        self.since = None
        self.time_limit = time_limit
        self.position_tolerance = position_tolerance
        self.static = False

    def apply(self, ball, now):
        if ball is None:
            return None
        xy = (ball['x'], ball['y'])
        if self.anchor is None or math.dist(xy, self.anchor) > self.position_tolerance:
            self.anchor = xy
            self.since = now
            self.static = False
            return ball
        if self.since is not None and now - self.since >= self.time_limit:
            self.static = True
        return None if self.static else ball

    def reset(self):
        self.anchor = None
        self.since = None
        self.static = False


def _ellipse(c, source, inner=True):
    if len(c) < 5:
        return None
    (x, y), (a, b), angle = cv2.fitEllipse(c)
    # fitEllipse axes may be rotated; use ellipse's bounding extents later.
    if inner:
        scale = 1.0
    else:
        # Approximate 35-mm inner / 44-mm outer rim ratio.
        scale = 35.0 / 44.0
    return dict(x=float(x), y=float(y), rx=float(a * scale / 2),
                ry=float(b * scale / 2), angle=float(angle),
                area=float(cv2.contourArea(c)), source=source)


def _find_hole_candidates(mask):
    """Find interior holes in blue components after optional ring-gap repair."""
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return []
    hierarchy = hierarchy[0]
    results = []
    for i, c in enumerate(contours):
        area = cv2.contourArea(c)
        if area < 30 or len(c) < 5:
            continue
        parent = hierarchy[i][3]
        if parent < 0 or cv2.contourArea(contours[parent]) < area * 1.10:
            continue
        h = _ellipse(c, 'RIM HOLE')
        if (h and 4 <= min(h['rx'], h['ry']) and
                12 <= max(h['rx'], h['ry']) <= 110 and
                1.05 <= max(h['rx'], h['ry']) / max(1.0, min(h['rx'], h['ry'])) <= 5.0):
            results.append(h)
    return results


def find_hoop(mask, previous=None):
    """Find moving blue rim; repair small gaps before falling back to outline."""
    candidates = _find_hole_candidates(mask)
    if not candidates:
        # If a fast-moving/occluded blue rim has a gap, morphology can close
        # the arc enough to recover the opening (where plain contours fail).
        for k in (9, 15, 23):
            repaired = cv2.morphologyEx(
                mask, cv2.MORPH_CLOSE,
                cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, 7)))
            candidates = _find_hole_candidates(repaired)
            if candidates:
                for c in candidates:
                    c['source'] = 'REPAIRED RIM'
                break

    if not candidates:
        contours, hierarchy = cv2.findContours(mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        if hierarchy is not None:
            hierarchy = hierarchy[0]
            for i, c in enumerate(contours):
                if hierarchy[i][3] >= 0:
                    continue
                area = cv2.contourArea(c)
                if area < 65 or len(c) < 5:
                    continue
                _, _, w, h = cv2.boundingRect(c)
                if w < 19 or h < 7:
                    continue
                ell = _ellipse(c, 'RIM OUTLINE (approx)', inner=False)
                if (ell and 4 <= min(ell['rx'], ell['ry']) and
                    12 <= max(ell['rx'], ell['ry']) <= 110 and
                    max(ell['rx'], ell['ry']) / min(ell['rx'], ell['ry']) <= 5.0):
                    candidates.append(ell)

    if not candidates:
        return None
    if previous:
        near = [h for h in candidates
                if math.hypot(h['x'] - previous['x'], h['y'] - previous['y']) < 140]
        if near:
            candidates = near
    return max(candidates, key=lambda h: (h['source'] != 'RIM OUTLINE (approx)', h['area']))


def ellipse_extents(h):
    theta = math.radians(h['angle'])
    a, b = h['rx'], h['ry']
    rx = math.hypot(a * math.cos(theta), b * math.sin(theta))
    ry = math.hypot(a * math.sin(theta), b * math.cos(theta))
    return rx, ry


class DiagonalScorer:
    def __init__(self, gate_fraction=0.7, x_offset=0, y_offset=0,
                 hoop_hold=0.7, track_gap=0.32, cooldown=0.8):
        self.score = 0
        self.gate_fraction = gate_fraction
        self.x_offset = x_offset
        self.y_offset = y_offset
        self.hoop_hold = hoop_hold
        self.track_gap = track_gap
        self.cooldown = cooldown
        self.hoop = None
        self.hoop_time = -999.0
        self.hoop_velocity = (0.0, 0.0)
        self.ball = None
        self.ball_time = -999.0
        self.prev_rel = None
        self.armed_at = None
        self.last_score_at = -999.0
        self.flash_until = -999.0
        self.status = 'Waiting for BLUE hoop'
        self.hoop_mode = 'LOST'
        self.ball_mode = 'LOST'
        self.was_last_manual = False

    def reset(self):
        self.score = 0
        self.armed_at = None
        self.prev_rel = None
        self.ball = None
        self.last_score_at = -999
        self.flash_until = -999
        self.status = 'Counter reset'

    def manual_test(self, now):
        self.score += 1
        self.flash_until = now + 1.0
        self.was_last_manual = True
        self.status = 'MANUAL TEST +1 (not ball detection)'

    def update(self, ball, detected_hoop, now):
        """Return (scored, displayed hoop, scoring geometry)."""
        if detected_hoop is not None:
            if self.hoop is not None and now > self.hoop_time:
                dt = now - self.hoop_time
                if 0.005 < dt < 0.4:
                    vx = (detected_hoop['x'] - self.hoop['x']) / dt
                    vy = (detected_hoop['y'] - self.hoop['y']) / dt
                    # Ignore huge jumps from false detections.
                    if abs(vx) < 500 and abs(vy) < 500:
                        self.hoop_velocity = (0.65 * self.hoop_velocity[0] + 0.35 * vx,
                                              0.65 * self.hoop_velocity[1] + 0.35 * vy)
            self.hoop = detected_hoop
            self.hoop_time = now
            self.hoop_mode = 'DETECTED'
        elif self.hoop is not None and now - self.hoop_time <= self.hoop_hold:
            self.hoop_mode = 'HELD (camera missed it)'
        else:
            self.hoop_mode = 'LOST'

        if self.hoop_mode == 'LOST':
            self.armed_at = None
            self.prev_rel = None
            self.ball_mode = 'DETECTED' if ball else 'LOST'
            self.status = 'BLUE rim missing: check blue mask / lighting'
            return False, None, None

        hoop = self.hoop.copy()
        if self.hoop_mode.startswith('HELD'):
            age = now - self.hoop_time
            # Small bounded prediction lets the gate move briefly while hidden.
            if age < 0.30:
                hoop['x'] += self.hoop_velocity[0] * age
                hoop['y'] += self.hoop_velocity[1] * age
        half_x, half_y = ellipse_extents(hoop)
        hx = hoop['x'] + self.x_offset
        hy = hoop['y'] + self.y_offset
        gate = max(5.0, half_x * self.gate_fraction)
        # Green/yellow ball center must have recently approached from above.
        arm_y = max(4.0, half_y * 0.3)
        geom = dict(cx=hx, cy=hy, half_x=half_x, half_y=half_y,
                    gate=gate, arm_y=arm_y)

        if self.armed_at is not None and now - self.armed_at > 1.0:
            self.armed_at = None

        if ball is None:
            self.ball_mode = 'LOST'
            if now - self.ball_time > self.track_gap:
                self.prev_rel = None
                self.ball = None
                self.armed_at = None
            self.status = ('Ball not found: check ball mask' if self.armed_at is None
                           else 'Ball briefly hidden; waiting for reappearance')
            return False, hoop, geom

        self.ball_mode = 'DETECTED'
        dx, dy = ball['x'] - hx, ball['y'] - hy
        prev = self.prev_rel if now - self.ball_time < self.track_gap else None
        self.ball, self.ball_time = ball, now
        self.prev_rel = (dx, dy)

        if now - self.last_score_at < self.cooldown:
            self.status = 'Cooldown (preventing duplicate score)'
            self.armed_at = None
            return False, hoop, geom

        if dy <= -arm_y and abs(dx) <= max(half_x * 1.5, gate * 2):
            if self.armed_at is None:
                self.armed_at = now
            self.status = 'ARMED: ball above rim'
        else:
            self.status = 'Tracking; waiting for downward rim crossing'

        if prev is not None:
            px, py = prev
            # Cross through the CENTERLINE even if the ball skips over it
            # between consecutive frames, or disappears briefly behind rim.
            if py < 0 <= dy and dy - py > 2:
                fraction = -py / (dy - py)
                x_at_crossing = px + fraction * (dx - px)
                if abs(x_at_crossing) <= gate and (self.armed_at is not None or py < -arm_y):
                    self.score += 1
                    self.last_score_at = now
                    self.flash_until = now + 1.15
                    self.armed_at = None
                    self.was_last_manual = False
                    self.status = 'POSSIBLE BASKET +1'
                    return True, hoop, geom
                self.armed_at = None
                self.status = 'Crossing outside score gate OR not armed'
        return False, hoop, geom


def put(frame, label, pos, size=0.6, color=(255, 255, 255), thick=2):
    cv2.putText(frame, label, pos, FONT, size, color, thick, cv2.LINE_AA)


def draw(frame, hoop, ball, geo, scorer, fps, args, now, blue_pixels, ball_pixels, rim_roi=None, ball_zone=None):
    H, W = frame.shape[:2]
    if rim_roi is not None:
        x, y, w, h = rim_roi
        cv2.rectangle(frame, (x, y), (x+w, y+h), (255, 170, 55), 1)
        put(frame, 'RIM SEARCH ROI', (x+3, max(15,y-6)), 0.40, (255, 170, 55), 1)
    if ball_zone is not None:
        x1, y1, x2, y2 = ball_zone
        cv2.rectangle(frame, (x1,y1), (x2,y2), (70,195,70), 1)
    if hoop is not None:
        center = (round(hoop['x']), round(hoop['y']))
        axes = (max(2, round(hoop['rx'])), max(2, round(hoop['ry'])))
        color = (0, 220, 255) if scorer.hoop_mode == 'DETECTED' else (0, 110, 255)
        cv2.ellipse(frame, center, axes, hoop['angle'], 0, 360, color, 2)
        if geo:
            cx, cy, gate = round(geo['cx']), round(geo['cy']), round(geo['gate'])
            cv2.line(frame, (cx - gate, cy), (cx + gate, cy), (255, 255, 255), 3)
            cv2.circle(frame, (cx, cy), 4, (255, 255, 255), -1)
            cv2.line(frame, (cx - gate, round(cy - geo['arm_y'])),
                     (cx + gate, round(cy - geo['arm_y'])), (0, 255, 255), 1)
    if ball:
        bx, by = round(ball['x']), round(ball['y'])
        cv2.circle(frame, (bx, by), max(2, round(ball['radius'])), (0, 255, 0), 2)
        cv2.circle(frame, (bx, by), 3, (255, 255, 255), -1)
        put(frame, 'BALL', (min(W-100, bx+10), max(15, by-8)), 0.5, (80, 255, 90), 1)

    # Compact HUD on 320x240; do not cover the hoop/ball unnecessarily.
    compact = W < 500 or H < 360
    panel_width = min(115, W // 3) if compact else min(190, max(125, W // 3))
    panel_bottom = 77 if compact else 117
    px = W - panel_width - 7
    overlay = frame.copy()
    cv2.rectangle(overlay, (px, 5), (W-5, panel_bottom), (16, 23, 30), -1)
    cv2.addWeighted(overlay, 0.82, frame, 0.18, 0, frame)
    active = now < scorer.flash_until
    border = (70, 235, 85) if active else (255, 210, 70)
    cv2.rectangle(frame, (px, 5), (W-5, panel_bottom), border, 1 if compact else 2)
    put(frame, f'PLAYER {args.player}', (px+7, 19 if compact else 28),
        0.34 if compact else 0.48, (235,235,235), 1)
    put(frame, str(scorer.score), (px+(30 if compact else 55), 58 if compact else 89),
        1.45 if compact else 2.0, border, 3 if compact else 4)
    label = ('TEST +1' if active and scorer.was_last_manual else
             ('+1 BASKET!' if active else ('BASKETS' if compact else 'POSSIBLE BASKETS')))
    put(frame, label, (px+7, panel_bottom-7), 0.30 if compact else 0.36,
        border if active else (190,195,200), 1)

    # The bottom diagnostics do not mask 40% of a 240p image.
    h_color = (70, 225, 80) if scorer.hoop_mode == 'DETECTED' else (
        (0, 190, 255) if scorer.hoop_mode != 'LOST' else (50, 80, 240))
    b_color = (70, 225, 80) if ball else (50, 80, 240)
    diagnostics = [
        ('HOOP: ' + scorer.hoop_mode, h_color),
        ('BALL: ' + scorer.ball_mode, b_color),
        (f'FPS: {fps:.1f} | blue px: {blue_pixels} | ball px: {ball_pixels}', (230, 230, 230)),
        (scorer.status, (120, 240, 165) if active else (225, 225, 225)),
    ]
    bar_height = 60 if compact else 94
    cv2.rectangle(frame, (0, H-bar_height), (W, H), (20, 23, 27), -1)
    font_size = 0.32 if compact else 0.51
    line_height = 13 if compact else 21
    for i, (label, color) in enumerate(diagnostics):
        available = W//7 if compact else max(20,W//10)
        put(frame, label[:available],
            (6 if compact else 10, H-bar_height+12 + i*line_height),
            font_size, color, 1)
    if 0 < fps < 24:
        put(frame, 'LOW FPS: use ROI, no masks', (7, 14 if compact else 25),
            0.34 if compact else 0.49, (0, 150, 255), 1 if compact else 2)


def open_capture(args):
    if args.video:
        cap = cv2.VideoCapture(args.video)
    else:
        cap = cv2.VideoCapture(args.device, cv2.CAP_V4L2)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(args.device)
        # MJPEG commonly enables higher throughput than raw YUYV.
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
        cap.set(cv2.CAP_PROP_FPS, args.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Backend may ignore this setting.
    if not cap.isOpened():
        raise RuntimeError('USB camera did not open. Try --device 1; inspect v4l2-ctl --list-devices')
    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps_reported = cap.get(cv2.CAP_PROP_FPS)
    code = int(cap.get(cv2.CAP_PROP_FOURCC))
    fourcc = ''.join(chr((code >> 8*i) & 255) for i in range(4))
    print(f'CAMERA: requested {args.width}x{args.height}@{args.fps} FPS (MJPG)')
    print(f'CAMERA: reported {actual_w}x{actual_h}@{fps_reported:.1f} FPS, format={fourcc!r}')
    if (actual_w, actual_h) != (args.width, args.height):
        print('WARNING: camera did not accept requested resolution; use v4l2-ctl --list-formats-ext')
    return cap


def mqtt_connection(host):
    try:
        import paho.mqtt.client as mqtt
    except ImportError as exc:
        raise RuntimeError('Install MQTT library: pip install paho-mqtt') from exc
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:
        client = mqtt.Client()
    client.connect(host, 1883, 60)
    client.loop_start()
    return client


def main(argv=None):
    p = argparse.ArgumentParser(description='Moving-blue-hoop camera scoring — new webcam false-positive protection')
    p.add_argument('--source', choices=['usb', 'video'], default='usb')
    p.add_argument('--video', help='Use a recorded video instead of USB camera')
    p.add_argument('--device', type=int, default=0)
    p.add_argument('--width', type=int, default=320)
    p.add_argument('--height', type=int, default=240)
    p.add_argument('--fps', type=int, default=60)
    p.add_argument('--ball-color', choices=BALL_HSV, default='green')
    p.add_argument('--min-ball-area', type=int, default=12)
    p.add_argument('--max-ball-radius', type=float, default=45,
                   help='Maximum apparent ball radius in pixels (reject huge reflections)')
    p.add_argument('--min-ball-circularity', type=float, default=0.27,
                   help='Filled area / minimal enclosing circle area; 0.27 is lattice-friendly')
    p.add_argument('--ball-h-min', type=int, default=None,
                   help='Minimum ball HSV hue [0..179]; overrides default for chosen color')
    p.add_argument('--ball-h-max', type=int, default=None)
    p.add_argument('--ball-s-min', type=int, default=None,
                   help='Minimum HSV saturation; raise to reject gray/white reflections')
    p.add_argument('--ball-v-min', type=int, default=None,
                   help='Minimum HSV brightness; raise to reject dark shadows')
    p.add_argument('--gate-fraction', type=float, default=0.70)
    p.add_argument('--rim-x-offset', type=int, default=0)
    p.add_argument('--rim-y-offset', type=int, default=0)
    p.add_argument('--blue-h-min', type=int, default=95)
    p.add_argument('--blue-h-max', type=int, default=125)
    p.add_argument('--blue-s-min', type=int, default=100)
    p.add_argument('--blue-v-min', type=int, default=85)
    p.add_argument('--blue-delta-red', type=int, default=35,
                   help='Minimum blue channel minus red, rejects gray backboard')
    p.add_argument('--blue-delta-green', type=int, default=18,
                   help='Minimum blue channel minus green')
    p.add_argument('--ball-above-px', type=int, default=105,
                   help='How high above hoop center to search for the ball')
    p.add_argument('--ball-below-px', type=int, default=75,
                   help='How far below hoop center to search for the ball')
    p.add_argument('--roi-file', default='camera_rim_roi.json',
                   help='Saved camera selection, used between runs')
    p.add_argument('--masks', action='store_true')
    p.add_argument('--display-every', type=int, default=2,
                   help='Display only every Nth frame; detection still runs on EVERY frame')
    p.add_argument('--capture-only', action='store_true',
                   help='Measure USB camera throughput without OpenCV detection/display')
    p.add_argument('--seconds', type=float, default=10.0,
                   help='Duration of --capture-only test')
    p.add_argument('--no-display', action='store_true')
    p.add_argument('--record', help='Write annotated video file')
    p.add_argument('--player', type=int, default=1)
    p.add_argument('--mqtt-host')
    p.add_argument('--publish-as-score', action='store_true')
    args = p.parse_args(argv)
    if args.source == 'video' and not args.video:
        p.error('--source video requires --video PATH')
    if args.display_every < 1:
        p.error('--display-every must be at least 1')
    if not 0 < args.gate_fraction <= 1:
        p.error('--gate-fraction must be in (0,1]')
    if not args.no_display and not args.capture_only and os.name != 'nt' and not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
        p.error('No graphical display. Run inside the Pi desktop, or use --no-display.')

    cv2.setUseOptimized(True)
    # OpenCV may create many threads for small images; keep threading overhead modest.
    cv2.setNumThreads(2)
    cap = open_capture(args)
    if args.capture_only:
        start = time.monotonic()
        frames = 0
        while time.monotonic() - start < args.seconds:
            ok, _ = cap.read()
            if not ok:
                break
            frames += 1
        elapsed = max(0.001, time.monotonic() - start)
        cap.release()
        print(f'CAPTURE-ONLY: {frames} frames / {elapsed:.2f}s = {frames/elapsed:.1f} FPS')
        print('If this is near 15 FPS, the bottleneck is camera mode/exposure, not OpenCV detection.')
        return
    client = mqtt_connection(args.mqtt_host) if args.mqtt_host else None
    score = DiagonalScorer(args.gate_fraction, args.rim_x_offset, args.rim_y_offset)
    previous_t = None
    frame_number = 0
    rim_roi = None
    roi_loaded = False
    ball_zone = None
    static_exclusion = None
    static_filter = StaticCandidateFilter()
    fps_average = 0.0
    writer = None
    print('Keys: c select rim tracking rectangle (entire horizontal travel), C clear ROI, q quit')
    print('      r reset, t TEST +1, w/x and a/d move scoring line, -/= resize gate, s screenshot')
    print('Blue mask adjust: 1 decrease hue min, 2 increase hue max, 3/4 saturation min -/+, 5/6 value min -/+')
    print('Scores are POSSIBLE baskets (single camera cannot prove a ball passed through the hoop).')
    print('Speed: every frame is analyzed; video preview is throttled via --display-every.')
    print('NEW: with NO BALL present, press b to calibrate away static green/yellow objects.')
    print('NEW: press v to clear background calibration. Press s for debug screenshot.')
    print('Ball HSV range:', ball_hsv_range(args))
    print('IMPORTANT: at new camera resolution, press c to recalibrate the hoop travel ROI.')
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print('No camera frame (or video finished).')
                break
            now = time.monotonic()
            if previous_t:
                fps_now = 1.0 / max(now - previous_t, 0.001)
                fps_average = fps_now if not fps_average else .1*fps_now + .9*fps_average
            previous_t = now
            if not roi_loaded:
                rim_roi = load_roi(args.roi_file, frame.shape)
                roi_loaded = True
            # Fast path: detect colors within the hoop travel ROI and ball corridor.
            # We keep full-frame coordinates for scoring and overlays.
            candidate_hoop, blue_small, blue_box = detect_hoop_cropped(
                frame, rim_roi, args, score.hoop)
            reference_hoop = (candidate_hoop if candidate_hoop is not None else
                              (score.hoop if now - score.hoop_time < 0.4 else None))
            old_ball = score.ball if now - score.ball_time <= score.track_gap else None
            ball, ball_small, ball_zone = detect_ball_cropped(
                frame, reference_hoop, args, old_ball, static_exclusion)
            raw_ball = ball
            ball = static_filter.apply(ball, now)
            scored, hoop, geo = score.update(ball, candidate_hoop, now)
            if raw_ball is not None and static_filter.static:
                score.ball_mode = 'STATIC REJECTED'
                if not scored:
                    score.status = 'Static color spot ignored: calibrate empty court with b' 
            if scored:
                event_name = 'basket_scored' if args.publish_as_score else 'possible_basket'
                event = {'event': event_name, 'player': args.player, 'score': score.score,
                         'timestamp': datetime.now().isoformat(timespec='milliseconds'),
                         'method': 'single_camera_diagonal_2d_webcam_safe'}
                print(json.dumps(event), flush=True)
                if client:
                    client.publish(f'IDD/basketball/players/{args.player}/events',
                                   json.dumps(event), qos=1)
            frame_number += 1
            should_render = bool(args.record) or (
                not args.no_display and frame_number % args.display_every == 0)
            if should_render:
                display = frame.copy()
                draw(display, hoop, ball, geo, score, fps_average, args, now,
                     cv2.countNonZero(blue_small) if blue_small is not None else 0,
                     cv2.countNonZero(ball_small) if ball_small is not None else 0,
                     rim_roi, ball_zone)
                if args.record:
                    if writer is None:
                        h, w = display.shape[:2]
                        output_fps = float(args.fps) if not args.video else float(cap.get(cv2.CAP_PROP_FPS) or args.fps)
                        writer = cv2.VideoWriter(args.record, cv2.VideoWriter_fourcc(*'MJPG'),
                                                 max(1, output_fps), (w, h))
                        if not writer.isOpened():
                            raise RuntimeError('Unable to open video writer: ' + args.record)
                    writer.write(display)
                if not args.no_display:
                    cv2.imshow('Basketball | DIAGONAL webcam-safe', display)
                    if args.masks:
                        cv2.imshow('BLUE hoop mask', as_full_mask(blue_small, blue_box, frame.shape))
                        cv2.imshow('BALL mask', as_full_mask(ball_small, ball_zone, frame.shape))
            if not args.no_display:
                # Process GUI events every iteration; only draw every Nth frame.
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    break
                if key == ord('b'):
                    # Use an EMPTY COURT with no green/yellow ball visible.
                    hsv_background = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
                    static_exclusion = segment(hsv_background, *ball_hsv_range(args))
                    # Pad slightly to reject the halo around colored reflections.
                    static_exclusion = cv2.dilate(static_exclusion, K3, iterations=1)
                    static_filter.reset()
                    score.ball = None
                    score.prev_rel = None
                    score.armed_at = None
                    print('EMPTY COURT CALIBRATED:', cv2.countNonZero(static_exclusion),
                          'static ball-color pixels will be ignored')
                elif key == ord('v'):
                    static_exclusion = None
                    static_filter.reset()
                    print('Empty-court calibration cleared')
                elif key == ord('r'):
                    score.reset()
                elif key == ord('t'):
                    score.manual_test(now)
                elif key == ord('w'):
                    score.y_offset -= 2
                elif key == ord('x'):
                    score.y_offset += 2
                elif key == ord('a'):
                    score.x_offset -= 2
                elif key == ord('d'):
                    score.x_offset += 2
                elif key == ord('-'):
                    score.gate_fraction = max(.2, score.gate_fraction-.05)
                elif key in (ord('='), ord('+')):
                    score.gate_fraction = min(1.0, score.gate_fraction+.05)
                elif key == ord('c'):
                    # Choose a shallow horizontal band around the BLUE RIM,
                    # extending over its COMPLETE left-right motion.
                    roi = cv2.selectROI('Select BLUE rim travel area - ENTER to accept',
                                        frame, showCrosshair=True, fromCenter=False)
                    cv2.destroyWindow('Select BLUE rim travel area - ENTER to accept')
                    if roi[2] > 5 and roi[3] > 5:
                        rim_roi = tuple(int(t) for t in roi)
                        save_roi(args.roi_file, rim_roi, frame.shape)
                        score.hoop = None
                        score.hoop_time = -999.0
                        score.prev_rel = None
                        score.armed_at = None
                elif key == ord('C'):
                    rim_roi = None
                    if args.roi_file and Path(args.roi_file).exists():
                        Path(args.roi_file).unlink()
                    score.hoop = None
                    score.hoop_time = -999.0
                    score.prev_rel = None
                    score.armed_at = None
                    print('Cleared saved rim ROI')
                elif key == ord('s'):
                    name = 'basketball_debug_' + str(int(time.time())) + '.png'
                    cv2.imwrite(name, display if should_render else frame)
                    print('Saved:', name)
                elif key == ord('1'):
                    args.blue_h_min = max(0, args.blue_h_min-2)
                elif key == ord('2'):
                    args.blue_h_max = min(179, args.blue_h_max+2)
                elif key == ord('3'):
                    args.blue_s_min = max(0, args.blue_s_min-5)
                elif key == ord('4'):
                    args.blue_s_min = min(255, args.blue_s_min+5)
                elif key == ord('5'):
                    args.blue_v_min = max(0, args.blue_v_min-5)
                elif key == ord('6'):
                    args.blue_v_min = min(255, args.blue_v_min+5)
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        if writer:
            writer.release()
        if client:
            client.loop_stop()
            client.disconnect()
        if not args.no_display:
            cv2.destroyAllWindows()
    print('Final score:', score.score)


if __name__ == '__main__':
    main()
