/* The server starts a shared action only after A and B explicitly agree. */
(function () {
  'use strict';
  const params = new URLSearchParams(location.search);
  if (params.get('mock') === '1') return;
  const challenge = params.get('camera') === '1' ? 1 : params.get('chapter') === '3' ? 3 : 2;
  let version = 0, send, choosing = params.get('choose') === '1', pending = false, entryTutorial = false;
  let entryIntent=choosing;
  const entryAction=params.get('new')==='1'?'new_game':'select';
  const matchesEntry=p=>p&&p.challenge===challenge&&p.action===entryAction;
  let connected = false, proposal = null, player = null, shownProposal = null, needsIntro = !!window.MachineGuide, role = null, guideKey = null;
  const actions = document.createElement('div');
  actions.className = 'game-actions';
  actions.innerHTML = '<button id="game-choose" type="button">Choose challenge</button><button id="game-restart" type="button" disabled>Restart this challenge</button><button id="game-help" type="button">How to play</button><button id="game-ready-status" type="button" hidden>Ready check</button>';
  document.querySelector('.top').append(actions);
  const dialog = document.createElement('dialog');
  dialog.id = 'game-menu';
  dialog.innerHTML = `<div class="game-menu-heading"><h2 id="game-menu-title">Choose your next challenge</h2><button id="game-menu-close" type="button" aria-label="Close game menu">✕</button></div>
    <p id="game-menu-description">Choose a game. It starts when both of you are ready. You can change games or start again together.</p>
    <div class="game-choices"><button type="button" data-challenge="1"><b>01 · Face to face</b><span>Match the expression using your cameras.</span></button><button type="button" data-challenge="2"><b>02 · Guide together</b><span>Find colors and light, then steer as a team.</span></button><button type="button" data-challenge="3"><b>03 · Picture & voice</b><span>Describe the pictures and decode the symbol lock.</span></button></div>
    <div id="game-proposal-guide" hidden></div><section id="game-ready-panel" hidden><div class="ready-players"><p id="game-ready-A"></p><p id="game-ready-B"></p></div><p id="game-ready-message" role="status"></p><div class="ready-actions"><button id="game-ready-confirm" type="button">I’m ready</button><button id="game-ready-cancel" type="button">Cancel ready check</button></div></section>
    <p id="game-menu-status" role="status"></p>`;
  document.body.append(dialog);
  const $ = id => document.getElementById(id);
  const restart = $('game-restart'), status = $('game-menu-status');
  const choices = dialog.querySelector('.game-choices');
  const buttons = [...dialog.querySelectorAll('[data-challenge]')];
  function open() { if(entryIntent&&proposal&&!matchesEntry(proposal))return; if (document.getElementById('machine-tutorial')?.open) return; if (!dialog.open) dialog.showModal(); }
  for (const button of buttons) {
    button.setAttribute('aria-current', Number(button.dataset.challenge) === challenge ? 'true' : 'false');
    button.onclick = () => {
      const target=Number(button.dataset.challenge),go=()=>request({type:'select_challenge',challenge:target});
      if(window.MachineGuide){dialog.close();window.MachineGuide.chapter(target,go);}else go();
    };
  }
  function draw() {
    if(entryIntent&&proposal&&!matchesEntry(proposal)){dialog.close();$('game-ready-status').hidden=true;return;}
    $('game-ready-panel').hidden = !proposal;
    const lesson=$('game-proposal-guide');
    lesson.hidden=!proposal||!window.MachineGuide;
    if(proposal&&window.MachineGuide){
      const key=[proposal.id,player,role].join(':');
      if(key!==guideKey){guideKey=key;lesson.innerHTML=window.MachineGuide.proposalView(proposal,player,role);}
    }
    $('game-ready-status').hidden = !proposal;
    choices.hidden = !!proposal;
    restart.disabled = !connected || pending || !!proposal;
    for (const button of buttons) button.disabled = !connected || pending;
    if (!proposal) {
      $('game-menu-title').textContent = 'Choose your next challenge';
      $('game-menu-description').textContent = 'Choose a game. It starts when both of you are ready. You can change games or start again together.';
      return;
    }
    const label = proposal.action === 'new_game' ? 'Start a new game · Face to face' : proposal.action === 'restart' ? `Restart Challenge ${proposal.challenge}` : proposal.action === 'start' ? 'Start Challenge 2' : proposal.action === 'face_next' ? `Next face · Round ${proposal.roundIndex+2} of 3` : proposal.action === 'next_round' ? 'Continue to round 2 · swap roles' : `Enter Challenge ${proposal.challenge}`;
    const ownReady = proposal.ready[player] === true;
    const partnerReady = proposal.ready[player === 'A' ? 'B' : 'A'] === true;
    $('game-menu-title').textContent = label;
    $('game-menu-description').textContent = proposal.challenge===2&&['select','restart'].includes(proposal.action)?'Both players must be ready. Your saved setup loads automatically. Use Recalibrate if needed.':'The game is paused. It continues when both of you are ready.';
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
    if (!send || !connected) { status.textContent = 'Connecting to your game…'; open(); return; }
    pending = true;
    status.textContent = 'Sending your choice…';
    draw();
    send({...command, sessionVersion:version});
  }
  $('game-choose').onclick = open;
  $('game-help').onclick = ()=>window.MachineGuide?.chapter(challenge);
  $('game-ready-status').onclick = open;
  $('game-menu-close').onclick = () => dialog.close();
  $('game-ready-confirm').onclick = () => {if(proposal){window.MachineGuide?.acknowledge(proposal.challenge);request({type:'session_ready',proposalId:proposal.id});}};
  $('game-ready-cancel').onclick = () => proposal && request({type:'session_cancel', proposalId:proposal.id});
  restart.onclick = () => request({type:'restart_challenge'});
  window.EscapeSession = {
    version: () => version,
    request,
    enter(sender) { send = sender; connected = true; draw(); return choosing || needsIntro; },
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
      role = state.privateState?.role;
      window.MachineGuide?.update(state);
      const previous = proposal;
      proposal = state.session.proposal || null;
      if(entryIntent&&(matchesEntry(proposal)||(!choosing&&!pending&&state.session.challenge===challenge&&!proposal)))entryIntent=false;
      if (proposal && proposal.id !== shownProposal) { shownProposal = proposal.id; open(); }
      if (previous && !proposal) { pending = false; status.textContent = ''; dialog.close(); }
      draw();
      if (choosing) {
        // Keep the entry intent until the tutorial finishes. Otherwise the next
        // snapshot redirects to the previous game before this selection is sent.
        if (!entryTutorial) {
          entryTutorial=true;
          needsIntro=false;
          const guide=document.getElementById('machine-tutorial');
          const cancelEntry=()=>{if(choosing&&!guide.open)location.assign('/');};
          guide?.addEventListener('close',cancelEntry);
          const go=()=>{
            guide?.removeEventListener('close',cancelEntry);
            choosing=false;
            const url=new URL(location.href);
            url.searchParams.delete('choose');
            url.searchParams.delete('new');
            history.replaceState(null,'',url);
            request(params.get('new')==='1'?{type:'new_game'}:{type:'select_challenge',challenge});
          };
          if(window.MachineGuide)window.MachineGuide.chapter(challenge,go,{forceBasics:entryAction==='new_game'});else go();
        }
        return true;
      }
      const target = state.session.challenge;
      if(needsIntro && (!target || target===challenge)){
        needsIntro=false;
        window.MachineGuide.join(challenge,()=>{
          if(!target)request({type:'select_challenge',challenge});
          else if(challenge===1)send({type:'face_enter'});
          else if(challenge===3)send({type:'puzzle_enter'});
        });
        return true;
      }
      if ([1, 2, 3].includes(target) && target !== challenge && !proposal && !pending && !entryIntent) {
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
