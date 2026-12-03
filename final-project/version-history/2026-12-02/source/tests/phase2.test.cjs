const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const base=path.resolve(__dirname,'../frontend');
function boot(player){
 const els={};function el(id){return els[id]??={id,value:'',checked:false,hidden:false,disabled:false,textContent:'',firstChild:{textContent:''},style:{},attrs:{},events:{},classes:new Set(),adds:{},classList:null,setAttribute(k,v){this.attrs[k]=String(v)},addEventListener(k,f){this.events[k]=f}}}
 const defaults={'mock-level':'1','mock-phase':'MATCHING','mock-partner':'true','mock-paused':'false','mock-own':'.45','mock-own-valid':'true','mock-partner-valid':'true','mock-hold':'0','mock-checkpoint':'0','mock-gate':'0','mock-done-A':'false','mock-done-B':'false','mock-position':'0','mock-round':'0'};
 Object.entries(defaults).forEach(([id,v])=>el(id).value=v);
 const document={getElementById(id){let e=el(id);if(!e.classList)e.classList={toggle(k,v){v?e.classes.add(k):e.classes.delete(k)},add(k){e.classes.add(k);e.adds[k]=(e.adds[k]||0)+1},remove(k){e.classes.delete(k)}};return e}};
 const ctx={window:{},document,location:{search:'?mock=1&player='+player},URLSearchParams};vm.createContext(ctx);
 for(const f of ['state-adapter.js','map-data.js','geometry-utils.js','mock-provider.js','calibration.js','app.js']){vm.runInContext(fs.readFileSync(path.join(base,f),'utf8'),ctx);Object.assign(ctx,ctx.window)}
 function set(id,v){el(id).value=v} function apply(){el('mock-apply').events.click()} function checked(i,v){el('mock-clear-'+i).checked=v}
 return {el,set,apply,checked,ctx};
}
for(const player of ['A','B']){
 const b=boot(player);b.set('mock-level','2');b.set('mock-phase','COLOR_TASK');b.apply();
 assert.equal(b.el('color-target-A').textContent,'RED');assert.equal(b.el('color-target-B').textContent,'BLUE');assert(b.el('color-player-'+player).textContent.includes('You'));assert(b.el('color-progress').textContent.includes('0%'));assert(!b.el('fog-0').classes.has('is-cleared'));
 b.set('mock-done-A','true');b.apply();assert(b.el('color-progress').textContent.includes('50%'));assert(b.el('color-status-A').textContent.includes('Completed'));assert(!b.el('fog-0').classes.has('is-cleared'));
 b.set('mock-done-A','false');b.set('mock-done-B','true');b.apply();assert(b.el('color-progress').textContent.includes('50%'));assert(b.el('color-status-B').textContent.includes('Completed'));assert(!b.el('fog-0').classes.has('is-cleared'));
 b.set('mock-done-A','true');b.apply();assert(b.el('color-progress').textContent.includes('100%'));assert(!b.el('fog-0').classes.has('is-cleared'));
 b.checked(0,true);b.set('mock-phase','REVEAL');b.apply();assert(b.el('fog-0').classes.has('is-cleared'));assert.equal(b.el('fog-0').adds['fog-reveal'],1);assert.equal(b.el('checkpoints').textContent,'Checkpoints reached: 0');assert(b.el('nav-phase-message').textContent.includes('neutral'));
 b.apply();assert.equal(b.el('fog-0').adds['fog-reveal'],1);
 b.set('mock-phase','COLOR_TASK');b.set('mock-gate','1');b.set('mock-checkpoint','1');b.set('mock-done-A','false');b.set('mock-done-B','false');b.apply();assert.equal(b.el('checkpoints').textContent,'Checkpoint 1 reached!');assert.equal(b.el('color-target-A').textContent,'YELLOW');assert.equal(b.el('color-target-B').textContent,'RED');assert(b.el('fog-0').classes.has('is-cleared'));
 b.set('mock-done-A','true');b.set('mock-done-B','true');b.checked(1,true);b.set('mock-phase','NAVIGATE');b.set('mock-position','60');b.apply();let before=b.ctx.window.EscapeTogether.getLatest().publicState.navigation;assert(before.gateCompleted.A&&before.gateCompleted.B);assert(b.el('nav-phase-message').textContent.includes('Guide'));assert(b.el('fog-0').classes.has('is-cleared')&&b.el('fog-1').classes.has('is-cleared'));
 b.set('mock-position','20');b.apply();let after=b.ctx.window.EscapeTogether.getLatest().publicState.navigation;assert(after.gateCompleted.A&&after.gateCompleted.B);assert.deepEqual(Array.from(after.clearedSegments),[0,1]);assert.notEqual(before.position.x,after.position.x);
 b.set('mock-gate','2');b.set('mock-checkpoint','2');b.set('mock-partner','false');b.set('mock-paused','true');b.apply();assert.equal(b.el('color-target-A').textContent,'BLUE');assert.equal(b.el('color-target-B').textContent,'YELLOW');assert(b.el('partner').textContent.includes('disconnected'));assert(!b.el('pause-info').hidden);
 b.set('mock-phase','COMPLETE');b.apply();assert(b.el('nav-phase-message').textContent.includes('Completed'));
}
console.log('Passed Phase 2: both roles, 0/50/100 and A/B order, independent fog/checkpoints, one-time reveal, gate colors, recovery snapshots, phase/position/pause.');
