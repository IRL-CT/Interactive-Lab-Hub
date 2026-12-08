// Exercise the actual client scripts with a DOM/WebSocket harness; no visual browser.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const nodes=new Map(),sent=[],intervals=[];let clock=0;
function element(tag='div'){
 const classes=new Set();
 const el={tag,children:[],dataset:{},style:{},disabled:false,textContent:'',value:0,hidden:false,
 classList:{add:x=>classes.add(x),remove:x=>classes.delete(x),toggle(x,on){if(on)classes.add(x);else classes.delete(x);}},
 append(child){this.children.push(child);},prepend(child){this.children.unshift(child);},insertBefore(child){this.children.unshift(child);},replaceWith(){},focus(){},setAttribute(){},
 addEventListener(name,fn){this[name==='click'?'clickEvent':name]=fn;},click(){if(!this.disabled)(this.onclick||this.clickEvent)?.();},querySelector(){return nodes.get('map-svg');},
 querySelectorAll(){const found=[];function visit(e){if(e.tag==='button')found.push(e);for(const c of e.children)visit(c);}visit(this);return found;}};
 Object.defineProperty(el,'id',{get(){return this._id;},set(id){this._id=id;nodes.set(id,this);}});
 Object.defineProperty(el,'innerHTML',{set(html){for(const m of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"/g)){const c=element(m[1]);c.id=m[2];this.children.push(c);}}});return el;
}
const main=element('main'),body=element('body');
for(const id of ['level-2','map-svg','color-card-A','color-card-B','color-status-A','color-status-B','nav-phase-message','connection','pause-info','color-target-B','swatch-B','color-progress','nav-objective']){const e=element();e.id=id;}
class FakeSocket{static OPEN=1;constructor(){this.readyState=1;FakeSocket.latest=this;}send(raw){sent.push(JSON.parse(raw));}}
class TestDate extends Date{static now(){return clock;}}
const document={body,hidden:false,createElement:element,getElementById:id=>nodes.get(id),querySelector:()=>main,addEventListener(){}};
const context={document,window:{EscapeTogether:{receiveSnapshot:()=>true},scrollTo(){}},WebSocket:FakeSocket,location:{search:'?token=test',hostname:'localhost',protocol:'http:'},URLSearchParams,confirm:()=>true,setTimeout:()=>0,setInterval:fn=>intervals.push(fn),Date:TestDate};
vm.createContext(context);for(const file of ['calibration-flow.js','live-connection.js'])vm.runInContext(fs.readFileSync('frontend/'+file,'utf8'),context);
const ws=FakeSocket.latest,saved=['neutral','right','down','empty','red','yellow','blue'];
function snapshot(steps=[],phase='NAVIGATE',started=false,done=false,recalibrating=false,role='A'){
 const own={online:true,ready:role==='B'?steps.length===5:steps.length===7,steps,axes:[1,0],color:null,colorRaw:{r:50,g:30,b:20},joystick:{x:900,y:500},capturing:null,recalibrating};
 ws.onmessage({data:JSON.stringify({currentPlayer:role,phase,paused:recalibrating,partnerConnected:true,publicState:{started,hardware:{A:role==='A'?own:{...own,steps:saved,ready:true},B:role==='B'?own:{...own,steps:saved,ready:true}},notice:'Ready',navigation:{phase,gateIndex:0,gateCompleted:{A:done,B:done},targets:{A:'red',B:role==='B'?'bright':'blue'},lastReachedCheckpoint:0,scanProgress:{A:.5,B:0}}}})});
}
function notice(ok,message='Saved',busy=false){ws.onmessage({data:JSON.stringify({type:'notice',ok,message,busy})});}
snapshot();assert.equal(body.dataset.flow,'navigate');assert.equal(nodes.get('live-setup').hidden,true);
snapshot([],'NAVIGATE',false,false,true);assert.equal(body.dataset.flow,'setup');assert.equal(nodes.get('level-2').hidden,true);
nodes.get('live-begin').click();clock=2000;intervals[0]();assert.deepEqual(sent.pop(),{type:'calibrate',step:'neutral'});assert.doesNotMatch(nodes.get('live-checklist').children[0].textContent,/✓/);
notice(true);snapshot(['neutral']);assert.match(nodes.get('live-checklist').children[0].textContent,/✓/);assert.equal(nodes.get('live-x').value,900);
clock+=3000;intervals[0]();assert.deepEqual(sent.pop(),{type:'calibrate',step:'right'});notice(false,'Hold fully right');assert.equal(nodes.get('live-begin').textContent,'Retry this step');assert.equal(nodes.get('setup-message').className,'flow-feedback is-error');
nodes.get('live-reset-colors').click();assert.deepEqual(sent.pop(),{type:'reset_calibration',scope:'colors'});
snapshot(saved,'NAVIGATE',true,false,true);assert.equal(nodes.get('live-start').disabled,false);nodes.get('live-start').click();assert.deepEqual(sent.pop(),{type:'resume_calibration'});
snapshot(saved,'COLOR_TASK',true);assert.equal(body.dataset.flow,'color');assert.equal(nodes.get('live-setup').hidden,true);assert.equal(nodes.get('level-2').hidden,false);assert.match(nodes.get('challenge-title').textContent,/RED/);assert.equal(nodes.get('steering-guide').hidden,true);
nodes.get('live-manual-color').click();assert.deepEqual(sent.pop(),{type:'manual_confirm_color',gateIndex:0});
nodes.get('live-color-recalibrate').click();assert.deepEqual(sent.pop(),{type:'reset_calibration',scope:'colors'});
snapshot(['neutral','right','down'],'COLOR_TASK',true,false,true);assert.equal(body.dataset.flow,'setup');assert.match(nodes.get('live-start').textContent,/Resume/);assert.equal(nodes.get('live-start').disabled,true);
nodes.get('live-cancel-calibration').click();assert.deepEqual(sent.pop(),{type:'cancel_calibration'});
snapshot(saved,'COLOR_TASK',true,false,true);assert.equal(nodes.get('live-start').disabled,false);nodes.get('live-start').click();assert.deepEqual(sent.pop(),{type:'resume_calibration'});
snapshot(saved,'REVEAL',true,true);assert.equal(body.dataset.flow,'reveal');assert.equal(nodes.get('live-success').hidden,true);
snapshot(saved,'NAVIGATE',true,true);assert.equal(body.dataset.flow,'navigate');assert.equal(nodes.get('steering-guide').hidden,false);assert.match(nodes.get('steering-own').textContent,/YOU/);
snapshot(saved,'COMPLETE',true,true);assert.equal(body.dataset.flow,'complete');assert.equal(nodes.get('live-success').hidden,false);assert.equal(nodes.get('level-2').hidden,true);
nodes.get('live-play-again').click();assert.deepEqual(sent.pop(),{type:'restart'});snapshot();assert.equal(body.dataset.flow,'navigate');assert.doesNotMatch(nodes.get('live-checklist').children[0].textContent,/✓/);
ws.onclose({code:1006});assert.equal(nodes.get('live-begin').disabled,true);
console.log('Live UI PASS: automatic capture/checkmarks/retry, setup → color → reveal → navigation → success, reset and disconnect');

snapshot(['neutral','right','down'],'COLOR_TASK',false,false,false,'B');
assert.equal(nodes.get('live-checklist').children.filter(x=>x.dataset.step==='bright').length,1);
assert.match(nodes.get('live-next').textContent,/3 \/ 5/);
nodes.get('live-begin').click();clock+=4000;intervals[0]();assert.deepEqual(sent.pop(),{type:'calibrate',step:'bright'});
notice(true);snapshot(['neutral','right','down','bright'],'COLOR_TASK',false,false,false,'B');
clock+=4000;intervals[0]();assert.deepEqual(sent.pop(),{type:'calibrate',step:'dark'});
notice(true);snapshot(['neutral','right','down','bright','dark'],'COLOR_TASK',true,false,false,'B');
assert.match(nodes.get('challenge-title').textContent,/light in/);assert.equal(nodes.get('color-target-B').textContent,'LIGHT / UNCOVER');
console.log('B brightness UI PASS: five-step wizard, bright/dark capture, task label and light instructions');
