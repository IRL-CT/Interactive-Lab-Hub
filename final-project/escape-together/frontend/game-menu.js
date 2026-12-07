/* Shared navigation is decided by the server; every player follows its snapshot. */
(function () {
  'use strict';
  const params = new URLSearchParams(location.search);
  if (params.get('mock') === '1') return;
  const challenge = params.get('camera') === '1' ? 1 : params.get('chapter') === '3' ? 3 : 2;
  let version = 0, send, choosing = params.get('choose') === '1', pending = false, connected = false;
  const actions = document.createElement('div');
  actions.className = 'game-actions';
  actions.innerHTML = '<button id="game-choose" type="button">Choose challenge</button><button id="game-restart" type="button" disabled>Restart this challenge</button>';
  document.querySelector('.top').append(actions);
  const dialog = document.createElement('dialog');
  dialog.id = 'game-menu';
  dialog.innerHTML = `<div class="game-menu-heading"><h2>Choose your next challenge</h2><button id="game-menu-close" type="button" aria-label="Close challenge menu">✕</button></div>
    <p>Either player can choose. Both screens will switch together. Changing challenges starts a fresh game; your camera and controller calibration stay ready.</p>
    <div class="game-choices"><button type="button" data-challenge="1"><b>01 · Face to face</b><span>Match the expression using your cameras.</span></button><button type="button" data-challenge="2"><b>02 · Guide together</b><span>Find colors and light, then steer as a team.</span></button><button type="button" data-challenge="3"><b>03 · Picture & voice</b><span>Describe the pictures and decode the symbol lock.</span></button></div>
    <p id="game-menu-status" role="status"></p>`;
  document.body.append(dialog);
  const restart = document.getElementById('game-restart');
  const status = document.getElementById('game-menu-status');
  const buttons = [...dialog.querySelectorAll('[data-challenge]')];
  for (const button of buttons) {
    button.setAttribute('aria-current', Number(button.dataset.challenge) === challenge ? 'true' : 'false');
    button.addEventListener('click', () => {
      const target = Number(button.dataset.challenge);
      if (target !== challenge && !confirm('Switch both players to this challenge? The current game will be reset. Calibration will be kept.')) return;
      request({type: 'select_challenge', challenge: target});
    });
  }
  function request(command) {
    if (!send || !connected) { status.textContent = 'Waiting for the game server to connect.'; return; }
    pending = true;
    status.textContent = 'Updating both player screens…';
    restart.disabled = true;
    for (const button of buttons) button.disabled = true;
    send({...command, sessionVersion: version});
  }
  document.getElementById('game-choose').onclick = () => dialog.showModal();
  document.getElementById('game-menu-close').onclick = () => dialog.close();
  restart.onclick = () => {
    if (confirm('Restart this challenge for both players? This challenge’s progress will reset. Camera and controller calibration will be kept.')) request({type: 'restart_challenge'});
  };
  window.EscapeSession = {
    version: () => version,
    enter(sender) { send = sender; connected = true; return choosing; },
    disconnect() {
      connected = false;
      pending = false;
      restart.disabled = true;
      for (const button of buttons) button.disabled = true;
      status.textContent = 'Disconnected. Reconnecting before changing the game…';
    },
    receive(state) {
      if (state.type === 'notice') {
        if (pending) {
          pending = false;
          status.textContent = state.message;
          restart.disabled = false;
          for (const button of buttons) button.disabled = false;
          if (state.ok) dialog.close();
          else if (!dialog.open) dialog.showModal();
        }
        return false;
      }
      if (!state.session) return false;
      connected = true;
      version = state.session.version;
      if (!pending) for (const button of buttons) button.disabled = false;
      if (choosing) {
        choosing = false;
        // Consume the entry intent once, so refreshing/reconnecting never resets a game.
        const url = new URL(location.href);
        url.searchParams.delete('choose');
        history.replaceState(null, '', url);
        request({type: 'select_challenge', challenge});
        return true;
      }
      const target = state.session.challenge;
      if ([1, 2, 3].includes(target) && target !== challenge && !pending) {
        const url = new URL('/', location.href);
        url.searchParams.set('token', params.get('token'));
        url.searchParams.set('port', params.get('port') || '8766');
        if (target === 1) url.searchParams.set('camera', '1');
        if (target === 3) url.searchParams.set('chapter', '3');
        location.replace(url);
        return true;
      }
      restart.disabled = pending;
      return false;
    }
  };
})();
