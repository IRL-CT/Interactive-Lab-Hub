const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const base=path.resolve(__dirname,'../frontend'), html=fs.readFileSync(path.join(base,'index.html'),'utf8');
function boot(search){
 const els={}; function el(id){return els[id]??={id,hidden:false,disabled:false,value:'',textContent:'',firstChild:{textContent:''},style:{},attrs:{},events:{},classList:{toggle(){},add(){},remove(){}},setAttribute(k,v){this.attrs[k]=String(v)},addEventListener(k,f){this.events[k]=f}}}
 el('mock-panel').hidden=true; const defaults={'mock-level':'1','mock-phase':'MATCHING','mock-partner':'true','mock-paused':'false','mock-own':'.45','mock-own-valid':'true','mock-partner-valid':'true','mock-hold':'0','mock-checkpoint':'0','mock-gate':'0','mock-done-A':'false','mock-done-B':'false','mock-position':'0','mock-round':'0'};Object.entries(defaults).forEach(([k,v])=>el(k).value=v);
 const ctx={window:{},document:{getElementById:el},location:{search},URLSearchParams};vm.createContext(ctx);
 for(const f of ['state-adapter.js','map-data.js','geometry-utils.js','mock-provider.js','calibration.js','app.js']){vm.runInContext(fs.readFileSync(path.join(base,f),'utf8'),ctx);Object.assign(ctx,ctx.window)}
 return {ctx,el,change(id,value){el(id).value=value},click(id){el(id).events.click()},apply(){el('mock-apply').events.click()}};
}
for(const role of ['A','B']) {
 const b=boot('?mock=1&player='+role);assert.equal(b.el('identity').textContent,'Player '+role);assert.equal(b.el('mock-panel').hidden,false);assert(b.el('task').textContent.includes(role==='A'?'finger distance':'mouth opening'));
 const oldEye=b.el('current-left-lid').attrs.height,oldMouth=b.el('current-mouth').attrs.d;b.change('mock-own','0.9');b.apply();
 assert.equal(b.el('current-left-lid').attrs.height===oldEye,role==='B');assert.equal(b.el('current-mouth').attrs.d===oldMouth,role==='A');assert.equal(b.el('current-mouth').attrs.fill,'#243D37');
 b.change('mock-own-valid','false');b.change('mock-partner-valid','false');b.change('mock-partner','false');b.change('mock-paused','true');b.change('mock-hold','0.7');b.apply();
 assert(b.el(role==='A'?'eye-valid':'mouth-valid').textContent.includes('Your'));assert(b.el(role==='A'?'mouth-valid':'eye-valid').textContent.includes('Partner'));assert(b.el('eye-valid').textContent.includes('lost'));assert(b.el('partner').textContent.includes('disconnected'));assert(!b.el('pause-info').hidden);assert.equal(b.el('face-hold').textContent,'Hold: 0.7 / 1.5 s');assert.equal(b.el('face-progress-track').attrs['aria-valuenow'],'47');assert(b.el('face-completed').hidden);
 const first=role==='A'?'together':'Close',second=role==='A'?'apart':'Open';assert(b.el('calibration-instruction').textContent.includes(first));b.click('calibration-error');assert(b.el('calibration-message').textContent.includes('failed'));b.click('calibration-capture');assert(b.el('calibration-instruction').textContent.includes(second));b.click('calibration-capture');assert(b.el('calibration-message').textContent.includes('successful'));assert(b.el('calibration-capture').disabled);b.click('calibration-reset');assert(b.el('calibration-instruction').textContent.includes(first));
 b.change('mock-phase','COMPLETE');b.apply();assert(!b.el('face-completed').hidden);b.click('mock-reset');assert(b.el('face-completed').hidden);assert.equal(b.el('face-progress').style.width,'0%');assert.equal(b.el('mock-own-valid').value,'true');
 b.change('mock-level','2');b.change('mock-phase','COLOR_TASK');b.change('mock-checkpoint','1');b.change('mock-done-A','true');b.apply();assert(!b.el('level-2').hidden);assert.equal(b.el('checkpoints').textContent,'Checkpoint 1 reached!');assert(b.el('color-progress').textContent.includes('50%'));
 b.change('mock-level','3');b.change('mock-round','0');b.apply();assert.equal(b.el('role-title').textContent,role==='A'?'Decoder':'Speaker');b.change('mock-round','1');b.apply();assert.equal(b.el('role-title').textContent,role==='A'?'Speaker':'Decoder');
 const snap=b.ctx.window.EscapeTogether.getLatest();assert.equal(b.ctx.window.EscapeTogether.receiveSnapshot(snap),false);snap.stateVersion++;snap.currentPlayer=role==='A'?'B':'A';assert.equal(b.ctx.window.EscapeTogether.receiveSnapshot(snap),false);
}
const production=boot('?player=B');assert(production.el('mock-panel').hidden);assert(production.el('calibration-capture').hidden);assert(!production.el('identity').textContent.includes('Player B'));
assert(html.includes('id="target-component"')&&html.includes('id="current-component"')&&html.includes('class="navigation-map"'));
console.log('Passed Phase 1: role-specific inputs and tasks, eye/mouth independence, tracking, pause/partner, snapshot hold/completion, calibration error/retry/reset, mock reset, L2/L3, identity/version guards.');
