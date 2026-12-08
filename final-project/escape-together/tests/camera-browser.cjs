const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:1100,height:900}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(process.argv[2]+'&camera=1');
  await page.waitForSelector('#camera-closed');
  await page.waitForFunction(()=>document.querySelector('#camera-status').textContent!=='Connecting…');
  assert.match(await page.locator('#camera-title').textContent(),/Player A/);
  assert.equal(await page.locator('#live-setup').count(),0);
  assert.equal(await page.locator('#mock-panel').isVisible(),false);
  assert.equal(await page.locator('#camera-closed').isDisabled(),true);
  assert.equal(await page.locator('#level-1').isVisible(),true);
  assert.equal(await page.locator('#level-2').isVisible(),false);
  assert.equal(await page.locator('#camera-next').isVisible(),false);
  await page.setViewportSize({width:390,height:844});
  assert.equal(await page.locator('#camera-status').isVisible(),true);
  assert.deepEqual(errors,[]);
  console.log('Camera browser PASS: real page bootstrap, role, waiting-camera state, no mock UI, level isolation, mobile controls, no script errors');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
