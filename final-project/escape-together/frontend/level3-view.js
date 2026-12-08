/* Role-filtered presentation. No puzzle fixtures or answer validation. */
(function(global){
'use strict';
const images=['moon','wave','flame','leaf','sun'],symbols=['circle','diamond','triangle','square','star'];
const commands={record:'Start recording',stop:'Stop recording',preview:'Preview / stop',rerecord:'Record again',send:'Send',play:'Play / stop',request_more:'Request more',lock_submit:'Submit password',next_round:'Continue · swap roles'};
function icon(type,id){const valid=type==='art'?images:symbols;if(!valid.includes(id))return '';return `<svg class="l3-icon" role="img" aria-label="${id}"><use href="#${type}-${id}"></use></svg>`;}
global.createLevel3View=function({mockMode,liveMode=false,onAction}){
 const $=id=>document.getElementById(id);let state=null,items=[],menu=null,lastKey='',lastContent='',previousSlots=null,keys=new Set();
 function refreshFocus(){const nodes=$('level-3').querySelectorAll('[data-l3-index]');nodes.forEach(node=>node.classList.toggle('focused',Number(node.dataset.l3Index)===(menu?menu.getFocus():liveMode?(state?.privateState.focus||0):0)));}
 function makeMenu(){if(!mockMode||!global.createJoystickMenu)return null;return global.createJoystickMenu({items:()=>items,onFocus:refreshFocus,onProgress:v=>{$('l3-hold-fill').style.width=(v*100)+'%';},onSlot:(index,direction)=>onAction({type:'lock_edit',slot:index,direction}),onCommand:id=>onAction({type:id})});}
 menu=makeMenu();
 function button(id,index,text){return `<button type="button" class="l3-focusable" data-l3-index="${index}" data-l3-command="${id}" ${(mockMode||liveMode)&&!state?.paused?'':'disabled'}>${text}</button>`;}
 function render(snapshot){
  state=snapshot;const priv=snapshot.privateState||{},shared=snapshot.publicState.puzzle||{},role=priv.role,round=Number.isInteger(shared.roundId)?shared.roundId:0;
  if(liveMode){
   const {focus,holdProgress,matchProgress,audioPlay,...content}=priv;
   const signature=JSON.stringify([snapshot.level,snapshot.phase,snapshot.paused,content,shared]);
   if(signature===lastContent){$('l3-hold-fill').style.width=Math.max(0,Math.min(1,Math.max(Number(holdProgress)||0,Number(matchProgress)||0)))*100+'%';refreshFocus();return;}
   lastContent=signature;
  }
  const key=`${round}:${role}:${snapshot.level}`;if(key!==lastKey){lastKey=key;previousSlots=null;const paper=$('l3-card');paper.classList.remove('round-enter');void paper.offsetWidth;paper.classList.add('round-enter');if(menu){menu.reset();if(keys.size===0)menu.neutral();}}
  if(snapshot.paused&&menu)menu.cancel();
  $('role-title').textContent=role==='speaker'?'Speaker':role==='decoder'?'Decoder':'Waiting for role';
  $('role-description').textContent=role==='speaker'?'Describe what you see to your partner.':role==='decoder'?(liveMode?'Use the joystick to choose three symbols. A correct match unlocks automatically.':'Listen, then translate the pictures into the lock.'):'Waiting for a role-specific state.';
  $('l3-round').textContent=`Round ${round+1} · ${role==='speaker'?'Speaker':role==='decoder'?'Decoder':'Waiting'}`;
  $('l3-shared').textContent=`Locks opened: ${Number.isInteger(shared.openedLocks)?shared.openedLocks:0} / 2`;
  $('l3-speaker').hidden=role!=='speaker';$('l3-decoder').hidden=role!=='decoder';
  $('l3-pictures').innerHTML='';$('l3-bird').innerHTML='';$('l3-chart').innerHTML='';$('l3-lock').innerHTML='';$('l3-speaker-actions').innerHTML='';$('l3-decoder-actions').innerHTML='';items=[];
  const audioValid=typeof shared.audioId==='string'&&shared.audioRoundId===round;
  if(role==='speaker'){
    const pics=Array.isArray(priv.pictures)?priv.pictures.filter(p=>images.includes(p)).slice(0,3):[];
    $('l3-pictures').innerHTML=pics.map(p=>`<div>${icon('art',p)}<strong>${p}</strong></div>`).join('');
    const direction=priv.birdDirection==='left'?'left':priv.birdDirection==='right'?'right':null;
    $('l3-bird').innerHTML=direction?`<div class="l3-bird"><svg viewBox="0 0 110 60" role="img" aria-label="Bird facing ${direction}"><g ${direction==='left'?'transform="translate(110 0) scale(-1 1)"':''}><path d="M16 31 Q27 8 55 17 L78 21 91 13 88 24 106 29 88 35 Q73 46 55 44 L34 53 38 42Z" fill="#326fba"/><circle cx="81" cy="26" r="3" fill="#203e38"/><path d="M106 29 L95 25 95 33Z" fill="#f5bd4d"/></g></svg><strong>Bird faces ${direction.toUpperCase()}</strong></div>`:'';
    $('l3-record-state').textContent=`${mockMode?'Simulated recording':'USB microphone'}: ${shared.recordingState||'IDLE'}${shared.playing?' · preview playing':''}`;
    const available={IDLE:['record'],RECORDING:['stop'],PREVIEW:['preview','rerecord',...(shared.canSend?['send']:[])],UPLOADING:[],SENT:['preview','rerecord'],ERROR:['rerecord',...(shared.canSend?['send']:[])]}[shared.recordingState]||[];
    items=liveMode?[]:available.map(id=>({kind:'command',id}));$('l3-speaker-actions').innerHTML=items.map((item,i)=>button(item.id,i,commands[item.id])).join('');
  } else if(role==='decoder'){
    const chart=Array.isArray(priv.chart)?priv.chart.filter(e=>images.includes(e.picture)&&symbols.includes(e.symbol)):[];
    $('l3-chart').innerHTML=chart.map(e=>`<div>${icon('art',e.picture)}<b>${e.picture}</b><span class="chart-join">maps to</span>${icon('shape',e.symbol)}<b>${e.symbol}</b></div>`).join('');
    const slots=Array.isArray(priv.slots)?priv.slots:[null,null,null];
    items=[0,1,2].map(index=>({kind:'slot',index}));
    $('l3-lock').innerHTML=items.map((item,i)=>{const val=symbols.includes(slots[i])?slots[i]:null,changed=previousSlots!==null && previousSlots[i]!==val;return `<button type="button" class="l3-focusable" data-l3-index="${i}" data-l3-slot="${i}" aria-label="Slot ${i+1}: ${val||'empty'}" ${(mockMode||liveMode)&&!state?.paused?'':'disabled'}>${val?`<span class="dial-symbol ${changed?'dial-changed':''}">${icon('shape',val)}</span>`:'<span class="dial-empty">·</span>'}<small>${val||'empty'}</small></button>`;}).join('');
    previousSlots=slots.map(v=>symbols.includes(v)?v:null);
    $('l3-mechanism').classList.toggle('is-open',shared.lockOpened===true);
    $('l3-audio').textContent=audioValid?(shared.playing?(mockMode?'Simulated playback is playing.':'Playback is playing.'):(mockMode?'New simulated recording available.':'Partner recording available. Choose Play.')):'No recording received for this round.';
    const available=[...(audioValid?['play']:[]),'request_more',...(!shared.lockOpened&&slots.length===3&&slots.every(x=>symbols.includes(x))?['lock_submit']:[])];
    items=items.concat(available.map(id=>({kind:'command',id})));
    $('l3-decoder-actions').innerHTML=available.map((id,i)=>button(id,i+3,commands[id])).join('');
  }
  if(liveMode&&shared.lockOpened&&round===0){
    items=[{kind:'command',id:'next_round'}];
    $('l3-speaker-actions').innerHTML=role==='speaker'?button('next_round',0,commands.next_round):'';
    $('l3-decoder-actions').innerHTML=role==='decoder'?button('next_round',0,commands.next_round):'';
    $('l3-lock').querySelectorAll('button').forEach(b=>{b.disabled=true;delete b.dataset.l3Index;});
  }
  if(liveMode)$('l3-hold-fill').style.width=Math.max(0,Math.min(1,Math.max(Number(priv.holdProgress)||0,Number(priv.matchProgress)||0)))*100+'%';
  $('l3-feedback').textContent=typeof shared.feedback==='string'?shared.feedback:'';
  $('l3-feedback').classList.toggle('is-error', typeof shared.feedback==='string' && shared.feedback.startsWith('Not quite'));
  $('l3-feedback').classList.toggle('is-success',shared.lockOpened===true);
  if(shared.openedLocks>=2) $('l3-feedback').textContent='Both locks opened! Game complete (snapshot).';
  $('l3-menu-help').hidden=!(mockMode||liveMode);if(liveMode)$('l3-menu-help').textContent=shared.lockOpened?'Press the dedicated Qwiic button to continue and swap roles.':role==='speaker'?'Hold the dedicated Qwiic button to talk. Release to send automatically.': 'Joystick: LEFT / RIGHT moves focus; UP / DOWN changes a symbol. Return to center between inputs. Correct symbols unlock automatically after 0.5 s at center. Press the separate Qwiic button to confirm, play or submit. Never press down on the joystick.'; if(menu)menu.sync();refreshFocus();
 }
 $('level-3').addEventListener('click',event=>{
   if(!(mockMode||liveMode)||!state||state.paused)return;const target=event.target.closest('[data-l3-command],[data-l3-slot]');if(!target)return;
   if(target.dataset.l3Slot!==undefined)onAction({type:'lock_edit',slot:Number(target.dataset.l3Slot),direction:'up'});
   else onAction({type:target.dataset.l3Command});
 });
 if(mockMode&&menu){
  const keyMap={ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down'};
  document.addEventListener('keydown',e=>{if(!state||state.level!==3||state.paused||!keyMap[e.key]||e.metaKey||e.altKey||e.ctrlKey)return;e.preventDefault();if(keys.has(e.key))return;keys.add(e.key);menu.direction(keyMap[e.key],performance.now());});
  document.addEventListener('keyup',e=>{if(!keyMap[e.key])return;keys.delete(e.key);if(keys.size===0)menu.neutral();});
  function clear(){keys.clear();menu.reset();menu.neutral();}
  window.addEventListener('blur',clear);document.addEventListener('visibilitychange',()=>{if(document.hidden)clear();});
  function frame(now){if(state&&state.level===3&&!state.paused)menu.tick(now);requestAnimationFrame(frame);}requestAnimationFrame(frame);
 }
 function deactivate(){state=null;keys.clear();lastKey='';lastContent='';if(menu){menu.reset();menu.neutral();}}
 return {render,deactivate};
};
})(window);
