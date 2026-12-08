// Exercise the actual client scripts with a DOM/WebSocket harness; no visual browser.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const nodes=new Map(),sent=[],intervals=[];let clock=0;
function element(tag='div'){
 const classes=new Set();
 const el={tag,children:[],dataset:{},style:{},disabled:false,textContent:'',value:0,hidden:false,
 classList:{add:x=>classes.add(x),remove:x=>classes.delete(x),toggle(x,on){if(on)classes.add(x);else classes.delete(x);}},
 append(child){this.children.push(child);},prepend(child){this.children.unshift(child);},insertBefore(child){this.children.unshift(child);},replaceWith(){},focus(){},setAttribute(k,v){this[k]=v;},getAttribute(k){return this[k];},removeAttribute(k){delete this[k];},load(){},play(){this.paused=false;return Promise.resolve();},pause(){this.paused=true;},
 addEventListener(name,fn){this[name==='click'?'clickEvent':name]=fn;},click(){if(!this.disabled)(this.onclick||this.clickEvent)?.();},querySelector(){return nodes.get('map-svg');},
 querySelectorAll(){const found=[];function visit(e){if(e.tag==='button')found.push(e);for(const c of e.children)visit(c);}visit(this);return found;}};
 Object.defineProperty(el,'id',{get(){return this._id;},set(id){this._id=id;nodes.set(id,this);}});
 Object.defineProperty(el,'innerHTML',{set(html){for(const m of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"/g)){const c=element(m[1]);c.id=m[2];this.children.push(c);}}});return el;
}
const main=element('main');
for(const id of ['level-3','l3-speaker-actions']){const e=element();e.id=id;e.querySelector=()=>null;}
nodes.get('l3-speaker-actions').parentNode=element();
let projected=null;
class FakeSocket{static OPEN=1;constructor(){this.readyState=1;FakeSocket.latest=this;}send(raw){sent.push(JSON.parse(raw));}}
const context={document:{createElement:element,getElementById:id=>nodes.get(id),querySelector:()=>main},window:{addEventListener(){},EscapeTogether:{receiveSnapshot:s=>{projected=s;return true;}}},location:{search:'?chapter=3&token=test',hostname:'localhost',protocol:'http:'},URLSearchParams,WebSocket:FakeSocket,setTimeout:()=>0,confirm:()=>true};
vm.createContext(context);vm.runInContext(fs.readFileSync('frontend/puzzle-live.js','utf8'),context);
const ws=FakeSocket.latest;ws.onopen();assert.deepEqual(sent.pop(),{type:'puzzle_enter'});
function snapshot(round=0,id='clip',serial=0,roundToken='r0',playState='IDLE'){
 ws.onmessage({data:JSON.stringify({currentPlayer:'A',level:3,paused:false,pauseReason:'',privateState:{role:round?'speaker':'decoder',piPlayback:{state:playState,device:'UACDemoV10',error:''},audioPlay:serial?{serial,id}:null},publicState:{puzzle:{roundId:round,roundToken,audioId:id}}})});
}
snapshot();assert.equal(nodes.get('puzzle-audio').src,'/audio.wav?token=test&id=clip');assert.equal(nodes.get('puzzle-play').disabled,false);assert.match(nodes.get('puzzle-audio-status').textContent,/New recording from Player B/);assert.equal(nodes.get('puzzle-download').hidden,false);
context.window.EscapePuzzleAction({type:'lock_edit',slot:0,direction:'up'});
assert.deepEqual(sent.pop(),{type:'puzzle_action',roundId:0,roundToken:'r0',action:{type:'lock_edit',slot:0,direction:'up'}});
nodes.get('puzzle-play').click();assert.deepEqual(sent.pop(),{type:'puzzle_action',roundId:0,roundToken:'r0',action:{type:'play'}});nodes.get('puzzle-enable-audio').click();assert.equal(nodes.get('puzzle-audio').src,'/audio.wav?token=test&id=clip');
snapshot(0,'clip',1);assert.equal(nodes.get('puzzle-audio').src,'/audio.wav?token=test&id=clip');
snapshot(0,'clip',0,'r0','PLAYING');assert.equal(nodes.get('puzzle-play').textContent,'Stop listening');assert.match(nodes.get('puzzle-pi-status').textContent,/Playing your message/);
snapshot(1,null,0,'r1');assert.equal(nodes.get('puzzle-play').disabled,true);assert.equal(nodes.get('puzzle-audio').src,undefined);assert.equal(nodes.get('puzzle-audio').paused,true);
snapshot(1,'own-clip',0,'r1');assert.match(nodes.get('puzzle-play').textContent,/Listen to my message/);assert.match(nodes.get('puzzle-audio-status').textContent,/Your recording was sent/);assert.equal(nodes.get('puzzle-audio').src,'/audio.wav?token=test&id=own-clip');
ws.onclose({code:1006});context.window.EscapePuzzleAction({type:'record'});assert.equal(sent.length,0);
console.log('Live puzzle UI PASS: join, role snapshot, round-bound actions, physical-command audio playback, role-swap clearing and disconnect');
