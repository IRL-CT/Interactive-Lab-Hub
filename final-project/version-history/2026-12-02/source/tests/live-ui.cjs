// Exercise real client event handlers with a small DOM/WebSocket harness; no visual browser.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const nodes=new Map(),sent=[];
function element(tag='div') {
  const el={tag,children:[],dataset:{},style:{},disabled:false,textContent:'',value:0,
    classList:{add(){},remove(){}},
    append(child){this.children.push(child);},prepend(child){this.children.unshift(child);},
    addEventListener(name,fn){this[name]=fn;},
    click(){if(!this.disabled)(this.clickHandler||this.onclick||this.clickEvent)?.();},
    querySelectorAll(){return [...this.innerNodes||[],...nodes.get('live-steps').children].filter(e=>e.tag==='button');}
  };
  el.addEventListener=(name,fn)=>{el[name==='click'?'clickEvent':name]=fn;};
  Object.defineProperty(el,'innerHTML',{set(html){
    this.innerNodes=[];
    for(const match of html.matchAll(/<(\w+)[^>]*\bid="([^"]+)"/g)) {
      const child=element(match[1]); nodes.set(match[2],child);this.innerNodes.push(child);
    }
  }});
  return el;
}
const main=element('main');
for(const id of ['nav-phase-message','connection','pause-info'])nodes.set(id,element());
class FakeSocket {
  static OPEN=1;
  constructor(){this.readyState=1;FakeSocket.latest=this;}
  send(raw){sent.push(JSON.parse(raw));}
}
const context={document:{createElement:element,getElementById:id=>nodes.get(id),
  querySelector:()=>main,querySelectorAll:()=>nodes.get('live-steps').children},
  window:{EscapeTogether:{receiveSnapshot:()=>true}},WebSocket:FakeSocket,
  location:{search:'?token=test',hostname:'localhost',protocol:'http:'},
  URLSearchParams,confirm:()=>true,setTimeout:()=>0};
vm.runInNewContext(fs.readFileSync('frontend/live-connection.js','utf8'),context);
const ws=FakeSocket.latest;
function snapshot(steps=[],extra={}) {
  const own={online:true,ready:false,steps,axes:[1,0],color:null,
    colorRaw:{r:50,g:30,b:20},joystick:{x:900,y:500},capturing:null,...extra};
  ws.onmessage({data:JSON.stringify({currentPlayer:'A',publicState:{started:false,
    hardware:{A:own,B:{...own,steps:[],axes:[0,0]}},notice:'Setup'}})});
}
snapshot();
const buttons=nodes.get('live-steps').children;
assert.equal(buttons[1].disabled,true);
buttons[0].click();
assert.deepEqual(sent.pop(),{type:'calibrate',step:'neutral'});
ws.onmessage({data:JSON.stringify({type:'notice',message:'Capturing neutral',busy:true})});
snapshot([], {capturing:'neutral'});
assert.equal(buttons[0].disabled,true);
ws.onmessage({data:JSON.stringify({type:'notice',message:'Saved neutral',busy:false,ok:true})});
snapshot(['neutral']);
assert.match(buttons[0].textContent,/✓/);
assert.equal(buttons[1].disabled,false);
assert.equal(nodes.get('live-x').value,900);
assert.match(nodes.get('live-next').textContent,/RIGHT/);
nodes.get('live-reset-colors').click();
assert.deepEqual(sent.pop(),{type:'reset_calibration',scope:'colors'});
nodes.get('live-reset-all').click();
assert.deepEqual(sent.pop(),{type:'reset_calibration',scope:'all'});
snapshot();
assert.doesNotMatch(buttons[0].textContent,/✓/);
ws.onmessage({data:JSON.stringify({type:'notice',message:'Too dark',busy:false,ok:false})});
assert.equal(nodes.get('live-message').style.color,'#b42318');
ws.onclose({code:1006});
assert.equal(buttons[0].disabled,true);
console.log('Live UI: capture progress/checkmarks, raw joystick preview, reset actions and errors PASS');
