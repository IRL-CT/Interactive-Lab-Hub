// Exercise the actual client scripts with a DOM/WebSocket harness; no visual browser.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const nodes=new Map(),sent=[],intervals=[];let clock=0;
function element(tag='div'){
 const classes=new Set();
 const el={tag,children:[],dataset:{},style:{},disabled:false,textContent:'',value:0,hidden:false,
 classList:{add:x=>classes.add(x),remove:x=>classes.delete(x),toggle(x,on){if(on)classes.add(x);else classes.delete(x);}},
 append(child){this.children.push(child);},prepend(child){this.children.unshift(child);},insertBefore(child){this.children.unshift(child);},replaceWith(){},focus(){},setAttribute(k,v){this[k]=v;},getAttribute(k){return this[k];},
 addEventListener(name,fn){this[name==='click'?'clickEvent':name]=fn;},click(){if(!this.disabled)(this.onclick||this.clickEvent)?.();},querySelector(){return nodes.get('map-svg');},
 querySelectorAll(){const found=[];function visit(e){if(e.tag==='button')found.push(e);for(const c of e.children)visit(c);}visit(this);return found;}};
 Object.defineProperty(el,'id',{get(){return this._id;},set(id){this._id=id;nodes.set(id,this);}});
 Object.defineProperty(el,'innerHTML',{set(html){for(const m of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"/g)){const c=element(m[1]);c.id=m[2];this.children.push(c);}}});return el;
}
const calibration=element(),level=element(); level.id='level-1'; level.querySelector=()=>calibration;
const body=element('body');
let received=null;
class FakeSocket{static OPEN=1;constructor(){this.readyState=1;FakeSocket.latest=this;}send(raw){sent.push(JSON.parse(raw));}}
const context={document:{body,querySelector:()=>element('main'),createElement:element,getElementById:id=>nodes.get(id)},window:{EscapeTogether:{receiveSnapshot:s=>{received=s;return true;}}},location:{search:'?camera=1&token=test',hostname:'localhost',protocol:'http:'},URLSearchParams,WebSocket:FakeSocket,setTimeout:()=>0};
vm.createContext(context);vm.runInContext(fs.readFileSync('frontend/camera-live.js','utf8'),context);
const ws=FakeSocket.latest;ws.onopen();assert.deepEqual(sent.pop(),{type:'face_enter'});
function snapshot(role='A',tracking=false,steps=[],done=false,extra={}){ws.onmessage({data:JSON.stringify({stateVersion:1,currentPlayer:role,partnerConnected:true,publicState:{},cameraState:{done,steps,ready:steps.length===2,partnerReady:true,tracking,status:'Tracking',preview:null,face:{eye:.55,mouth:.45,targetEye:.55,targetMouth:.45,eyeValid:tracking,mouthValid:true,holdMs:done?1200:0,holdTargetMs:1200},...extra}})});}
snapshot();assert.equal(nodes.get('camera-closed').disabled,true);assert.equal(nodes.get('camera-next').hidden,true);
snapshot('A',true);assert.equal(nodes.get('camera-closed').disabled,false);assert.equal(nodes.get('camera-open').disabled,true);nodes.get('camera-closed').click();assert.deepEqual(sent.pop(),{type:'face_capture',step:'closed'});
snapshot('A',true,['closed']);assert.equal(nodes.get('camera-open').disabled,false);nodes.get('camera-open').click();assert.deepEqual(sent.pop(),{type:'face_capture',step:'open'});
snapshot('A',true,['closed','open'],true);assert.equal(received.level,1);assert.equal(received.phase,'COMPLETE');assert.equal(nodes.get('camera-next').hidden,false);assert.equal(nodes.get('camera-next').href,'/?token=test&port=8766&choose=1');assert.equal(nodes.get('camera-success').hidden,false);assert.equal(level.hidden,true);nodes.get('camera-play-again').click();assert.deepEqual(sent.pop(),{type:'face_restart'});
snapshot('B',true,['closed','open']);assert.match(nodes.get('camera-role').textContent,/Close your lips/);assert.match(received.privateState.objective,/mouth/);
snapshot('A',true,['closed','open'],false,{roundIndex:1,roundCount:3,roundDone:true,roundName:'The surprised face',handControl:'eyebrow height',mouthControl:'mouth width'});
assert.equal(received.phase,'ROUND_COMPLETE');assert.equal(nodes.get('camera-next').hidden,false);assert.match(nodes.get('camera-title').textContent,/eyebrow height/);
context.window.EscapeSession={request:data=>sent.push(JSON.parse(JSON.stringify(data))),version:()=>0,receive:()=>false,disconnect(){}};
nodes.get('camera-next').onclick({preventDefault(){}});assert.deepEqual(sent.pop(),{type:'face_next',roundIndex:1});
snapshot('A',true,['closed','open'],true,{roundIndex:2,roundCount:3,roundDone:true});
nodes.get('camera-next').onclick({preventDefault(){}});assert.deepEqual(sent.pop(),{type:'select_challenge',challenge:2});
ws.onclose({code:1006});assert.equal(nodes.get('camera-closed').disabled,true);assert.equal(nodes.get('camera-next').hidden,true);
console.log('Camera UI PASS: real-mode routing, role instructions, tracking-dependent capture, server-confirmed completion, next challenge, disconnect');
