/* Real USB cameras are read on each Pi. This page receives only its own preview. */
(function(){
'use strict';
const params=new URLSearchParams(location.search);
if(params.get('camera')!=='1'||params.get('mock')==='1')return;
const $=id=>document.getElementById(id),level=$('level-1');
level.querySelector('.calibration').hidden=true;
const panel=document.createElement('section');panel.className='calibration camera-panel';
panel.innerHTML=`<h2 id="camera-title">Your USB camera</h2><p id="camera-role"></p>
<div class="camera-capture"><div class="camera-preview-frame"><img id="camera-preview" width="240" height="180" alt="Live preview from your Raspberry Pi camera" hidden style="background:#203e38;border-radius:12px;object-fit:contain"></div><div class="camera-capture-actions"><p id="camera-status" role="status">Connecting…</p><p id="camera-calibration"></p><button id="camera-closed">1 · Capture closed</button><button id="camera-open">2 · Capture open</button></div></div>
<p id="camera-match"></p><p id="camera-feedback" role="status"></p>
<p>Hold each pose steady for one second before clicking Capture. Calibrate once, then match all three faces. Hold each match for 1.2 seconds; both players confirm before the next face.</p>
<button id="camera-again" class="secondary">Restart face challenge</button>
<a id="camera-next" hidden style="padding:12px;background:#f5bd4d;color:#203e38;font-weight:bold;margin:12px">Continue to Challenge 2 →</a>`;
level.prepend(panel);
let socket,epoch=0,latestFace=null;
const token=params.get('token'),port=params.get('port')||'8766';
function feedback(text){$('camera-feedback').textContent=text;}
function send(data){if(window.EscapeSession)data={...data,sessionVersion:window.EscapeSession.version()};if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify(data));else feedback('Disconnected. Waiting to reconnect.');}
$('camera-closed').onclick=()=>send({type:'face_capture',step:'closed'});
$('camera-open').onclick=()=>send({type:'face_capture',step:'open'});
$('camera-again').onclick=()=>send({type:'face_restart'});
$('camera-next').onclick=event=>{if(window.EscapeSession){event.preventDefault();window.EscapeSession.request(latestFace?.done?{type:'select_challenge',challenge:2}:{type:'face_next',roundIndex:latestFace?.roundIndex});}};
function render(state){
const c=state.cameraState;if(!c)return;latestFace=c;
const who=state.currentPlayer,isA=who==='A',f=c.face,readyBoth=c.ready&&c.partnerReady;
const hand=c.handControl||'eye openness',mouth=c.mouthControl||'mouth opening',round=c.roundIndex||0,total=c.roundCount||1;
const projected={...state,level:1,phase:c.done?'COMPLETE':c.roundDone?'ROUND_COMPLETE':readyBoth?'MATCHING':'CALIBRATE',
 paused:!!state.session?.proposal||!state.partnerConnected||!f.eyeValid||!f.mouthValid,
 pauseReason:state.session?.proposal?'Waiting for both players to be ready.':!state.partnerConnected?'Waiting for the other player’s camera page.':!f.eyeValid?'Player A: show your hand to the USB camera.':!f.mouthValid?'Player B: face your USB camera.':'',
 publicState:{...state.publicState,face:f},privateState:{objective:isA?`Use your thumb and index finger to control ${hand}.`:`Open and close your mouth to control ${mouth}.`}};
window.EscapeTogether.receiveSnapshot(projected);
$('camera-title').textContent=`Player ${who} · ${isA?'Hand → '+hand:'Mouth → '+mouth}`;
$('camera-role').textContent=isA?'Show your whole hand, palm facing the camera. Pinch your thumb and index finger for CLOSED; spread them apart for OPEN.':'Face the camera. Close your lips for CLOSED; open your mouth comfortably wide for OPEN.';
$('camera-status').textContent=c.status+(c.tracking?' · Tracking live':' · Not tracking');
$('camera-calibration').textContent=`Closed: ${c.steps.includes('closed')?'✓ saved':'waiting'} · Open: ${c.steps.includes('open')?'✓ saved':'waiting'} · Partner: ${c.partnerReady?'calibrated':'calibrating'}`;
$('camera-closed').disabled=!c.tracking||c.done||!!c.roundDone;
$('camera-open').disabled=!c.tracking||!c.steps.includes('closed')||c.done||!!c.roundDone;
$('camera-again').disabled=false;
$('camera-next').hidden=!c.done&&!c.roundDone;
$('camera-next').textContent=c.done?'Continue to Challenge 2 →':'Next face · both players ready →';
const roundLabel=$('face-round-label');if(roundLabel)roundLabel.textContent=`Face ${round+1} of ${total} · ${c.roundName||'Match the expression together'}`;
$('camera-next').href=`/?token=${encodeURIComponent(token)}&port=${encodeURIComponent(port)}&choose=1`;
if(c.preview){const url='data:image/jpeg;base64,'+c.preview;if($('camera-preview').getAttribute('src')!==url)$('camera-preview').src=url;$('camera-preview').hidden=false;}
$('camera-match').textContent=c.done?'✓ All three faces matched! Both players can continue to Challenge 2.':c.roundDone?'✓ Face matched! Choose Next face, then wait for both players to be ready.':!readyBoth?'Finish both players’ two camera captures first.':`Hand ${Math.round(f.eye*100)}% / target ${Math.round(f.targetEye*100)}% · Mouth ${Math.round(f.mouth*100)}% / target ${Math.round(f.targetMouth*100)}%. Match and hold together.`;
}
function connect(){
if(!token||!/^\d{1,5}$/.test(port)||Number(port)>65535){feedback('Return to the home page and choose Player A or B.');return;}
const id=++epoch;socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.hostname}:${port}/?token=${encodeURIComponent(token)}&camera=1`);
socket.onopen=()=>{if(window.EscapeSession?.enter(send))return;feedback('Connected to your Pi cameras.');send({type:'face_enter'});};
socket.onmessage=event=>{if(id!==epoch)return;let data;try{data=JSON.parse(event.data);}catch{return;}if(window.EscapeSession?.receive(data))return;if(data.type==='notice'){feedback(data.message);return;}render(data);};
socket.onerror=()=>feedback('Cannot reach the game server. Checking connection…');
socket.onclose=event=>{if(id!==epoch)return;window.EscapeSession?.disconnect();$('camera-status').textContent='Connection lost. Camera matching is paused.';for(const key of ['camera-closed','camera-open','camera-again'])$(key).disabled=true;$('camera-next').hidden=true;$('camera-preview').hidden=true;if(event.code===1008)feedback('Return home and choose your player again.');else setTimeout(connect,1500);};
}
connect();
})();
