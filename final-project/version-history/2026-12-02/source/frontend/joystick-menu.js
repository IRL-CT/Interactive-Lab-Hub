/* Reusable menu direction adapter: no device or network access. */
(function(global){
'use strict';
global.createJoystickMenu=function({items,onFocus,onSlot,onCommand,onProgress,deadZone=.25,threshold=.6,holdMs=800}){
 let focus=0,armed=true,held=null,heldSince=0,fired=false;
 function list(){return items()||[];} function current(){const all=list();focus=Math.max(0,Math.min(focus,all.length-1));return all[focus];}
 function reset(){focus=0;armed=false;held=null;fired=false;onProgress(0);onFocus(focus);}
 function cancel(){held=null;fired=false;onProgress(0);}
 function direction(name,now){if(!armed)return;armed=false;const all=list(),item=current();if(!item)return;
  if(name==='left'||name==='right'){focus=Math.max(0,Math.min(all.length-1,focus+(name==='right'?1:-1)));cancel();onFocus(focus);return;}
  if(item.kind==='slot'){if(name==='up'||name==='down')onSlot(item.index,name);return;}
  if(name==='down'){held=item.id;heldSince=now;fired=false;onProgress(0);}
 }
 function neutral(){armed=true;cancel();}
 function axes(x,y,now){x=Math.abs(x)<=deadZone?0:x;y=Math.abs(y)<=deadZone?0:y;if(x===0&&y===0){neutral();return;}if(Math.abs(x)<threshold&&Math.abs(y)<threshold)return;if(Math.abs(x)>=Math.abs(y))direction(x<0?'left':'right',now);else direction(y<0?'up':'down',now);}
 function tick(now){if(held!==null&&!fired){let amount=Math.max(0,Math.min(1,(now-heldSince)/holdMs));onProgress(amount);if(amount>=1){fired=true;const id=held;onCommand(id);}}}
 function sync(){const i=focus;current();if(i!==focus)onFocus(focus);}
 return {direction,neutral,axes,tick,reset,cancel,sync,getFocus:()=>focus};
};
})(window);
