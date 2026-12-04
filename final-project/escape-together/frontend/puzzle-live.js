/* Live third challenge: authoritative snapshots, Pi microphone audio, hardware menu. */
(function(){
'use strict';
const params=new URLSearchParams(location.search);
if(params.get('chapter')!=='3'||params.get('mock')==='1')return;
const $=id=>document.getElementById(id),token=params.get('token'),port=params.get('port')||'8766';
const panel=document.createElement('section');panel.className='calibration';
panel.innerHTML=`<h2>Picture & voice · connected</h2><p id="puzzle-status" role="status">Connecting…</p>
<p>Hold the dedicated Qwiic button to speak into your Pi USB microphone. Release to stop and send automatically. Your partner presses Play to listen.</p>
<button id="puzzle-enable-audio">Enable sound</button><audio id="puzzle-audio" controls preload="none" style="display:block;width:100%;margin-top:12px"></audio>
<p id="puzzle-audio-status" role="status"></p><button id="puzzle-restart" class="secondary">Restart both locks</button><a href="/">Home</a>`;
document.querySelector('main').prepend(panel);
const pttPanel=document.createElement('div');pttPanel.id='puzzle-ptt-controls';
pttPanel.innerHTML='<button id="puzzle-ptt" type="button" style="touch-action:none;user-select:none;min-height:70px;font-size:20px">Hold to talk · release to send</button><p id="puzzle-ptt-device"></p><p id="puzzle-mic-error" role="alert" style="font-weight:bold;color:#fff6e3"></p>';
$('l3-speaker-actions').parentNode.append(pttPanel);
let pointerHeld=false,heldRound=null;
function press(){if(pointerHeld||!latest||latest.paused||latest.privateState.role!=='speaker'||latest.publicState.puzzle.recordingState==='UPLOADING')return;pointerHeld=true;heldRound=latest.publicState.puzzle.roundToken;window.EscapePuzzleAction({type:'record'});}
function release(){if(!pointerHeld)return;pointerHeld=false;if(latest?.privateState.role==='speaker'&&latest.publicState.puzzle.roundToken===heldRound&&latest.publicState.puzzle.recordingState!=='UPLOADING')window.EscapePuzzleAction({type:'stop'});}
const ptt=$('puzzle-ptt');
ptt.addEventListener('pointerdown',event=>{event.preventDefault();ptt.setPointerCapture?.(event.pointerId);press();});
for(const kind of ['pointerup','pointercancel','lostpointercapture'])ptt.addEventListener(kind,release);
ptt.addEventListener('keydown',event=>{if([' ','Enter'].includes(event.key)){event.preventDefault();if(!event.repeat)press();}});
ptt.addEventListener('keyup',event=>{if([' ','Enter'].includes(event.key)){event.preventDefault();release();}});
for(const kind of ['blur','pagehide'])window.addEventListener(kind,release);
const audio=$('puzzle-audio');let socket,latest=null,epoch=0,playingId=null,request=0;
// Enable the same media element in a user gesture before physical-joystick playback.
$('puzzle-enable-audio').onclick=async()=>{
 try{audio.src='data:audio/wav;base64,UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQIAAACAgA==';await audio.play();audio.pause();audio.removeAttribute('src');audio.load();playingId=null;$('puzzle-audio-status').textContent='Sound enabled. Use your joystick or the audio controls to play recordings.';}
 catch{$('puzzle-audio-status').textContent='Use the audio player’s Play button when a recording arrives.';}
};
function send(data){if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify(data));else $('puzzle-status').textContent='Disconnected. Waiting to reconnect.';}
function playback(clipId){
 if(!clipId)return;
 if(playingId===clipId&&!audio.paused){audio.pause();return;}
 playingId=clipId;audio.src=`/audio.wav?token=${encodeURIComponent(token)}&id=${encodeURIComponent(clipId)}`;
 audio.play().then(()=>{$('puzzle-audio-status').textContent='Playing recording.';}).catch(()=>{$('puzzle-audio-status').textContent='Press Play on the audio player once to allow sound.';});
}
window.EscapePuzzleAction=action=>{
 if(!latest||(latest.paused&&action.type!=='stop'))return;
 send({type:'puzzle_action',roundId:latest.publicState.puzzle.roundId,roundToken:latest.publicState.puzzle.roundToken,action});
};
$('puzzle-restart').onclick=()=>{if(confirm('Restart both locks for both players? Joystick calibration is kept.'))send({type:'puzzle_restart'});};
function connect(){
 if(!token||!/^\d{1,5}$/.test(port)||Number(port)>65535){$('puzzle-status').textContent='Open /puzzle/A or /puzzle/B to join.';return;}
 const id=++epoch;socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.hostname}:${port}/?token=${encodeURIComponent(token)}&chapter=3`);
 socket.onopen=()=>send({type:'puzzle_enter'});
 socket.onmessage=event=>{
  if(id!==epoch)return;let state;try{state=JSON.parse(event.data);}catch{return;}
  if(state.type==='notice'){$('puzzle-status').textContent=state.message;return;}
  const previous=latest,old=previous?.publicState.puzzle,shared=state.publicState?.puzzle;if(!shared)return;
  latest=state;window.EscapeTogether.receiveSnapshot(state);
  pttPanel.hidden=state.privateState.role!=='speaker'||shared.lockOpened;
  ptt.disabled=state.paused||shared.recordingState==='UPLOADING';
  ptt.textContent=shared.recordingState==='STARTING'?'Starting microphone… keep holding':shared.recordingState==='RECORDING'?'● Recording… release to send':shared.recordingState==='UPLOADING'?'Sending automatically…':shared.recordingState==='SENT'?'✓ Sent · hold to record another message':'Hold to talk · release to send';
  ptt.style.background=shared.recordingState==='RECORDING'?'#b64036':'#f5bd4d';
  $('puzzle-ptt-device').textContent=(state.privateState.pttAvailable?'Qwiic button connected.':'Qwiic button unavailable. Use the hold button on this page or check its 0x6F connection.')+(shared.recordDevice?' Microphone: '+shared.recordDevice:'');
  $('puzzle-mic-error').textContent=shared.recordError||'';
  $('puzzle-status').textContent=state.paused?state.pauseReason:`Player ${state.currentPlayer} · ${state.privateState.role} · Round ${shared.roundId+1} · Hardware connected`;
  if(old&&(old.roundToken!==shared.roundToken||(old.audioId&&!shared.audioId))){audio.pause();audio.removeAttribute('src');audio.load();playingId=null;request=0;$('puzzle-audio-status').textContent='New round. The previous recording was cleared.';}
  // Physical joystick playback is announced by a per-player event counter.
  const playEvent=state.privateState.audioPlay;
  if(playEvent&&playEvent.serial>request){request=playEvent.serial;playback(playEvent.id);}
  const radio=$('level-3').querySelector('.l3-radio-heading small');if(radio)radio.textContent='USB MICROPHONE';const radioPanel=$('level-3').querySelector('.l3-radio');if(radioPanel)radioPanel.setAttribute('aria-label','Pi USB microphone recording');
  if(state.level==='COMPLETE'){$('puzzle-status').textContent='Both locks opened. Escape complete!';audio.pause();}
 };
 socket.onerror=()=>{$('puzzle-status').textContent='Cannot connect to the game server.';};
 socket.onclose=event=>{if(id!==epoch)return;audio.pause();$('puzzle-status').textContent='Disconnected. Puzzle controls are paused.';latest=null;if(event.code!==1008)setTimeout(connect,1500);else $('puzzle-status').textContent='Return home and choose your player again.';};
}
connect();
})();
