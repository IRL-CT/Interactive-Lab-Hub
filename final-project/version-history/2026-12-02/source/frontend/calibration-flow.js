/* Preparation timers never mark success: only accepted server snapshots do. */
(function(global){
'use strict';
global.createCalibrationFlow=function({steps,send,onChange,now=Date.now}){
 let saved=[],online=false,started=false,running=false,status='idle',index=-1,until=0,error='';
 function state(){return {running,status,step:steps[index]?.id||null,remaining:Math.max(0,until-now()),error};}
 function emit(){onChange(state());}
 function prepare(){index=steps.findIndex(s=>!saved.includes(s.id));if(index<0){running=false;status='done';error='';emit();return;}status='prepare';until=now()+steps[index].prepareMs;error='';emit();}
 function start(){if(!online||started)return;running=true;prepare();}
 function stop(){running=false;status='idle';index=-1;error='';emit();}
 function pause(reason='Calibration paused. Click Continue when ready.'){if(!running)return;running=false;status='paused';error=reason;emit();}
 function update(next){
  saved=Array.isArray(next.steps)?next.steps:[];online=next.online===true;started=next.started===true;
  if(started){if(running)stop();return;}
  if(running&&!online){pause('Controller disconnected. Reconnect, then continue.');return;}
  if(running&&status==='sampling'&&saved.includes(steps[index]?.id))prepare();
  else if(!running&&steps.every(s=>saved.includes(s.id))){status='done';emit();}
  else if(!running&&status==='done'){status='idle';emit();}
 }
 function notice(msg){if(running&&status==='sampling'&&msg.ok===false){running=false;status='error';error=msg.message||'Capture failed. Retry this step.';emit();}}
 function tick(){if(!running)return;if(status==='prepare'&&now()>=until){status='sampling';until=now();emit();send({type:'calibrate',step:steps[index].id});}else if(status==='sampling'&&now()-until>5000)pause('Capture timed out. Check the connection, then retry.');else if(status==='prepare')emit();}
 return {start,stop,pause,update,notice,tick,getState:state};
};
})(window);
