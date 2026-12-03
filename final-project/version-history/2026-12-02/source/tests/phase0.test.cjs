const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const base=path.resolve(__dirname,'../frontend');
const html=fs.readFileSync(path.join(base,'index.html'),'utf8');
function boot(search){
 const els={}; function el(id){return els[id]??={id,hidden:false,value:'',textContent:'',firstChild:{textContent:''},style:{},attrs:{},events:{},classList:{toggle(){},add(){},remove(){}},setAttribute(k,v){this.attrs[k]=String(v)},addEventListener(k,f){this.events[k]=f}}}
 el('mock-panel').hidden=true; const defaults={'mock-level':'1','mock-phase':'MATCHING','mock-partner':'true','mock-paused':'false','mock-own':'.45','mock-own-valid':'true','mock-partner-valid':'true','mock-hold':'0','mock-checkpoint':'0','mock-gate':'0','mock-done-A':'false','mock-done-B':'false','mock-position':'0','mock-round':'0'};Object.entries(defaults).forEach(([k,v])=>el(k).value=v);
 const ctx={window:{},document:{getElementById:el},location:{search},URLSearchParams};vm.createContext(ctx);
 for(const f of ['state-adapter.js','map-data.js','geometry-utils.js','mock-provider.js','calibration.js','app.js']){vm.runInContext(fs.readFileSync(path.join(base,f),'utf8'),ctx);Object.assign(ctx,ctx.window)}
 return {ctx,el,change(id,value){el(id).value=value},apply(){el('mock-apply').events.click()}};
}
for(const role of ['A','B']){
 const b=boot('?mock=1&player='+role);assert.equal(b.el('identity').textContent,'Player '+role);assert.equal(b.el('mock-panel').hidden,false);
 assert(b.el('task').textContent.includes(role==='A'?'eye openness':'mouth opening'));assert(!b.el('level-1').hidden);
 let eye=b.el('current-left-lid').attrs.height,mouth=b.el('current-mouth').attrs.d;b.change('mock-own','0.9');b.apply();assert.equal(b.el('current-left-lid').attrs.height===eye,role==='B');assert.equal(b.el('current-mouth').attrs.d===mouth,role==='A');
 b.change('mock-partner','false');b.change('mock-paused','true');b.change('mock-level','2');b.change('mock-phase','COLOR_TASK');b.change('mock-checkpoint','1');b.change('mock-done-A','true');b.apply();assert(b.el('partner').textContent.includes('disconnected'));assert(!b.el('pause-info').hidden);assert(!b.el('level-2').hidden);assert.equal(b.el('checkpoints').textContent,'Checkpoint 1 reached!');assert(b.el('color-progress').textContent.includes('50%'));
 b.change('mock-level','3');b.change('mock-round','0');b.apply();assert.equal(b.el('role-title').textContent,role==='A'?'Decoder':'Speaker');assert(!('pictures' in b.ctx.window.EscapeTogether.getLatest().privateState));
 b.change('mock-round','1');b.apply();assert.equal(b.el('role-title').textContent,role==='A'?'Speaker':'Decoder');
 const snapshot=b.ctx.window.EscapeTogether.getLatest();assert.equal(b.ctx.window.EscapeTogether.receiveSnapshot(snapshot),false);snapshot.stateVersion++;snapshot.currentPlayer=role==='A'?'B':'A';assert.equal(b.ctx.window.EscapeTogether.receiveSnapshot(snapshot),false);
}
const production=boot('?player=B');assert.notEqual(production.el('mock-panel').hidden,false);assert(!production.el('identity').textContent.includes('Player B'));
assert(html.includes('id="target-component"')&&html.includes('id="current-component"')&&html.includes('class="navigation-map"'));
console.log('Passed: A/B mock views, state changes, independent face channels, connection/pause, map updates, role swap, identity/version guards, production role isolation, SVG presence.');
