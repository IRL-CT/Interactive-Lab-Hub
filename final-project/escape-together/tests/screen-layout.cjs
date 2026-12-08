// Browser regression: live snapshots drive the real scripts; hardware is simulated.
// Run: python -m http.server 8090 --directory frontend
//      node tests/screen-layout.cjs [http://127.0.0.1:8090]
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const fs = require('node:fs');
const fontData = process.env.CHANGO_FONT_PATH ? fs.readFileSync(process.env.CHANGO_FONT_PATH).toString('base64') : null;
const base = process.argv[2] || 'http://127.0.0.1:8090';
const viewports = [[1920,1080],[1440,900],[1366,768],[1280,720],[1024,600],[800,600],[390,844]];
function snapshot(player='A') {
  return {stateVersion:1,currentPlayer:player,level:2,phase:'COLOR_TASK',partnerConnected:true,connection:'connected',paused:false,pauseReason:'',privateState:{objective:'Work together.'},publicState:{started:true,notice:'',hardware:Object.fromEntries(['A','B'].map(p=>[p,{online:true,ready:true,steps:['neutral','right','down',...(p==='A'?['empty','red','yellow','blue']:['bright','dark'])],axes:[0,0],color:'red',colorRaw:{r:80,g:10,b:10,clear:100},joystick:{x:512,y:512},capturing:false,recalibrating:false}])),navigation:{phase:'COLOR_TASK',gateIndex:0,targets:{A:'yellow',B:'dark'},gateCompleted:{A:false,B:false},scanProgress:{A:.5,B:.5},clearedSegments:[],lastReachedCheckpoint:0,position:{x:65,y:350}}}};
}
async function emit(page,state) {
  await page.evaluate(s=>window.testSocket.onmessage({data:JSON.stringify(s)}),state);
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r)))));
}
async function bounds(page,label) {
  const result=await page.evaluate(()=>{
    const main=document.querySelector('main'),r=main.getBoundingClientRect();
    const clipped=[...main.querySelectorAll('button,a,summary,.faces,.navigation-map,.l3-chart,.l3-lock,#camera-preview')].filter(e=>e.checkVisibility({checkVisibilityCSS:true})&&(!e.closest('details:not([open])')||e.tagName==='SUMMARY')).filter(e=>{const b=e.getBoundingClientRect();return b.width&&b.height&&(b.left<-.6||b.top<-.6||b.right>innerWidth+.6||b.bottom>innerHeight+.6);}).map(e=>e.id||e.className);
    return {rect:{left:r.left,top:r.top,right:r.right,bottom:r.bottom},width:innerWidth,height:innerHeight,scrollX,scrollY,clipped,scale:main.style.getPropertyValue('--screen-scale')};
  });
  assert(result.rect.left>=-.6&&result.rect.top>=-.6&&result.rect.right<=result.width+.6&&result.rect.bottom<=result.height+.6,`${label}: ${JSON.stringify(result)}`);
  assert.deepEqual(result.clipped,[],`${label}: clipped controls`);
  await page.mouse.wheel(0,600);
  assert.equal(await page.evaluate(()=>scrollY),0,`${label}: wheel scrolled document`);
  return Number(result.scale);
}
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 const errors=[];let checks=0;
 try {
  for(const mode of ['camera','map','puzzle'])for(const player of ['A','B']){
   const page=await browser.newPage();page.on('pageerror',e=>errors.push(e.message));
   await page.route('https://fonts.googleapis.com/**',r=>r.abort());
   await page.addInitScript(()=>{
    window.sent=[];
    window.WebSocket=class {static OPEN=1;readyState=1;constructor(){window.testSocket=this;queueMicrotask(()=>this.onopen?.());}send(s){window.sent.push(JSON.parse(s));}};
   });
   await page.goto(`${base}/?token=test&${mode==='camera'?'camera=1':mode==='puzzle'?'chapter=3':''}`);
   let version=0,fontLoaded=false;
   for(const [width,height] of viewports){
    await page.setViewportSize({width,height});
    let cameraBounds=null;
    for(const phase of mode==='camera'?['CALIBRATE','MATCHING','COMPLETE']:mode==='map'?['SETUP','COLOR_TASK','REVEAL','NAVIGATE','NAVIGATE_2','COMPLETE']:['speaker','decoder','swap','complete']){
     const s=snapshot(player);s.stateVersion=++version;
     if(mode==='camera'){
      const round=0;
      const modes=['eyes-mouth','brows-width','tilt-smile'],hands=['eye openness','eyebrow height','head tilt'],mouths=['mouth opening','mouth width','smile curve'];
      s.cameraState={done:phase==='COMPLETE',roundDone:phase==='ROUND2_COMPLETE'||phase==='COMPLETE',roundIndex:round,roundCount:1,roundName:['The sleepy face','The surprised face','The cheeky face'][round],handControl:hands[round],mouthControl:mouths[round],steps:phase==='CALIBRATE'?[]:['closed','open'],ready:phase!=='CALIBRATE',partnerReady:true,tracking:true,status:'Camera tracking live',preview:null,face:{mode:modes[round],roundIndex:round,roundCount:1,handControl:hands[round],mouthControl:mouths[round],eye:.55,mouth:.45,targetEye:[.55,.8,.25][round],targetMouth:[.45,.7,.8][round],eyeValid:true,mouthValid:true,holdMs:phase==='COMPLETE'?1200:0,holdTargetMs:1200}};
     } else if(mode==='map'){
      const segment=phase==='NAVIGATE_2'?1:phase==='NAVIGATE_3'?2:0;
      s.phase=phase.startsWith('NAVIGATE')?'NAVIGATE':phase;s.publicState.navigation.phase=s.phase;s.publicState.started=phase!=='SETUP';
      if(phase==='SETUP')s.publicState.hardware[player].recalibrating=true;
      Object.assign(s.publicState.navigation,{segmentIndex:segment,segmentCount:2,checkpointCount:1,colorRoundCount:1,movementMultiplier:[1.6,3.2][segment],difficulty:['Easy','Hard'][segment],lastReachedCheckpoint:segment});
     } else {
      s.level=phase==='complete'?'COMPLETE':3;s.phase=phase==='complete'?'COMPLETE':'DESCRIBE_AND_DECODE';
      s.publicState={puzzle:{roundId:phase==='swap'?1:0,roundToken:'r'+version,openedLocks:phase==='complete'?2:phase==='swap'?1:0,lockOpened:phase==='swap',audioId:null,recordingState:'IDLE',feedback:phase==='swap'?'Lock opened! Continue to swap roles.':''}};
      s.privateState={objective:'Describe and decode together.',role:phase==='speaker'?'speaker':'decoder',pttAvailable:true,pictures:['moon','wave','flame'],birdDirection:'left',chart:['moon','wave','flame','leaf','sun'].map((picture,i)=>({picture,symbol:['circle','diamond','triangle','square','star'][i]})),slots:['circle','diamond','triangle']};
     }
     await emit(page,s);
     if(mode==='puzzle'&&phase==='decoder'&&fontData&&!fontLoaded){
      // Reproduce the actual display font arriving after the first fitted screen.
      await page.evaluate(async data=>{const font=new FontFace('Chango',`url(data:font/woff2;base64,${data})`);document.fonts.add(font);await font.load();await document.fonts.ready;},fontData);
      await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(r)))));
      fontLoaded=true;
     }
     const label=`${mode} ${player} ${phase} ${width}x${height}`;
     const scale=await bounds(page,label);checks++;
     if(mode==='map')assert.equal(await page.locator('#checkpoint-zone-2').isVisible(),false,label+' extra checkpoint visible');
     if(mode==='map'&&phase.startsWith('NAVIGATE')) {
      const segment=phase==='NAVIGATE_2'?1:phase==='NAVIGATE_3'?2:0;
      assert.match(await page.locator('#map-caption').textContent(),new RegExp(['Gentle','Extra quick'][segment]));
      if(width===1366&&player==='A'&&segment===1)await page.screenshot({path:'/tmp/escape-hard-maze.png'});
     }
     if(mode==='map'&&phase==='COMPLETE') {
      const styles=await page.locator('#live-next-puzzle').evaluate(e=>({display:getComputedStyle(e).display,decoration:getComputedStyle(e).textDecorationLine,gap:getComputedStyle(e.parentElement).gap}));
      assert(['flex','inline-flex'].includes(styles.display));assert.equal(styles.decoration,'none');assert(['10px','14px'].includes(styles.gap));
      const a=await page.locator('#live-next-puzzle').boundingBox(),b=await page.locator('#live-play-again').boundingBox();
      assert(a.x+a.width<b.x||a.y+a.height<b.y,label+' completion buttons overlap');
      if(width===1366&&player==='A')await page.screenshot({path:'/tmp/escape-success-fixed.png'});
     }
     if(mode==='camera')assert.equal(await page.locator('body').evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(18, 75, 73)',label+' changed original green palette');
     if(mode==='camera'&&phase==='COMPLETE'){
      assert(await page.locator('#camera-success').isVisible(),label+' success page missing');
      assert.equal(await page.locator('#level-1').isVisible(),false);
      await page.locator('#camera-play-again').click();assert.equal((await page.evaluate(()=>sent.at(-1))).type,'face_restart');
      if(width===1366&&player==='A')await page.screenshot({path:'/tmp/escape-face-success.png'});
     }
     if(mode==='camera'&&phase!=='COMPLETE'){
      const left=await page.locator('.camera-panel').boundingBox(),right=await page.locator('.faces').boundingBox();assert(left.x+left.width<=right.x+1,label+' columns overlap');
      const button=await page.locator('#camera-closed').boundingBox();
      if(cameraBounds&&cameraBounds.round===s.cameraState.roundIndex)for(const key of ['x','y','width','height'])assert(Math.abs(button[key]-cameraBounds[key])<1,label+' moved capture button');
      cameraBounds={...button,round:s.cameraState.roundIndex};
      if(['ROUND2','ROUND3'].includes(phase)) {
       const mouthBefore=await page.locator('#current-mouth').getAttribute('d');
       const part=phase==='ROUND2'?'#current-brows':'#current-component';
       const handBefore=await page.locator(part).getAttribute('transform');
       s.stateVersion=++version;s.cameraState.face.eye=.1;await emit(page,s);
       assert.equal(await page.locator('#current-mouth').getAttribute('d'),mouthBefore,label+' hand changed mouth');
       assert.notEqual(await page.locator(part).getAttribute('transform'),handBefore,label+' hand did not move feature');
       const handAfter=await page.locator(part).getAttribute('transform');
       s.stateVersion=++version;s.cameraState.face.mouth=.9;await emit(page,s);
       assert.equal(await page.locator(part).getAttribute('transform'),handAfter,label+' mouth changed hand feature');
       assert.notEqual(await page.locator('#current-mouth').getAttribute('d'),mouthBefore,label+' mouth did not move feature');
      }
      if(phase==='ROUND2')assert.equal(await page.locator('#current-brows').getAttribute('visibility'),'visible');
      if(phase==='ROUND3')assert.notEqual(await page.locator('#current-component').getAttribute('transform'),'rotate(0 238 250)');
      if(width===1366&&phase==='ROUND2'&&player==='A')await page.screenshot({path:'/tmp/escape-face-round2.png'});
      if(width===1366&&phase==='ROUND3'&&player==='A')await page.screenshot({path:'/tmp/escape-face-round3.png'});
      if(phase==='CALIBRATE') {await page.locator('#camera-closed').click();assert.equal((await page.evaluate(()=>sent.at(-1))).type,'face_capture');}
     }
     if(mode==='puzzle'&&phase==='decoder') {
      const chart=await page.locator('.l3-reference').boundingBox(),lock=await page.locator('.l3-mechanism').boundingBox();
      assert(chart.x+chart.width<=lock.x+1,label+' decoder boards overlap');
      assert(Math.abs(chart.y-lock.y)<1,label+' decoder boards stacked vertically');
      await page.locator('[data-l3-slot="0"]').click();assert.equal((await page.evaluate(()=>sent.at(-1))).action.type,'lock_edit');}
     if(mode==='puzzle'&&phase==='speaker') {await page.locator('#puzzle-ptt').hover();await page.mouse.down();await page.mouse.up();assert.deepEqual(await page.evaluate(()=>sent.slice(-2).map(x=>x.action.type)),['record','stop']);}
     if(width===1366)console.log(label+': scale '+scale.toFixed(2));
     if(width===1366&&((mode==='camera'&&phase==='MATCHING')||(mode==='map'&&phase==='COLOR_TASK')||(mode==='puzzle'&&phase==='decoder')))await page.screenshot({path:`/tmp/escape-${mode}-${player}.png`});
    }
   }
   if(mode==='puzzle'){await page.locator('#puzzle-connection summary').click();await bounds(page,'optional computer audio');}
   if(mode==='map'){
    const s=snapshot(player);s.stateVersion=++version;await emit(page,s);
    await page.locator('#live-settings summary').click();await bounds(page,'diagnostics overlay');await page.locator('#live-settings summary').click();
    await page.locator('#scan-help summary').click();page.once('dialog',d=>d.accept());await page.locator('#live-manual-color').click();assert.equal((await page.evaluate(()=>sent.at(-1))).type,'manual_confirm_color');
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);console.log(`PASS: ${checks} viewport/role/phase layouts, no scrolling or clipped controls, camera captures, lock edits, hold-to-talk and manual confirmation.`);
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
