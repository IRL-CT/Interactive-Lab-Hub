/* The server starts a shared action only after A and B explicitly agree. */
(function () {
  'use strict';
  const params = new URLSearchParams(location.search);
  if (params.get('mock') === '1') return;
  const challenge = params.get('camera') === '1' ? 1 : params.get('chapter') === '3' ? 3 : 2;
  let version = 0, send, choosing = params.get('choose') === '1', pending = false;
  let connected = false, proposal = null, player = null, shownProposal = null;
  const actions = document.createElement('div');
  actions.className = 'game-actions';
  actions.innerHTML = '<button id="game-choose" type="button">Choose challenge</button><button id="game-restart" type="button" disabled>Restart this challenge</button><button id="game-ready-status" type="button" hidden>Ready check</button>';
  document.querySelector('.top').append(actions);
  const dialog = document.createElement('dialog');
  dialog.id = 'game-menu';
  dialog.innerHTML = `<div class="game-menu-heading"><h2 id="game-menu-title">Choose your next challenge</h2><button id="game-menu-close" type="button" aria-label="Close game menu">✕</button></div>
    <p id="game-menu-description">Choose any challenge, then wait for your partner to confirm. Both players must be ready before switching or restarting. Camera and joystick setup are kept. Maze games require fresh color/light calibration.</p>
    <div class="game-choices"><button type="button" data-challenge="1"><b>01 · Face to face</b><span>Match the expression using your cameras.</span></button><button type="button" data-challenge="2"><b>02 · Guide together</b><span>Find colors and light, then steer as a team.</span></button><button type="button" data-challenge="3"><b>03 · Picture & voice</b><span>Describe the pictures and decode the symbol lock.</span></button></div>
    <section id="game-ready-panel" hidden><div class="ready-players"><p id="game-ready-A"></p><p id="game-ready-B"></p></div><p id="game-ready-message" role="status"></p><div class="ready-actions"><button id="game-ready-confirm" type="button">I’m ready</button><button id="game-ready-cancel" type="button">Cancel ready check</button></div></section>
    <p id="game-menu-status" role="status"></p>`;
  document.body.append(dialog);
  const $ = id => document.getElementById(id);
  const restart = $('game-restart'), status = $('game-menu-status');
  const choices = dialog.querySelector('.game-choices');
  const buttons = [...dialog.querySelectorAll('[data-challenge]')];
  function open() { if (!dialog.open) dialog.showModal(); }
  for (const button of buttons) {
    button.setAttribute('aria-current', Number(button.dataset.challenge) === challenge ? 'true' : 'false');
    button.onclick = () => request({type:'select_challenge', challenge:Number(button.dataset.challenge)});
  }
  function draw() {
    $('game-ready-panel').hidden = !proposal;
    $('game-ready-status').hidden = !proposal;
    choices.hidden = !!proposal;
    restart.disabled = !connected || pending || !!proposal;
    for (const button of buttons) button.disabled = !connected || pending;
    if (!proposal) {
      $('game-menu-title').textContent = 'Choose your next challenge';
      $('game-menu-description').textContent = 'Choose any challenge, then wait for your partner to confirm. Both players must be ready before switching or restarting. Camera and joystick setup are kept. Maze games require fresh color/light calibration.';
      return;
    }
    const label = proposal.action === 'restart' ? `Restart Challenge ${proposal.challenge}` : proposal.action === 'start' ? 'Start Challenge 2' : proposal.action === 'face_next' ? `Next face · Round ${proposal.roundIndex+2} of 3` : proposal.action === 'next_round' ? 'Continue to round 2 · swap roles' : `Enter Challenge ${proposal.challenge}`;
    const ownReady = proposal.ready[player] === true;
    const partnerReady = proposal.ready[player === 'A' ? 'B' : 'A'] === true;
    $('game-menu-title').textContent = label;
    $('game-menu-description').textContent = proposal.challenge===2&&['select','restart'].includes(proposal.action)?'Both players must confirm. Then capture fresh colors and brightness for this game. Saved joystick setup is kept.':'Both players must confirm before the game continues. The current game is paused while you decide. Calibration is kept.';
    for (const p of ['A','B']) {
      $('game-ready-'+p).textContent = `Player ${p}${p===player?' · You':''}: ${proposal.ready[p]?'✓ Ready':'Waiting to be ready'}`;
      $('game-ready-'+p).classList.toggle('is-ready', proposal.ready[p]);
    }
    $('game-ready-message').textContent = ownReady ? 'You’re ready! Waiting for your partner to be ready.' : partnerReady ? 'Your partner is ready. Click “I’m ready” when you are ready too.' : 'Click “I’m ready” when you are ready. Both players must confirm.';
    $('game-ready-confirm').textContent = ownReady ? '✓ Ready · waiting for partner' : 'I’m ready';
    $('game-ready-confirm').disabled = !connected || pending || ownReady;
    $('game-ready-cancel').disabled = !connected || pending;
    $('game-ready-status').textContent = ownReady ? '✓ Ready · waiting for partner' : partnerReady ? 'Partner ready · confirm' : 'Ready check · confirm';
  }
  function request(command) {
    if (!send || !connected) { status.textContent = 'Waiting for the game server to connect.'; open(); return; }
    pending = true;
    status.textContent = 'Sending your choice…';
    draw();
    send({...command, sessionVersion:version});
  }
  $('game-choose').onclick = open;
  $('game-ready-status').onclick = open;
  $('game-menu-close').onclick = () => dialog.close();
  $('game-ready-confirm').onclick = () => proposal && request({type:'session_ready', proposalId:proposal.id});
  $('game-ready-cancel').onclick = () => proposal && request({type:'session_cancel', proposalId:proposal.id});
  restart.onclick = () => request({type:'restart_challenge'});
  window.EscapeSession = {
    version: () => version,
    request,
    enter(sender) { send = sender; connected = true; draw(); return choosing; },
    disconnect() {
      connected = false;
      pending = false;
      status.textContent = 'Disconnected. Reconnect and confirm readiness again.';
      draw();
    },
    receive(state) {
      if (state.type === 'notice') {
        if (pending) {
          pending = false;
          status.textContent = state.message;
          draw();
          if (!state.ok) open();
        }
        return false;
      }
      if (!state.session) return false;
      connected = true;
      version = state.session.version;
      player = state.currentPlayer;
      const previous = proposal;
      proposal = state.session.proposal || null;
      if (proposal && proposal.id !== shownProposal) { shownProposal = proposal.id; open(); }
      if (previous && !proposal) { pending = false; status.textContent = ''; dialog.close(); }
      draw();
      if (choosing) {
        choosing = false;
        const url = new URL(location.href);
        url.searchParams.delete('choose');
        history.replaceState(null, '', url);
        request({type:'select_challenge', challenge});
        return true;
      }
      const target = state.session.challenge;
      if ([1, 2, 3].includes(target) && target !== challenge && !proposal && !pending) {
        const url = new URL('/', location.href);
        url.searchParams.set('token', params.get('token'));
        url.searchParams.set('port', params.get('port') || '8766');
        if (target === 1) url.searchParams.set('camera', '1');
        if (target === 3) url.searchParams.set('chapter', '3');
        location.replace(url);
        return true;
      }
      return false;
    }
  };
})();
