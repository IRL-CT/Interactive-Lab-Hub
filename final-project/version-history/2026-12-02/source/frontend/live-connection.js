/* Real LAN transport. Mock mode keeps the original behavior. */
(function () {
  'use strict';
  const params = new URLSearchParams(location.search);
  if (params.get('mock') === '1') return;
  const token = params.get('token');
  const panel = document.createElement('section');
  panel.className = 'mock-panel';
  panel.innerHTML = `<h2>Controller setup · Challenge 2</h2>
    <p id="live-status" role="status">Connecting…</p>
    <p><strong>Position the joystick/object, then click Capture. Hold it steady during the 0.5-second capture.</strong></p><p id="live-next" role="status"></p>
    <div id="live-steps" class="mock-fields"></div>
    <p>Empty = remove the colored object, leaving the normal background. Keep the same lighting and distance.</p>
    <p id="live-hardware"></p><label>Raw joystick X <meter id="live-x" min="0" max="1023" value="512"></meter></label> <label>Raw joystick Y <meter id="live-y" min="0" max="1023" value="512"></meter></label><p id="live-message" role="status" style="font-weight:700;min-height:2em"></p>
    <button id="live-start" type="button">Start challenge</button>
    <button id="live-restart" type="button">Restart challenge · keep calibration</button><button id="live-reset-colors" type="button">Reset my COLORS</button><button id="live-reset-all" type="button">Reset ALL my calibration</button>`;
  document.querySelector('main').prepend(panel);
  const status = document.getElementById('live-status');
  const message = document.getElementById('live-message');
  if (!token) { status.textContent = 'Open your private player link printed by game_server.py.'; return; }
  const steps = [['neutral','Release joystick'],['right','Hold joystick RIGHT'],['down','Hold joystick DOWN'],
    ['empty','Remove color object'],['red','Show RED object'],['yellow','Show YELLOW object'],['blue','Show BLUE object']];
  let socket, busy=false;
  function send(data) {
    if (socket?.readyState === WebSocket.OPEN) {
      if(data.type==='calibrate') { busy=true; message.textContent='Capturing… hold still for 0.5 seconds.'; }
      socket.send(JSON.stringify(data));
    }
    else message.textContent = 'Disconnected. Waiting to reconnect.';
  }
  for (const [step, label] of steps) {
    const button = document.createElement('button');
    button.type = 'button'; button.dataset.step = step; button.textContent = 'Capture: '+label;
    button.addEventListener('click', () => send({type:'calibrate',step}));
    document.getElementById('live-steps').append(button);
  }
  document.getElementById('live-start').onclick = () => send({type:'start'});
  document.getElementById('live-restart').onclick = () => {
    if (confirm('Restart Challenge 2 for both players? Color and joystick calibration will be kept.')) send({type:'restart'});
  };
  for (const [id,scope] of [['live-reset-colors','colors'],['live-reset-all','all']]) {
    document.getElementById(id).onclick=()=>{
      if(confirm(`Reset ${scope==='colors'?'your four COLOR references':'ALL your calibration'}? This restarts the shared challenge. Your partner’s calibration is kept.`)) send({type:'reset_calibration',scope});
    };
  }
  function connect() {
    const port = params.get('port') || '8766';
    if (!/^\d{1,5}$/.test(port) || Number(port) > 65535) { status.textContent='Invalid server port.'; return; }
    socket = new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.hostname}:${port}/?token=${encodeURIComponent(token)}`);
    socket.onopen = () => { status.textContent='Connected. Waiting for controller data…'; };
    socket.onmessage = event => {
      let state;
      try { state=JSON.parse(event.data); } catch { return; }
      if (state.type==='notice') {
        busy=state.busy===true; message.textContent=state.message;
        message.style.color=state.ok===false?'#b42318':state.ok===true?'#137333':'';
        return;
      }
      if (!window.EscapeTogether.receiveSnapshot(state)) return;
      const hardware=state.publicState.hardware, who=state.currentPlayer, own=hardware[who];
      status.textContent=`Player ${who} · Pi A ${hardware.A.online?'connected':'disconnected'} · Pi B ${hardware.B.online?'connected':'disconnected'} · A ${hardware.A.ready?'calibrated':'needs setup'} · B ${hardware.B.ready?'calibrated':'needs setup'}`;
      for(const button of document.querySelectorAll('#live-steps button')) {
        const [step,label]=steps.find(s=>s[0]===button.dataset.step);
        button.textContent=`${own.steps.includes(step)?'✓ ':''}${own.capturing===step?'Capturing… ':'Capture: '}${label}`;
        button.disabled=busy || Boolean(own.capturing) || state.publicState.started || !own.online || (['right','down'].includes(step)&&!own.steps.includes('neutral'));
      }
      const joy=own.joystick, color=own.colorRaw;
      document.getElementById('live-hardware').textContent=`Joystick: ${joy?`${joy.x}, ${joy.y}`:'unavailable'} · RGB: ${color?`${color.r}, ${color.g}, ${color.b}`:'unavailable'} · Detected: ${own.color||'none'} · Your direction: ${own.axes.map(v=>v.toFixed(2)).join(', ')}`;
      const next=steps.find(([step])=>!own.steps.includes(step));
      document.getElementById('live-next').textContent=own.capturing?`Capturing ${own.capturing}… hold still.`:next?`${own.steps.filter(s=>steps.some(([k])=>k===s)).length}/7 saved · Next: ${next[1]}. Click its Capture button.`:'7/7 saved. Your controller is ready.';
      if(joy) {document.getElementById('live-x').value=joy.x;document.getElementById('live-y').value=joy.y;}
      document.getElementById('live-start').disabled=state.publicState.started || busy || Boolean(hardware.A.capturing) || Boolean(hardware.B.capturing) || !hardware.A.ready || !hardware.B.ready;
      document.getElementById('live-reset-colors').disabled=busy || Boolean(own.capturing);
      document.getElementById('live-reset-all').disabled=busy || Boolean(own.capturing);
      document.getElementById('live-restart').disabled=busy || Boolean(own.capturing);
      document.getElementById('nav-phase-message').textContent=state.publicState.notice;
    };
    socket.onerror = () => { status.textContent='Connection failed. Check that game_server.py is running.'; };
    socket.onclose = event => {
      busy=false;
      status.textContent='Disconnected. Game input is paused until reconnection.';
      document.getElementById('connection').textContent='Server disconnected';
      document.getElementById('connection').classList.add('disconnected');
      document.getElementById('pause-info').hidden=false;
      document.getElementById('pause-info').textContent='Paused: server disconnected.';
      for (const b of panel.querySelectorAll('button')) b.disabled=true;
      if(event.code===1008) message.textContent='This link has expired. Use the new link from the server terminal.';
      else setTimeout(connect,1500);
    };
  }
  connect();
})();
