(function(){
'use strict';
const $=id=>document.getElementById(id),captures={},buttons=['bright1','dark','bright2'];
let socket,lastAt=0,seq=null,busy=null,samples=[],timer=null,epoch=0,report='';
function median(values){const a=[...values].sort((a,b)=>a-b);return a.length%2?a[a.length>>1]:(a[a.length/2-1]+a[a.length/2])/2;}
function assess(c){
 if(!buttons.every(k=>c[k]))return null;
 const light=(c.bright1.median+c.bright2.median)/2,dark=c.dark.median;
 const noise=Math.max(...buttons.map(k=>c[k].range)),gap=light-dark;
 const drift=Math.abs(c.bright1.median-c.bright2.median)/Math.max(1,light);
 const enough=gap>=Math.max(5,light*.25,noise*3),repeat=drift<=.25;
 const pass=enough&&repeat&&Math.max(...buttons.map(k=>c[k].max))<65500;
 return {pass,light,dark,gap,noise,drift};
}
// Export only the deterministic report calculation for regression checks.
window.assessBrightness=assess;
function update(){
 const a=assess(captures);if(!a)return;
 $('result').textContent=a.pass?'PASS · Bright/dark separation looks usable. Share the results with Sina before enabling the B brightness task.':'NOT READY · Contrast is too small, noisy, saturated or not repeatable. Adjust the covering or lighting, then test again.';
 report=JSON.stringify({device:$('host').value,units:'raw Clear channel (not lux)',...a,captures},null,2);$('report').textContent=report;$('copy').disabled=false;
}
function enabled(){for(const k of buttons)$(k).disabled=Boolean(busy)||!socket||socket.readyState!==WebSocket.OPEN||Date.now()-lastAt>500;}
function abort(message){clearTimeout(timer);timer=null;busy=null;samples=[];$('sampling').textContent=message;enabled();}
for(const k of buttons)$(k).onclick=()=>{
 if(busy||Date.now()-lastAt>500)return;busy=k;samples=[];$('sampling').textContent='Recording 2 seconds… keep it steady.';enabled();
 timer=setTimeout(()=>{const values=samples;busy=null;samples=[];if(values.length<8){abort('Not enough fresh readings. Check the sensor connection and retry.');return;}
 captures[k]={median:median(values),range:Math.max(...values)-Math.min(...values),min:Math.min(...values),max:Math.max(...values),samples:values.length};
 $('sampling').textContent=`Saved ${k}: ${captures[k].median}.`;$(k).textContent=$(k).textContent.replace(/^✓ /,'');$(k).textContent='✓ '+$(k).textContent;update();enabled();},2000);
};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText(report);$('sampling').textContent='Copied.';}catch{const range=document.createRange();range.selectNodeContents($('report'));const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);$('sampling').textContent='Results selected. Press Cmd+C / Ctrl+C to copy.';}};
function connect(){
 const host=$('host').value.trim();if(!/^[a-zA-Z0-9.-]+$/.test(host)){$('status').textContent='Enter an IP address or hostname.';return;}
 const id=++epoch;if(socket)socket.close();abort('');lastAt=0;seq=null;
 for(const key of buttons)delete captures[key];report='';$('report').textContent='';$('copy').disabled=true;$('result').textContent='Capture all three states to compare.';
 socket=new WebSocket(`ws://${host}:8765`);$('status').textContent='Connecting to Pi B…';enabled();
 socket.onopen=()=>{if(id===epoch)$('status').textContent='Connected. Waiting for fresh sensor readings…';};
 socket.onmessage=event=>{if(id!==epoch)return;let d;try{d=JSON.parse(event.data);}catch{return;}const r=d.colorRaw;
 if(d.type!=='hardware_input'||d.sensorValid!==true||!r||!Number.isFinite(r.clear)||r.clear<0||r.clear>65535||!Number.isFinite(d.colorAgeMs)||d.colorAgeMs>=500)return;
 if(seq===d.seq)return;seq=d.seq;lastAt=Date.now();$('clear').textContent=r.clear;$('meter').max=Math.max(100,r.clear*1.3);$('meter').value=r.clear;
 $('rgb').textContent=`RGB ${r.r}, ${r.g}, ${r.b} · Clear ${r.clear} · reading age ${d.colorAgeMs} ms`;$('status').textContent='Live sensor readings ✓';
 if(busy)samples.push(r.clear);enabled();};
 socket.onclose=()=>{if(id!==epoch)return;abort('Connection lost. Reconnect and retry the capture.');$('status').textContent='Disconnected.';};
 socket.onerror=()=>{if(id===epoch)$('status').textContent='Cannot reach the sensor. Check Pi B and port 8765.';};
}
$('connect').onclick=connect;setInterval(()=>{if(lastAt&&Date.now()-lastAt>500){$('status').textContent='Sensor data stale. Check B sensor service.';if(busy)abort('Capture cancelled: readings stopped.');}enabled();},200);connect();
})();
