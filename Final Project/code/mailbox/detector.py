"""Fixed-view letter detector: cached empty scene -> new-object box -> crop.

From letter_recognition.py (mailbox.zip). The detection itself is unchanged.
No ML model and no OCR. The camera must stay in one position (the mailbox view).

In the mailbox, box.py runs this on the sending box's camera stream and serves
this page on its own port (detector.port, 8080):
    1. Empty the box, open the page, drag over the slot with "select area",
       press "calibrate empty scene". It is saved next to the box's other
       files (null_scene.jpg + null_scene.json) and reused at every start.
    2. A new object that stays in the same place for --stable-frames diffs
       becomes a LETTER; box.py then photographs, sends and drops it.
    3. Flip H/V turns the camera input before detection. The flips are saved
       with the empty scene, and the printed letter is turned the same way.

On its own, for tuning (no sending, no servos):
    python3 -m mailbox.detector                    # http://<pi>:8080/
    python3 -m mailbox.detector --calibrate        # confirm in the terminal

Tuning (all optional; in the mailbox they are under [detector] in mailbox.toml)
    --diff-threshold 18     pixel difference threshold
    --min-area 0.004        min changed area as a fraction of the frame
    --stable-frames 3       hits before a candidate counts as a letter
    --infer-fps 10          diff rate (diff itself takes a few ms)
    --hold 1.0              keep the box after the letter disappears

Routes
    /                viewer page
    /stream.mjpg     annotated MJPEG stream
    /raw.mjpg        unannotated MJPEG stream (flipped like the input)
    /snapshot.jpg    one annotated JPEG
    /crop.jpg        latest rectified letter crop (503 until one is found)
    /raw.jpg         one raw JPEG
    /status          JSON: camera, calibration and detection stats
    /detections.json JSON: letter box + crop URL for other scripts
    /calibrate       POST: cache the current frame as the empty scene
    /flip            POST {"h": bool, "v": bool}: flip the camera input

Needs OpenCV: sudo apt install python3-opencv
"""

import argparse
import html
import json
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import cv2
    import numpy as np
except ImportError:  # reported with install instructions by require_opencv()
    cv2 = None
    np = None

from PIL import Image, ImageOps

BOUNDARY = b"--frame\r\n"

# Locked camera settings, applied by default so the cached empty scene stays
# valid. This camera runs auto exposure (aperture priority): when a bright
# sheet fills the view it stops down and darkens the whole frame by ~27 grey
# levels - more than --diff-threshold - so the background, not the letter,
# becomes the biggest change and nothing is detected. Manual exposure keeps
# the scene still while a letter comes and goes.
#
# Tuned for the mailbox view at 1280x720: exposure=24 ms, gain=0 puts the
# empty green slot at L~167 (paper sits ~+70 above it, nothing is clipped) and
# still fits inside a 30 fps frame. In the mailbox these are camera.exposure_ms,
# camera.gain and camera.brightness; mailbox/camera.py applies them.
CAMERA_LOCK = {"exposure_ms": 24, "gain": 0, "brightness": 5}

# Extra state for /status, e.g. box.py registers {"dispense": {...}}
# so the page can show "Letter Dispensed". Each hook returns a dict.
STATUS_HOOKS: list = []


def require_opencv() -> None:
    if cv2 is None or np is None:
        raise SystemExit("OpenCV is needed for the camera's detectors (box.trigger = \"camera\", paper.watch).\n"
                         "Install it with:  sudo apt install python3-opencv")


def extra_status() -> dict:
    merged: dict = {}
    for hook in list(STATUS_HOOKS):
        try:
            merged.update(hook() or {})
        except Exception as error:  # a bad hook must not break /status
            print(f"status hook error: {error}", flush=True)
    return merged


class Feed:
    """The box's camera stream (mailbox/camera.py), with the interface of the
    camera_web.Camera this detector was written for."""

    def __init__(self, camera) -> None:
        self.camera = camera
        self.stopping = False

    @property
    def cond(self):
        return self.camera.new

    @property
    def frame(self) -> bytes | None:
        return self.camera.recent[-1][1] if self.camera.recent else None

    @property
    def frames(self) -> int:
        return self.camera.count

    @property
    def error(self):
        return self.camera.error

    @property
    def fps(self) -> float:
        recent = list(self.camera.recent)
        span = recent[-1][0] - recent[0][0] if len(recent) > 1 else 0
        return (len(recent) - 1) / span if span > 0 else 0.0

    @property
    def last_at(self) -> float:
        """When the newest frame arrived, on the monotonic clock."""
        recent = self.camera.recent
        return time.monotonic() - (time.time() - recent[-1][0]) if recent else time.monotonic()

    def wait_frame(self, last_seq: int, timeout: float = 5.0):
        seq, jpeg = self.camera.wait_new(max(last_seq, 0), timeout)
        return (seq, jpeg) if jpeg is not None and seq != last_seq else None

    def stop(self) -> None:
        self.stopping = True


def lan_url(port: int) -> str:
    """http://<this computer's address on the network>:<port>/"""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))  # picks the outgoing interface; sends nothing
        address = probe.getsockname()[0]
    except OSError:
        address = "127.0.0.1"
    finally:
        probe.close()
    return f"http://{address}:{port}/"


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Letter Detection</title>
<style>
  :root {
    color-scheme: dark;
    --bg: #101114; --panel: #15171c; --line: #2a2d33;
    --text: #e8eaed; --muted: #9aa0a6;
    --ok: #34a853; --warn: #fbbc04; --accent: #8ab4f8; --bad: #ea4335;
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; margin: 0; }
  body {
    background: var(--bg); color: var(--text);
    font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
    display: grid; grid-template-rows: auto minmax(0, 1fr);
    gap: 12px; padding: 12px 16px 14px; overflow: hidden;
  }
  header {
    display: flex; align-items: center; justify-content: space-between;
    gap: 12px; flex-wrap: wrap;
  }
  h1 { font-size: 15px; font-weight: 600; letter-spacing: .02em; margin: 0; opacity: .9; }
  .clock { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums;
           display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  main {
    display: grid; min-height: 0;
    grid-template-columns: minmax(0, 1fr) clamp(260px, 26vw, 340px);
    gap: 12px;
  }
  /* left: live feed and latest crop share the width 50/50 */
  .left { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; min-width: 0; min-height: 0; }
  .panel {
    background: var(--panel); border: 1px solid var(--line); border-radius: 12px;
    overflow: hidden; position: relative; min-width: 0; min-height: 0;
  }
  .stage {
    display: grid; place-items: center; background: #000;
    box-shadow: 0 10px 30px rgba(0, 0, 0, .45);
  }
  img.feed { width: 100%; height: 100%; object-fit: contain; display: block; }
  .stage.hit { box-shadow: 0 0 0 2px var(--ok), 0 10px 30px rgba(0, 0, 0, .45); }
  .stage.selecting { cursor: crosshair; touch-action: none; }
  .stage.selecting img.feed { user-select: none; -webkit-user-drag: none; }
  .roi {
    position: absolute; display: none; z-index: 3; pointer-events: none;
    border: 2px dashed var(--warn); background: rgba(251, 188, 4, .14);
    box-shadow: inset 0 0 0 1px rgba(0, 0, 0, .55);
  }
  .notice {
    position: absolute; left: 0; right: 0; bottom: 0; display: flex;
    align-items: center; justify-content: center; text-align: center;
    padding: 8px 12px; background: rgba(10, 12, 16, .85);
    color: var(--text); font-size: 12px; line-height: 1.45;
    pointer-events: none; z-index: 4;
  }
  .notice strong { color: var(--warn); }
  .notice[hidden] { display: none; }

  /* latest letter crop, same box as the feed */
  .crop { display: flex; flex-direction: column; }
  .crop .cap {
    display: flex; align-items: baseline; justify-content: space-between; gap: 8px;
    padding: 6px 10px; font-size: 12px; color: var(--muted);
    border-bottom: 1px solid var(--line);
  }
  .crop .body { flex: 1; min-height: 0; display: grid; place-items: center; padding: 8px; }
  .crop .body a { display: grid; place-items: center; max-width: 100%; max-height: 100%; }
  .crop img { max-width: 100%; max-height: 100%; object-fit: contain;
              border-radius: 8px; display: block; }
  .crop .placeholder { color: #6b7075; font-size: 12px; text-align: center; padding: 12px; }
  .crop.empty img, .crop.empty .cap .stamp { display: none; }
  .crop:not(.empty) .placeholder { display: none; }

  /* right column */
  .side { display: flex; flex-direction: column; gap: 10px; min-height: 0; overflow-y: auto; }
  .card {
    background: var(--panel); border: 1px solid var(--line);
    border-radius: 12px; padding: 10px 12px; display: flex;
    flex-direction: column; gap: 8px;
  }
  .card h2 {
    font-size: 11px; font-weight: 600; text-transform: uppercase;
    letter-spacing: .08em; color: var(--muted); margin: 0;
  }
  .status { border-left: 4px solid #3c4043; gap: 2px; }
  .status .title { font-size: 16px; font-weight: 600; }
  .status .sub { font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }
  .status[data-state="detected"] { border-left-color: var(--warn); }
  .status[data-state="detected"] .title { color: #ffe08a; }
  .status[data-state="dispensed"] { border-left-color: var(--ok); }
  .status[data-state="dispensed"] .title { color: #81c995; }
  .row { display: flex; gap: 8px; flex-wrap: wrap; }
  .row > * { flex: 1 1 0; }
  button {
    font: inherit; font-size: 13px; color: var(--text); cursor: pointer;
    background: #1d1f24; border: 1px solid #34373d; border-radius: 8px;
    padding: 6px 10px;
  }
  button:hover { background: #26292f; }
  button[aria-pressed="true"] { background: #2b4a7d; border-color: #4f7cc4; color: #fff; }
  #select-area[aria-pressed="true"] {
    background: #5c4a12; border-color: var(--warn); color: #ffe08a;
  }
  #calibrate { width: 100%; background: #2b4a7d; border-color: #4f7cc4;
               color: #fff; font-weight: 600; }
  #calibrate:disabled { opacity: .5; cursor: default; }
  .links { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; }
  a { color: var(--accent); text-decoration: none; }
  a:hover { text-decoration: underline; }
  .calib { color: #6b7075; font-size: 12px; }
  .calib.off { color: var(--warn); }
  .kv { color: var(--muted); font-size: 12px; font-variant-numeric: tabular-nums; }
  .hint { color: #6b7075; font-size: 11px; line-height: 1.5; }
  code { color: #b7bcc2; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ok);
         box-shadow: 0 0 8px var(--ok); display: inline-block; }
  .dot.off { background: var(--bad); box-shadow: 0 0 8px var(--bad); }
  #det { color: var(--muted); }
  .toast {
    position: fixed; left: 50%; bottom: 22px; transform: translateX(-50%);
    max-width: 92vw; z-index: 20; padding: 10px 16px; border-radius: 10px;
    background: #17351f; color: #d7f5df; border: 1px solid #2f6b3f;
    font-size: 13px; box-shadow: 0 10px 24px rgba(0, 0, 0, .5);
  }
  .toast.err { background: #3a1b1b; color: #ffd7d7; border-color: #7d3030; }
  .toast[hidden] { display: none; }

  @media (max-width: 900px) {
    body { overflow: auto; grid-template-rows: auto auto; }
    main { grid-template-columns: minmax(0, 1fr); }
    .left { grid-template-columns: minmax(0, 1fr); }
    .stage { aspect-ratio: 16 / 9; }
    .crop { min-height: 220px; }
    .side { overflow: visible; }
  }
</style>
</head>
<body>
  <header>
    <h1>__DEVICE__ &middot; letter detection (信件)</h1>
    <div class="clock">
      <span><span id="dot" class="dot"></span></span>
      <span id="state">connecting</span>
      <span id="info"></span>
    </div>
  </header>

  <main>
    <div class="left">
      <div class="panel stage" id="stage">
        <img class="feed" id="feed" src="/stream.mjpg" alt="Live camera feed">
        <div class="notice" id="notice">
          <div><strong>Empty scene not calibrated.</strong><br>
            Clear the letter area &mdash; optionally drag on the feed to select
            just the slot &mdash; then press <strong>Calibrate</strong>.</div>
        </div>
        <div class="roi" id="roi"></div>
      </div>

      <figure class="panel crop empty" id="cropwrap">
        <figcaption class="cap">
          <span>latest letter crop</span>
          <span class="stamp" id="crop-time"></span>
        </figcaption>
        <div class="body">
          <a href="/crop.jpg" target="_blank"><img id="cropimg" alt="latest letter crop"></a>
          <div class="placeholder">no crop yet &mdash; it appears here when a letter is detected</div>
        </div>
      </figure>
    </div>

    <aside class="side">
      <!-- status indicator: No Letter / Letter Detected / Letter Dispensed -->
      <section class="card status" id="status" data-state="none">
        <div class="title" id="status-title">No Letter</div>
        <div class="sub" id="det">no letter in view</div>
      </section>

      <section class="card">
        <h2>Calibration</h2>
        <div class="row">
          <button id="select-area" type="button" aria-pressed="false"
                  title="drag on the feed to select the area letters appear in">select area</button>
          <button id="clear-area" type="button"
                  title="use the whole frame again">clear area</button>
        </div>
        <button id="calibrate" type="button">calibrate empty scene</button>
        <div class="kv" id="roi-info">area: full frame</div>
        <div class="calib" id="calib">checking empty-scene cache...</div>
      </section>

      <section class="card">
        <h2>Camera input</h2>
        <div class="row">
          <button id="flip-h" type="button" aria-pressed="false"
                  title="flip the camera input left/right (applied before detection)">flip H</button>
          <button id="flip-v" type="button" aria-pressed="false"
                  title="flip the camera input upside down (applied before detection)">flip V</button>
          <button id="overlay" type="button" aria-pressed="true"
                  title="show/hide the boxes (display only)">boxes</button>
        </div>
        <div class="links">
          <a href="/snapshot.jpg" target="_blank">snapshot</a>
          <a href="/raw.jpg" target="_blank">raw frame</a>
          <a href="/crop.jpg" target="_blank">crop</a>
          <a href="/detections.json" target="_blank">detections</a>
        </div>
        <div class="hint">cached scene <code>__NULL_SCENE__</code><br>
          keys: B boxes &middot; H/V flip &middot; drag with
          <strong>select area</strong> to limit detection<br>
          the printed letter is turned the way this picture is flipped</div>
      </section>
    </aside>
  </main>

  <div class="toast" id="toast" hidden></div>
<script>
  const feed = document.getElementById('feed');
  const stage = document.getElementById('stage');
  feed.addEventListener('error', () => {
    setTimeout(() => { feed.src = '/stream.mjpg?t=' + Date.now(); }, 1500);
  });

  // Flips are applied to the camera input by the server (before detection),
  // so /stream.mjpg, /raw.mjpg, snapshots and crops are all flipped at source.
  let flips = { h: false, v: false };
  function renderFlipButtons() {
    document.getElementById('flip-h').setAttribute('aria-pressed', String(flips.h));
    document.getElementById('flip-v').setAttribute('aria-pressed', String(flips.v));
  }
  async function setFlips(next) {
    if (next.h !== flips.h) selection = mirrorRect(selection, 'h');
    if (next.v !== flips.v) selection = mirrorRect(selection, 'v');
    if (selection) setSelection(selection, true);
    flips = { h: !!next.h, v: !!next.v };
    renderFlipButtons();
    try {
      await fetch('/flip', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(flips),
      });
    } catch (e) { /* next poll resyncs with the server */ }
    poll();
  }
  for (const axis of ['h', 'v']) {
    document.getElementById('flip-' + axis).addEventListener('click', () => {
      setFlips({ ...flips, [axis]: !flips[axis] });
    });
  }

  // ---- calibration area: drag on the feed to select the letter slot ----
  const roiBox = document.getElementById('roi');
  const roiInfo = document.getElementById('roi-info');
  const toast = document.getElementById('toast');
  let frameSize = { w: 1280, h: 720 };
  let selection = null;       // {x, y, w, h} in current frame coordinates
  let roiDirty = false;       // user changed it locally, don't sync from server
  let selectMode = false;
  let dragStart = null;
  let dragRect = null;
  let toastTimer = null;

  feed.draggable = false;

  function contentGeom() {
    const sr = stage.getBoundingClientRect();
    const ir = feed.getBoundingClientRect();
    const scale = Math.min(ir.width / frameSize.w,
                           ir.height / frameSize.h) || 1;
    return {
      scale,
      left: (ir.left - sr.left) + (ir.width - frameSize.w * scale) / 2,
      top: (ir.top - sr.top) + (ir.height - frameSize.h * scale) / 2,
    };
  }

  function toFrame(clientX, clientY) {
    const sr = stage.getBoundingClientRect();
    const g = contentGeom();
    return {
      x: Math.max(0, Math.min(frameSize.w,
                              (clientX - sr.left - g.left) / g.scale)),
      y: Math.max(0, Math.min(frameSize.h,
                              (clientY - sr.top - g.top) / g.scale)),
    };
  }

  function roundedRect(rect) {
    return { x: Math.round(rect.x), y: Math.round(rect.y),
             w: Math.round(rect.w), h: Math.round(rect.h) };
  }

  function roiFromArray(a) {
    return (a && a.length === 4)
      ? { x: a[0], y: a[1], w: a[2], h: a[3] } : null;
  }

  function roiText(rect) {
    if (!rect) return 'full frame';
    return Math.round(rect.w) + '×' + Math.round(rect.h) + ' @ ' +
           Math.round(rect.x) + ',' + Math.round(rect.y);
  }

  function drawRoi(rect) {
    if (!rect || rect.w < 1 || rect.h < 1) {
      roiBox.style.display = 'none';
      return;
    }
    const g = contentGeom();
    roiBox.style.display = 'block';
    roiBox.style.left = (g.left + rect.x * g.scale) + 'px';
    roiBox.style.top = (g.top + rect.y * g.scale) + 'px';
    roiBox.style.width = (rect.w * g.scale) + 'px';
    roiBox.style.height = (rect.h * g.scale) + 'px';
  }

  function setSelection(rect, dirty) {
    selection = rect ? roundedRect(rect) : null;
    roiDirty = !!dirty;
    roiInfo.textContent = 'area: ' + roiText(selection);
    drawRoi(selection);
  }

  function mirrorRect(rect, axis) {
    if (!rect) return null;
    if (axis === 'h') {
      return { ...rect, x: frameSize.w - (rect.x + rect.w) };
    }
    return { ...rect, y: frameSize.h - (rect.y + rect.h) };
  }

  function setSelectMode(on) {
    selectMode = on;
    document.getElementById('select-area')
      .setAttribute('aria-pressed', String(on));
    stage.classList.toggle('selecting', on);
  }

  function showToast(message, ok) {
    toast.textContent = message;
    toast.className = 'toast' + (ok ? '' : ' err');
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; }, 6000);
  }

  document.getElementById('select-area').addEventListener('click', () => {
    setSelectMode(!selectMode);
  });
  document.getElementById('clear-area').addEventListener('click', () => {
    setSelection(null, true);
    setSelectMode(false);
    showToast('Area cleared — press Calibrate to save a full-frame empty scene.', true);
  });

  stage.addEventListener('pointerdown', (e) => {
    if (!selectMode || e.button !== 0) return;
    e.preventDefault();
    dragStart = toFrame(e.clientX, e.clientY);
    dragRect = { x: dragStart.x, y: dragStart.y, w: 0, h: 0 };
    drawRoi(dragRect);
    try { stage.setPointerCapture(e.pointerId); } catch (err) {}
  });
  stage.addEventListener('pointermove', (e) => {
    if (!dragStart) return;
    const p = toFrame(e.clientX, e.clientY);
    dragRect = {
      x: Math.min(dragStart.x, p.x), y: Math.min(dragStart.y, p.y),
      w: Math.abs(p.x - dragStart.x), h: Math.abs(p.y - dragStart.y),
    };
    drawRoi(dragRect);
  });
  function finishDrag() {
    if (!dragStart) return;
    const rect = dragRect;
    dragStart = null;
    dragRect = null;
    setSelectMode(false);
    if (rect && rect.w >= 20 && rect.h >= 20) {
      setSelection(rect, true);
      showToast('Area selected: ' + roiText(selection) +
                ' — press Calibrate to save it.', true);
    } else {
      drawRoi(selection);
    }
  }
  window.addEventListener('pointerup', finishDrag);
  window.addEventListener('pointercancel', finishDrag);
  window.addEventListener('resize', () => drawRoi(dragRect || selection));

  // Boxes are burned into /stream.mjpg; toggling swaps to /raw.mjpg.
  const overlayBtn = document.getElementById('overlay');
  let boxes = true;
  function applyOverlay() {
    overlayBtn.setAttribute('aria-pressed', String(boxes));
    feed.src = (boxes ? '/stream.mjpg' : '/raw.mjpg') + '?t=' + Date.now();
  }
  overlayBtn.addEventListener('click', () => { boxes = !boxes; applyOverlay(); });

  document.addEventListener('keydown', (e) => {
    const key = e.key.toLowerCase();
    if (key === 'h') { setFlips({ ...flips, h: !flips.h }); }
    else if (key === 'v') { setFlips({ ...flips, v: !flips.v }); }
    else if (key === 'b') { boxes = !boxes; applyOverlay(); }
  });

  const calibrateBtn = document.getElementById('calibrate');
  calibrateBtn.addEventListener('click', async () => {
    calibrateBtn.disabled = true;
    calibrateBtn.textContent = 'calibrating...';
    try {
      const r = await fetch('/calibrate', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({roi: selection}),
      });
      const body = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(body.error || ('HTTP ' + r.status));
      setSelection(roiFromArray(body.roi), false);
      const when = body.saved_at
        ? new Date(body.saved_at * 1000).toLocaleTimeString() : 'now';
      showToast('✓ Calibration saved: ' + body.null_scene + ' · area ' +
                roiText(roiFromArray(body.roi)) + ' · ' + when, true);
      await poll();
    } catch (err) {
      showToast('Calibration failed: ' + err.message, false);
    } finally {
      calibrateBtn.disabled = false;
      calibrateBtn.textContent = 'calibrate empty scene';
    }
  });

  function fmtBox(b) {
    return b.label + ' ' + b.confidence.toFixed(2);
  }

  // Status indicator: No Letter / Letter Detected / Letter Dispensed.
  // "Letter Dispensed" comes from auto_dispense.py, which registers a
  // /status hook; the standalone detector simply never reports a dispense.
  const statusCard = document.getElementById('status');
  const statusTitle = document.getElementById('status-title');
  function renderStatus(detection) {
    const disp = detection.dispense || null;
    const det = document.getElementById('det');
    let state = 'none';
    let title = 'No Letter';
    if (disp && disp.state === 'dispensed') {
      state = 'dispensed';
      title = 'Letter Dispensed';
      det.textContent = 'trapdoor cycle ' + disp.count +
        (disp.age_seconds == null ? '' : ' · ' + disp.age_seconds.toFixed(1) + ' s ago');
    } else if (detection.letters > 0) {
      state = 'detected';
      title = 'Letter Detected';
      det.textContent = 'LETTER ×' + detection.letters + ' · ' +
        detection.boxes.filter(b => b.is_letter).map(fmtBox).join(', ');
    } else if (detection.count > 0) {
      det.textContent = 'confirming change… ' + detection.count +
        '/' + detection.stable_frames;
    } else {
      det.textContent = 'no letter in view';
    }
    statusCard.dataset.state = state;
    statusTitle.textContent = title;
    stage.classList.toggle('hit', detection.letters > 0);
  }

  let cropStamp = null;
  async function poll() {
    try {
      const s = await (await fetch('/status', {cache: 'no-store'})).json();
      const d = s.detection;
      const live = s.viewers > 0 && s.age_seconds < 2;
      const [nw, nh] = String(s.resolution || '').split('x').map(Number);
      if (nw && nh && (nw !== frameSize.w || nh !== frameSize.h)) {
        frameSize = { w: nw, h: nh };
        drawRoi(dragRect || selection);
      }
      flips = { h: !!d.flips.h, v: !!d.flips.v };
      renderFlipButtons();
      if (!roiDirty && !dragStart) {
        setSelection(roiFromArray(d.roi), false);
      }
      document.getElementById('dot').className = 'dot' + (live ? '' : ' off');
      document.getElementById('state').textContent = live ? 'live' : 'waiting for camera';
      document.getElementById('info').textContent =
        s.resolution + ' @ ' + s.fps + ' fps' +
        (s.render_fps ? ' · view ' + s.render_fps + ' fps' : '') +
        (d.inference_ms ? ' · diff ' + d.inference_ms.toFixed(0) + ' ms' : '');

      document.getElementById('notice').hidden = d.calibrated;
      const calib = document.getElementById('calib');
      if (d.calibrated) {
        const age = d.calibration_age_seconds;
        calib.textContent = 'cached empty scene · area ' +
          roiText(roiFromArray(d.roi)) +
          (age === null ? '' : ' · ' + Math.round(age) + ' s old');
        calib.className = 'calib';
      } else {
        calib.textContent = 'not calibrated — clear the view and press Calibrate';
        calib.className = 'calib off';
      }

      renderStatus(d);

      const cropwrap = document.getElementById('cropwrap');
      if (d.crop_available) {
        if (d.crop_timestamp !== cropStamp) {
          cropStamp = d.crop_timestamp;
          document.getElementById('cropimg').src = '/crop.jpg?t=' + cropStamp;
          document.getElementById('crop-time').textContent =
            new Date(cropStamp * 1000).toLocaleTimeString();
        }
        cropwrap.classList.remove('empty');
      } else {
        cropwrap.classList.add('empty');
        cropStamp = null;
      }
    } catch (e) {
      document.getElementById('dot').className = 'dot off';
      document.getElementById('state').textContent = 'server offline';
    }
  }
  poll(); setInterval(poll, 500);
</script>
</body>
</html>
"""


class FrameStore:
    """Holds the newest annotated JPEG so every HTTP client can share it."""

    def __init__(self) -> None:
        self.cond = threading.Condition()
        self.frame: bytes | None = None
        self.seq = 0
        self.frames = 0
        self.fps = 0.0
        self.last_at = time.monotonic()
        self._window_start = time.monotonic()
        self._window_frames = 0

    def publish(self, frame: bytes) -> None:
        now = time.monotonic()
        with self.cond:
            self.frame = frame
            self.seq += 1
            self.frames += 1
            self.last_at = now
            self._window_frames += 1
            elapsed = now - self._window_start
            if elapsed >= 1.0:
                self.fps = self._window_frames / elapsed
                self._window_start = now
                self._window_frames = 0
            self.cond.notify_all()

    def wait_frame(self, last_seq: int, timeout: float = 5.0) -> tuple[int, bytes] | None:
        with self.cond:
            if self.seq == last_seq:
                self.cond.wait(timeout=timeout)
            if self.frame is None or self.seq == last_seq:
                return None
            return self.seq, self.frame

    def latest(self) -> bytes | None:
        with self.cond:
            return self.frame


def _iou(a: dict, b: dict) -> float:
    x1 = max(a["x1"], b["x1"])
    y1 = max(a["y1"], b["y1"])
    x2 = min(a["x2"], b["x2"])
    y2 = min(a["y2"], b["y2"])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    union = a["width"] * a["height"] + b["width"] * b["height"] - inter
    return inter / union if union > 0 else 0.0


def _warp_quad(frame, quad):
    """Rectify a 4-point letter quad into a straight top-down crop."""
    points = np.asarray(quad, dtype=np.float32).reshape(-1, 2)
    if len(points) != 4:
        return None
    sums = points.sum(axis=1)
    diffs = np.diff(points, axis=1).ravel()
    tl, br = points[np.argmin(sums)], points[np.argmax(sums)]
    tr, bl = points[np.argmin(diffs)], points[np.argmax(diffs)]
    width = int(round(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl))))
    height = int(round(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl))))
    if width < 20 or height < 20:
        return None
    source = np.array([tl, tr, br, bl], dtype=np.float32)
    target = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1],
                       [0, height - 1]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(source, target)
    return cv2.warpPerspective(frame, matrix, (width, height))


def _clamp_roi(roi, width: int, height: int):
    """Validate a [x, y, w, h] rectangle against the frame size."""
    try:
        x, y, w, h = (int(round(float(v))) for v in roi)
    except (TypeError, ValueError):
        return None
    x = max(0, min(width - 1, x))
    y = max(0, min(height - 1, y))
    w = max(1, min(width - x, w))
    h = max(1, min(height - y, h))
    if w < 20 or h < 20:
        return None
    return [x, y, w, h]


def _mirror_roi(roi, flips: dict, width: int, height: int):
    """Mirror a rectangle through the H/V flips (the operation is its own inverse)."""
    x, y, w, h = roi
    if flips["h"]:
        x = width - (x + w)
    if flips["v"]:
        y = height - (y + h)
    return [x, y, w, h]


class LetterDetector:
    """Cached empty-scene diff detector with stable boxes and rectified crops."""

    def __init__(self, camera: Feed, null_scene: Path, diff_threshold: int,
                 min_area_frac: float, stable_frames: int, hold: float,
                 infer_fps: float, display_fps: float, quality: int,
                 save_crops: str | None = None,
                 flips: dict | None = None,
                 on_letter=None, max_aspect: float = 5.0,
                 noun: str = "letter", any_shape: bool = False) -> None:
        self.camera = camera
        self.on_letter = on_letter   # called once per new stable letter
        self.max_aspect = max_aspect  # longest side / shortest side a change may have
        self.noun = noun              # what it looks for, on the overlay: "letter" or "paper"
        # any_shape: count every changed pixel in the area, whatever shape they
        # make. For the printer's paper, which curls as it comes out, casts a
        # shadow and sways: only whether something is there matters.
        self.any_shape = any_shape
        self.null_scene = Path(null_scene)
        self.diff_threshold = diff_threshold
        self.min_area_frac = min_area_frac
        self.stable_frames = max(1, stable_frames)
        self.infer_interval = 1.0 / max(infer_fps, 0.1)
        self.frame_interval = 1.0 / max(display_fps, 0.1)
        self.hold = max(hold, 0.0)
        self.quality = quality
        self.save_dir = Path(save_crops) if save_crops else None
        if self.save_dir:
            self.save_dir.mkdir(parents=True, exist_ok=True)
        # None = the flips saved with the empty scene (or none)
        self._flips_given = flips is not None
        flips = flips or {}
        self.flips = {"h": bool(flips.get("h")), "v": bool(flips.get("v"))}

        self.roi_sensor: list[int] | None = None   # ROI in sensor orientation
        self._roi: list[int] | None = None         # ROI in current flip orientation
        self._frame_size: tuple[int, int] | None = None
        self._reference = None       # cached empty scene, sensor orientation
        self._bg = None              # reference after applying the flips
        self._calibrated_at: float | None = None
        self._last_box: dict | None = None
        self._hits = 0
        self._event_id = 0
        self._saved_event = -1

        self.output = FrameStore()
        self.raw_output = FrameStore()
        self.stopping = False
        self._thread: threading.Thread | None = None
        self._render_thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._boxes: list[dict] = []
        self._boxes_at = 0.0
        self._infer_at = 0.0
        self._infer_ms = 0.0
        self._inferences = 0
        self.crop: bytes | None = None
        self.crop_at = 0.0

        self._load_cached_scene()

    # -- flips -----------------------------------------------------------

    def _apply_flips(self, frame, flips: dict | None = None):
        flips = flips or self.flips
        if flips["h"] and flips["v"]:
            return cv2.flip(frame, -1)
        if flips["h"]:
            return cv2.flip(frame, 1)
        if flips["v"]:
            return cv2.flip(frame, 0)
        return frame

    def _recompute_background(self) -> None:
        """Derive the diff reference from the cached scene + current flips."""
        if self._reference is None:
            self._bg = None
            return
        self._bg = self._make_background(self._apply_flips(self._reference))

    def _update_roi(self) -> None:
        """Recompute the display ROI from the sensor ROI and current flips."""
        if self.roi_sensor is None or self._frame_size is None:
            self._roi = None
            return
        width, height = self._frame_size
        self._roi = _clamp_roi(
            _mirror_roi(self.roi_sensor, self.flips, width, height),
            width, height)

    @property
    def roi_path(self) -> Path:
        return self.null_scene.with_suffix(".json")

    def set_flips(self, h: bool, v: bool) -> dict:
        """Flip the camera input. Detection/crops restart on the new orientation."""
        with self._lock:
            if self.flips == {"h": bool(h), "v": bool(v)}:
                return dict(self.flips)
            self.flips = {"h": bool(h), "v": bool(v)}
            if self._reference is None:
                self._bg = None
            else:
                self._bg = self._make_background(
                    self._apply_flips(self._reference))
            self._update_roi()
            self._boxes = []
            self._boxes_at = 0.0
            self._last_box = None
            self._hits = 0
            self.crop = None
            self.crop_at = 0.0
        self._save_flips()
        print(f"Camera input flips: h={self.flips['h']} v={self.flips['v']}",
              flush=True)
        return dict(self.flips)

    def _save_flips(self) -> None:
        """Keep the flips with the empty scene, so the next start uses them too."""
        try:
            meta = json.loads(self.roi_path.read_text()) if self.roi_path.exists() else {}
        except (OSError, ValueError):
            meta = {}
        meta["flips"] = dict(self.flips)
        try:
            self.roi_path.parent.mkdir(parents=True, exist_ok=True)
            self.roi_path.write_text(json.dumps(meta))
        except OSError as error:
            print(f"could not save the flips in {self.roi_path}: {error}", flush=True)

    # -- calibration -----------------------------------------------------

    def _make_background(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        return cv2.GaussianBlur(gray, (5, 5), 0).astype(np.float32)

    def _load_cached_scene(self) -> None:
        if not self._flips_given and self.roi_path.exists():
            try:
                saved = json.loads(self.roi_path.read_text()).get("flips") or {}
                self.flips = {"h": bool(saved.get("h")), "v": bool(saved.get("v"))}
            except (OSError, ValueError, AttributeError):
                pass
        if not self.null_scene.exists():
            print(f"No cached empty scene at {self.null_scene}; "
                  "calibrate before detection can start.", flush=True)
            return
        reference = cv2.imread(str(self.null_scene))
        if reference is None:
            print(f"Warning: could not read {self.null_scene}; recalibrate.",
                  flush=True)
            return
        height, width = reference.shape[:2]
        self._reference = reference
        self._frame_size = (width, height)
        if self.roi_path.exists():
            try:
                meta = json.loads(self.roi_path.read_text())
            except (OSError, ValueError):
                meta = {}
            if meta.get("roi"):
                self.roi_sensor = _clamp_roi(meta["roi"], width, height)
        self._recompute_background()
        self._update_roi()
        self._calibrated_at = self.null_scene.stat().st_mtime
        roi_text = (f"ROI {self._roi[2]}x{self._roi[3]}"
                    if self._roi else "full frame")
        print(f"Loaded cached empty scene {self.null_scene} ({roi_text})",
              flush=True)

    def calibrate(self, roi=None, keep_roi: bool = False) -> dict:
        """Cache the latest raw camera frame as the empty scene.

        roi is [x, y, w, h] in the current (flipped) display coordinates,
        or None for the full frame. keep_roi preserves the existing ROI.
        """
        with self.camera.cond:
            jpeg = self.camera.frame
        if jpeg is None:
            raise RuntimeError("no camera frame yet; try again in a second")
        frame = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError("could not decode the camera frame")
        height, width = frame.shape[:2]

        # The page sends the ROI in the currently displayed (flipped) frame;
        # convert it to sensor orientation so flips never invalidate it.
        sensor_roi = self.roi_sensor
        if not keep_roi:
            display_roi = _clamp_roi(roi, width, height) if roi else None
            sensor_roi = (_mirror_roi(display_roi, self.flips, width, height)
                          if display_roi else None)

        self.null_scene.parent.mkdir(parents=True, exist_ok=True)
        # The cache keeps the sensor orientation; flips are applied on use so
        # changing H/V never invalidates the calibrated empty scene.
        if not cv2.imwrite(str(self.null_scene), frame,
                           [cv2.IMWRITE_JPEG_QUALITY, 95]):
            raise RuntimeError(f"could not write {self.null_scene}")
        saved_at = time.time()
        try:
            self.roi_path.write_text(json.dumps({
                "roi": sensor_roi,
                "frame": [width, height],
                "flips": dict(self.flips),
                "saved_at": saved_at,
            }))
        except OSError as error:
            raise RuntimeError(f"could not write {self.roi_path}: {error}")

        with self._lock:
            self._reference = frame
            self._frame_size = (width, height)
            self.roi_sensor = sensor_roi
            self._recompute_background()
            self._update_roi()
            self._calibrated_at = saved_at
            self._boxes = []
            self._boxes_at = 0.0
            self._last_box = None
            self._hits = 0
            self.crop = None
            self.crop_at = 0.0
            display_roi = list(self._roi) if self._roi else None
        self._saved_event = self._event_id
        roi_text = (f"ROI {display_roi[2]}x{display_roi[3]}"
                    if display_roi else "full frame")
        print(f"Calibrated empty scene -> {self.null_scene} ({roi_text})",
              flush=True)
        return {"calibrated": True, "null_scene": str(self.null_scene),
                "width": width, "height": height,
                "roi": display_roi, "roi_sensor": sensor_roi,
                "saved_at": saved_at}

    def is_calibrated(self) -> bool:
        return self._bg is not None

    @property
    def roi(self) -> list | None:
        """The selected area [x, y, w, h] in the displayed picture, or None for all of it."""
        with self._lock:
            return list(self._roi) if self._roi else None

    @property
    def calibrated_at(self) -> float | None:
        return self._calibrated_at if self._bg is not None else None

    def forget(self) -> None:
        """Stop detecting until the empty scene is calibrated again. The saved
        file stays, so a restart loads it."""
        with self._lock:
            self._reference = None
            self._bg = None
            self._calibrated_at = None
            self._boxes = []
            self._last_box = None
            self._hits = 0

    # -- for box.py -------------------------------------------------------

    @property
    def event_id(self) -> int:
        """Goes up by one each time a new letter is confirmed (the on_letter edge)."""
        return self._event_id

    def letter_now(self, max_age: float = 0.5) -> dict | None:
        """The confirmed letter in view right now, or None."""
        with self._lock:
            if (self._boxes and self._boxes[0]["is_letter"]
                    and time.monotonic() - self._boxes_at <= max_age):
                return dict(self._boxes[0])
        return None

    def anything_now(self, max_age: float = 0.5) -> dict | None:
        """Any change in view right now, confirmed or still being confirmed
        (a hand reaching in, paper still moving), or None."""
        with self._lock:
            if self._boxes and time.monotonic() - self._boxes_at <= max_age:
                return dict(self._boxes[0])
        return None

    def letter_photo(self, photo, box: dict | None = None, inset: float = 0.015):
        """A full camera photo (PIL RGB), flipped like the detection view.

        With a letter's box: the card straightened from the box's four corners
        (the same rectification as /crop.jpg), with `inset` of it trimmed off
        each edge so none of the box floor shows. Without one: cut to the
        selected area, or the whole picture. Returns (image, straightened).
        """
        with self._lock:
            flips = dict(self.flips)
            roi = list(self._roi) if self._roi else None
        if flips["h"]:
            photo = ImageOps.mirror(photo)
        if flips["v"]:
            photo = ImageOps.flip(photo)
        if box and box.get("quad"):
            quad = np.asarray(box["quad"], np.float32)
            centre = quad.mean(axis=0)
            quad = centre + (quad - centre) * (1 - 2 * inset)
            card = _warp_quad(np.asarray(photo)[:, :, ::-1], quad.tolist())
            if card is not None:
                return Image.fromarray(np.ascontiguousarray(card[:, :, ::-1])), True
        if box:
            x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]
        elif roi:
            x1, y1, x2, y2 = roi[0], roi[1], roi[0] + roi[2], roi[1] + roi[3]
        else:
            return photo, False
        return photo.crop((max(0, int(x1)), max(0, int(y1)),
                           min(photo.width, int(x2)), min(photo.height, int(y2)))), False

    # -- detection -------------------------------------------------------

    def _detect(self, frame) -> None:
        started = time.monotonic()
        with self._lock:
            background = self._bg
            flips = dict(self.flips)
            roi = list(self._roi) if self._roi else None
            self._infer_ms = 0.0
            self._infer_at = started
        if background is None:
            return

        frame = self._apply_flips(frame, flips)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        if background.shape != gray.shape:
            background = cv2.resize(
                background, (gray.shape[1], gray.shape[0]),
                interpolation=cv2.INTER_AREA)

        diff = cv2.absdiff(gray, cv2.convertScaleAbs(background))
        _, mask = cv2.threshold(diff, self.diff_threshold, 255, cv2.THRESH_BINARY)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE,
                                np.ones((9, 9), np.uint8), iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,
                                np.ones((5, 5), np.uint8))
        if roi is not None:
            x, y, w, h = roi
            allowed = np.zeros(mask.shape, np.uint8)
            allowed[y:y + h, x:x + w] = 255
            mask = cv2.bitwise_and(mask, allowed)
        contours = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]

        frame_area = frame.shape[0] * frame.shape[1]
        min_area = self.min_area_frac * frame_area
        best = None
        best_area = 0.0
        if self.any_shape:
            points = cv2.findNonZero(mask)
            changed = 0 if points is None else len(points)
            if min_area <= changed <= 0.9 * frame_area:
                best, best_area = (cv2.minAreaRect(points), None), float(changed)
            contours = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < min_area or area > 0.9 * frame_area:
                continue
            rect = cv2.minAreaRect(contour)
            (_, _), (rw, rh), _ = rect
            short, long = min(rw, rh), max(rw, rh)
            if short < 15 or long / short > self.max_aspect:
                continue
            if area / (rw * rh) < 0.35:   # sparse diff = shadow / jitter
                continue
            if area > best_area:
                best_area = area
                best = (rect, contour)

        now = time.monotonic()
        if best is None:
            self._hits = 0
            self._last_box = None
            with self._lock:
                self._infer_ms = (now - started) * 1000.0
                self._infer_at = now
                self._inferences += 1
                if self._boxes and now - self._boxes_at > self.hold:
                    self._boxes = []
            return

        rect, contour = best
        (cx, cy), (rw, rh), angle = rect
        quad = cv2.boxPoints(rect).tolist()
        xs = [p[0] for p in quad]
        ys = [p[1] for p in quad]
        x1, y1, x2, y2 = (int(round(min(xs))), int(round(min(ys))),
                          int(round(max(xs))), int(round(max(ys))))
        box = {
            "label": self.noun,
            "is_letter": False,
            "confidence": 0.0,
            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
            "cx": int(cx), "cy": int(cy),
            "width": x2 - x1, "height": y2 - y1,
            "area": int(best_area), "angle": round(float(angle), 1),
            "quad": [[round(float(px), 1), round(float(py), 1)] for px, py in quad],
        }
        if self._last_box is not None and _iou(box, self._last_box) > 0.25:
            self._hits += 1
        else:
            self._hits = 1
        self._last_box = box
        stable = self._hits >= self.stable_frames
        new_event = stable and self._hits == self.stable_frames
        if new_event:
            self._event_id += 1
        box["is_letter"] = stable
        box["confidence"] = round(min(1.0, self._hits / self.stable_frames), 2)

        with self._lock:
            self._boxes = [box]
            self._boxes_at = now
            self._infer_ms = (time.monotonic() - started) * 1000.0
            self._infer_at = now
            self._inferences += 1

        if new_event and self.on_letter is not None:
            try:
                self.on_letter(box)
            except Exception as error:  # never kill the detect loop
                print(f"on_letter handler error: {error}", flush=True)

    def live_boxes(self) -> tuple[list[dict], float]:
        with self._lock:
            age = time.monotonic() - self._boxes_at
            if self._boxes and age <= self.hold:
                return list(self._boxes), age
            return [], age

    def stats(self) -> dict:
        boxes, age = self.live_boxes()
        letters = [b for b in boxes if b["is_letter"]]
        now = time.monotonic()
        with self._lock:
            infer_age = now - self._infer_at if self._infer_at else None
            calibrated_at = self._calibrated_at
            roi = list(self._roi) if self._roi else None
        return {
            "count": len(boxes),
            "letters": len(letters),
            "boxes": boxes,
            "best_confidence": boxes[0]["confidence"] if boxes else 0.0,
            "inference_ms": round(self._infer_ms, 1),
            "since_inference": round(infer_age, 2) if infer_age is not None else None,
            "age_seconds": round(age, 2) if boxes else None,
            "inferences": self._inferences,
            "detector": "diff",
            "calibrated": self._bg is not None,
            "null_scene": str(self.null_scene),
            "roi": roi,
            "roi_sensor": list(self.roi_sensor) if self.roi_sensor else None,
            "frame_size": list(self._frame_size) if self._frame_size else None,
            "flips": dict(self.flips),
            "calibration_age_seconds": round(time.time() - calibrated_at, 1)
            if calibrated_at else None,
            "stable_frames": self.stable_frames,
            "hold": self.hold,
            "crop_available": self.crop is not None,
            "crop_url": "/crop.jpg" if self.crop is not None else None,
            "crop_timestamp": round(self.crop_at, 3) if self.crop_at else None,
        }

    # -- drawing / crop --------------------------------------------------

    @staticmethod
    def _draw_corners(frame, x1: int, y1: int, x2: int, y2: int,
                      color: tuple[int, int, int], thickness: int) -> None:
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)
        length = max(10, int(min(x2 - x1, y2 - y1) * 0.18))
        for px, py, dx, dy in ((x1, y1, 1, 1), (x2, y1, -1, 1),
                               (x1, y2, 1, -1), (x2, y2, -1, -1)):
            cv2.line(frame, (px, py), (px + dx * length, py), color,
                     thickness + 1, cv2.LINE_AA)
            cv2.line(frame, (px, py), (px, py + dy * length), color,
                     thickness + 1, cv2.LINE_AA)

    def _annotate(self, frame, boxes: list[dict]) -> None:
        height, width = frame.shape[:2]
        for index, box in enumerate(boxes):
            x1 = max(0, min(width - 1, box["x1"]))
            y1 = max(0, min(height - 1, box["y1"]))
            x2 = max(0, min(width - 1, box["x2"]))
            y2 = max(0, min(height - 1, box["y2"]))
            color = (90, 220, 120) if box["is_letter"] else (120, 190, 255)
            self._draw_corners(frame, x1, y1, x2, y2, color,
                               3 if index == 0 else 2)

            text = (f"{self.noun.upper()} {box['confidence']:.2f}" if box["is_letter"]
                    else f"CONFIRMING {box['confidence']:.2f}")
            font = cv2.FONT_HERSHEY_SIMPLEX
            scale = 0.55
            (tw, th), _ = cv2.getTextSize(text, font, scale, 1)
            ty = y1 - 8 if y1 - th - 10 >= 0 else y1 + th + 8
            cv2.rectangle(frame, (x1, ty - th - 6), (x1 + tw + 10, ty + 4),
                          color, -1, cv2.LINE_AA)
            cv2.putText(frame, text, (x1 + 5, ty - 2), font, scale,
                        (15, 20, 15), 1, cv2.LINE_AA)
            cv2.drawMarker(frame, (box["cx"], box["cy"]), color,
                           cv2.MARKER_CROSS, 14, 2, cv2.LINE_AA)

        # Status HUD (top-left).
        if not self.is_calibrated():
            headline = "NOT CALIBRATED"
            color = (120, 190, 255)
        elif boxes and boxes[0]["is_letter"]:
            headline = f"{self.noun.upper()}  x{len(boxes)}  conf {boxes[0]['confidence']:.2f}"
            color = (90, 220, 120)
        elif boxes:
            headline = f"CONFIRMING {boxes[0]['confidence']:.2f}"
            color = (120, 190, 255)
        else:
            headline = f"NO {self.noun.upper()}"
            color = (165, 170, 175)
        with self._lock:
            infer_ms = self._infer_ms
        for text, y, scale, thickness in (
                (headline, 30, 0.75, 2),
                (f"diff {infer_ms:.0f} ms", 56, 0.5, 1)):
            cv2.putText(frame, text, (14, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                        (10, 12, 10), thickness + 3, cv2.LINE_AA)
            cv2.putText(frame, text, (14, y), cv2.FONT_HERSHEY_SIMPLEX, scale,
                        color, thickness, cv2.LINE_AA)

    def _store_crop(self, crop) -> None:
        if crop is None or crop.size == 0:
            return
        ok, encoded = cv2.imencode(
            ".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if ok:
            self.crop = encoded.tobytes()
            self.crop_at = time.time()

    def _update_crop(self, frame, boxes: list[dict]) -> None:
        if not boxes:
            return
        quad = boxes[0].get("quad")
        crop = _warp_quad(frame, quad) if quad else None
        if crop is None:
            height, width = frame.shape[:2]
            box = boxes[0]
            margin = max(2, int(0.01 * max(box["width"], box["height"])))
            x1 = max(0, box["x1"] - margin)
            y1 = max(0, box["y1"] - margin)
            x2 = min(width, box["x2"] + margin)
            y2 = min(height, box["y2"] + margin)
            crop = frame[y1:y2, x1:x2]
        self._store_crop(crop)

        if self.save_dir and self._event_id != self._saved_event:
            stamp = time.strftime("letter_%Y%m%d-%H%M%S")
            path = self.save_dir / f"{stamp}-{int(time.time() % 1 * 1000):03d}.jpg"
            path.write_bytes(self.crop)
            self._saved_event = self._event_id
            print(f"Saved crop {path}", flush=True)

    # -- threads ---------------------------------------------------------

    def start(self) -> None:
        self._thread = threading.Thread(target=self._detect_loop, daemon=True)
        self._render_thread = threading.Thread(target=self._render_loop, daemon=True)
        self._thread.start()
        self._render_thread.start()

    def stop(self) -> None:
        self.stopping = True

    def _detect_loop(self) -> None:
        last_seq = -1
        last_run = 0.0
        while not self.stopping and not self.camera.stopping:
            result = self.camera.wait_frame(last_seq, timeout=0.5)
            if result is None:
                continue
            last_seq, jpeg = result
            now = time.monotonic()
            if now - last_run < self.infer_interval:
                continue
            last_run = now
            frame = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                continue
            try:
                self._detect(frame)
            except Exception as error:  # keep the stream alive
                print(f"Diff error: {error}", flush=True)
                time.sleep(0.5)

    def _render_loop(self) -> None:
        last_seq = -1
        last_publish = 0.0
        while not self.stopping and not self.camera.stopping:
            result = self.camera.wait_frame(last_seq, timeout=0.5)
            if result is None:
                continue
            last_seq, jpeg = result

            now = time.monotonic()
            if now - last_publish < self.frame_interval:
                continue
            last_publish = now

            frame = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                continue

            frame = self._apply_flips(frame)
            ok, raw = cv2.imencode(
                ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
            if ok:
                self.raw_output.publish(raw.tobytes())

            boxes, _ = self.live_boxes()
            # crop before annotating, so the box outline is not baked in. Only
            # while the letter is still seen: during --hold it may have gone
            # (through the trapdoor), and the crop would show the empty slot.
            fresh = self.letter_now(max_age=2 * self.infer_interval)
            self._update_crop(frame, [fresh] if fresh else [])
            self._annotate(frame, boxes)

            ok, encoded = cv2.imencode(
                ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
            if ok:
                self.output.publish(encoded.tobytes())


# The page's wording when it watches the printer's paper exit (box.py's paper watch)
PAPER_WORDS = [
    ("<title>Letter Detection</title>", "<title>Printer Paper</title>"),
    ("letter detection (信件)", "printer paper watch"),
    ("Clear the letter area &mdash; optionally drag on the feed to select\n            just the slot",
     "Tear off any paper &mdash; drag on the feed to select\n            where the paper comes out of the printer"),
    ("latest letter crop", "latest paper crop"),
    ("it appears here when a letter is detected", "it appears here when paper is seen"),
    ("the area letters appear in", "where the paper comes out"),
    ("the printed letter is turned the way this picture is flipped",
     "select generously: the print curls as it comes out. The flag goes up when "
     "paper shows here, and down once it has been taken"),
    ("'No Letter'", "'No Paper'"),
    ("'Letter Detected'", "'Paper Out'"),
    ("'LETTER ×'", "'PAPER ×'"),
    ("'no letter in view'", "'no paper in view'"),
]


def make_handler(camera: Feed, detector: LetterDetector, info: dict):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "letter-recognition"

        def log_message(self, fmt: str, *args) -> None:
            pass  # keep the terminal quiet

        def _send(self, status: int, body: bytes, content_type: str,
                  cache: str = "no-store") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def _page(self) -> bytes:
            page = PAGE
            if info.get("noun") == "paper":
                for old, new in PAPER_WORDS:
                    page = page.replace(old, new)
            page = (page
                    .replace("__DEVICE__", html.escape(info["device"]))
                    .replace("__NULL_SCENE__", html.escape(
                        str(detector.null_scene))))
            return page.encode("utf-8")

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                if path == "/":
                    self._send(200, self._page(), "text/html; charset=utf-8")
                elif path == "/status":
                    with camera.cond:
                        payload = {
                            **info,
                            "frames": camera.frames,
                            "fps": round(camera.fps, 1),
                            "viewers": info["viewers"],
                            "age_seconds": round(time.monotonic() - camera.last_at, 2)
                            if camera.frames else 99,
                            "error": camera.error,
                            "render_fps": round(detector.output.fps, 1),
                            "detection": detector.stats(),
                            **extra_status(),
                        }
                    self._send(200, json.dumps(payload).encode("utf-8"),
                               "application/json")
                elif path == "/detections.json":
                    payload = {"timestamp": time.time(), **detector.stats()}
                    self._send(200, json.dumps(payload).encode("utf-8"),
                               "application/json")
                elif path == "/calibrate":
                    self._calibrate(keep_roi=True)
                elif path == "/flip/h":
                    self._set_flips(not detector.flips["h"], detector.flips["v"])
                elif path == "/flip/v":
                    self._set_flips(detector.flips["h"], not detector.flips["v"])
                elif path == "/crop.jpg":
                    crop = detector.crop
                    if crop is None:
                        self._send(503, b"", "image/jpeg")
                    else:
                        self._send(200, crop, "image/jpeg")
                elif path in ("/snapshot.jpg", "/raw.jpg"):
                    store = detector.raw_output if path == "/raw.jpg" else detector.output
                    with store.cond:
                        frame = store.frame
                    if frame is None:
                        self._send(503, b"", "image/jpeg")
                    else:
                        self._send(200, frame, "image/jpeg")
                elif path == "/favicon.ico":
                    self._send(204, b"", "image/x-icon")
                elif path in ("/stream.mjpg", "/raw.mjpg"):
                    store = detector.raw_output if path == "/raw.mjpg" else detector.output
                    self._stream(store)
                else:
                    self._send(404, b"Not found", "text/plain")
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            try:
                if path == "/calibrate":
                    try:
                        data = json.loads(body or b"{}")
                    except (ValueError, UnicodeDecodeError):
                        data = {}
                    self._calibrate(data)
                elif path == "/flip":
                    try:
                        data = json.loads(body or b"{}")
                    except (ValueError, UnicodeDecodeError):
                        data = {}
                    self._set_flips(data.get("h"), data.get("v"))
                else:
                    self._send(404, b"Not found", "text/plain")
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _set_flips(self, h, v) -> None:
            if h is None and v is None:
                self._send(400, json.dumps(
                    {"error": 'send {"h": bool, "v": bool}'}).encode("utf-8"),
                    "application/json")
                return
            current = detector.flips
            result = detector.set_flips(
                bool(current["h"] if h is None else h),
                bool(current["v"] if v is None else v),
            )
            self._send(200, json.dumps({"flips": result}).encode("utf-8"),
                       "application/json")

        def _calibrate(self, data: dict | None = None,
                       keep_roi: bool = False) -> None:
            try:
                if keep_roi or data is None:
                    result = detector.calibrate(keep_roi=True)
                else:
                    result = detector.calibrate(data.get("roi"))
            except RuntimeError as error:
                self._send(503, json.dumps({"error": str(error)}).encode("utf-8"),
                           "application/json")
                return
            self._send(200, json.dumps(result).encode("utf-8"),
                       "application/json")

        def _stream(self, store: FrameStore) -> None:
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

            info["viewers"] += 1
            last_seq = -1
            try:
                while not camera.stopping:
                    result = store.wait_frame(last_seq)
                    if result is None:
                        continue
                    last_seq, frame = result
                    header = (BOUNDARY + b"Content-Type: image/jpeg\r\n"
                              b"Content-Length: " + str(len(frame)).encode() + b"\r\n\r\n")
                    self.wfile.write(header + frame + b"\r\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                info["viewers"] -= 1

    return Handler


def start(camera, cfg: dict, null_scene: Path, on_letter=None, section: str = "detector",
          noun: str = "letter"):
    """Detector + its page on the box's camera, from mailbox.toml's [camera] and
    [detector]. Returns (detector, server); the caller runs server.serve_forever().

    The receiving box's paper watch passes section="paper", noun="paper": its
    [paper] settings replace the [detector] ones they share."""
    require_opencv()
    d, c = {**cfg["detector"], **cfg[section]}, cfg["camera"]
    feed = Feed(camera)
    detector = LetterDetector(
        feed, null_scene, d["diff_threshold"], d["min_area"], d["stable_frames"],
        d["hold"], d["infer_fps"], d["display_fps"], d["quality"],
        on_letter=on_letter, max_aspect=d["max_aspect"], noun=noun, any_shape=section == "paper")
    info = {"device": camera.device, "resolution": c["size"], "fps": c["fps"], "viewers": 0, "noun": noun}
    server = ThreadingHTTPServer(("0.0.0.0", d["port"]), make_handler(feed, detector, info))
    detector.start()
    return detector, server


def main(argv=None) -> int:
    """The detector and its page alone, for tuning: no sending and no servos.
    Stop the mailbox first; only one program can open the webcam."""
    from . import camera as camera_module, config

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", help="mailbox.toml to read [camera] and [detector] from")
    parser.add_argument("--port", type=int, help="HTTP port (default: detector.port)")
    parser.add_argument("--null-scene", metavar="PATH",
                        help="cached empty-scene image (default: <state_dir>/null_scene.jpg)")
    parser.add_argument("--calibrate", action="store_true",
                        help="prompt in the terminal, then cache the current "
                             "frame as the empty scene (the page button works too)")
    for name, kind in (("diff-threshold", int), ("min-area", float), ("stable-frames", int),
                       ("infer-fps", float), ("hold", float)):
        parser.add_argument(f"--{name}", type=kind)
    args = parser.parse_args(argv)
    require_opencv()

    cfg = config.load(args.config)
    for key in ("port", "diff_threshold", "min_area", "stable_frames", "infer_fps", "hold"):
        if getattr(args, key) is not None:
            cfg["detector"][key] = getattr(args, key)
    c = cfg["camera"]
    device = c["device"] or c["live_device"] or "/dev/video0"
    if device.startswith("/dev/") and not Path(device).exists():
        sys.exit(f"Camera device {device} not found. Is the USB camera plugged in?")
    lock = ({k: c[k] for k in ("exposure_ms", "gain", "brightness")} if c["lock_exposure"] else None)
    say = lambda source, message, level="info": print(f"{source}: {message}", flush=True)
    camera = camera_module.Camera(device, c["size"], c["fps"], c["setup_command"], say, lock)
    null_scene = Path(args.null_scene or Path(cfg["box"]["state_dir"]) / "null_scene.jpg")
    detector, server = start(camera, cfg, null_scene,
                             on_letter=lambda box: print(f"Letter detected at ({box['cx']}, {box['cy']})", flush=True))

    if args.calibrate:
        if camera.wait_new(0, timeout=5.0)[1] is None:
            print("Camera has not produced a frame yet; calibrate from the page.", flush=True)
        else:
            try:
                input("Clear the letter area, then press Enter to cache the empty scene...")
                detector.calibrate(keep_roi=True)
            except EOFError:
                print("No terminal input; use the Calibrate button on the page.", flush=True)
            except RuntimeError as error:
                print(f"Calibration failed: {error}", flush=True)

    url = lan_url(cfg["detector"]["port"])
    print(f"Live letter view at {url}", flush=True)
    if not detector.is_calibrated():
        print(f"No empty scene yet: clear the view and press 'calibrate empty scene' at {url}", flush=True)
    print("Ctrl-C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        detector.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
