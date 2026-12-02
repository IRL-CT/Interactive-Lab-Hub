/* Local mock calibration UI; no camera, sensor samples or backend effects. */
(function (global) {
  'use strict';
  global.createCalibration = function createCalibration(elements, mockMode) {
    let role = null, step = 0, error = false;
    const instructions = {
      A:['Bring your fingers comfortably together.','Spread your fingers comfortably apart.','Calibration complete.'],
      B:['Close your mouth.','Open your mouth comfortably.','Calibration complete.']
    };
    function render() {
      const available = role === 'A' || role === 'B';
      elements.progress.textContent = available ? `Step ${Math.min(step+1,3)} of 3` : 'Waiting for your assigned role.';
      elements.instruction.textContent = available ? instructions[role][step] : '';
      elements.message.classList.toggle('calibration-error',error);
      elements.message.textContent = !mockMode ? 'Camera calibration is not connected yet.' : error ? 'Mock calibration failed. Retry this step.' : step===2 ? 'Mock calibration successful. No camera was used.' : 'Practice mode: no camera is used.';
      elements.capture.disabled = !available || !mockMode || step===2;
      elements.error.disabled = !available || !mockMode || step===2;
      elements.capture.textContent = error ? 'Retry mock sample' : 'Capture mock sample';
      elements.error.hidden = !mockMode; elements.capture.hidden = !mockMode;
    }
    function reset() { step=0; error=false; render(); }
    elements.capture.addEventListener('click',()=>{if(!mockMode || !role || step===2)return; error=false; step++; render();});
    elements.error.addEventListener('click',()=>{if(!mockMode || !role || step===2)return;error=true;render();});
    elements.reset.addEventListener('click',reset);
    render();
    return {setRole(next){if(next!==role){role=next;reset();}},reset};
  };
})(window);
