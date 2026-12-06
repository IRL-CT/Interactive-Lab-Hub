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

let state;
let online = false;
let pending = false;
let requestVersion = 0;
let boardKey;
let audio;

function setText(element, text) {
  if (element.textContent !== text) element.textContent = text;
}

function formatTime(seconds) {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

function playBuzzer(frequency, duration) {
  if (audio?.state !== 'running') return;
  const tone = audio.createOscillator();
  const volume = audio.createGain();
  const now = audio.currentTime;
  tone.frequency.value = frequency;
  volume.gain.setValueAtTime(0.15, now);
  volume.gain.exponentialRampToValueAtTime(0.001, now + duration);
  tone.connect(volume).connect(audio.destination);
  tone.start();
  tone.stop(now + duration);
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
    setText(roundTitle, `${next.name} · ${next.score} ${baskets}`);
    setText(roundDetail, result.tied ? `Tied for #${result.rank}` : `Rank #${result.rank}`);
  } else if (active) {
    setText(roundTitle, countdown ? 'Get ready' : next.name);
    setText(roundDetail, countdown ? next.name : 'Round in progress');
  }

  if (playing && state && next.score > state.score) {
    setText(announcement, `${next.score} ${next.score === 1 ? 'basket' : 'baskets'}`);
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      score.animate([{ transform: 'scale(1.12)', color: '#fff5e9' }, { transform: 'scale(1)' }], 220);
    }
  } else if (countdown) {
    setText(announcement, '');
  }
  if (playing && state?.phase === 'countdown') playBuzzer(660, 0.24);
  if (finished && (state?.phase === 'playing' || state?.phase === 'countdown')) playBuzzer(220, 0.65);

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
  if ('AudioContext' in window) {
    audio ??= new AudioContext();
    audio.resume().catch(() => {});
  }
  if (await action('/api/start', { name: nameInput.value, netid: netidInput.value })) {
    form.reset();
  }
});

demoButton.addEventListener('click', () => action('/api/demo/basket', {}));
poll();
