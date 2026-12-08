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
   await page.goto(base+'/camera/'+p+'?choose=1');
   await page.waitForSelector('#machine-tutorial[open]');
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
  await pages[0].reload();await settled(3);
  assert.equal(await pages[0].evaluate(()=>EscapeSession.version()),version,'Refresh restarted the game');
  await choose(pages[1],pages[0],1);
  const cameraVersion=await pages[1].evaluate(()=>EscapeSession.version());
  await pages[0].locator('#game-restart').click();
  await confirmOther(pages[1]);
  for(const page of pages)await page.waitForFunction(v=>EscapeSession.version()>v&&!EscapeTogether.getLatest().session.proposal,cameraVersion);
  async function calibrate(){
   for(const page of pages) {
    assert(await page.locator('#live-start').isDisabled(),'Saved colors bypassed calibration');
    const own=await page.evaluate(()=>EscapeTogether.getLatest().publicState.hardware[EscapeTogether.getLatest().currentPlayer]);
    assert(own.steps.includes('neutral'));assert(!own.ready);
   }
   for(const [index,steps] of [[0,[['empty',[50,50,50]],['red',[80,10,10]],['yellow',[48,48,4]],['blue',[10,10,80]]]],[1,[['bright',[100,0,0]],['dark',[0,0,0]]]]]){
    const page=pages[index],role=index===0?'A':'B';
    await page.locator('#live-settings summary').click();
    for(const [step,rgb] of steps){
     const values=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
     values[role]={r:rgb[0],g:rgb[1],b:rgb[2],clear:rgb.reduce((a,b)=>a+b,0)};
     fs.writeFileSync(process.argv[3],JSON.stringify(values));
     await page.locator(`#live-steps [data-step="${step}"]`).click();
     await page.waitForFunction(step=>EscapeTogether.getLatest().publicState.hardware[EscapeTogether.getLatest().currentPlayer].steps.includes(step),step);
    }
    await page.locator('#live-settings summary').click();
   }
   for(const page of pages)await page.waitForSelector('#live-start:not([disabled])');
  }
  await choose(pages[0],pages[1],2);
  await calibrate();
  await pages[0].locator('#live-start').click();
  await pages[1].waitForSelector('#game-ready-confirm:not([disabled])');
  assert.equal(await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.started),false,'One player started alone');
  await confirmOther(pages[1]);
  for(const page of pages)await page.waitForFunction(()=>document.body.dataset.flow==='color'&&!EscapeTogether.getLatest().session.proposal);
  const mapVersion=await pages[1].evaluate(()=>EscapeSession.version());
  await pages[1].locator('#game-restart').click();
  await pages[0].waitForSelector('#game-ready-cancel:not([disabled])');
  await pages[0].locator('#game-ready-cancel').click();
  for(const page of pages)await page.waitForFunction(()=>!EscapeTogether.getLatest().session.proposal);
  assert.equal(await pages[1].evaluate(()=>EscapeSession.version()),mapVersion,'Cancel restarted the game');
  await pages[1].locator('#game-restart').click();await confirmOther(pages[0]);
  for(const page of pages)await page.waitForFunction(v=>EscapeSession.version()>v&&document.body.dataset.flow==='setup'&&!EscapeTogether.getLatest().session.proposal,mapVersion);
  await calibrate();
  await pages[0].locator('#live-start').click();await confirmOther(pages[1]);
  for(const page of pages)await page.waitForFunction(()=>document.body.dataset.flow==='color'&&!EscapeTogether.getLatest().session.proposal);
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
