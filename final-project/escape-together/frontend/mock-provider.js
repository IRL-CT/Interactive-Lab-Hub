/* Independent, local snapshots. These are not shared or sent anywhere. */
(function (global) {
  'use strict';
  function createMockProvider(player, publish) {
    let version = 0, puzzle = null;
    function emit(options) {
      const level = Number(options.level), round = Number(options.round), checkpoint = Number(options.checkpoint);
      const speaker = round === 0 ? 'B' : 'A';
      const gate = Number(options.gate);
      const targets = [{A:'red',B:'blue'},{A:'yellow',B:'red'},{A:'blue',B:'yellow'}][gate];
      const role = player === speaker ? 'speaker' : 'decoder';
      const objective = level === 1 ? (player === 'A' ? 'Your task: control eye openness with your finger distance.' : 'Your task: control mouth opening with your mouth.') :
        level === 2 ? (player === 'A' ? 'Your task: scan your target color and guide horizontal movement.' : 'Your task: scan your target color and guide vertical movement.') :
        (role === 'speaker' ? 'Your task: describe the pictures and bird direction to your partner.' : 'Your task: listen and decode the pattern for the lock.');
      // Mock-only centerline sampling; no collision, gameplay or checkpoint decisions.
      const position = global.MapGeometryUtils.positionAtFraction(global.MapGeometry, (Number(options.position)||0)/100);
      const sim=options.sim || null;
      const navPhase=sim ? (sim.phase==='completed'?'COMPLETE':'NAVIGATE') : options.phase;
      const state = {
        stateVersion: ++version, room:'mock-room', currentPlayer:player, partnerConnected:options.partner,
        connection:'mock', level, phase:options.phase, paused:options.paused,
        pauseReason:options.paused ? 'Paused in mock mode.' : '',
        publicState:{
          face:{targetEye:.7,targetMouth:.4,eye:player==='A'?options.own:.7,mouth:player==='B'?options.own:.4,eyeValid:player==='A'?options.ownValid:options.partnerValid,mouthValid:player==='B'?options.ownValid:options.partnerValid,holdMs:options.holdMs,holdTargetMs:1500},
          navigation:{phase:navPhase,position:sim?sim.position:position,lastReachedCheckpoint:sim?sim.lastReachedCheckpoint:checkpoint,playtestMessage:sim?sim.message:null,playtestExitHold:sim?sim.exitHold:null,clearedSegments:options.clearedSegments,gateIndex:gate,targets,gateCompleted:{A:options.doneA,B:options.doneB}},
          roundIndex:round, speaker
        },
        privateState:{objective, ...(level===3 ? {role} : {}), ...(level===2 ? {targetColor:targets[player]} : {})}
      };
      if(level===3 && puzzle){
        puzzle.setRound(round);const projection=puzzle.projection();
        state.publicState.puzzle=projection.shared;
        Object.assign(state.privateState,projection.privateData);
      }
      publish(state);
      return state;
    }
    return {emit,attachPuzzle(value){puzzle=value;}};
  }
  global.createMockProvider=createMockProvider;
})(window);
