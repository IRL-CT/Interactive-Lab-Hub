/* Live setup, color search, navigation and completion; no mock state authority. */
(function(){
'use strict';
const params=new URLSearchParams(location.search);
if(params.get('mock')==='1'||params.get('camera')==='1'||params.get('chapter')==='3')return;
document.body.classList.add('live-mode');
const $=id=>document.getElementById(id),token=params.get('token'),main=document.querySelector('main'),level=$('level-2');
const panel=document.createElement('section');panel.id='live-setup';panel.className='flow-page setup-page';
panel.innerHTML=`<p class="flow-eyebrow" id="setup-kicker">01 / GET READY</p><h1 id="setup-title">Let’s get in sync.</h1>
 <p id="setup-lead" class="flow-lead">One click to begin. Follow the prompts; we’ll capture each step automatically.</p>
 <p id="live-status" class="connection-note" role="status">Connecting…</p>
 <div class="setup-grid"><div class="setup-prompt"><div id="wizard-icon" class="wizard-icon" aria-hidden="true">✦</div>
 <p id="live-next" class="step-counter">Follow your controller setup.</p><h2 id="wizard-title">Ready when you are.</h2>
 <p id="wizard-detail"></p><p id="wizard-timer" class="wizard-timer" aria-live="off"></p>
 <div class="wizard-track" aria-hidden="true"><div id="wizard-progress"></div></div>
 <div class="flow-actions"><button id="live-begin" class="flow-primary" type="button">Begin calibration</button><button id="live-pause" type="button" hidden>Pause</button></div></div>
 <ol id="live-checklist" class="setup-checklist" aria-label="Calibration checklist"></ol></div>
 <p id="setup-message" class="flow-feedback" role="status"></p><div class="setup-ready"><p id="partner-ready">Waiting for controller data.</p>
 <button id="live-start" class="flow-primary" type="button" disabled>Start challenge →</button><button id="live-cancel-calibration" type="button" hidden>Cancel · keep previous calibration</button></div>`;
main.insertBefore(panel,level);
const heading=document.createElement('div');heading.className='challenge-heading';
heading.innerHTML='<p class="flow-eyebrow" id="challenge-kicker"></p><h1 id="challenge-title" tabindex="-1"></h1><p id="challenge-detail" class="flow-lead"></p>';
level.prepend(heading);
const map=level.querySelector('.navigation-map'),mapStage=document.createElement('div');mapStage.className='map-stage';map.replaceWith(mapStage);mapStage.append(map);
const caption=document.createElement('p');caption.id='map-caption';caption.className='map-caption';mapStage.append(caption);
const steer=document.createElement('div');steer.id='steering-guide';steer.className='steering-guide';steer.innerHTML='<span id="steering-own"></span><span id="steering-partner"></span>';mapStage.append(steer);
const complete=document.createElement('section');complete.id='live-success';complete.className='flow-page success-page';complete.hidden=true;
complete.innerHTML=`<div class="paper-confetti" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div><div class="success-seal" aria-hidden="true">★</div>
 <p class="flow-eyebrow">03 / MADE IT, TOGETHER</p><h1 id="success-title" tabindex="-1">Path cleared.<br>Teamwork unlocked.</h1>
 <p class="flow-lead">Challenge 2 completed! You matched colors and light, then guided each other all the way home.</p>
 <p class="success-checks">✓ Path revealed &nbsp; ✓ Checkpoint reached</p><div class="success-actions"><a id="live-next-puzzle" class="flow-primary">Continue to Challenge 3 →</a><button id="live-play-again" class="flow-primary" type="button">Play again →</button></div>`;
main.append(complete);
const tools=document.createElement('details');tools.id='live-settings';tools.className='live-settings';
tools.innerHTML=`<summary>Controller settings &amp; diagnostics</summary><p id="live-hardware"></p>
 <label>Joystick X <meter id="live-x" min="0" max="1023" value="512"></meter></label><label>Joystick Y <meter id="live-y" min="0" max="1023" value="512"></meter></label>
 <p id="live-message" role="status"></p><div id="live-steps" class="manual-steps"></div><div class="flow-actions">
 <button id="live-invert-horizontal" type="button" hidden>Reverse left/right</button><a href="/light-test.html" target="_blank" rel="noopener">Test B brightness ↗</a><button id="live-restart" type="button">Restart challenge · keep calibration</button><button id="live-reset-colors" type="button">Set up colors again</button><button id="live-reset-all" type="button">Recalibrate controller · keep progress</button></div>`;
main.append(tools);
const scanHelp=document.createElement('details');scanHelp.id='scan-help';scanHelp.className='scan-help';
scanHelp.innerHTML='<summary>Need a hand?</summary><p>Try showing your object closer to the little window.</p><div class="flow-actions"><button id="live-color-recalibrate" type="button">Set up colors again</button><button id="live-manual-color" type="button">My color is here</button></div><small>Manual confirmation completes only your task. Your partner still needs to finish theirs.</small>';
level.append(scanHelp);

for(const p of ['A','B']){const progress=document.createElement('progress');progress.id='scan-progress-'+p;progress.max=1;progress.value=0;progress.setAttribute('aria-label',`Player ${p} scan progress`);$('color-card-'+p).append(progress);}
const steps=[
 {id:'neutral',label:'Release the joystick',detail:'Let it return to the center. Keep your hands off the stick.',icon:'○',prepareMs:1800},
 {id:'right',label:'Push and hold RIGHT',detail:'Hold the stick all the way to your right until the checkmark appears.',icon:'→',prepareMs:2800},
 {id:'down',label:'Push and hold DOWN',detail:'Hold the stick toward you until the checkmark appears.',icon:'↓',prepareMs:2800},
 {id:'empty',label:'Uncover the little window',detail:'Let go of the stick. Move colored objects away from the little window.',icon:'◇',prepareMs:3200},
 {id:'red',label:'Show something RED',detail:'Place your red object in front of the sensor at your usual scanning distance.',icon:'●',prepareMs:3800},
 {id:'yellow',label:'Show something YELLOW',detail:'Swap in your yellow object. Keep the same distance and lighting.',icon:'●',prepareMs:3800},
 {id:'blue',label:'Show something BLUE',detail:'Swap in your blue object. Keep it steady until the checkmark appears.',icon:'●',prepareMs:3800}
];
const rows=new Map(),manual=new Map();
function rebuildSteps(){
 rows.clear();manual.clear();$('live-checklist').innerHTML='';$('live-steps').innerHTML='';
 for(const step of steps){
 const row=document.createElement('li');row.dataset.step=step.id;row.textContent='○ '+step.label;rows.set(step.id,row);$('live-checklist').append(row);
 const button=document.createElement('button');button.type='button';button.dataset.step=step.id;button.textContent='Capture: '+step.label;
 button.addEventListener('click',()=>{wizard.stop();send({type:'calibrate',step:step.id});});manual.set(step.id,button);$('live-steps').append(button);
 }
}
rebuildSteps();
let stepRole='A';
let socket,latest=null,busy=false,screen='',socketEpoch=0;
function feedback(text,ok){for(const id of ['setup-message','live-message']){$(id).textContent=text;$(id).className=ok===false?'flow-feedback is-error':ok===true?'flow-feedback is-success':'flow-feedback';}}
function send(data){if(window.EscapeSession)data={...data,sessionVersion:window.EscapeSession.version()};if(socket?.readyState!==WebSocket.OPEN){feedback('Disconnected. Waiting to reconnect.',false);return;}if(data.type==='calibrate')busy=true;socket.send(JSON.stringify(data));}
function drawWizard(state){
 const own=latest?.publicState.hardware[latest.currentPlayer],step=steps.find(s=>s.id===state.step),saved=own?.steps||[];
 for(const entry of steps){const row=rows.get(entry.id),done=saved.includes(entry.id);row.textContent=(done?'✓ ':'○ ')+entry.label;row.className=done?'is-done':entry.id===state.step?'is-active':'';}
 $('live-pause').hidden=!state.running;$('live-pause').disabled=socket?.readyState!==WebSocket.OPEN;$('live-begin').hidden=state.running||own?.ready===true;$('live-begin').disabled=!own?.online||busy;
 $('live-begin').textContent=state.status==='error'?'Retry this step':saved.length?'Continue calibration':'Begin calibration';
 $('live-next').textContent=`${saved.filter(k=>steps.some(s=>s.id===k)).length} / ${steps.length} steps saved`;
 $('wizard-icon').dataset.color=step&&['red','yellow','blue'].includes(step.id)?step.id:'';$('wizard-icon').textContent=state.status==='done'?'✓':step?.icon||'✦';
 $('wizard-title').textContent=state.status==='done'?'Your controller is ready.':step?.label||'Ready when you are.';
 $('wizard-detail').textContent=state.error||step?.detail||(stepRole==='B'?'Prepare your joystick. Then uncover and cover the light sensor.':'Prepare your joystick and red, yellow and blue objects. Click once to begin automatic calibration.');
 $('wizard-detail').className=state.status==='error'?'is-error':'';
 $('wizard-timer').textContent=state.status==='prepare'?`Capturing in ${Math.max(1,Math.ceil(state.remaining/1000))}…`:state.status==='sampling'?'Hold it still…':state.status==='done'?'You’re all set.':'';
 const ratio=state.status==='prepare'&&step?1-state.remaining/step.prepareMs:state.status==='sampling'||state.status==='done'?1:0;$('wizard-progress').style.width=`${Math.max(0,Math.min(1,ratio))*100}%`;
}
const wizard=window.createCalibrationFlow({steps,send,onChange:drawWizard});
$('live-begin').onclick=()=>{feedback('',null);wizard.start();};$('live-pause').onclick=()=>wizard.pause();$('live-start').onclick=()=>{wizard.stop();const who=latest?.currentPlayer;send({type:who&&latest.publicState.hardware[who].recalibrating?'resume_calibration':'start'});};
function restart(){wizard.stop();send({type:'restart'});}
$('live-play-again').onclick=restart;
$('live-next-puzzle').onclick=event=>{if(window.EscapeSession){event.preventDefault();window.EscapeSession.request({type:'select_challenge',challenge:3});}};
$('live-restart').onclick=()=>{if(confirm('Restart this challenge for both players? Calibration will be kept.'))restart();};
function recalibrate(scope){
 if(confirm(`Recalibrate your ${scope==='colors'?'colors':'controller'}? The game pauses and keeps your exact position, checkpoint, revealed roads and completed scans.`)){wizard.stop();send({type:'reset_calibration',scope});}
}
$('live-invert-horizontal').onclick=()=>send({type:'set_horizontal_inverted',enabled:!latest?.publicState.hardware[latest.currentPlayer].invertHorizontal});
$('live-reset-colors').onclick=()=>recalibrate('colors');
$('live-reset-all').onclick=()=>recalibrate('all');
$('live-color-recalibrate').onclick=()=>recalibrate('colors');
$('live-cancel-calibration').onclick=()=>{wizard.stop();send({type:'cancel_calibration'});};
$('live-manual-color').onclick=()=>{
 const nav=latest?.publicState.navigation,who=latest?.currentPlayer;
 if(nav&&confirm(`Manually confirm your ${String(nav.targets[who]).toUpperCase()} target? This uses your confirmation instead of the sensor, and completes only your current task.`))send({type:'manual_confirm_color',gateIndex:nav.gateIndex});
};
function render(state){
 latest=state;
 $('live-next-puzzle').href='/puzzle/'+state.currentPlayer+'?choose=1';
 const pub=state.publicState,hardware=pub.hardware,who=state.currentPlayer,own=hardware[who],partner=hardware[who==='A'?'B':'A'],nav=pub.navigation;
 if(who==='B'&&stepRole!=='B'){
  wizard.stop();stepRole='B';steps.splice(3,steps.length-3,
   {id:'bright',label:'Let the light in',detail:'Uncover the little window. Use your room light or a phone light and hold it steady.',icon:'☀',prepareMs:3800},
   {id:'dark',label:'Cover your sensor',detail:'Fully cover the small light/color sensor with your hand. Keep it covered until the checkmark appears.',icon:'●',prepareMs:3800});
  rebuildSteps();$('live-reset-colors').textContent='Set up light again';$('live-color-recalibrate').textContent='Set up light again';
  $('live-manual-color').textContent='My light is ready';
 }
 const ownRecal=own.recalibrating===true;
 $('live-invert-horizontal').hidden=false;
 $('live-invert-horizontal').textContent=own.invertHorizontal?'Left/right reversed · restore calibrated direction':'Reverse left/right';
 $('live-invert-horizontal').disabled=busy||Boolean(own.capturing);
 const next=ownRecal?'setup':state.phase==='COMPLETE'?'complete':nav.phase==='COLOR_TASK'?'color':nav.phase==='REVEAL'?'reveal':'navigate';
 document.body.dataset.flow=next;panel.hidden=next!=='setup';complete.hidden=next!=='complete';level.hidden=next==='setup'||next==='complete';
 $('live-status').textContent=`Player ${who} · Your controller ${own.online?'connected':'disconnected'} · Partner ${partner.online&&state.partnerConnected?'connected':'not connected'}`;
 $('partner-ready').textContent=own.ready&&partner.ready?'Both controllers are ready. Let’s play!':own.ready?'You’re ready. Waiting for your partner to finish calibration.':'Finish your calibration to begin.';
 wizard.update({...own,started:pub.started&&!ownRecal});drawWizard(wizard.getState());
 for(const step of steps){const b=manual.get(step.id);b.textContent=(own.steps.includes(step.id)?'✓ ':'')+'Capture: '+step.label;b.disabled=busy||Boolean(own.capturing)||wizard.getState().running||(pub.started&&!ownRecal)||!own.online||(['right','down'].includes(step.id)&&!own.steps.includes('neutral'));}
 const joy=own.joystick,color=own.colorRaw;$('live-hardware').textContent=`Joystick: ${joy?`${joy.x}, ${joy.y}`:'unavailable'} · RGB: ${color?`${color.r}, ${color.g}, ${color.b}`:'unavailable'} · Clear: ${color?.clear??'unavailable'} · Detected: ${own.color||'none'} · Direction: ${own.axes.map(v=>v.toFixed(2)).join(', ')}`;
 if(joy){$('live-x').value=joy.x;$('live-y').value=joy.y;}
 $('setup-kicker').textContent=ownRecal?'RECALIBRATE / PROGRESS SAVED':'01 / GET READY';
 $('setup-title').textContent=ownRecal?'Fine-tune. Pick up where you left off.':who==='A'?'Let’s learn your colors.':'Let’s learn your light.';
 $('setup-lead').textContent=ownRecal?'Follow the prompts to recalibrate. Your position and progress are kept.':own.ready?'Your saved setup is ready. The game starts when both players are connected.':who==='A'?'First-time setup: show your colors once. Future games reuse this setup.':'First-time setup: uncover the window, then cover it. Future games reuse this setup.';
 if(ownRecal)$('partner-ready').textContent=`Position saved at checkpoint ${nav.lastReachedCheckpoint}. Your revealed roads and completed scans are kept.`;
 $('live-start').textContent=ownRecal?'Resume saved game →':'Start challenge →';
 $('live-start').disabled=ownRecal?(busy||Boolean(own.capturing)||!own.ready||!own.online):(pub.started||busy||Boolean(hardware.A.capturing)||Boolean(hardware.B.capturing)||!hardware.A.ready||!hardware.B.ready||!hardware.A.online||!hardware.B.online||!state.partnerConnected);
 $('live-cancel-calibration').hidden=!ownRecal;$('live-cancel-calibration').disabled=busy||Boolean(own.capturing);
 for(const id of ['live-reset-colors','live-reset-all','live-restart'])$(id).disabled=busy||Boolean(own.capturing);
 $('live-play-again').disabled=false;
 const ownDone=nav.gateCompleted[who];
 $('scan-help').hidden=next!=='color';
 $('live-manual-color').disabled=ownDone||state.paused||busy||Boolean(own.capturing);
 $('live-color-recalibrate').disabled=busy||Boolean(own.capturing);
 $('challenge-kicker').textContent=`02 / ${next==='color'?'FIND IT TOGETHER':next==='reveal'?'PATH UNLOCKED':'MOVE TOGETHER'} · ONE SHARED TASK`;
 $('challenge-title').textContent=next==='color'?(ownDone?'Your color is locked.':`Find something ${String(nav.targets[who]).toUpperCase()}.`):next==='reveal'?'The fog is lifting!':'Guide the piece together.';
 $('challenge-detail').textContent=next==='color'?(ownDone?'Nice find! Wait for your partner to finish their scan.':'Look around your room. Hold an object of that color over the little window until it lights up.'):next==='reveal'?'The rest of the path is open. Release both joysticks, then continue.':who==='A'?'You steer LEFT and RIGHT. Your partner steers UP and DOWN.':'You steer UP and DOWN. Your partner steers LEFT and RIGHT.';
 const segment=Number.isInteger(nav.segmentIndex)?nav.segmentIndex:nav.lastReachedCheckpoint;
 const multiplier=Number.isFinite(nav.movementMultiplier)?nav.movementMultiplier:[1.6,3.2][segment]||1.6;
 const difficulty=nav.difficulty||['Easy','Hard'][segment]||'Easy';
 $('map-caption').textContent=next==='color'?'At the checkpoint · show yellow and cover the light window':`Path ${segment+1} / ${nav.segmentCount||2} · ${['Gentle','Extra quick'][segment]} · ${segment?'Tiny pushes work best':'Stay on the paper path'}`;
 $('steering-guide').hidden=next==='color';$('steering-own').textContent=who==='A'?'← YOU →':'↑ YOU ↓';$('steering-partner').textContent=who==='A'?'↑ PARTNER ↓':'← PARTNER →';$('nav-phase-message').textContent=pub.notice;
 for(const p of ['A','B']){$('scan-progress-'+p).value=nav.gateCompleted[p]?1:nav.scanProgress?.[p]||0;$('color-card-'+p).classList.toggle('is-locked',nav.gateCompleted[p]);$('color-status-'+p).textContent=nav.gateCompleted[p]?(nav.manualConfirmed?.[p]?'✓ Manually confirmed':'✓ Color locked'):p===who?'Hold your object over the little window':'Partner is searching…';}
 if(nav.targets.B==='bright'||nav.targets.B==='dark'){
  const bright=nav.targets.B==='bright';
  if(!nav.gateCompleted.B)$('color-status-B').textContent=who==='B'?(bright?'Keep the little window uncovered.':'Keep the little window covered.'):'Your partner is changing the light.';
  $('color-target-B').textContent=bright?'LIGHT / UNCOVER':'DARK / COVER';
  $('swatch-B').setAttribute('class','color-swatch');$('swatch-B').style.background=bright?'#f5bd4d':'#243d37';
  $('color-progress').textContent=`Shared task: ${(nav.gateCompleted.A?50:0)+(nav.gateCompleted.B?50:0)}% · A color · B light`;
  $('nav-objective').textContent=next==='color'?'A finds the color; B changes the light. Both are needed.':$('nav-objective').textContent;
  if(who==='B'){
   $('challenge-title').textContent=next==='color'?(ownDone?'Your light task is locked.':bright?'Let the light in.':'Cover your sensor.'):next==='reveal'?'The fog is lifting!':'Guide the piece together.';
   $('challenge-detail').textContent=next==='color'?(ownDone?'Wait for A to finish their color.':bright?'Uncover the little window or shine a light on it. Hold until the bar fills.':'Cover the little window with your hand. Hold it there until the bar fills.'):next==='reveal'?'Release both joysticks to move together.':'You steer UP and DOWN. Your partner steers LEFT and RIGHT.';
  }
 }
 if(next!==screen){screen=next;if(next==='complete')$('success-title').focus({preventScroll:true});else if(['color','navigate','reveal'].includes(next))$('challenge-title').focus({preventScroll:true});}
}
setInterval(()=>wizard.tick(),100);
document.addEventListener('visibilitychange',()=>{if(document.hidden)wizard.pause('Calibration paused while this window was hidden. Click Continue when you return.');});
function connect(){
 const port=params.get('port')||'8766';if(!token){$('live-status').textContent='Open your private player link printed by the game server.';return;}if(!/^\d{1,5}$/.test(port)||Number(port)>65535){$('live-status').textContent='Invalid server port.';return;}
 const epoch=++socketEpoch;socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.hostname}:${port}/?token=${encodeURIComponent(token)}`);
 socket.onopen=()=>{if(window.EscapeSession?.enter(send))return;$('live-status').textContent='Connected. Waiting for controller data…';};
 socket.onmessage=event=>{if(epoch!==socketEpoch)return;let state;try{state=JSON.parse(event.data);}catch{return;}if(window.EscapeSession?.receive(state))return;if(state.type==='notice'){busy=state.busy===true;feedback(state.message,state.ok);wizard.notice(state);if(latest)render(latest);return;}if(window.EscapeTogether.receiveSnapshot(state))render(state);};
 socket.onerror=()=>{$('live-status').textContent='Cannot connect. Check that the game server is running.';};
 socket.onclose=event=>{if(epoch!==socketEpoch)return;window.EscapeSession?.disconnect();busy=false;wizard.pause('Connection lost. Reconnect, then continue calibration.');$('live-status').textContent='Disconnected. Waiting to reconnect.';$('connection').textContent='Server disconnected';$('connection').classList.add('disconnected');$('pause-info').hidden=false;$('pause-info').textContent='Paused: server disconnected.';for(const section of [panel,tools,complete,scanHelp])for(const b of section.querySelectorAll('button'))b.disabled=true;if(event.code===1008)feedback('This player link expired. Open the new link from the server terminal.',false);else setTimeout(connect,1500);};
}
document.body.dataset.flow='setup';level.hidden=true;drawWizard(wizard.getState());connect();
})();
