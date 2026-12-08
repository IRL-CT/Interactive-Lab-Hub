(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const mockMode = params.get('mock') === '1';
  const playtestMode = mockMode && params.get('playtest') === '1';
  const unit = value => Number.isFinite(value) ? Math.max(0,Math.min(1,value)) : 0;
  const label = value => typeof value === 'string' ? value : '';
  function drawFace(prefix, eye, mouth, mode='eyes-mouth') {
    eye=unit(eye); mouth=unit(mouth);
    for (const side of ['left','right']) $(prefix+'-'+side+'-lid').setAttribute('height',((1-(mode==='eyes-mouth'?eye:.8))*52).toFixed(2));
    const node=$(prefix+'-mouth'), height=mouth*32;
    node.setAttribute('fill',mode==='tilt-smile'?'none':'#243D37');
    if(mode==='brows-width') {
      const half=25+mouth*65;
      node.setAttribute('d',`M${238-half} 327 Q238 311 ${238+half} 327 Q238 343 ${238-half} 327`);
    } else if(mode==='tilt-smile') {
      node.setAttribute('d',`M184 327 Q238 ${(290+mouth*90).toFixed(2)} 294 327`);
    } else {
      node.setAttribute('d',`M184 327 Q238 ${(327-height).toFixed(2)} 294 327 Q238 ${(327+height).toFixed(2)} 184 327`);
    }
    $(prefix+'-component')?.setAttribute('transform',`rotate(${mode==='tilt-smile'?(eye-.5)*32:0} 238 250)`);
    $(prefix+'-brows')?.setAttribute('visibility',mode==='brows-width'?'visible':'hidden');
    $(prefix+'-brows')?.setAttribute('transform',`translate(0 ${mode==='brows-width'?-eye*28:0})`);
    $(prefix+'-skin')?.setAttribute('fill',mode==='brows-width'?'#86B9CC':mode==='tilt-smile'?'#91BEA1':'#F36B67');
  }
  const calibration=createCalibration({progress:$('calibration-progress'), instruction:$('calibration-instruction'), message:$('calibration-message'), capture:$('calibration-capture'), error:$('calibration-error'), reset:$('calibration-reset')},mockMode);
  let lastCleared = null, lastCheckpoint = null, lastLevel = null;
  let puzzle=null;
  const level3=typeof window.createLevel3View==='function'?window.createLevel3View({mockMode,liveMode:params.get('chapter')==='3',onAction:action=>{
    if(!puzzle){if(params.get('chapter')==='3')window.EscapePuzzleAction?.(action);return;}
    puzzle.setFailure($('mock-send-fail').checked);
    if(puzzle.perform(action)){if(action.type==='next_round')$('mock-round').value='1';mockUpdate();}
  }}):null;
  function render(state) {
    window.MachineGuide?.update(state);
    if (state.level !== lastLevel) { lastCleared=null; lastCheckpoint=null; lastLevel=state.level; }
    if(state.level!==3 && level3)level3.deactivate();
    calibration.setRole(state.currentPlayer);
    $('identity').textContent = `Player ${state.currentPlayer}`;
    $('partner').textContent = `Partner: ${state.partnerConnected ? 'connected' : 'disconnected'}`;
    $('partner').classList.toggle('disconnected',!state.partnerConnected);
    const shownPhase=state.level===2 && typeof state.publicState.navigation?.phase==='string' ? state.publicState.navigation.phase : state.phase;
    $('phase').textContent = `Phase: ${shownPhase.replaceAll('_',' ')}`;
    $('connection').textContent = state.connection === 'mock' ? 'Mock mode · local only' : state.connection === 'connected' ? 'Server connected' : 'Server disconnected';
    $('connection').classList.toggle('disconnected',state.connection !== 'connected');
    $('pause-info').hidden=!state.paused;
    $('pause-info').textContent=state.paused ? `Paused${state.pauseReason ? ': '+label(state.pauseReason) : ''}` : '';
    $('task').textContent=label(state.privateState.objective) || 'Waiting for your task.';
    $('chapter-label').textContent=state.level==='COMPLETE' ? 'Escape Together · Complete' : `Game ${state.level} of 3`;
    for (const level of [1,2,3]) $('level-'+level).hidden=state.level!==level;
    $('level-complete').hidden=state.level!=='COMPLETE';
    if (state.level===1) {
      const f=state.publicState.face || {};
      drawFace('target',f.targetEye,f.targetMouth,f.mode); drawFace('current',f.eye,f.mouth,f.mode);
      if(f.roundCount){
        $('face-completed').textContent=state.phase==='COMPLETE'?'Face matched!':`Face ${f.roundIndex+1} matched!`;
      }
      for (const part of ['eye','mouth']) {
        const valid=f[part+'Valid']===true, node=$(part+'-valid');
        const owner=(part==='eye'?'A':'B')===state.currentPlayer?'Your':'Partner’s';
        node.textContent=`${owner} ${part==='eye'?(f.handControl||part):(f.mouthControl||part)}: ${valid?'tracking':'tracking lost'}`;
        node.classList.toggle('on',valid);
      }
      const ms=Number.isFinite(f.holdMs)?Math.max(0,f.holdMs):0, total=Number.isFinite(f.holdTargetMs)&&f.holdTargetMs>0?f.holdTargetMs:1500;
      $('face-hold').textContent=`Hold: ${(ms/1000).toFixed(1)} / ${(total/1000).toFixed(1)} s`;
      $('face-progress').style.width=`${Math.min(1,ms/total)*100}%`;
      $('face-progress-track').setAttribute('aria-valuenow',Math.round(Math.min(1,ms/total)*100));
      $('face-completed').hidden=!['COMPLETE','ROUND_COMPLETE'].includes(state.phase);
      if (mockMode) $('mock-values').textContent=`Eye: ${unit(f.eye).toFixed(2)} · Mouth: ${unit(f.mouth).toFixed(2)}`;
    }
    if (state.level===2) {
      const n=state.publicState.navigation || {}, pos=n.position || {};
      if(Number.isFinite(pos.x)&&Number.isFinite(pos.y)) { $('nav-player').setAttribute('cx',pos.x);$('nav-player').setAttribute('cy',pos.y); }
      const count=Number.isInteger(n.lastReachedCheckpoint)?Math.max(0,Math.min(2,n.lastReachedCheckpoint)):0;
      for(let i=1;i<=2;i++) $('nav-checkpoint-'+i).classList.toggle('active',i<=count);
      const completed=n.gateCompleted || {}, targets=n.targets || {};
      const cleared=Array.isArray(n.clearedSegments)?n.clearedSegments.filter(i=>Number.isInteger(i)&&i>=0&&i<=2):[];
      const clearedSet=new Set(cleared);
      for(let i=0;i<3;i++) {
        const fog=$('fog-'+i), isClear=clearedSet.has(i), newlyCleared=lastCleared!==null && !lastCleared.has(i) && isClear;
        fog.classList.toggle('is-cleared',isClear);
        if(newlyCleared) fog.classList.add('fog-reveal');
        else if(!isClear || lastCleared===null) fog.classList.remove('fog-reveal');
      }
      for (let i=1;i<=2;i++) {
        const visible=i<=(n.checkpointCount??2)&&clearedSet.has(i-1);
        $('checkpoint-zone-'+i).style.display=visible?'':'none';
        $('checkpoint-label-'+i).style.display=visible?'':'none';
      }
      $('exit-marker').style.display=clearedSet.has(2)?'':'none';
      $('exit-safe').style.display=clearedSet.has(2)?'':'none';
      lastCleared=clearedSet;
      const phase=typeof n.phase==='string'?n.phase:state.phase;
      const messages={COLOR_TASK:'Find and scan your target color.',REVEAL:'Path revealed! Return both joysticks to neutral.',NAVIGATE:'Guide the piece to the next checkpoint.',COMPLETE:'Challenge Completed!'};
      $('nav-phase-message').textContent=messages[phase] || 'Waiting for navigation state.';
      if(playtestMode && typeof n.playtestMessage==='string') $('playtest-status').textContent=n.playtestMessage;
      $('nav-objective').textContent=phase==='COLOR_TASK'?'Navigation is temporarily unavailable.':phase==='NAVIGATE'?'Work together: A guides horizontally, B guides vertically.':'';
      const gate=Number.isInteger(n.gateIndex)?n.gateIndex:null;
      for(const who of ['A','B']) {
        const own=state.currentPlayer===who, color=label(targets[who]).toLowerCase(), done=completed[who]===true;
        $('color-player-'+who).textContent=`Player ${who}${own?' · You':''}`;
        $('color-card-'+who).classList.toggle('current',own);
        $('color-target-'+who).textContent=['red','yellow','blue'].includes(color)?color.toUpperCase():'Waiting for color';
        $('swatch-'+who).setAttribute('class',`color-swatch ${['red','yellow','blue'].includes(color)?color:''}`);
        $('color-status-'+who).textContent=done?'✓ Completed · locked':'Waiting for scan';
      }
      const percent=((completed.A===true?1:0)+(completed.B===true?1:0))*50;
      $('color-progress').textContent=`Color task: ${percent}% · A ${completed.A===true?'done':'waiting'} · B ${completed.B===true?'done':'waiting'}`;
      $('color-progress-fill').style.width=`${percent}%`;
      $('color-progress-track').setAttribute('aria-valuenow',percent);
      $('color-task').textContent=`Current task: ${gate===null?'waiting':gate+1}`;
      $('checkpoints').textContent=count>0?`Checkpoint ${count} reached!`:'Checkpoints reached: 0';
      lastCheckpoint=count;
      $('cleared').textContent=`Cleared path segments: ${cleared.length ? cleared.map(i=>i+1).join(', ') : 'none'}`;
    }
    if (state.level===3) {
      const role=state.privateState.role;
      if(level3)level3.render(state);
      else {
        $('role-title').textContent=role==='speaker'?'Speaker':role==='decoder'?'Decoder':'Waiting for role';
        $('role-description').textContent=role==='speaker'?'Your private picture-and-direction view will appear here.':role==='decoder'?'Your private decoding rules and lock will appear here.':'Waiting for a role-specific state.';
      }
    }
  }
  for(let i=0;i<3;i++) $('fog-'+i).addEventListener('animationend',event=>{if(event.animationName==='fog-reveal') $('fog-'+i).classList.remove('fog-reveal');});
  const adapter=createStateAdapter(render);
  // The future connection layer will call receiveSnapshot with the server's role-filtered state.
  window.EscapeTogether = Object.freeze({receiveSnapshot: snapshot => adapter.receive(snapshot), getLatest: () => adapter.getLatest()});
  if (!mockMode) return;
  const player=params.get('player')==='B'?'B':'A';
  const provider=createMockProvider(player, state=>adapter.receive(state));
  if(typeof window.createMockPuzzle==='function') {puzzle=window.createMockPuzzle(player,()=>mockUpdate());provider.attachPuzzle(puzzle);} 
  $('mock-puzzle-controls').hidden=!puzzle;
  const simulator=playtestMode ? window.createPlaytestSimulator(window.MapGeometry,window.MapGeometryUtils) : null;
  $('mock-panel').hidden=false;
  $('mock-own').value=player==='A'?'0.45':'0.30';
  $('mock-own-label').firstChild.textContent=player==='A'?'Your eye input':'Your mouth input';
  const phaseDefaults={1:'MATCHING',2:'COLOR_TASK',3:'DESCRIBE_AND_DECODE'};
  $('mock-level').addEventListener('change',()=>{$('mock-phase').value=phaseDefaults[$('mock-level').value];});
  function mockUpdate() {
    provider.emit({level:$('mock-level').value,phase:$('mock-phase').value,partner:$('mock-partner').value==='true',paused:$('mock-paused').value==='true',own:Number($('mock-own').value),ownValid:$('mock-own-valid').value==='true',partnerValid:$('mock-partner-valid').value==='true',holdMs:Number($('mock-hold').value)*1000,checkpoint:$('mock-checkpoint').value,gate:$('mock-gate').value,doneA:$('mock-done-A').value==='true',doneB:$('mock-done-B').value==='true',clearedSegments:[0,1,2].filter(i=>$('mock-clear-'+i).checked),position:$('mock-position').value,round:$('mock-round').value,sim:simulator?simulator.state():null});
  }
  $('mock-apply').addEventListener('click',mockUpdate);
  if(puzzle){
    $('mock-receive').addEventListener('click',()=>{const round=Number($('mock-round').value);puzzle.audioEvent({roundId:round,audioId:`mock-partner-r${round}`});mockUpdate();});
    $('mock-partner-open').addEventListener('click',()=>{puzzle.perform({type:'simulate_partner_open'});mockUpdate();});
    $('mock-next-round').addEventListener('click',()=>{if(puzzle.perform({type:'next_round'})){$('mock-round').value='1';mockUpdate();}});
  }
  $('mock-reset').addEventListener('click',()=>{
    $('mock-level').value='1'; $('mock-phase').value='MATCHING'; $('mock-partner').value='true'; $('mock-paused').value='false';
    $('mock-own').value=player==='A'?'0.45':'0.30'; $('mock-own-valid').value='true'; $('mock-partner-valid').value='true'; $('mock-hold').value='0';
    $('mock-checkpoint').value='0'; $('mock-gate').value='0'; $('mock-done-A').value='false'; $('mock-done-B').value='false'; $('mock-position').value='0'; [0,1,2].forEach(i=>$('mock-clear-'+i).checked=false); $('mock-round').value='0'; calibration.reset(); if(puzzle)puzzle.reset(); if(simulator){simulator.reset();$('mock-level').value='2';$('mock-phase').value='NAVIGATE';} mockUpdate();
  });
  if(playtestMode){
    $('playtest-panel').hidden=false; $('mock-level').value='2'; $('mock-phase').value='NAVIGATE'; $('mock-position').disabled=true;
    const keys=new Set(); let lastTime=null, lastSignature='';
    const allowed=['a','d','w','s'];
    function inputState(){return {x:Number(keys.has('d'))-Number(keys.has('a')),y:Number(keys.has('s'))-Number(keys.has('w')),released:keys.size===0};}
    document.addEventListener('keydown',e=>{const key=e.key.toLowerCase();if($('mock-level').value!=='2'||!allowed.includes(key)||e.metaKey||e.ctrlKey||e.altKey)return;e.preventDefault();keys.add(key);});
    document.addEventListener('keyup',e=>{const key=e.key.toLowerCase();if(allowed.includes(key))keys.delete(key);});
    window.addEventListener('blur',()=>{keys.clear();lastTime=null;});
    document.addEventListener('visibilitychange',()=>{if(document.hidden){keys.clear();lastTime=null;}});
    $('playtest-restart').addEventListener('click',()=>{keys.clear();simulator.reset();$('mock-level').value='2';$('mock-phase').value='NAVIGATE';$('mock-paused').value='false';lastTime=null;mockUpdate();});
    function loop(now){
      if($('mock-level').value==='2' && $('mock-paused').value!=='true'){
        simulator.setUnlocked([0,1,2].filter(i=>$('mock-clear-'+i).checked));
        const dt=lastTime===null?0:(now-lastTime)/1000;
        simulator.update(dt,inputState());
        const signature=JSON.stringify(simulator.state());
        if(signature!==lastSignature){lastSignature=signature;mockUpdate();}
        lastTime=now;
      } else {keys.clear();lastTime=null;}
      requestAnimationFrame(loop);
    }
    simulator.setUnlocked([0,1,2].filter(i=>$('mock-clear-'+i).checked)); mockUpdate(); requestAnimationFrame(loop);
  } else { $('mock-phase').value='MATCHING'; mockUpdate(); }
})();
