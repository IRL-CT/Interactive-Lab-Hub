/* DEVELOPMENT ONLY. Fixtures and mock validation are not secrets or production authority. */
(function(global){
'use strict';
const rounds=[{speaker:'B',pictures:['moon','wave','flame'],bird:'left'},{speaker:'A',pictures:['sun','leaf','wave'],bird:'right'}];
const map={moon:'circle',wave:'diamond',flame:'triangle',leaf:'square',sun:'star'};
const order=['circle','diamond','triangle','square','star'];
function createMockPuzzle(player,notify){
 let round=0,slots,recording,audioId,playing,previewed,feedback,opened=new Set(),failed=false,token=0;
 function resetRound(){token++;slots=[null,null,null];recording='IDLE';audioId=null;playing=false;previewed=false;feedback='';}
 function reset(){opened=new Set();round=0;resetRound();}
 function setRound(n){if((n===0||n===1)&&n!==round){round=n;resetRound();}}
 function setFailure(value){failed=!!value;}
 function audioEvent(event){if(!event || event.roundId!==round || typeof event.audioId!=='string' || rounds[round].speaker===player)return false;audioId=event.audioId;playing=false;feedback='New simulated recording received.';return true;}
 function projection(){
  const data=rounds[round],role=data.speaker===player?'speaker':'decoder';
  const shared={roundId:round,openedLocks:opened.size,lockOpened:opened.has(round),audioId,audioRoundId:audioId===null?null:round,recordingState:recording,playing,canSend:previewed,feedback};
  const privateData=role==='speaker'?{role,pictures:[...data.pictures],birdDirection:data.bird}:{role,chart:Object.entries(map).map(([picture,symbol])=>({picture,symbol})),slots:[...slots]};
  return {shared,privateData};
 }
 function perform(action){
  const data=rounds[round],isSpeaker=data.speaker===player;
  if(action.type==='lock_edit'&&!isSpeaker&&!opened.has(round)&&Number.isInteger(action.slot)&&action.slot>=0&&action.slot<3){
    const old=slots[action.slot],idx=order.indexOf(old);slots[action.slot]=idx<0?(action.direction==='up'?order[0]:order.at(-1)):order[(idx+(action.direction==='up'?1:-1)+order.length)%order.length];feedback='';return true;
  }
  if(action.type==='record'&&isSpeaker&&recording==='IDLE'){recording='RECORDING';feedback='Simulated recording in progress.';return true;}
  if(action.type==='stop'&&isSpeaker&&recording==='RECORDING'){recording='PREVIEW';previewed=false;feedback='Simulated recording ready to preview.';return true;}
  if(action.type==='preview'&&isSpeaker&&['PREVIEW','SENT'].includes(recording)){playing=!playing;previewed=true;feedback=playing?'Simulated preview playing.':'Simulated preview stopped.';return true;}
  if(action.type==='rerecord'&&isSpeaker&&['PREVIEW','SENT','ERROR'].includes(recording)){recording='RECORDING';playing=false;previewed=false;feedback='Simulated re-recording.';return true;}
  if(action.type==='send'&&isSpeaker&&previewed&&['PREVIEW','ERROR'].includes(recording)){
    recording='UPLOADING';playing=false;feedback='Sending simulated recording…';const active=++token,expectedRound=round;
    setTimeout(()=>{if(active!==token||round!==expectedRound)return;if(failed){recording='ERROR';feedback='Simulated send failed. Retry or record again.';}else{recording='SENT';audioId=`mock-r${round}-${active}`;feedback='Simulated recording sent.';}notify();},250);return true;
  }
  if(action.type==='play'&&!isSpeaker&&audioId){playing=!playing;feedback=playing?'Simulated playback playing.':'Simulated playback stopped.';return true;}
  if(action.type==='request_more'&&!isSpeaker){feedback='Requested more information (simulated).';return true;}
  if(action.type==='lock_submit'&&!isSpeaker&&!opened.has(round)&&slots.every(Boolean)){
    const ordered=data.bird==='left'?[...data.pictures].reverse():data.pictures;const expected=ordered.map(p=>map[p]);
    if(slots.every((value,i)=>value===expected[i])){opened.add(round);feedback='Lock opened!';}else feedback='Not quite. Check the pictures and reading direction.';return true;
  }
  if(action.type==='simulate_partner_open'&&isSpeaker){opened.add(round);feedback='Partner opened the lock (simulated).';return true;}
  if(action.type==='next_round'&&opened.has(round)&&round===0){setRound(1);return true;}
  return false;
 }
 reset();return {projection,perform,setRound,setFailure,audioEvent,reset};
}
global.createMockPuzzle=createMockPuzzle;
})(window);
