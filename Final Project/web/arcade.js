const display = document.querySelector('#display');
const score = document.querySelector('#score');
const timer = document.querySelector('#timer');
const clockLabel = document.querySelector('#clock-label');
const form = document.querySelector('#start-form');
const nameInput = document.querySelector('#name');
const netidInput = document.querySelector('#netid');
const startButton = document.querySelector('#start');
const demoLabel = document.querySelector('#demo-label');
const demoButton = document.querySelector('#demo-basket');
const statusPanel = document.querySelector('#round-status');
const roundTitle = document.querySelector('#round-title');
const roundDetail = document.querySelector('#round-detail');
const announcement = document.querySelector('#score-announcement');
const connection = document.querySelector('#connection');
const leaders = document.querySelector('#leaders');
const leaderRows = document.querySelector('#leader-rows');
const emptyBoard = document.querySelector('#empty-board');
const clips = ['game-starting-in', 'five', 'four', 'three', 'two', 'one',
  'ten-seconds-left', 'start', 'finish', 'basket'];
const audioBuffers = new Map();

let state;
let online = false;
let pending = false;
let requestVersion = 0;
let boardKey;
let audio;
let lastCue;
let nextBasketSound = 0;

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

function formatTime(seconds) {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

async function prepareAudio() {
  if (!state?.browser_audio || !('AudioContext' in window)) return;
  audio ??= new AudioContext();
  audio.resume().catch(() => {});
  await Promise.all(clips.filter(clip => !audioBuffers.has(clip)).map(async clip => {
    try {
      const response = await fetch(`/audio/${clip}.wav`, { signal: AbortSignal.timeout(3000) });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      audioBuffers.set(clip, await audio.decodeAudioData(await response.arrayBuffer()));
    } catch (error) {
      console.warn(`Could not load arcade audio: ${clip}`, error);
    }
  }));
}

function playBuffer(buffer, time) {
  const source = audio.createBufferSource();
  source.buffer = buffer;
  source.connect(audio.destination);
  source.start(time);
}

function playCue(cue) {
  if (!cue || cue.id === lastCue || audio?.state !== 'running') return;
  const buffer = audioBuffers.get(cue.clip);
  if (!buffer) return;
  lastCue = cue.id;
  playBuffer(buffer, audio.currentTime);
  nextBasketSound = Math.max(nextBasketSound, audio.currentTime + buffer.duration);
}

function playBasketSounds(count) {
  const buffer = audioBuffers.get('basket');
  if (!buffer || audio?.state !== 'running') return;
  nextBasketSound = Math.max(nextBasketSound, audio.currentTime);
  for (let index = 0; index < count; index += 1) {
    playBuffer(buffer, nextBasketSound);
    nextBasketSound += buffer.duration + 0.04;
  }
}

function updateControls() {
  startButton.disabled = demoButton.disabled = pending || !online || !!state?.sensor_error || !!state?.motor_error;
}

function showMessage(message = '') {
  setText(connection, message);
  connection.hidden = !message;
}

function renderBoard(entries, currentId) {
  const nextKey = JSON.stringify([entries, currentId]);
  if (nextKey === boardKey) return;
  boardKey = nextKey;
  leaders.hidden = entries.length === 0;
  emptyBoard.hidden = entries.length !== 0;
  leaderRows.replaceChildren();
  for (const entry of entries) {
    const row = leaderRows.insertRow();
    row.classList.toggle('current', entry.id === currentId);
    row.insertCell().textContent = `#${entry.rank}`;
    row.insertCell().textContent = entry.name;
    row.insertCell().textContent = entry.netid;
    row.insertCell().textContent = String(entry.score);
  }
}

function render(next) {
  const { phase, seconds, result } = next;
  const countdown = phase === 'countdown';
  const playing = phase === 'playing';
  const active = countdown || playing;
  const finished = phase === 'finished';
  const wasActive = state?.phase === 'playing' || state?.phase === 'countdown';
  const newBaskets = (playing || finished) && wasActive ? next.score - state.score : 0;

  display.dataset.phase = phase;
  display.dataset.urgent = playing && seconds <= 10;
  setText(score, String(next.score).padStart(2, '0'));
  setText(timer, countdown ? String(seconds) : formatTime(seconds));
  setText(clockLabel, countdown ? 'Starts in' : 'Time left');
  form.hidden = active || next.sensor_error || next.motor_error;
  demoLabel.hidden = !next.demo;
  demoButton.hidden = !next.demo || !playing;
  statusPanel.hidden = !active && !finished;

  if (finished) {
    const baskets = next.score === 1 ? 'basket' : 'baskets';
    const rank = result.tied ? `Tied for #${result.rank}` : `Rank #${result.rank}`;
    setText(roundTitle, `${next.name} · ${next.score} ${baskets}`);
    setText(roundDetail, result.best_score > next.score ? `Personal best ${result.best_score} · ${rank}` : rank);
  } else if (active) {
    setText(roundTitle, countdown ? 'Get ready' : next.name);
    setText(roundDetail, countdown ? next.name : 'Round in progress');
  }

  if (playing && newBaskets > 0) {
    setText(announcement, `${next.score} ${next.score === 1 ? 'basket' : 'baskets'}`);
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      score.animate([{ transform: 'scale(1.12)', color: '#fff5e9' }, { transform: 'scale(1)' }], 220);
    }
  } else if (countdown) {
    setText(announcement, '');
  }
  playCue(next.audio_cue);
  if (next.browser_audio && newBaskets > 0) playBasketSounds(newBaskets);

  state = next;
  renderBoard(next.leaders, result?.id);
  updateControls();
}

async function fetchState(path, options) {
  const response = await fetch(path, { ...options, signal: AbortSignal.timeout(3000) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'The arcade is unavailable.');
  return data;
}

function showHardwareStatus(next) {
  if (next.sensor_error) {
    showMessage('Sensor disconnected. Restart the arcade to reconnect it.');
  } else if (next.motor_error) {
    showMessage('Hoop motor unavailable. Check its connection, then restart the arcade.');
  } else {
    showMessage();
  }
}

async function poll() {
  const version = requestVersion;
  try {
    if (!pending) {
      const next = await fetchState('/api/state');
      if (version === requestVersion) {
        online = true;
        render(next);
        showHardwareStatus(next);
      }
    }
  } catch {
    if (version === requestVersion) {
      online = false;
      updateControls();
      showMessage('Arcade unavailable. Reconnecting…');
    }
  } finally {
    const active = state?.phase === 'countdown' || state?.phase === 'playing';
    window.setTimeout(poll, active || !online ? 200 : 750);
  }
}

async function action(path, data) {
  if (pending) return false;
  pending = true;
  requestVersion += 1;
  updateControls();
  try {
    if (path === '/api/start') await prepareAudio();
    const next = await fetchState(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    render(next);
    showHardwareStatus(next);
    return true;
  } catch (error) {
    showMessage(error.message);
    return false;
  } finally {
    pending = false;
    updateControls();
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (await action('/api/start', { name: nameInput.value, netid: netidInput.value })) {
    form.reset();
  }
});

demoButton.addEventListener('click', () => action('/api/demo/basket', {}));
poll();
