/* Live third challenge: authoritative snapshots, Pi microphone audio, hardware menu. */
(function(){
'use strict';
const params=new URLSearchParams(location.search);
if(params.get('chapter')!=='3'||params.get('mock')==='1')return;
const $=id=>document.getElementById(id),token=params.get('token'),port=params.get('port')||'8766';
const panel=document.createElement('section');panel.className='calibration';panel.id='puzzle-connection';
panel.innerHTML=`<h2>Your machine</h2><p id="puzzle-status" role="status">Connecting…</p>
<button id="puzzle-play" disabled>Listen</button><p id="puzzle-pi-status" role="status">Waiting for a message.</p><details><summary>Sound options</summary><button id="puzzle-enable-audio">Listen on this computer</button> <a id="puzzle-download" hidden download="partner-message.wav">Save message</a><audio id="puzzle-audio" controls preload="metadata" style="display:block;width:100%;margin-top:12px"></audio><p id="puzzle-audio-status" role="status"></p><p id="puzzle-diagnostic"></p></details><button id="puzzle-restart" class="secondary">Start this game again</button>`;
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
const audio=$('puzzle-audio');let socket,latest=null,epoch=0,playingId=null,loadedId=null,audioEpoch=0,request=0;
const audioUrl=id=>`/audio.wav?token=${encodeURIComponent(token)}&id=${encodeURIComponent(id)}`;
function readyText(){
 const role=latest?.privateState.role,partner=latest?.currentPlayer==='A'?'B':'A';
 const seconds=Number.isFinite(audio.duration)&&audio.duration>0?` (${audio.duration.toFixed(1)} s)`:'';
 return role==='speaker'?`Your recording was sent${seconds}. Press Play to listen to your message.`:`New recording from Player ${partner}${seconds}. Press Play to listen.`;
}
function loadClip(id){
 if(!id||id===loadedId)return;
 audioEpoch++;audio.pause();loadedId=id;playingId=null;audio.src=audioUrl(id);audio.preload='metadata';audio.load();
 $('puzzle-play').disabled=false;
 $('puzzle-play').textContent=latest?.privateState.role==='speaker'?'Listen to my message':'Listen to my partner';
 $('puzzle-download').href=audioUrl(id);$('puzzle-download').hidden=false;
 $('puzzle-audio-status').textContent=readyText();
}
function clearClip(message){
 audioEpoch++;audio.pause();audio.removeAttribute('src');audio.load();loadedId=null;playingId=null;
 $('puzzle-play').disabled=true;$('puzzle-play').textContent='Play recording';$('puzzle-download').hidden=true;
 $('puzzle-audio-status').textContent=message;
}
// Enabling sound must never erase an already received recording.
$('puzzle-enable-audio').onclick=async()=>{
 const id=latest?.publicState.puzzle.audioId;
 if(id){playback(id);return;}
 const generation=++audioEpoch;
 try{
  audio.src='data:audio/wav;base64,UklGRiYAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQIAAACAgA==';
  await audio.play();
  if(generation!==audioEpoch)return;
  audio.pause();audio.removeAttribute('src');audio.load();playingId=null;
  $('puzzle-audio-status').textContent='Sound enabled. Waiting for a recording.';
 }catch{if(generation===audioEpoch)$('puzzle-audio-status').textContent='When a recording arrives, press Play to allow sound.';}
};
function send(data){if(window.EscapeSession)data={...data,sessionVersion:window.EscapeSession.version()};if(socket?.readyState===WebSocket.OPEN)socket.send(JSON.stringify(data));else $('puzzle-status').textContent='Disconnected. Waiting to reconnect.';}
function playback(clipId){
 if(!clipId)return;
 loadClip(clipId);
 if(playingId===clipId&&!audio.paused){audio.pause();$('puzzle-audio-status').textContent='Paused. Press Play to continue.';return;}
 playingId=clipId;const generation=audioEpoch;
 audio.play().then(()=>{if(generation===audioEpoch)$('puzzle-audio-status').textContent='Playing recording.';}).catch(()=>{if(generation===audioEpoch)$('puzzle-audio-status').textContent='Press the triangle Play button in the audio player to allow sound. If loading fails, try Download recording.';});
}
$('puzzle-play').onclick=()=>{if(latest?.publicState.puzzle.audioId)window.EscapePuzzleAction({type:'play'});};
audio.addEventListener('loadedmetadata',()=>{if(loadedId)$('puzzle-audio-status').textContent=readyText();});
audio.addEventListener('ended',()=>{if(loadedId)$('puzzle-audio-status').textContent='Playback finished. Press Play to listen again.';});
audio.addEventListener('error',()=>{if(loadedId)$('puzzle-audio-status').textContent=`Could not load this recording (audio error ${audio.error?.code||'unknown'}). Try Download recording and check the file.`;});
window.EscapePuzzleAction=action=>{
 if(!latest||(latest.paused&&!['stop','play','preview'].includes(action.type)))return;
 send({type:'puzzle_action',roundId:latest.publicState.puzzle.roundId,roundToken:latest.publicState.puzzle.roundToken,action});
};
$('puzzle-restart').onclick=()=>{if(confirm('Restart both locks for both players? Joystick calibration is kept.'))send({type:'puzzle_restart'});};
function connect(){
 if(!token||!/^\d{1,5}$/.test(port)||Number(port)>65535){$('puzzle-status').textContent='Open /puzzle/A or /puzzle/B to join.';return;}
 const id=++epoch;socket=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.hostname}:${port}/?token=${encodeURIComponent(token)}&chapter=3`);
 socket.onopen=()=>{if(window.EscapeSession?.enter(send))return;send({type:'puzzle_enter'});};
 socket.onmessage=event=>{
  if(id!==epoch)return;let state;try{state=JSON.parse(event.data);}catch{return;}
  if(window.EscapeSession?.receive(state))return;if(state.type==='notice'){$('puzzle-status').textContent=state.message;return;}
  const previous=latest,old=previous?.publicState.puzzle,shared=state.publicState?.puzzle;if(!shared)return;
  latest=state;window.EscapeTogether.receiveSnapshot(state);
  pttPanel.hidden=state.privateState.role!=='speaker'||shared.lockOpened;
  ptt.disabled=state.paused||shared.recordingState==='UPLOADING';
  ptt.textContent=shared.recordingState==='STARTING'?'Starting microphone… keep holding':shared.recordingState==='RECORDING'?'● Recording… release to send':shared.recordingState==='UPLOADING'?'Sending automatically…':shared.recordingState==='SENT'?'✓ Sent · hold to record another message':'Hold to talk · release to send';
  ptt.style.background=shared.recordingState==='RECORDING'?'#b64036':'#f5bd4d';
  $('puzzle-ptt-device').textContent=(state.privateState.pttAvailable?'Use the blue button in the pink square.':'Use the hold button on this screen.');
  $('puzzle-mic-error').textContent=shared.recordError?'Could not send. Try holding the button again.':'';
  $('puzzle-diagnostic').textContent=shared.recordError||'';
  $('puzzle-status').textContent=state.paused?state.pauseReason:`Player ${state.currentPlayer} · Round ${shared.roundId+1}`;
  if(old&&old.roundToken!==shared.roundToken){clearClip('New round. Waiting for the next recording.');request=0;}
  else if(old?.audioId&&!shared.audioId)clearClip('Recording a new message… let go of the blue button to send.');
  if(shared.audioId)loadClip(shared.audioId);
  else if(!old)$('puzzle-audio-status').textContent='Waiting for a recording. Your partner holds the blue button to talk, then lets go to send.';
  const output=state.privateState.piPlayback||{state:'IDLE'};
  if(output.state==='ERROR')$('puzzle-pi-status').textContent='Could not play. Try Listen again.';
  else if(output.state==='STARTING')$('puzzle-pi-status').textContent='Getting your message ready…';
  else if(output.state==='PLAYING')$('puzzle-pi-status').textContent='Playing your message…';
  else if(output.state==='ENDED')$('puzzle-pi-status').textContent='Finished. Press Listen to hear it again.';
  else if(output.state==='STOPPED')$('puzzle-pi-status').textContent='Stopped.';
  else if(output.state==='STOPPING')$('puzzle-pi-status').textContent='Stopping…';
  else $('puzzle-pi-status').textContent=shared.audioId?'Message ready. Press Listen.':'Waiting for a recording.';
  if(shared.audioId)$('puzzle-play').textContent=['STARTING','PLAYING'].includes(output.state)?'Stop listening':state.privateState.role==='speaker'?'Listen to my message':'Listen to my partner';
  // Physical joystick playback is announced by a per-player event counter.
  const playEvent=state.privateState.audioPlay;
  if(playEvent&&playEvent.serial>request){request=playEvent.serial;playback(playEvent.id);}
  const radio=$('level-3').querySelector('.l3-radio-heading small');if(radio)radio.textContent='HOLD TO TALK';const radioPanel=$('level-3').querySelector('.l3-radio');if(radioPanel)radioPanel.setAttribute('aria-label','Your voice message');
  if(state.level==='COMPLETE'){$('puzzle-status').textContent='Both locks opened. Escape complete!';audio.pause();}
 };
 socket.onerror=()=>{$('puzzle-status').textContent='Cannot connect to the game server.';};
 socket.onclose=event=>{if(id!==epoch)return;window.EscapeSession?.disconnect();audio.pause();$('puzzle-status').textContent='Disconnected. Puzzle controls are paused.';latest=null;if(event.code!==1008)setTimeout(connect,1500);else $('puzzle-status').textContent='Return home and choose your player again.';};
}
connect();
})();
