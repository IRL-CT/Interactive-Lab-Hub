// Run with two player URLs from a local test server; requires Playwright for this check only.
const assert = require('node:assert/strict');
const {chromium} = require('playwright');
(async () => {
  const browser = await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox']});
  const errors=[];
  try {
    for (const [index,url] of process.argv.slice(2).entries()) {
      const page=await browser.newPage();
      page.on('pageerror',error=>errors.push(error.message));
      await page.goto(url);
      await page.waitForFunction(()=>window.EscapeTogether?.getLatest()?.connection==='connected');
      const player=index===0?'A':'B';
      assert.equal(await page.locator('#identity').textContent(),`Player ${player}`);
      assert.equal(await page.locator('#level-2').isVisible(),true);
      assert.equal(await page.locator('#level-1').isVisible(),false);
      await page.waitForFunction(()=>!document.querySelector('[data-step="neutral"]').disabled);
      await page.locator('[data-step="neutral"]').click();
      await page.waitForFunction(()=>document.getElementById('live-message').textContent.includes('Saved neutral'));
      assert.match(await page.locator('#live-status').textContent(),/Pi A connected · Pi B connected/);
      // Ensure disconnect feedback is visible even when a snapshot no longer arrives.
      await page.context().setOffline(true);
      await page.waitForFunction(()=>document.getElementById('pause-info').textContent.includes('disconnected'));
      assert.equal(await page.locator('[data-step="neutral"]').isDisabled(),true);
      await page.close();
    }
    assert.deepEqual(errors,[]);
    console.log('Two live player views, calibration actions and disconnect feedback: PASS');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
