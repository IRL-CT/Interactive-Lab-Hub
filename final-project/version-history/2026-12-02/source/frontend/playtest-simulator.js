/* Local development simulation only. Never used as production authority. */
(function (global) {
  'use strict';
  global.createPlaytestSimulator = function(config, utils) {
    const paths=config.segments.map(s=>utils.sampleSegment(s,100));
    const limit=config.pathWidth/2-config.playerRadius, speed=140;
    let position, checkpoint, phase, hold, message, unlocked;
    const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
    function lineDistance(p,a,b){const dx=b.x-a.x,dy=b.y-a.y,den=dx*dx+dy*dy;if(!den)return dist(p,a);const t=Math.max(0,Math.min(1,((p.x-a.x)*dx+(p.y-a.y)*dy)/den));return Math.hypot(p.x-a.x-t*dx,p.y-a.y-t*dy);}
    function inside(p, ids){return ids.some(id=>paths[id] && paths[id].slice(1).some((b,i)=>lineDistance(p,paths[id][i],b)<=limit+1e-6));}
    function reset(){position={...config.start};checkpoint=0;phase='playing';hold=0;message='Local playtest · A/D and W/S';}
    function setUnlocked(ids){unlocked=[...new Set(ids)].filter(id=>Number.isInteger(id)&&id>=0&&id<paths.length);}
    function state(){return {position:{...position},lastReachedCheckpoint:checkpoint,phase,exitHold:hold,message,clearedSegments:[...unlocked]};}
    function update(dt,input){
      if(phase==='completed')return state();
      const released=input.released===true;
      if(phase==='waiting'){if(released){phase='playing';message='Controls released. Continue.';}return state();}
      const x=Math.max(-1,Math.min(1,Number(input.x)||0)),y=Math.max(-1,Math.min(1,Number(input.y)||0));
      const magnitude=Math.hypot(x,y),factor=magnitude>1?1/magnitude:1,delta=Math.min(.05,Math.max(0,Number(dt)||0));
      if(magnitude>0){
        hold=0;
        const candidate={x:position.x+x*factor*speed*delta,y:position.y+y*factor*speed*delta};
        if(!unlocked.length){message='Unlock segment 0 in the playtest controls first.';return state();}
        if(!inside(candidate,unlocked)){
          if(inside(candidate,[0,1,2])){message='The next segment is locked. Reveal it in the test controls.';return state();}
          position={...(checkpoint?config.checkpoints[checkpoint-1]:config.start)};phase='waiting';hold=0;message='Off the Path! Release both controls to continue.';return state();
        }
        position=candidate;message='Local playtest · guide the piece together.';
      }
      if(checkpoint<config.checkpoints.length && unlocked.includes(checkpoint) && dist(position,config.checkpoints[checkpoint])<=18){checkpoint++;message=`Checkpoint ${checkpoint} reached!`;}
      if(checkpoint===config.checkpoints.length && unlocked.includes(2) && dist(position,config.exit)<=22 && released){hold+=delta;if(hold>=.5){hold=.5;phase='completed';message='Challenge completed! (local playtest)';}else message=`Hold at exit: ${hold.toFixed(1)} / 0.5s`;}
      else hold=0;
      return state();
    }
    unlocked=[];reset();return {reset,setUnlocked,update,state};
  };
})(window);
