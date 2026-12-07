// Full browser navigation against the real game server and simulated hardware.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
(async()=>{
 const base=process.argv[2],browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 const errors=[];
 try {
  const pages=await Promise.all(['A','B'].map(async p=>{
   const page=await browser.newPage({viewport:{width:1280,height:720}});
   page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());
   await page.route('https://fonts.googleapis.com/**',r=>r.abort());
   await page.goto(base+'/camera/'+p+'?choose=1');
   await page.waitForFunction(()=>EscapeTogether.getLatest()?.level===1);
   return page;
  }));
  async function choose(page,n){await page.locator('#game-choose').click();await page.locator(`[data-challenge="${n}"]`).click();}
  async function both(n){for(const page of pages)await page.waitForFunction(n=>EscapeTogether.getLatest()?.level===n,n);}
  await choose(pages[0],3);await both(3);
  assert.match(await pages[0].locator('#role-title').textContent(),/Decoder/);
  assert.match(await pages[1].locator('#role-title').textContent(),/Speaker/);
  assert(!new URL(pages[0].url()).searchParams.has('choose'));
  const old=await pages[0].evaluate(()=>EscapeTogether.getLatest().publicState.puzzle.roundToken);
  await pages[1].locator('#game-restart').click();
  for(const page of pages)await page.waitForFunction(old=>EscapeTogether.getLatest()?.publicState.puzzle.roundToken!==old,old);
  const version=await pages[0].evaluate(()=>EscapeSession.version());
  await pages[0].reload();await both(3);
  assert.equal(await pages[0].evaluate(()=>EscapeSession.version()),version,'refresh restarted the game');
  await choose(pages[1],1);await both(1);
  const cameraVersion=await pages[1].evaluate(()=>EscapeSession.version());
  await pages[0].locator('#game-restart').click();
  for(const page of pages)await page.waitForFunction(v=>EscapeSession.version()>v,cameraVersion);
  await choose(pages[0],2);await both(2);
  for(const page of pages)await page.waitForSelector('#live-start:not([disabled])');
  await pages[0].locator('#live-start').click();
  for(const page of pages)await page.waitForFunction(()=>document.body.dataset.flow==='color');
  const mapVersion=await pages[1].evaluate(()=>EscapeSession.version());
  await pages[1].locator('#game-restart').click();
  for(const page of pages)await page.waitForFunction(v=>EscapeSession.version()>v&&document.body.dataset.flow==='color',mapVersion);
  // Move away mid-game, without requiring maze completion.
  await choose(pages[0],3);await both(3);
  for(const page of pages){
   assert.equal(await page.evaluate(()=>scrollY),0);
   assert(await page.locator('#game-choose').isVisible());
   assert(await page.locator('#game-restart').isEnabled());
   await page.waitForFunction(()=>{const r=document.querySelector('main').getBoundingClientRect();return r.top>=-1&&r.bottom<=innerHeight+1;});
   const r=await page.locator('main').boundingBox();assert(r.y>=-1&&r.y+r.height<=721,JSON.stringify(r));
  }
  await pages[0].locator('#game-choose').click();await pages[0].screenshot({path:'/tmp/escape-chooser.png'});
  assert.deepEqual(errors,[]);
  console.log('PASS: both browsers follow shared selection, all three restarts, mid-game switching, role privacy, refresh without reset, fixed-screen controls.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
