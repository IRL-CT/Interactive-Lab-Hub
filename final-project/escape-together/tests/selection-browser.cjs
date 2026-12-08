// Real browser/WS ready checks: one player can propose; only two players can proceed.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fs=require('node:fs');
(async()=>{
 const base=process.argv[2],browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 const errors=[];
 try {
  async function finishTutorial(page){
   for(let i=0;i<6;i++){
    if(!await page.locator('#machine-tutorial').evaluate(e=>e.open))break;
    await page.locator('#tutorial-next').click();
   }
  }
  const pages=await Promise.all(['A','B'].map(async p=>{
   const page=await browser.newPage({viewport:{width:1280,height:720}});
   page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());
   await page.route('https://fonts.googleapis.com/**',r=>r.abort());
   await page.goto(base+'/');
   await page.waitForSelector('#machine-tutorial[open]');
   assert.match(await page.locator('#tutorial-count').textContent(),/MEET YOUR MACHINE.*1 \/ 4/);
   assert.equal(await page.locator('main').evaluate(e=>e.inert),true);
   await finishTutorial(page);
   assert.equal(await page.locator('main').evaluate(e=>e.inert),false);
   assert.equal(await page.locator('.players a').count(),2);
   await page.locator('#choose-player-'+p).click();
   assert.match(await page.locator('#player-label').textContent(),new RegExp('PLAYER '+p));
   assert.equal(await page.locator('.actions > *').count(),2);
   assert(await page.locator('#challenge-options').isHidden());
   await page.locator('#start-new-game').click();
   await page.waitForSelector('#machine-tutorial[open]');
   assert.match(await page.locator('#tutorial-count').textContent(),/GAME 1/);
   await finishTutorial(page);
   await page.waitForFunction(()=>EscapeTogether.getLatest()?.level===1);
   return page;
  }));
  async function settled(n){for(const page of pages)await page.waitForFunction(n=>{const s=EscapeTogether.getLatest();return s?.level===n&&!s.session.proposal&&s.session.challenge===n;},n);}
  await settled(1);
  async function confirmOther(page){await page.waitForSelector('#game-ready-confirm:not([disabled])');await page.locator('#game-ready-confirm').click();}
  async function choose(page,other,n){
   const oldUrl=page.url();
   await page.locator('#game-choose').click();await page.locator(`[data-challenge="${n}"]`).click();
   await finishTutorial(page);
   await page.waitForFunction(()=>EscapeTogether.getLatest()?.session.proposal?.ready[EscapeTogether.getLatest().currentPlayer]);
   assert.match(await page.locator('#game-ready-message').textContent(),/Waiting for your partner/);
   assert.equal(page.url(),oldUrl,'One ready player switched alone');
   await confirmOther(other);await settled(n);
  }
  for(const page of pages)await page.waitForSelector('#camera-success:not([hidden])');
  assert(await pages[0].locator('#camera-success-next').isVisible());
  await pages[0].screenshot({path:'/tmp/escape-face-success.png'});
  await pages[0].locator('#camera-play-again').click();
  assert(await pages[0].locator('#camera-success').isVisible(),'Replay started without partner consent');
  await confirmOther(pages[1]);
  for(const page of pages)await page.waitForSelector('#camera-success:not([hidden])');
  await choose(pages[0],pages[1],3);
  assert.match(await pages[0].locator('#role-title').textContent(),/You choose/);
  assert.match(await pages[1].locator('#role-title').textContent(),/You describe/);
  const old=await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.puzzle.roundToken);
  await pages[1].locator('#game-restart').click();
  await pages[0].waitForSelector('#game-ready-confirm:not([disabled])');
  assert.equal(await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.puzzle.roundToken),old);
  await pages[0].screenshot({path:'/tmp/escape-ready-check.png'});
  await confirmOther(pages[0]);
  for(const page of pages)await page.waitForFunction(old=>EscapeTogether.getLatest()?.publicState.puzzle.roundToken!==old&&!EscapeTogether.getLatest().session.proposal,old);
  const version=await pages[0].evaluate(()=>EscapeSession.version());
  await pages[0].reload();
  await pages[0].waitForSelector('#machine-tutorial[open]');
  assert.match(await pages[0].locator('#tutorial-count').textContent(),/GAME 3/);
  await finishTutorial(pages[0]);await settled(3);
  assert.equal(await pages[0].evaluate(()=>EscapeSession.version()),version,'Refresh restarted the game');
  await choose(pages[1],pages[0],1);
  const cameraVersion=await pages[1].evaluate(()=>EscapeSession.version());
  await pages[0].locator('#game-restart').click();
  await confirmOther(pages[1]);
  for(const page of pages)await page.waitForFunction(v=>EscapeSession.version()>v&&!EscapeTogether.getLatest().session.proposal,cameraVersion);
  for(const page of pages)await page.waitForSelector('#camera-success:not([hidden])');
  await pages[0].locator('#camera-success-next').click();
  await finishTutorial(pages[0]);
  await pages[0].waitForFunction(()=>EscapeTogether.getLatest().session.proposal?.ready.A);
  assert(await pages[0].locator('#camera-success').isVisible(),'Continued without partner consent');
  await confirmOther(pages[1]);await settled(2);
  for(const page of pages){
   await page.waitForFunction(()=>document.body.dataset.flow==='navigate'&&!EscapeTogether.getLatest().session.proposal);
   const own=await page.evaluate(()=>EscapeTogether.getLatest().publicState.hardware[EscapeTogether.getLatest().currentPlayer]);
   assert(own.ready,'Saved calibration was discarded');
   assert(await page.locator('#live-setup').isHidden(),'Unnecessary setup screen shown');
  }
  const inputFile=process.argv[3];
  function inputs(a,b,axes){
   const values=JSON.parse(fs.readFileSync(inputFile,'utf8'));
   if(a)values.A={r:a[0],g:a[1],b:a[2],clear:a.reduce((x,y)=>x+y,0)};
   if(b)values.B={r:b[0],g:b[1],b:b[2],clear:b.reduce((x,y)=>x+y,0)};
   if(axes)values._joystick=axes;
   fs.writeFileSync(inputFile+'.tmp',JSON.stringify(values));
   fs.renameSync(inputFile+'.tmp',inputFile);
  }
  const initial=await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.navigation);
  assert.deepEqual(initial.clearedSegments,[0]);assert.equal(initial.phase,'NAVIGATE');
  inputs([50,50,50],[0,0,0]);
  const path=await pages[0].evaluate(()=>MapGeometryUtils.sampleSegment(MapGeometry.segments[0],100));
  let waypoint=0;
  for(let turn=0;turn<450;turn++){
   const nav=await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.navigation);
   if(nav.phase==='COLOR_TASK')break;
   const pos=nav.position;
   while(waypoint<path.length-1&&Math.hypot(path[waypoint].x-pos.x,path[waypoint].y-pos.y)<10)waypoint++;
   const dx=path[waypoint].x-pos.x,dy=path[waypoint].y-pos.y,d=Math.max(1,Math.hypot(dx,dy));
   const raw=v=>Math.round(Math.sign(v)*(.18+.82*Math.abs(v))*400);
   inputs(null,null,{A:{x:500+raw(dx/d),y:500},B:{x:500,y:500-raw(dy/d)}});
   await pages[0].waitForTimeout(35);
  }
  inputs(null,null,{A:{x:500,y:500},B:{x:500,y:500}});
  for(const page of pages)await page.waitForFunction(()=>document.body.dataset.flow==='color');
  assert.deepEqual(await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.navigation.clearedSegments),[0]);
  inputs([80,10,10],null);
  await pages[0].waitForFunction(()=>EscapeTogether.getLatest().publicState.navigation.gateCompleted.A);
  assert.deepEqual(await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.navigation.clearedSegments),[0],'One player lifted fog alone');
  inputs(null,[100,0,0]);
  await pages[0].waitForFunction(()=>document.querySelector('#fog-1').classList.contains('fog-reveal'));
  await pages[0].screenshot({path:'/tmp/escape-checkpoint-fog.png'});
  for(const page of pages)await page.waitForFunction(()=>document.body.dataset.flow==='navigate');
  assert.deepEqual(await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.navigation.clearedSegments),[0,1,2]);
  const mapVersion=await pages[1].evaluate(()=>EscapeSession.version());
  await pages[1].locator('#game-restart').click();
  await pages[0].waitForSelector('#game-ready-cancel:not([disabled])');
  await pages[0].locator('#game-ready-cancel').click();
  for(const page of pages)await page.waitForFunction(()=>!EscapeTogether.getLatest().session.proposal);
  assert.equal(await pages[1].evaluate(()=>EscapeSession.version()),mapVersion,'Cancel restarted the game');
  await pages[1].locator('#game-restart').click();await confirmOther(pages[0]);
  for(const page of pages)await page.waitForFunction(v=>EscapeSession.version()>v&&document.body.dataset.flow==='navigate'&&!EscapeTogether.getLatest().session.proposal,mapVersion);
  await choose(pages[0],pages[1],1);
  for(const page of pages)await page.waitForSelector('#camera-success:not([hidden])');
  await pages[0].locator('#camera-success-next').click();await finishTutorial(pages[0]);
  await pages[0].waitForFunction(()=>EscapeTogether.getLatest()?.session.proposal?.challenge===2);
  const entrant=await browser.newPage({viewport:{width:1280,height:720}});
  entrant.on('pageerror',e=>errors.push(e.message));
  await entrant.route('https://fonts.googleapis.com/**',r=>r.abort());
  await entrant.goto(base+'/');
  await entrant.waitForSelector('#machine-tutorial[open]');await finishTutorial(entrant);
  await entrant.locator('#choose-player-A').click();
  await entrant.waitForTimeout(350);
  assert.match(new URL(entrant.url()).pathname,/lobby.html$/,'Role lobby redirected to an old game');
  await entrant.locator('#choose-challenge').click();
  assert.equal(await entrant.locator('#challenge-options a').count(),3);
  await entrant.locator('#choose-challenge').click();
  await entrant.locator('#start-new-game').click();await entrant.waitForSelector('#machine-tutorial[open]');
  await entrant.waitForTimeout(350);
  assert.equal(new URL(entrant.url()).searchParams.get('camera'),'1','Homepage entry redirected to the old maze during tutorial');
  assert.equal(new URL(entrant.url()).searchParams.get('choose'),'1','Entry intent was cleared too early');
  await entrant.locator('#tutorial-close').click();
  await entrant.waitForSelector('#machine-tutorial[open]');await finishTutorial(entrant);
  await entrant.waitForSelector('#choose-player-A');
  assert.equal(await pages[1].evaluate(()=>EscapeTogether.getLatest().session.challenge),1,'Cancelling entry changed the active game');
  await entrant.locator('#choose-player-A').click();await entrant.locator('#start-new-game').click();
  await entrant.waitForSelector('#machine-tutorial[open]');await finishTutorial(entrant);
  await entrant.waitForFunction(()=>EscapeTogether.getLatest()?.session.proposal?.action==='new_game');
  assert.equal(await pages[1].evaluate(()=>EscapeTogether.getLatest().session.challenge),1,'Started a new game without partner confirmation');
  assert.match(await entrant.locator('#game-menu-title').textContent(),/Start a new game/);
  assert.doesNotMatch(await entrant.locator('#game-menu-title').textContent(),/Challenge 2/);
  await confirmOther(pages[1]);
  await settled(1);
  await entrant.waitForFunction(()=>EscapeTogether.getLatest()?.session.challenge===1&&!EscapeTogether.getLatest().session.proposal);
  await entrant.close();
  await choose(pages[0],pages[1],3);
  for(const page of pages){
   assert.equal(await page.evaluate(()=>scrollY),0);
   assert(await page.locator('#game-choose').isVisible());
   assert(await page.locator('#game-restart').isEnabled());
   await page.waitForFunction(()=>{const r=document.querySelector('main').getBoundingClientRect();return r.top>=-1&&r.bottom<=innerHeight+1;});
  }
  assert.deepEqual(errors,[]);
  console.log('PASS: ready/waiting states, no solo transition or restart, both-player confirmation, cancel, role sync, refresh without reset, fixed-screen controls.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
