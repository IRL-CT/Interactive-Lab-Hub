/* Real USB cameras are read on each Pi. This page receives only its own preview. */
(function(){
'use strict';
const params=new URLSearchParams(location.search);
if(params.get('camera')!=='1'||params.get('mock')==='1')return;
const $=id=>document.getElementById(id),level=$('level-1');
document.body.classList.add('camera-mode');
level.querySelector('.calibration').hidden=true;
const panel=document.createElement('section');panel.className='calibration camera-panel';
panel.innerHTML=`<h2 id="camera-title">Your camera</h2><p id="camera-role"></p>
<div class="camera-capture"><div class="camera-preview-frame"><img id="camera-preview" width="240" height="180" alt="Your camera preview" hidden style="background:#203e38;border-radius:12px;object-fit:contain"></div><div class="camera-capture-actions"><p id="camera-status" role="status">Connecting…</p><p id="camera-calibration"></p><button id="camera-closed">1 · Save closed</button><button id="camera-open">2 · Save open</button></div></div>
<p id="camera-match"></p><p id="camera-feedback" role="status"></p>
<p>First, save your closed and open poses. Then match the face together. Hold still until the bar fills.</p>
<button id="camera-again" class="secondary">Restart face challenge</button>
<a id="camera-next" hidden style="padding:12px;background:#f5bd4d;color:#203e38;font-weight:bold;margin:12px">Continue to Challenge 2 →</a>`;
level.prepend(panel);
const success=document.createElement('section');success.id='camera-success';success.className='flow-page success-page';success.hidden=true;
success.setAttribute('aria-labelledby','camera-success-title');
success.innerHTML=`<div class="paper-confetti" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i></div><div class="success-seal" aria-hidden="true">★</div>
<p class="flow-eyebrow">01 / MADE IT, TOGETHER</p><h1 id="camera-success-title" tabindex="-1">Face matched.<br>Teamwork unlocked.</h1>
<p class="flow-lead">Challenge 1 completed! You matched the expression together.</p>
<p class="success-checks">✓ Hand and mouth in sync &nbsp; ✓ Face matched</p><div class="success-actions"><a id="camera-success-next" class="flow-primary">Continue to Challenge 2 →</a><button id="camera-play-again" class="flow-primary" type="button">Play again →</button></div>`;
document.querySelector('main').append(success);

let socket,epoch=0,latestFace=null,wasComplete=false;
const token=params.get('token'),port=params.get('port')||'8766';
function feedback(text){$('camera-feedback').textContent=text;}
function send(data){if(window.EscapeSession)data={...data,sessionVersion:window.EscapeSession.version()};if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify(data));else feedback('Disconnected. Waiting to reconnect.');}
$('camera-closed').onclick=()=>send({type:'face_capture',step:'closed'});
$('camera-open').onclick=()=>send({type:'face_capture',step:'open'});
$('camera-again').onclick=()=>send({type:'face_restart'});
$('camera-play-again').onclick=()=>send({type:'face_restart'});
$('camera-success-next').onclick=event=>{if(window.EscapeSession){event.preventDefault();const go=()=>window.EscapeSession.request({type:'select_challenge',challenge:2});if(window.MachineGuide)window.MachineGuide.chapter(2,go);else go();}};
$('camera-next').onclick=event=>{if(window.EscapeSession){event.preventDefault();window.EscapeSession.request(latestFace?.done?{type:'select_challenge',challenge:2}:{type:'face_next',roundIndex:latestFace?.roundIndex});}};
function render(state){
const c=state.cameraState;if(!c)return;latestFace=c;
const who=state.currentPlayer,isA=who==='A',f=c.face,readyBoth=c.ready&&c.partnerReady;
const hand=c.handControl||'eye openness',mouth=c.mouthControl||'mouth opening',round=c.roundIndex||0,total=c.roundCount||1;
const projected={...state,level:1,phase:c.done?'COMPLETE':c.roundDone?'ROUND_COMPLETE':readyBoth?'MATCHING':'CALIBRATE',
 paused:!!state.session?.proposal||!state.partnerConnected||(!c.done&&(!f.eyeValid||!f.mouthValid)),
 pauseReason:state.session?.proposal?'Waiting for both players to be ready.':!state.partnerConnected?'Waiting for the other player’s camera page.':!c.done&&!f.eyeValid?'Player A: show your hand to the USB camera.':!c.done&&!f.mouthValid?'Player B: face your USB camera.':'',
 publicState:{...state.publicState,face:f},privateState:{objective:isA?`Use your thumb and index finger to control ${hand}.`:`Open and close your mouth to control ${mouth}.`}};
window.EscapeTogether.receiveSnapshot(projected);
level.hidden=c.done;success.hidden=!c.done;document.body.dataset.flow=c.done?'complete':'matching';
if(c.done&&!wasComplete)$('camera-success-title').focus({preventScroll:true});wasComplete=c.done;
$('camera-play-again').disabled=false;
$('camera-success-next').href=`/?token=${encodeURIComponent(token)}&port=${encodeURIComponent(port)}&choose=1`;
$('camera-title').textContent=`Player ${who} · ${isA?'Hand → '+hand:'Mouth → '+mouth}`;
$('camera-role').textContent=isA?'Show your whole hand, palm facing the camera. Pinch your thumb and index finger for CLOSED; spread them apart for OPEN.':'Face the camera. Close your lips for CLOSED; open your mouth comfortably wide for OPEN.';
$('camera-status').textContent=c.tracking?(isA?'I can see your hand.':'I can see your face.'):(isA?'Hold a hand in front of your camera.':'Look toward your camera.');
$('camera-calibration').textContent=`Closed: ${c.steps.includes('closed')?'✓ saved':'waiting'} · Open: ${c.steps.includes('open')?'✓ saved':'waiting'} · Partner: ${c.partnerReady?'ready':'setting up'}`;
$('camera-closed').disabled=!c.tracking||c.done||!!c.roundDone;
$('camera-open').disabled=!c.tracking||!c.steps.includes('closed')||c.done||!!c.roundDone;
$('camera-again').disabled=false;
$('camera-next').hidden=!c.done&&!c.roundDone;
$('camera-next').textContent=c.done?'Continue to Challenge 2 →':'Next face · both players ready →';
const roundLabel=$('face-round-label');if(roundLabel)roundLabel.textContent=`Face ${round+1} of ${total} · ${c.roundName||'Match the expression together'}`;
$('camera-next').href=`/?token=${encodeURIComponent(token)}&port=${encodeURIComponent(port)}&choose=1`;
if(c.preview){const url='data:image/jpeg;base64,'+c.preview;if($('camera-preview').getAttribute('src')!==url)$('camera-preview').src=url;$('camera-preview').hidden=false;}
$('camera-match').textContent=c.done?'✓ Face matched! Next: Game 2.':c.roundDone?'✓ Face matched! Ready for the next face?':!readyBoth?'Save closed and open on both machines first.':'Match the face. Hold still until the bar fills.';
}
function connect(){
if(!token||!/^\d{1,5}$/.test(port)||Number(port)>65535){feedback('Return to the home page and choose Player A or B.');return;}
const id=++epoch;socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.hostname}:${port}/?token=${encodeURIComponent(token)}&camera=1`);
socket.onopen=()=>{if(window.EscapeSession?.enter(send))return;feedback('Connected to your Pi cameras.');send({type:'face_enter'});};
socket.onmessage=event=>{if(id!==epoch)return;let data;try{data=JSON.parse(event.data);}catch{return;}if(window.EscapeSession?.receive(data))return;if(data.type==='notice'){feedback(data.message);return;}render(data);};
socket.onerror=()=>feedback('Cannot reach the game server. Checking connection…');
socket.onclose=event=>{if(id!==epoch)return;window.EscapeSession?.disconnect();$('camera-status').textContent='Connection lost. Camera matching is paused.';for(const key of ['camera-closed','camera-open','camera-again','camera-play-again'])$(key).disabled=true;$('camera-next').hidden=true;$('camera-preview').hidden=true;if(event.code===1008)feedback('Return home and choose your player again.');else setTimeout(connect,1500);};
}
connect();
})();
