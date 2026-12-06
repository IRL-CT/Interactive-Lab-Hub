// ─────────────────────────────────────────────────────────────
//  Affirmation Mirror · water lilies  ·  p5.js (works in p5 1.x and 2.x)
//
//  Flow
//    IDLE     → an affirmation fades in every 15 s.  Thumbs up (A) to wake.
//    MENU     → fist (D) = Confident · thumbs up (A) = Calm
//               · open palm (C) = Stretch
//    CONFIDENT→ one affirmation at a time. Read it aloud: when the last
//               word is recognised (or you press A) the lilies open a
//               little more and the lights brighten pink → gold.
//               B exits to the menu.
//    CALM     → 5 rounds of breathing (inhale 4 · hold 4 · exhale 5).
//               Lilies start open with periwinkle lights; after each
//               round they close a little and the lights dim. B exits.
//    STRETCH  → 4 stretches, each with a few seconds to get into position
//               and then a 30 s hold with a countdown ring. The lilies
//               open a little after each one. A skips ahead, B exits.
//
//  Gestures come from the mirror's camera: thumbs up = A, thumbs down = B,
//  open palm = C, fist = D. The words shown on screen are in CONFIG.gestures.
//
//  Buttons are read as the A, B, C and D keys, so a USB button box / Makey
//  Makey / keyboard-emulating Arduino works as-is. From code you can
//  also call pressA(), pressB() and pressC().
//
//  Developer keys:  H = status line · L = preview LED outline on screen
//                   F = fullscreen · R = change screen rotation
//
//  Sideways monitor: the sketch draws in portrait and turns it 90° so a
//  horizontal monitor can be physically stood on its side. If the image
//  comes out upside down, press R (or change CONFIG.rotation).
//
//  getLedState() → { r, g, b, brightness }  for driving the real LEDs.
//
//  Voice recognition uses the browser's Web Speech API: use Chrome,
//  open the page over https or http://localhost (not file://), and
//  allow the microphone. If voice isn't available, Button A advances.
//
//  Calm and Stretch play CONFIG.music.file (upload it next to sketch.js).
//
//  Everything black stays reflective on a two-way mirror.
// ─────────────────────────────────────────────────────────────

const CONFIG = {
  mirror: { widthIn: 18, heightIn: 24 },   // arch mirror size (rounded top = width / 2)
  // Screen rotation for a monitor stood on its side:
  //   -90 = monitor turned clockwise · 90 = monitor turned counter-clockwise · 0 = no rotation
  rotation: 0,          // the mirror Pi rotates the screen itself (display settings), so no rotation here
  fillScreen: true,     // true = arch stretches to cover the whole screen; false = keep the 18 × 24 shape
  // behind two-way acrylic the picture loses a lot of light: these brighten it.
  // Black stays black (still reflective); everything lit gets brighter.
  screen: {
    brightness: 1,     // 1 = as drawn
    saturation: 1,     // 1 = as drawn; a little extra keeps colours from looking washed out
    minTextAlpha: 0.8,    // faint hint text is drawn at least this opaque (0–1)
  },
  ease: 0.035,           // how gradually lilies / lights change (smaller = slower)
  themeEase: 0.012,      // how gradually the water look changes
  lilyCount: 5,

  idle: {
    affirmationSeconds: 15,
    affirmations: ['I am loved', 'I am successful', 'I am intelligent', 'I am capable', 'I am strong'],
  },
  menuTimeoutSeconds: 60,          // back to idle if nobody presses anything

  // what each input is called on screen (camera gestures on the mirror)
  gestures: { a: 'Thumbs up', b: 'Thumbs down', c: 'Open palm', d: 'Fist' },

  confident: {
    look: 'day',
    // `accept` = words that count as hearing the last word
    affirmations: [
      { text: 'I am loved',       accept: ['loved', 'love', 'loves'] },
      { text: 'I am successful',  accept: ['successful', 'success', 'successfully'] },
      { text: 'I am intelligent', accept: ['intelligent', 'intelligence'] },
      { text: 'I am capable',     accept: ['capable'] },
      { text: 'I am strong',      accept: ['strong', 'stronger'] },
    ],
    finishText: 'Carry this with you today',
    finishSeconds: 8,
  },

  calm: {
    look: 'night',
    rounds: 5,
    phases: [
      { label: 'Inhale', seconds: 4, shape: 'grow' },
      { label: 'Hold',   seconds: 4, shape: 'hold' },
      { label: 'Exhale', seconds: 5, shape: 'shrink' },
    ],
    introText: 'Breathe with the circle',
    introSeconds: 4,
    finishText: 'Well done',
    finishSeconds: 4,
  },

  // third menu option
  stretch: {
    look: 'night',
    introText: 'Let\'s stretch',
    introSeconds: 4,
    getReadySeconds: 5,     // time to get into position
    holdSeconds: 30,        // time to hold each stretch
    list: [
      { name: 'Neck stretch · left',  how: 'Tilt your left ear toward your left shoulder' },
      { name: 'Neck stretch · right', how: 'Tilt your right ear toward your right shoulder' },
      { name: 'Overhead reach',       how: 'Lace your fingers and reach up tall' },
      { name: 'Chest opener',         how: 'Clasp your hands behind you and lift gently' },
    ],
    lightLevel: 0.35,       // soft periwinkle glow, brightening as you go
    finishText: 'Well done, nice and loose',
    finishSeconds: 5,
  },

  led: {
    showOnScreen: false,          // real mirror has physical LEDs (press L to preview)
    confidentStart: [255, 50, 150],    // pink
    confidentEnd:   [255, 175, 30],    // gold
    calm:           [125, 130, 255],   // periwinkle
    count: 180,
    // during any countdown (breathing phases, stretches) the LEDs fill up one
    // step per second and are fully lit when the clock reaches zero
    countdown: {
      enabled: true,
      from: 'both',          // 'both' = climb up both sides of the arch, 'start' = run from one end
      minBrightness: 0.5,    // keep the countdown visible even when the lights have dimmed
    },
    // at start-up, idle and on the menu the lights fade through these colours
    welcome: {
      colors: [
        [70, 110, 255],      // blue
        [255, 255, 255],     // white
        [255, 60, 160],      // pink
        [160, 70, 255],      // purple
      ],
      secondsEach: 4,        // how long each colour shows before fading to the next
      brightness: 0.7,
    },
    // each affirmation said out loud (or skipped with A) blinks the lights
    blink: {
      times: 3,
      seconds: 1.2,          // length of the whole blink
      // colours come from welcome.colors, one after another
    },
  },

  // relaxing music that fades in during these modes (file sits next to sketch.js)
  music: {
    file: 'peaceful-mind.ogg',
    volume: 0.5,            // 0–1
    fadeSeconds: 3,
    states: ['calmIntro', 'calm', 'calmDone', 'stretchIntro', 'stretch', 'stretchDone'],
  },

  font: '"Cormorant Garamond", Georgia, "Times New Roman", serif',
};

// Water looks. Colours are [r, g, b]; water alphas sit next to them.
const THEMES = {
  day: {
    waterMid: [10, 175, 205], waterMidA: 0.7,
    waterBot: [0, 105, 185], waterBotA: 0.95,
    shimmer: [200, 255, 255], shimmerA: 0.45,
    padLight: [60, 215, 95], padDark: [10, 125, 60],
    petalShade: 0.0,
  },
  night: {
    waterMid: [12, 30, 90],   waterMidA: 0.65,
    waterBot: [4, 8, 40],     waterBotA: 0.95,
    shimmer: [110, 160, 255], shimmerA: 0.2,
    padLight: [25, 140, 85],  padDark: [4, 50, 34],
    petalShade: 0.08,
  },
};

// view tilt (how much we look down at the water)
const TILT = 0.5;
const CA = Math.cos(TILT), SA = Math.sin(TILT);

const FLOWER_LAYERS = [
  // closed/open = petal angle from vertical (radians)
  { n: 10, len: 1.00, wid: 0.30, off: 0.0,  closed: 0.30, open: 1.42 },
  { n: 8,  len: 0.86, wid: 0.27, off: 0.5,  closed: 0.20, open: 1.10 },
  { n: 6,  len: 0.66, wid: 0.22, off: 0.25, closed: 0.10, open: 0.72 },
];

const PALETTES = [
  // [middle, tip, base]
  ['#ffe0ef', '#ff3d96', '#ffe48a'],   // hot pink
  ['#fff0f7', '#ff78b8', '#ffec95'],   // bright pink
  ['#f3e2ff', '#b14dff', '#ffe29a'],   // violet
  ['#ffeee4', '#ff6a4a', '#ffe48a'],   // coral
  ['#ffe3f1', '#ff2f86', '#fff0a0'],   // magenta
];

// ── state ────────────────────────────────────────────────────
let state = 'idle';
let stateStart = 0;
let lastInput = 0;
let lastPress = { A: -1, B: -1, C: -1, D: -1 };

let progress = 0, lilyTarget = 0;              // how open the lilies are
let ledBright = 0, ledBrightTarget = 0;        // 0 = off
let ledCol = [255, 140, 185], ledColTarget = [255, 140, 185];
let themeMix = 0, themeTarget = 0;             // 1 = day look, 0 = night look
let theme;

let idleIndex = 0;
let affIndex = 0;
const calm = { round: 0, phase: 0, phaseStart: 0 };
let confUI = 0, calmUI = 0;                    // fade-in of dots / breathing circle
const stretch = { i: 0, holding: false, phaseStart: 0 };
let stretchUI = 0;                             // fade-in of the stretch timer

let showHud = false;
let t = 0;

let arch, ledPts = [];
let VW = 0, VH = 0;     // upright picture size (screen size, swapped when rotated)
let lilies = [], ripples = [], motes = [];
let caption;

// ── setup ────────────────────────────────────────────────────
function setup() {
  createCanvas(windowWidth, windowHeight);
  const scr = CONFIG.screen;
  if (scr && (scr.brightness !== 1 || scr.saturation !== 1)) {
    drawingContext.canvas.style.filter = `brightness(${scr.brightness}) saturate(${scr.saturation})`;
  }
  pixelDensity(Math.min(2, window.devicePixelRatio || 1));
  layout();
  makeLilies();
  caption = new Caption();
  initVoice();
  theme = blendTheme(themeMix);
  setState('idle');
}

function blendTheme(m) {
  const out = {};
  for (const key in THEMES.day) {
    const a = THEMES.night[key], b = THEMES.day[key];
    out[key] = Array.isArray(a) ? mixRGB(a, b, m) : lerp(a, b, m);
  }
  return out;
}

function windowResized() {
  resizeCanvas(windowWidth, windowHeight);
  layout();
}

function layout() {
  // keep the real mirror's proportions (18 × 24 in → 3 : 4)
  const sideways = Math.abs(CONFIG.rotation) === 90;
  VW = sideways ? height : width;          // size of the upright picture
  VH = sideways ? width : height;
  const ratio = CONFIG.mirror.heightIn / CONFIG.mirror.widthIn;
  const pad = CONFIG.led.showOnScreen ? Math.min(VW, VH) * 0.035 : 0;
  let w, h;
  if (CONFIG.fillScreen) {
    w = VW - pad * 2;
    h = VH - pad * 2;
  } else {
    w = Math.min(VW - pad * 2, (VH - pad * 2) / ratio);
    h = w * ratio;
  }
  arch = { x: (VW - w) / 2, y: (VH - h) / 2, w, h, r: w / 2 };
  ledPts = sampleArch(CONFIG.led.count);
}

function makeLilies() {
  const n = CONFIG.lilyCount;
  const order = shuffle([...Array(n).keys()]);   // random bloom order
  lilies = [];
  for (let i = 0; i < n; i++) {
    lilies.push({
      fx: (i + 0.5) / n + random(-0.05, 0.05),
      depth: random(0.1, 0.9),
      size: random(0.85, 1.1),
      delay: (order[i] / n) * 0.4,
      seed: random(1000),
      padAngle: random(Math.PI * 2),
      pal: PALETTES[i % PALETTES.length],
      lp: 0,
    });
  }
  lilies.sort((a, b) => a.depth - b.depth);   // far ones first
}

// ── main loop ────────────────────────────────────────────────
function draw() {
  const dt = Math.min(deltaTime || 16.7, 50);
  const sec = dt / 1000;
  t += sec;

  updateState();
  updateWelcomeLights();

  const k = 1 - Math.pow(1 - CONFIG.ease, dt / 16.67);
  progress = lerp(progress, lilyTarget, k);
  ledBright = lerp(ledBright, ledBrightTarget, k);
  ledCol = mixRGB(ledCol, ledColTarget, k);
  const kt = 1 - Math.pow(1 - CONFIG.themeEase, dt / 16.67);
  themeMix = lerp(themeMix, themeTarget, kt);
  theme = blendTheme(themeMix);

  confUI = lerp(confUI, state === 'confident' ? 1 : 0, k * 2);
  calmUI = lerp(calmUI, state === 'calm' || state === 'calmIntro' ? 1 : 0, k * 2);
  stretchUI = lerp(stretchUI, state === 'stretch' ? 1 : 0, k * 2);

  background(0);
  const ctx = drawingContext;

  push();
  if (CONFIG.rotation === -90) { translate(0, height); rotate(-Math.PI / 2); }
  else if (CONFIG.rotation === 90) { translate(width, 0); rotate(Math.PI / 2); }

  ctx.save();
  archPath(ctx, 0, true);
  ctx.clip();
  drawWater();
  drawRipples();
  for (const L of lilies) updateAndDrawLily(L);
  drawMotes();
  drawFireflies();
  ctx.restore();

  caption.update(sec);
  caption.draw();
  if (confUI > 0.01) drawAffirmationDots(confUI);
  if (calmUI > 0.01) drawBreath(calmUI);
  if (stretchUI > 0.01) drawStretch(stretchUI);

  if (CONFIG.led.showOnScreen) drawLED();
  if (showHud) drawHud();
  pop();
  updateMusic(sec);
}

// ── music ────────────────────────────────────────────────────
let music = null;
function updateMusic(sec) {
  const M = CONFIG.music;
  if (!M || !M.file) return;
  if (!music) {
    music = new Audio(M.file);
    music.loop = true;
    music.volume = 0;
  }
  const want = M.states.includes(state);
  const step = (M.volume / M.fadeSeconds) * sec;
  if (want) {
    if (music.paused) {
      if (music.volume === 0) music.currentTime = 0;     // start each session from the top
      music.play().catch(() => {});                       // browsers may block until a click
    }
    music.volume = Math.min(M.volume, music.volume + step);
  } else if (!music.paused) {
    music.volume = Math.max(0, music.volume - step);
    if (music.volume === 0) music.pause();
  }
}

// ── LED outline (on-screen preview only) ─────────────────────
function drawLED() {
  const ctx = drawingContext;
  const S = arch.w;
  const L = window.getLedState();
  const c = [L.r, L.g, L.b];
  const b = L.brightness;
  if (b < 0.01) return;

  ctx.save();
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  ctx.shadowColor = rgba(c, Math.min(1, b));
  const passes = [
    [S * 0.06, 0.08, S * 0.10],
    [S * 0.022, 0.30, S * 0.04],
    [S * 0.007, 0.85, S * 0.012],
  ];
  for (const [lw, a, blur] of passes) {
    if (L.fill !== null) break;            // countdown: just the lit LEDs below
    archPath(ctx, 0, false);
    ctx.lineWidth = lw;
    ctx.strokeStyle = rgba(c, a * b);
    ctx.shadowBlur = blur * (0.4 + 0.6 * b);
    ctx.stroke();
  }
  ctx.shadowBlur = 0;
  const core = mixRGB(c, [255, 255, 255], 0.55);
  const rad = S * 0.0045;
  for (let i = 0; i < ledPts.length; i++) {
    if (!ledLit(i, ledPts.length, L.fill, L.from)) continue;
    const shimmer = 0.75 + 0.25 * Math.sin(i * 0.3 - t * 2.2);
    ctx.fillStyle = rgba(core, Math.min(1, b * shimmer));
    ctx.beginPath();
    ctx.arc(ledPts[i][0], ledPts[i][1], rad, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

// ── arch geometry ────────────────────────────────────────────
function archPath(ctx, inset, close) {
  const { x, y, w, h, r } = arch;
  const cy = y + r;
  ctx.beginPath();
  ctx.moveTo(x + inset, y + h);
  ctx.lineTo(x + inset, cy);
  ctx.arc(x + w / 2, cy, r - inset, Math.PI, 0);
  ctx.lineTo(x + w - inset, y + h);
  if (close) ctx.closePath();
}

function sampleArch(n) {
  const { x, y, w, h, r } = arch;
  const side = h - r, arcLen = Math.PI * r, total = side * 2 + arcLen;
  const pts = [];
  for (let i = 0; i < n; i++) {
    const s = (i / (n - 1)) * total;
    if (s < side) pts.push([x, y + h - s]);
    else if (s < side + arcLen) {
      const a = Math.PI + (s - side) / r;
      pts.push([x + r + r * Math.cos(a), y + r + r * Math.sin(a)]);
    } else pts.push([x + w, y + r + (s - side - arcLen)]);
  }
  return pts;
}
// ── water ────────────────────────────────────────────────────
function waterTop() { return arch.y + arch.h * 0.74; }

function drawWater() {
  const ctx = drawingContext;
  const top = waterTop(), bot = arch.y + arch.h, S = arch.w;
  const b = ledBright;      // LED light reflected in the water
  const c = ledCol;

  const g = ctx.createLinearGradient(0, top - S * 0.06, 0, bot);
  g.addColorStop(0, rgba(theme.waterMid, 0));
  g.addColorStop(0.3, rgba(theme.waterMid, theme.waterMidA));
  g.addColorStop(1, rgba(theme.waterBot, theme.waterBotA));
  ctx.fillStyle = g;
  ctx.fillRect(arch.x, top - S * 0.06, arch.w, bot - top + S * 0.06);

  // LED light reflected in the water
  const g2 = ctx.createLinearGradient(0, top, 0, bot);
  g2.addColorStop(0, rgba(c, 0));
  g2.addColorStop(1, rgba(c, lerp(0.04, 0.12, themeMix) * b));
  ctx.fillStyle = g2;
  ctx.fillRect(arch.x, top, arch.w, bot - top);

  // shimmer lines
  ctx.lineWidth = 1;
  for (let i = 0; i < 26; i++) {
    const d = i / 26;
    const yy = top + Math.pow(d, 1.4) * (bot - top);
    const w = arch.w * (0.05 + 0.3 * noise(i, t * 0.25));
    const xx = arch.x + arch.w * (0.5 + (noise(i * 3.1, t * 0.15) - 0.5) * 1.1);
    ctx.strokeStyle = rgba(mixRGB(theme.shimmer, c, 0.3), theme.shimmerA * (0.4 + d));
    ctx.beginPath();
    ctx.moveTo(xx - w / 2, yy);
    ctx.lineTo(xx + w / 2, yy);
    ctx.stroke();
  }

  // DAY: sun glints sparkling on the surface
  if (themeMix > 0.02) {
    for (let i = 0; i < 34; i++) {
      const gx = arch.x + arch.w * noise(i * 7.3, t * 0.05);
      const gy = top + (bot - top) * (0.1 + 0.85 * noise(i * 2.1 + 50, t * 0.04));
      const tw = Math.max(0, Math.sin(t * 3 + i * 1.7));
      const a = themeMix * tw * tw * 0.9;
      if (a < 0.02) continue;
      const r = S * 0.006 * (0.5 + tw);
      ctx.fillStyle = `rgba(255,255,240,${a})`;
      ctx.beginPath();
      ctx.moveTo(gx - r * 2.5, gy); ctx.lineTo(gx, gy - r * 0.6);
      ctx.lineTo(gx + r * 2.5, gy); ctx.lineTo(gx, gy + r * 0.6);
      ctx.fill();
    }
  }

  // NIGHT: a moonlight path across the water
  const nightA = 1 - themeMix;
  if (nightA > 0.02) {
    const mx = arch.x + arch.w * 0.72;
    for (let i = 0; i < 18; i++) {
      const d = i / 18;
      const yy = top + Math.pow(d, 1.3) * (bot - top);
      const w = arch.w * (0.02 + 0.07 * d) * (0.6 + 0.8 * noise(i * 4.2, t * 0.5));
      const xx = mx + (noise(i * 9.1, t * 0.3) - 0.5) * arch.w * 0.05;
      ctx.strokeStyle = `rgba(215,225,255,${nightA * 0.35 * (1 - d * 0.6)})`;
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      ctx.moveTo(xx - w / 2, yy);
      ctx.lineTo(xx + w / 2, yy);
      ctx.stroke();
    }
  }
}

// NIGHT: a few fireflies drifting above the water
function drawFireflies() {
  const nightA = 1 - themeMix;
  if (nightA < 0.02) return;
  const ctx = drawingContext;
  const top = waterTop(), S = arch.w;
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 9; i++) {
    const fx = arch.x + arch.w * (0.05 + 0.9 * noise(i * 13.7, t * 0.06));
    const fy = top - S * 0.02 - S * 0.28 * noise(i * 5.3 + 99, t * 0.07);
    const blink = Math.max(0, Math.sin(t * 1.3 + i * 2.4));
    const a = nightA * blink;
    if (a < 0.02) continue;
    const g = ctx.createRadialGradient(fx, fy, 0, fx, fy, S * 0.025);
    g.addColorStop(0, `rgba(230,255,150,${0.8 * a})`);
    g.addColorStop(1, 'rgba(230,255,150,0)');
    ctx.fillStyle = g;
    ctx.fillRect(fx - S * 0.025, fy - S * 0.025, S * 0.05, S * 0.05);
  }
  ctx.restore();
}

function spawnRipple(x, y, s) {
  ripples.push({ x, y, r: s * 0.3, max: s * 3, a: 1 });
}

function drawRipples() {
  const ctx = drawingContext;
  ctx.lineWidth = 1.2;
  for (let i = ripples.length - 1; i >= 0; i--) {
    const R = ripples[i];
    R.r += (R.max - R.r) * 0.015 + 0.15;
    R.a -= 0.006;
    if (R.a <= 0) { ripples.splice(i, 1); continue; }
    ctx.strokeStyle = `rgba(200,230,245,${0.35 * R.a})`;
    ctx.beginPath();
    ctx.ellipse(R.x, R.y, R.r, R.r * SA * 0.8, 0, 0, Math.PI * 2);
    ctx.stroke();
  }
}

// ── lilies ───────────────────────────────────────────────────
function lilyPos(L) {
  const top = waterTop(), bot = arch.y + arch.h;
  const s = arch.w * 0.085 * L.size * (0.8 + 0.4 * L.depth);
  const x = arch.x + arch.w * (L.fx + 0.025 * Math.sin(t * 0.15 + L.seed));
  const y = top + (bot - top) * (0.25 + 0.55 * L.depth) + Math.sin(t * 0.9 + L.seed) * s * 0.04;
  return { x, y, s };
}

function updateAndDrawLily(L) {
  // stagger: each lily opens over its own slice of the overall progress
  L.lp = constrain((progress - L.delay) / 0.6, 0, 1);
  const e = easeInOut(L.lp);
  const { x, y, s } = lilyPos(L);
  const ctx = drawingContext;

  if (random() < 0.004) spawnRipple(x, y, s);
  if (e > 0.5 && random() < 0.05 * e) {
    motes.push({ x: x + random(-s * 0.3, s * 0.3), y: y - s * 0.3, vy: -random(0.2, 0.6), vx: random(-0.15, 0.15), life: 1, r: random(0.8, 2) });
  }

  // soft glow under an open flower
  if (e > 0.02) {
    const pinkish = hexToRGB(L.pal[1]);
    const g = ctx.createRadialGradient(x, y - s * 0.3, 0, x, y - s * 0.3, s * 2.4);
    g.addColorStop(0, rgba(pinkish, lerp(0.22, 0.35, themeMix) * e));
    g.addColorStop(1, rgba(pinkish, 0));
    ctx.fillStyle = g;
    ctx.fillRect(x - s * 2.5, y - s * 2.8, s * 5, s * 5);
  }

  drawPad(L, x, y, s);

  // build petals in 3D, sort back-to-front, project
  const items = [];
  const rot = L.seed + t * 0.03;
  FLOWER_LAYERS.forEach((ly, li) => {
    for (let i = 0; i < ly.n; i++) {
      const th = rot + ((i + ly.off) / ly.n) * Math.PI * 2;
      const jitter = (noise(L.seed + li * 10 + i) * 2 - 1) * 0.12;
      const phi = lerp(ly.closed, ly.open, e) + jitter * e + 0.02 * Math.sin(t * 1.4 + i + li);
      const len = s * ly.len * (0.78 + 0.22 * e);
      const wid = s * ly.wid * (0.7 + 0.3 * e);
      const dx = Math.sin(phi) * Math.cos(th);
      const dy = Math.cos(phi);
      const dz = Math.sin(phi) * Math.sin(th);
      items.push({ z: dz * len * 0.5, dx, dy, dz, th, len, wid });
    }
  });
  items.push({ z: 0, center: true });
  items.sort((a, b) => a.z - b.z);

  ctx.save();
  ctx.translate(x, y - s * 0.06);
  for (const it of items) {
    if (it.center) drawCenter(s, e);
    else drawPetal(it, L, e);
  }
  ctx.restore();
}

function proj(x, y, z) {
  return [x, -y * CA + z * SA];
}

function drawPetal(p, L, e) {
  const ctx = drawingContext;
  const { dx, dy, dz, th, len: Ln, wid: W } = p;
  const sx = -Math.sin(th), sz = Math.cos(th);
  const cup = Ln * 0.12 * e;
  const pt = (a, side, lift) => proj(dx * a * Ln + sx * side, dy * a * Ln + lift, dz * a * Ln + sz * side);

  const base = pt(0.04, 0, 0);
  const tip = pt(1, 0, 0);
  const c1a = pt(0.3, W, cup), c2a = pt(0.85, W * 0.55, cup * 0.6);
  const c1b = pt(0.3, -W, cup), c2b = pt(0.85, -W * 0.55, cup * 0.6);

  ctx.beginPath();
  ctx.moveTo(base[0], base[1]);
  ctx.bezierCurveTo(c1a[0], c1a[1], c2a[0], c2a[1], tip[0], tip[1]);
  ctx.bezierCurveTo(c2b[0], c2b[1], c1b[0], c1b[1], base[0], base[1]);
  ctx.closePath();

  const g = ctx.createLinearGradient(base[0], base[1], tip[0], tip[1]);
  g.addColorStop(0, L.pal[2]);
  g.addColorStop(0.3, L.pal[0]);
  g.addColorStop(1, L.pal[1]);
  ctx.fillStyle = g;
  ctx.fill();

  // back petals a little darker for depth
  const shade = 0.28 * (0.5 - dz * 0.5) + theme.petalShade;
  ctx.fillStyle = `rgba(25,10,45,${shade})`;
  ctx.fill();

  ctx.strokeStyle = 'rgba(255,255,255,0.35)';
  ctx.lineWidth = 0.8;
  ctx.stroke();

  // centre vein
  const v0 = pt(0.1, 0, cup * 0.5), v1 = pt(0.85, 0, cup * 0.3);
  ctx.strokeStyle = 'rgba(255,255,255,0.25)';
  ctx.beginPath();
  ctx.moveTo(v0[0], v0[1]);
  ctx.lineTo(v1[0], v1[1]);
  ctx.stroke();
}

function drawCenter(s, e) {
  const ctx = drawingContext;
  const r = s * 0.16;
  const lift = s * 0.08 * e;

  if (e > 0.05) {
    const g = ctx.createRadialGradient(0, -lift, 0, 0, -lift, r * 3);
    g.addColorStop(0, `rgba(255,200,40,${0.7 * e})`);
    g.addColorStop(1, 'rgba(255,200,40,0)');
    ctx.fillStyle = g;
    ctx.fillRect(-r * 3, -lift - r * 3, r * 6, r * 6);
  }

  ctx.fillStyle = '#ffae00';
  ctx.beginPath();
  ctx.ellipse(0, -lift * 0.5, r, r * SA, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = '#ffe04a';
  for (let k = 0; k < 16; k++) {
    const a = (k / 16) * Math.PI * 2;
    const px = Math.cos(a) * r * 0.85;
    const py = Math.sin(a) * r * 0.85 * SA - lift;
    ctx.beginPath();
    ctx.arc(px, py, s * 0.022, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawPad(L, x, y, s) {
  const ctx = drawingContext;
  const pr = s * 1.55;
  const a0 = L.padAngle + Math.sin(t * 0.2 + L.seed) * 0.1;

  ctx.save();
  ctx.translate(x, y + s * 0.05);
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.ellipse(0, 0, pr, pr * SA, 0, a0 + 0.32, a0 + Math.PI * 2 - 0.04);
  ctx.closePath();

  const g = ctx.createRadialGradient(-pr * 0.25, -pr * 0.1 * SA, 0, 0, 0, pr);
  g.addColorStop(0, rgba(theme.padLight, 1));
  g.addColorStop(1, rgba(theme.padDark, 1));
  ctx.fillStyle = g;
  ctx.fill();
  ctx.strokeStyle = 'rgba(140,210,160,0.35)';
  ctx.lineWidth = 1;
  ctx.stroke();

  ctx.strokeStyle = 'rgba(160,220,170,0.14)';
  for (let k = 1; k < 9; k++) {
    const a = a0 + 0.32 + (k / 9) * (Math.PI * 2 - 0.36);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(Math.cos(a) * pr * 0.9, Math.sin(a) * pr * 0.9 * SA);
    ctx.stroke();
  }
  ctx.restore();
}

function drawMotes() {
  const ctx = drawingContext;
  ctx.save();
  ctx.globalCompositeOperation = 'lighter';
  for (let i = motes.length - 1; i >= 0; i--) {
    const m = motes[i];
    m.x += m.vx + Math.sin(t * 2 + m.y * 0.03) * 0.15;
    m.y += m.vy;
    m.life -= 0.005;
    if (m.life <= 0) { motes.splice(i, 1); continue; }
    ctx.fillStyle = `rgba(255,170,90,${0.18 * m.life})`;
    ctx.beginPath(); ctx.arc(m.x, m.y, m.r * 4, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = `rgba(255,225,140,${0.9 * m.life})`;
    ctx.beginPath(); ctx.arc(m.x, m.y, m.r, 0, Math.PI * 2); ctx.fill();
  }
  ctx.restore();
}

// ── state machine ────────────────────────────────────────────
function stateTime() { return t - stateStart; }

function setState(s) {
  state = s;
  stateStart = t;
  lastInput = t;

  if (s === 'idle' || s === 'menu') {
    lilyTarget = 0;
    ledBrightTarget = CONFIG.led.welcome.brightness;   // colours set in updateWelcomeLights()
    themeTarget = 0;
    stopListening();
  } else if (s === 'confident') {
    affIndex = 0;
    lilyTarget = 0;                       // lilies start closed
    ledBrightTarget = 0;                  // lights start off
    ledColTarget = CONFIG.led.confidentStart.slice();
    if (ledBright < 0.02) ledCol = ledColTarget.slice();
    themeTarget = CONFIG.confident.look === 'day' ? 1 : 0;
    startListening();
  } else if (s === 'confidentDone') {
    stopListening();
  } else if (s === 'calmIntro') {
    lilyTarget = 1;                       // lilies start open
    ledBrightTarget = 1;                  // lights start on
    ledColTarget = CONFIG.led.calm.slice();
    if (ledBright < 0.02) ledCol = ledColTarget.slice();
    themeTarget = CONFIG.calm.look === 'day' ? 1 : 0;
    stopListening();
  } else if (s === 'calm') {
    calm.round = 0;
    calm.phase = 0;
    calm.phaseStart = t;
  } else if (s === 'stretchIntro') {
    lilyTarget = 0;                       // lilies start closed, open with each stretch
    ledColTarget = CONFIG.led.calm.slice();
    if (ledBright < 0.02) ledCol = ledColTarget.slice();
    ledBrightTarget = CONFIG.stretch.lightLevel;
    themeTarget = CONFIG.stretch.look === 'day' ? 1 : 0;
    stopListening();
  } else if (s === 'stretch') {
    stretch.i = 0;
    stretch.holding = false;
    stretch.phaseStart = t;
  } else if (s === 'calmDone') {
    lilyTarget = 0;
    ledBrightTarget = 0;
  } else if (s === 'stretchDone') {
    ledBrightTarget = 0;
  }
}

function updateState() {
  const C = CONFIG.confident, K = CONFIG.calm, G = CONFIG.gestures;

  if (state === 'idle') {
    const list = CONFIG.idle.affirmations;
    idleIndex = Math.floor(stateTime() / CONFIG.idle.affirmationSeconds) % list.length;
    caption.set('idle-' + idleIndex, [
      { text: list[idleIndex], size: 0.08, y: 0.38 },
      { text: G.a + ' to begin', size: 0.03, y: 0.5, a: 0.45, italic: true },
    ]);
  }

  else if (state === 'menu') {
    if (t - lastInput > CONFIG.menuTimeoutSeconds) return setState('idle');
    caption.set('menu', [
      { text: 'How would you like to feel?', size: 0.042, y: 0.24, a: 0.7, italic: true },
      { text: 'Confident', size: 0.068, y: 0.33 },
      { text: G.d, size: 0.028, y: 0.375, a: 0.55, italic: true },
      { text: 'Calm', size: 0.068, y: 0.45 },
      { text: G.a, size: 0.028, y: 0.495, a: 0.55, italic: true },
      { text: 'Stretch', size: 0.068, y: 0.57 },
      { text: G.c, size: 0.028, y: 0.615, a: 0.55, italic: true },
    ]);
  }

  else if (state === 'confident') {
    const aff = C.affirmations[affIndex];
    const voiceOK = voice.supported && !voice.blocked;
    caption.set('conf-' + affIndex + (voiceOK ? '' : '-novoice'), [
      { text: aff.text, size: 0.085, y: 0.38 },
      { text: voiceOK ? 'Say it out loud' : 'Say it out loud, then ' + G.a.toLowerCase(), size: 0.03, y: 0.47, a: 0.5, italic: true },
      { text: G.a + ' next     ·     ' + G.b + ' exit', size: 0.024, y: 0.64, a: 0.3 },
    ]);
  }

  else if (state === 'confidentDone') {
    caption.set('conf-done', [
      { text: C.finishText, size: 0.06, y: 0.38, italic: true },
    ]);
    if (stateTime() > C.finishSeconds) setState('menu');
  }

  else if (state === 'calmIntro') {
    caption.set('calm-intro', [
      { text: K.introText, size: 0.05, y: 0.2, italic: true },
      { text: G.b + ' to stop', size: 0.024, y: 0.66, a: 0.3 },
    ]);
    if (stateTime() > K.introSeconds) setState('calm');
  }

  else if (state === 'calm') {
    let ph = K.phases[calm.phase];
    if (t - calm.phaseStart >= ph.seconds) {
      calm.phaseStart += ph.seconds;
      calm.phase++;
      if (calm.phase >= K.phases.length) {
        calm.phase = 0;
        calm.round++;
        // after each full breath: lilies close a little, lights dim a little
        const left = 1 - calm.round / K.rounds;
        lilyTarget = left;
        ledBrightTarget = left;
        rippleAll();
        if (calm.round >= K.rounds) return setState('calmDone');
      }
      ph = K.phases[calm.phase];
    }
    caption.set('calm-' + calm.phase, [
      { text: ph.label, size: 0.06, y: 0.2 },
      { text: G.b + ' to stop', size: 0.024, y: 0.66, a: 0.3 },
    ]);
  }

  else if (state === 'stretchIntro') {
    const S = CONFIG.stretch;
    caption.set('stretch-intro', [
      { text: S.introText, size: 0.06, y: 0.38, italic: true },
      { text: G.b + ' to stop', size: 0.024, y: 0.66, a: 0.3 },
    ]);
    if (stateTime() > S.introSeconds) setState('stretch');
  }

  else if (state === 'stretch') {
    const S = CONFIG.stretch;
    const limit = stretch.holding ? S.holdSeconds : S.getReadySeconds;
    if (t - stretch.phaseStart >= limit) nextStretchStep();
    if (state !== 'stretch') return;
    const st = S.list[stretch.i];
    caption.set('stretch-' + stretch.i + (stretch.holding ? '-hold' : '-ready'), [
      { text: stretch.holding ? st.name : 'Next · ' + st.name, size: stretch.holding ? 0.06 : 0.05, y: 0.17 },
      { text: stretch.holding ? 'Hold it, keep breathing' : st.how, size: 0.03, y: 0.235, a: 0.6, italic: true },
      { text: G.a + ' skip     ·     ' + G.b + ' stop', size: 0.024, y: 0.7, a: 0.3 },
    ]);
  }

  else if (state === 'stretchDone') {
    caption.set('stretch-done', [
      { text: CONFIG.stretch.finishText, size: 0.06, y: 0.38, italic: true },
    ]);
    if (stateTime() > CONFIG.stretch.finishSeconds) setState('menu');
  }

  else if (state === 'calmDone') {
    caption.set('calm-done', [
      { text: K.finishText, size: 0.07, y: 0.38, italic: true },
    ]);
    if (stateTime() > K.finishSeconds) setState('menu');
  }
}

function advanceAffirmation() {
  if (state !== 'confident') return;
  const n = CONFIG.confident.affirmations.length;
  const W = CONFIG.led.welcome.colors;
  ledBlink.color = W[affIndex % W.length];
  ledBlink.start = t;
  affIndex++;
  const f = affIndex / n;
  lilyTarget = f;
  ledBrightTarget = f;
  ledColTarget = mixRGB(CONFIG.led.confidentStart, CONFIG.led.confidentEnd, f);
  rippleAll();
  voice.cooldownUntil = t + 0.8;
  if (affIndex >= n) setState('confidentDone');
}

// get ready → hold → next stretch's get ready → … → done
function nextStretchStep() {
  if (state !== 'stretch') return;
  stretch.phaseStart = t;
  if (!stretch.holding) {
    stretch.holding = true;
    return;
  }
  stretch.holding = false;
  stretch.i++;
  const f = stretch.i / CONFIG.stretch.list.length;
  lilyTarget = f;
  ledBrightTarget = lerp(CONFIG.stretch.lightLevel, 1, f);
  rippleAll();
  if (stretch.i >= CONFIG.stretch.list.length) setState('stretchDone');
}

function rippleAll() {
  for (const L of lilies) {
    const { x, y, s } = lilyPos(L);
    spawnRipple(x, y, s);
  }
}

// ── buttons ──────────────────────────────────────────────────
function pressA() {
  if (t - lastPress.A < 0.3) return;      // ignore key-repeat / bounce
  lastPress.A = t;
  lastInput = t;
  if (state === 'idle') setState('menu');
  else if (state === 'menu') setState('calmIntro');      // thumbs up on the menu = Calm
  else if (state === 'confident') advanceAffirmation();
  else if (state === 'confidentDone') setState('menu');
  else if (state === 'stretch') nextStretchStep();
  else if (state === 'stretchDone') setState('menu');
}

function pressB() {
  if (t - lastPress.B < 0.3) return;
  lastPress.B = t;
  lastInput = t;
  if (state !== 'idle' && state !== 'menu') setState('menu');   // exit / stop
}

// fist: wakes the mirror, and on the menu chooses Confident
function pressD() {
  if (t - lastPress.D < 0.3) return;
  lastPress.D = t;
  lastInput = t;
  if (state === 'idle') setState('menu');
  else if (state === 'menu') setState('confident');
}

function pressC() {
  if (t - lastPress.C < 0.3) return;
  lastPress.C = t;
  lastInput = t;
  if (state === 'idle') setState('menu');
  else if (state === 'menu') setState('stretchIntro');
}

function keyPressed() {
  const k = typeof key === 'string' ? key.toLowerCase() : '';
  if (k === 'a') pressA();
  else if (k === 'b') pressB();
  else if (k === 'c') pressC();
  else if (k === 'd') pressD();
  else if (k === 'h') showHud = !showHud;
  else if (k === 'l') { CONFIG.led.showOnScreen = !CONFIG.led.showOnScreen; layout(); }
  else if (k === 'f') fullscreen(!fullscreen());
  else if (k === 'r') {
    CONFIG.rotation = CONFIG.rotation === -90 ? 90 : CONFIG.rotation === 90 ? 0 : -90;
    layout();
  }
  return false;
}

window.pressA = pressA;
window.pressB = pressB;
window.pressC = pressC;
window.pressD = pressD;

// Current colour/brightness for the real LED strip, e.g. to send to an
// Arduino over Web Serial. brightness 0 = off, 1 = full.
// blink after each affirmation: on/off `times` times in `ledBlink.color`
const ledBlink = { start: -100, color: [255, 255, 255] };
function blinkLevel() {
  const B = CONFIG.led.blink;
  const el = t - ledBlink.start;
  if (el < 0 || el >= B.seconds) return null;
  return Math.floor((el / B.seconds) * B.times * 2) % 2 === 0 ? 1 : 0;
}

// idle / menu: fade through the welcome colours
function updateWelcomeLights() {
  if (state !== 'idle' && state !== 'menu') return;
  const W = CONFIG.led.welcome;
  ledColTarget = W.colors[Math.floor(t / W.secondsEach) % W.colors.length].slice();
  ledBrightTarget = W.brightness;
}

window.getLedState = () => {
  const blink = blinkLevel();
  if (blink !== null) {
    const c = ledBlink.color;
    return { r: c[0], g: c[1], b: c[2], brightness: blink, fill: null, from: CONFIG.led.countdown.from };
  }
  const fill = ledCountdown();
  const b = fill === null ? ledBright : Math.max(ledBright, CONFIG.led.countdown.minBrightness);
  return {
    r: Math.round(ledCol[0]), g: Math.round(ledCol[1]), b: Math.round(ledCol[2]),
    brightness: +Math.max(0, b).toFixed(3),
    fill,                                  // null = whole strip, else 0–1 of the strip lit
    from: CONFIG.led.countdown.from,
  };
};

// How much of the current countdown is done, in whole seconds: with 4 s left
// of a 4 s phase 1/4 of the strip is lit, with 1 s left all of it. null when
// no clock is running.
function ledCountdown() {
  if (!CONFIG.led.countdown.enabled) return null;
  let total, el;
  if (state === 'calm') {
    total = CONFIG.calm.phases[calm.phase].seconds;
    el = t - calm.phaseStart;
  } else if (state === 'stretch') {
    total = stretch.holding ? CONFIG.stretch.holdSeconds : CONFIG.stretch.getReadySeconds;
    el = t - stretch.phaseStart;
  } else {
    return null;
  }
  return +(Math.min(total, Math.floor(Math.max(0, el)) + 1) / total).toFixed(3);
}

// is LED i of n lit for this countdown fill?
function ledLit(i, n, fill, from) {
  if (fill === null) return true;
  if (from === 'both') {
    const half = (fill * n) / 2;
    return i < half || i >= n - half;
  }
  return i < fill * n;
}

// ── voice recognition (Web Speech API) ───────────────────────
const voice = {
  supported: false, blocked: false, want: false, listening: false,
  from: 0, heard: '', error: '', cooldownUntil: 0,
};
let rec = null;

function initVoice() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return;
  voice.supported = true;
  rec = new SR();
  rec.continuous = true;
  rec.interimResults = true;
  rec.lang = 'en-US';

  rec.onstart = () => { voice.listening = true; voice.from = 0; };
  rec.onresult = (ev) => {
    if (state !== 'confident' || t < voice.cooldownUntil) return;
    const aff = CONFIG.confident.affirmations[affIndex];
    if (!aff) return;
    for (let i = Math.max(ev.resultIndex, voice.from); i < ev.results.length; i++) {
      const said = ev.results[i][0].transcript.toLowerCase();
      voice.heard = said;
      const words = said.split(/[^a-z']+/).filter(Boolean);
      if (words.some((w) => aff.accept.includes(w))) {
        voice.from = i + 1;            // don't re-use this phrase for the next affirmation
        advanceAffirmation();
        break;
      }
    }
  };
  rec.onerror = (e) => {
    voice.error = e.error;
    if (e.error === 'not-allowed' || e.error === 'service-not-allowed' || e.error === 'audio-capture') {
      voice.blocked = true;
    }
  };
  rec.onend = () => {
    voice.listening = false;
    if (voice.want && !voice.blocked) setTimeout(() => { if (voice.want) safeStart(); }, 250);
  };
}

function safeStart() { try { rec.start(); } catch (_) { /* already running */ } }
function startListening() { if (!rec) return; voice.want = true; voice.from = 0; safeStart(); }
function stopListening() { voice.want = false; if (rec) { try { rec.stop(); } catch (_) {} } }

// ── text & UI ────────────────────────────────────────────────
class Caption {
  constructor() { this.curKey = null; this.curLines = null; this.wantKey = null; this.wantLines = null; this.a = 0; }
  set(key, lines) { if (key !== this.wantKey) { this.wantKey = key; this.wantLines = lines; } }
  update(sec) {
    if (this.curKey !== this.wantKey) {
      this.a -= sec * 2.5;                 // fade out…
      if (this.a <= 0) { this.a = 0; this.curKey = this.wantKey; this.curLines = this.wantLines; }
    } else {
      this.a = Math.min(1, this.a + sec * 1.6);   // …then fade in
    }
  }
  draw() {
    if (!this.curLines || this.a <= 0) return;
    const ctx = drawingContext;
    const glow = mixRGB([190, 180, 255], ledCol, Math.min(1, ledBright));
    ctx.save();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (const ln of this.curLines) {
      const size = arch.w * ln.size;
      const a = this.a * Math.max(ln.a === undefined ? 1 : ln.a, CONFIG.screen ? CONFIG.screen.minTextAlpha : 0);
      ctx.font = `${ln.italic ? 'italic ' : ''}${Math.round(size)}px ${CONFIG.font}`;
      ctx.shadowColor = rgba(glow, 0.7 * a);
      ctx.shadowBlur = size * 0.45;
      ctx.fillStyle = `rgba(255,255,255,${a})`;
      ctx.fillText(ln.text, arch.x + arch.w / 2, arch.y + arch.h * ln.y);
    }
    ctx.restore();
  }
}

function drawAffirmationDots(alpha) {
  const ctx = drawingContext;
  const n = CONFIG.confident.affirmations.length;
  const cx = arch.x + arch.w / 2, y = arch.y + arch.h * 0.55;
  const gap = arch.w * 0.05, r = arch.w * 0.009;
  ctx.save();
  for (let i = 0; i < n; i++) {
    const x = cx + (i - (n - 1) / 2) * gap;
    const done = i < affIndex, current = i === affIndex;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    if (done) {
      ctx.shadowColor = rgba(ledCol, alpha);
      ctx.shadowBlur = r * 3;
      ctx.fillStyle = rgba(mixRGB(ledCol, [255, 255, 255], 0.4), alpha);
      ctx.fill();
    } else {
      ctx.shadowBlur = 0;
      ctx.strokeStyle = `rgba(255,255,255,${alpha * (current ? 0.6 + 0.3 * Math.sin(t * 3) : 0.3)})`;
      ctx.lineWidth = 1.2;
      ctx.stroke();
    }
  }
  ctx.restore();
}

function drawBreath(alpha) {
  const ctx = drawingContext;
  const K = CONFIG.calm;
  const cx = arch.x + arch.w / 2, cy = arch.y + arch.h * 0.42;
  const rMin = arch.w * 0.1, rMax = arch.w * 0.2;
  const col = CONFIG.led.calm;

  let r = rMin, frac = 0, remaining = null;
  if (state === 'calm') {
    const ph = K.phases[calm.phase];
    const el = t - calm.phaseStart;
    frac = constrain(el / ph.seconds, 0, 1);
    remaining = Math.max(1, Math.ceil(ph.seconds - el));
    if (ph.shape === 'grow') r = lerp(rMin, rMax, easeInOut(frac));
    else if (ph.shape === 'shrink') r = lerp(rMax, rMin, easeInOut(frac));
    else r = rMax * (1 + 0.01 * Math.sin(t * 4));
  }

  ctx.save();
  // soft filled circle
  const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
  g.addColorStop(0, rgba(col, 0.04 * alpha));
  g.addColorStop(1, rgba(col, 0.22 * alpha));
  ctx.fillStyle = g;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();

  // ring
  ctx.shadowColor = rgba(col, 0.9 * alpha);
  ctx.shadowBlur = arch.w * 0.03;
  ctx.strokeStyle = rgba(mixRGB(col, [255, 255, 255], 0.35), 0.85 * alpha);
  ctx.lineWidth = arch.w * 0.005;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();

  if (remaining !== null) {
    // countdown arc just outside the ring
    ctx.shadowBlur = 0;
    ctx.strokeStyle = rgba([255, 255, 255], 0.5 * alpha);
    ctx.lineWidth = arch.w * 0.003;
    ctx.beginPath();
    ctx.arc(cx, cy, r + arch.w * 0.02, -Math.PI / 2, -Math.PI / 2 + (1 - frac) * Math.PI * 2);
    ctx.stroke();

    // number
    const size = arch.w * 0.09;
    ctx.font = `${Math.round(size)}px ${CONFIG.font}`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.shadowColor = rgba(col, 0.8 * alpha);
    ctx.shadowBlur = size * 0.4;
    ctx.fillStyle = `rgba(255,255,255,${alpha})`;
    ctx.fillText(String(remaining), cx, cy);
  }

  // round dots
  const dy = cy + rMax + arch.w * 0.07;
  const gap = arch.w * 0.045, dr = arch.w * 0.008;
  ctx.shadowBlur = 0;
  for (let i = 0; i < K.rounds; i++) {
    const x = cx + (i - (K.rounds - 1) / 2) * gap;
    ctx.beginPath(); ctx.arc(x, dy, dr, 0, Math.PI * 2);
    if (i < calm.round && state === 'calm') {
      ctx.fillStyle = rgba(col, 0.9 * alpha); ctx.fill();
    } else {
      const cur = state === 'calm' && i === calm.round;
      ctx.strokeStyle = `rgba(255,255,255,${alpha * (cur ? 0.7 : 0.3)})`;
      ctx.lineWidth = 1.2; ctx.stroke();
    }
  }
  ctx.restore();
}

function drawStretch(alpha) {
  const ctx = drawingContext;
  const S = CONFIG.stretch;
  const cx = arch.x + arch.w / 2, cy = arch.y + arch.h * 0.45;
  const r = arch.w * 0.14;
  const col = CONFIG.led.calm;
  const n = S.list.length;

  const limit = stretch.holding ? S.holdSeconds : S.getReadySeconds;
  const el = state === 'stretch' ? t - stretch.phaseStart : 0;
  const frac = constrain(el / limit, 0, 1);
  const remaining = Math.max(1, Math.ceil(limit - el));

  ctx.save();
  // faint track, then the time left as a glowing arc
  ctx.strokeStyle = rgba([255, 255, 255], 0.12 * alpha);
  ctx.lineWidth = arch.w * 0.004;
  ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.stroke();

  const ringA = stretch.holding ? 0.9 : 0.45;
  ctx.shadowColor = rgba(col, ringA * alpha);
  ctx.shadowBlur = arch.w * 0.025;
  ctx.strokeStyle = rgba(mixRGB(col, [255, 255, 255], 0.35), ringA * alpha);
  ctx.lineWidth = arch.w * (stretch.holding ? 0.006 : 0.004);
  ctx.beginPath();
  ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + (1 - frac) * Math.PI * 2);
  ctx.stroke();

  // seconds left (smaller while getting into position)
  const size = arch.w * (stretch.holding ? 0.1 : 0.065);
  ctx.font = `${stretch.holding ? '' : 'italic '}${Math.round(size)}px ${CONFIG.font}`;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.shadowColor = rgba(col, 0.8 * alpha);
  ctx.shadowBlur = size * 0.4;
  ctx.fillStyle = `rgba(255,255,255,${alpha * (stretch.holding ? 1 : 0.7)})`;
  ctx.fillText(String(remaining), cx, cy);

  // one dot per stretch
  const dy = cy + r + arch.w * 0.07;
  const gap = arch.w * 0.045, dr = arch.w * 0.008;
  ctx.shadowBlur = 0;
  for (let i = 0; i < n; i++) {
    const x = cx + (i - (n - 1) / 2) * gap;
    ctx.beginPath(); ctx.arc(x, dy, dr, 0, Math.PI * 2);
    if (i < stretch.i) {
      ctx.fillStyle = rgba(col, 0.9 * alpha); ctx.fill();
    } else {
      const cur = i === stretch.i;
      ctx.strokeStyle = `rgba(255,255,255,${alpha * (cur ? 0.6 + 0.3 * Math.sin(t * 3) : 0.3)})`;
      ctx.lineWidth = 1.2; ctx.stroke();
    }
  }
  ctx.restore();
}

function drawHud() {
  const ctx = drawingContext;
  const L = window.getLedState();
  ctx.save();
  ctx.font = '12px monospace';
  ctx.textAlign = 'left';
  ctx.fillStyle = 'rgba(255,255,255,0.6)';
  const voiceTxt = !voice.supported ? 'no speech API' : voice.blocked ? `blocked (${voice.error})` : voice.listening ? 'listening' : 'off';
  ctx.fillText(`state: ${state}   lilies: ${progress.toFixed(2)}   led: rgb(${L.r},${L.g},${L.b}) × ${L.brightness}`, 10, VH - 28);
  ctx.fillText(`voice: ${voiceTxt}   heard: "${voice.heard}"`, 10, VH - 12);
  ctx.restore();
}

// ── helpers ──────────────────────────────────────────────────
function easeInOut(x) { return x * x * (3 - 2 * x); }
function mixRGB(a, b, m) { return [lerp(a[0], b[0], m), lerp(a[1], b[1], m), lerp(a[2], b[2], m)]; }
function rgba(c, a) { return `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${Math.max(0, Math.min(1, a))})`; }
function hexToRGB(h) {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
