/* Photo-based, role-aware instructions. This module never decides game success. */
(function(global){
'use strict';
const params=new URLSearchParams(location.search);
if(params.get('mock')==='1')return;
const asset='assets/console-guide.webp';
let marker=0,current=null,finish=null,basicIndex=0,kind='',chapter=1;
const seenKey='escape-machine-tour-v1';
const reloaded=global.performance?.getEntriesByType?.('navigation')?.[0]?.type==='reload';
function seen(){try{return sessionStorage.getItem(seenKey)==='yes';}catch{return false;}}
function remember(){try{sessionStorage.setItem(seenKey,'yes');}catch{}}
function diagram(parts=[],labels={}){
 const id='guide-arrow-'+(++marker),active=new Set(parts);
 const points={camera:[660,185,215,115],sensor:[400,650,93,93],button:[373,793,79,79],stick:[795,745,135,135],sound:[640,430,350,120]};
 const tags={camera:[810,65,1090,110],sensor:[310,575,130,390],button:[310,845,135,1035],stick:[880,820,1080,1000],sound:[950,440,1110,280]};
 const rings=Object.entries(points).map(([part,[x,y,rx,ry]])=>`<ellipse class="guide-ring ${active.has(part)?'is-active':''}" data-part="${part}" cx="${x}" cy="${y}" rx="${rx}" ry="${ry}"/>`).join('');
 const arrows=Object.entries(labels).filter(([part])=>points[part]).map(([part,label])=>{const[x,y,tx,ty]=tags[part];return `<g class="guide-callout"><path d="M${tx} ${ty} L${x} ${y}" marker-end="url(#${id})"/><rect x="${tx-125}" y="${ty-29}" width="250" height="58" rx="20"/><text x="${tx}" y="${ty+12}" text-anchor="middle">${label}</text></g>`;}).join('');
 return `<figure class="console-diagram" aria-label="Your game machine. Highlighted parts: ${parts.join(', ')}"><img src="${asset}" alt="Cartoon of your green and cream machine: camera above, small window and blue button on the left, joystick on the right" width="1312" height="1199"><svg viewBox="0 0 1312 1199" aria-hidden="true"><defs><marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#e86858"/></marker></defs>${rings}${arrows}</svg></figure>`;
}
const basics=[
 {title:'Meet your machine.',part:['camera'],labels:{camera:'Look here'},lead:'Your camera sees your movements.',steps:['Player A: pinch and spread two fingers.','Player B: open and close your mouth.'],demo:'pinch'},
 {title:'Tilt the stick.',part:['stick'],labels:{stick:'Move gently'},lead:'Move the joystick to steer or choose.',steps:['Tilt it left, right, up or down.','Let go to stop. The stick is not a push button.'],demo:'stick'},
 {title:'Find the little window.',part:['sensor'],labels:{sensor:'Color or light'},lead:'This window sees colors and light.',steps:['A: hold a colored object over the window.','B: uncover it for light; cover it for dark.'],demo:'color'},
 {title:'Hold. Talk. Let go.',part:['button','sound'],labels:{button:'Hold to talk',sound:'Listen here'},lead:'The blue button is in the pink square.',steps:['Hold it while you describe your pictures.','Let go to send. Your partner presses it to listen.','A glowing button means it is your turn to press.'],demo:'talk'}
];
function info(n,player='A',role){
 if(n===1)return{title:'Make a face, together.',part:['camera'],labels:{camera:player==='A'?'Use your hand':'Use your mouth'},lead:'Match the target face together.',steps:player==='A'?['Hold one hand where the camera can see it.','Pinch or spread your fingers to change your part of the face.','Match together and stay still until the bar fills.']:['Look toward your camera.','Open and close your mouth to change your part of the face.','Match together and stay still until the bar fills.'],demo:player==='A'?'pinch':'mouth'};
 if(n===2)return{title:'Move. Find. Reveal.',part:['sensor','stick'],labels:{sensor:player==='A'?'Find yellow':'Cover window',stick:player==='A'?'Left / right':'Up / down'},lead:'You share one moving piece. Both players are needed.',steps:['First, steer together to the checkpoint.',player==='A'?'At the checkpoint, find yellow. Hold it over the little window.':'At the checkpoint, cover the little window with your hand.','When both finish, the fog lifts. Continue to the exit.',player==='A'?'You steer left and right. Your partner steers up and down.':'You steer up and down. Your partner steers left and right.','Reach the checkpoint, then the exit. After the checkpoint, use tiny pushes.'],demo:player==='A'?'yellow':'cover'};
 const speaker=(role|| (player==='B'?'speaker':'decoder'))==='speaker';
 return speaker?{title:'Describe your secret pictures.',part:['button','sound'],labels:{button:'Hold → talk',sound:'Let go → send'},lead:'Your partner has a picture key. Help them open the lock.',steps:['Say the three pictures and which way the bird faces.','Hold the blue button while you speak. Let go to send.','When the lock opens, both players get ready to swap jobs.'],demo:'talk'}:{title:'Listen. Build the secret code.',part:['button','stick'],labels:{button:'Press to listen',stick:'Choose symbols'},lead:'Turn your partner’s pictures into symbols.',steps:['When your button glows, press it to hear the message.','Use the picture key. Bird left? Reverse the order.','Tilt left/right to choose a dial; up/down to change its symbol.','Let go when the code matches. The lock opens by itself.'],demo:'stick'};
}
const dialog=document.createElement('dialog');dialog.id='machine-tutorial';dialog.setAttribute('aria-labelledby','tutorial-title');dialog.setAttribute('aria-describedby','tutorial-lead');
dialog.innerHTML='<div class="tutorial-top"><span id="tutorial-count"></span><button type="button" id="tutorial-close" aria-label="Close instructions">✕</button></div><div class="tutorial-body"><div id="tutorial-art"></div><div class="tutorial-copy"><h1 id="tutorial-title"></h1><p id="tutorial-lead"></p><ol id="tutorial-steps"></ol><div id="tutorial-demo" aria-hidden="true"></div><div class="tutorial-actions"><button id="tutorial-back" type="button">Back</button><button id="tutorial-next" type="button">Next →</button></div></div></div>';
document.body.append(dialog);
const $=id=>document.getElementById(id);
function draw(){
 const player=current?.currentPlayer||params.get('player')||'A',data=kind==='basics'?basics[basicIndex]:info(chapter,player,current?.privateState?.role);
 $('tutorial-count').textContent=kind==='basics'?`MEET YOUR MACHINE · ${basicIndex+1} / ${basics.length}`:`GAME ${chapter} · YOUR CONTROLS`;
 $('tutorial-title').textContent=data.title;$('tutorial-lead').textContent=data.lead;
 $('tutorial-art').innerHTML=diagram(data.part,data.labels);
 $('tutorial-steps').innerHTML=data.steps.map(step=>`<li>${step}</li>`).join('');
 $('tutorial-demo').className='gesture-demo demo-'+data.demo;
 $('tutorial-demo').innerHTML=data.demo==='talk'?'<span class="demo-button">●</span><span>Hold</span><span class="demo-wave">▂ ▅ ▇ ▅ ▂</span><span>Let go → send</span>':data.demo==='yellow'?'<span class="demo-card" style="background:#f5bd4d;border-color:#275e50"></span><span>Find yellow → show → hold</span>':data.demo==='cover'?'<span class="demo-card" style="background:#243d37;animation:none"></span><span>Cover the window → hold</span>':data.demo==='color'?'<span class="demo-card"></span><span>Find → show → hold</span>':data.demo==='mouth'?'<span class="demo-mouth"></span><span>Open ↔ close</span>':data.demo==='pinch'?'<svg class="demo-hand" viewBox="0 0 100 85"><path d="M38 75L28 45Q24 35 31 32L45 53L45 28Q45 19 53 19L58 57Q78 52 79 65L68 79Z" fill="#f5bd4d" stroke="#275e50" stroke-width="3"/><path class="pinch-finger" d="M48 50L72 15Q78 7 83 14L65 56" fill="#f5bd4d" stroke="#275e50" stroke-width="3"/></svg><span>Pinch ↔ spread</span>':'<span class="demo-knob">●</span><span>← gently →</span>';
 $('tutorial-back').hidden=kind!=='basics'||basicIndex===0;
 $('tutorial-next').textContent=kind==='basics'?(basicIndex===basics.length-1?'Got it →':'Next →'):'I understand · ready →';
}
function open(){draw();if(!dialog.open)dialog.showModal();}
function basicsTour(done=()=>{},force=false){
 if(seen()&&!force){done();return;}
 kind='basics';basicIndex=0;finish=done;open();
}
function acknowledge(n){try{sessionStorage.setItem(seenKey+'-chapter-'+n,'yes');}catch{}}
function chapterTour(n,done=()=>{}){
 kind='chapter';chapter=n;finish=()=>{acknowledge(n);done();};open();
}
function joinTour(n,done){
 let ready=false;try{ready=!reloaded&&sessionStorage.getItem(seenKey+'-chapter-'+n)==='yes';}catch{}
 if(ready)done();else chapterTour(n,done);
}
$('tutorial-close').onclick=()=>dialog.close();
$('tutorial-back').onclick=()=>{basicIndex=Math.max(0,basicIndex-1);draw();};
$('tutorial-next').onclick=()=>{
 if(kind==='basics'&&basicIndex<basics.length-1){basicIndex++;draw();return;}
 if(kind==='basics')remember();
 const callback=finish;finish=null;dialog.close();callback?.();
};
function proposalView(proposal,player,role){
 if(!['select','restart','new_game','next_round'].includes(proposal.action))return '';
 const nextRole=proposal.action==='next_round'?(role==='speaker'?'decoder':'speaker'):proposal.challenge===3?(player==='B'?'speaker':'decoder'):role;
 const data=info(proposal.challenge,player,nextRole);
 return `<div class="proposal-lesson"><div>${diagram(data.part,data.labels)}</div><div><h3>${data.title}</h3><ol>${data.steps.map(s=>`<li>${s}</li>`).join('')}</ol></div></div>`;
}
let cueKey='';
function update(state){
 current=state;
 if(state.level!==3)return;
 const box=$('puzzle-connection');if(!box)return;
 let cue=$('console-cue');
 if(!cue){cue=document.createElement('div');cue.id='console-cue';box.insertBefore(cue,$('puzzle-play'));}
 const role=state.privateState.role,p=state.publicState.puzzle||{},hint=state.privateState.buttonHint|| (role==='speaker'?'Hold the blue button to talk.':'Choose a symbol on each dial.');
 const glow=state.privateState.buttonCue||'off',key=[role,hint,glow].join(':');
 if(key===cueKey)return;cueKey=key;
 cue.innerHTML=diagram(role==='speaker'?['button']:glow==='off'?['stick']:['button'])+`<p class="console-cue-text"></p>`;
 cue.querySelector('p').textContent=hint;cue.dataset.glow=glow;
 const ptt=$('puzzle-ptt');if(ptt)ptt.classList.toggle('button-is-ready',role==='speaker'&&glow==='pulse');
}
global.MachineGuide={diagram,basics:basicsTour,chapter:chapterTour,join:joinTour,acknowledge,proposalView,update,basicsSeen:seen};
if(document.body.dataset.page==='welcome'){
 const main=document.querySelector('main');
 if(main)main.inert=true;
 $('tutorial-close').hidden=true;
 dialog.addEventListener('cancel',event=>event.preventDefault());
 basicsTour(()=>{if(main)main.inert=false;},true);
}
})(window);
