const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const path = require('node:path');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME || undefined, channel:process.env.CHROME ? undefined : 'chrome',headless:true});
 try {
  for(const width of [360,768,1366]){
   const page=await browser.newPage({viewport:{width,height:820}});
   const errors=[];
   page.on('pageerror',err=>errors.push(err.message));
   await page.goto(pathToFileURL(path.resolve(__dirname,'index.html')).href);
   assert.equal(await page.locator('#choice option').count(),36);
   const report=JSON.parse(await page.locator('#data').textContent());
   await page.locator('[data-case="1"]').click();
   assert.match(await page.locator('#result').innerText(),/IVA/);
   await page.locator('[data-case="30"]').click();
   assert.match(await page.locator('#raw').innerText(),/798 \.60/);
   await page.locator('[data-mode="early"]').click();
   assert.match(await page.locator('#result').innerText(),/revisión/);
   await page.locator('[data-answer="2"]').click();
   assert.match(await page.locator('#feedback').innerText(),/^Correcto/);
   const checks=await page.evaluate(()=>{
    let checked=0;
    for (const button of document.querySelectorAll('[data-mode]')){
     button.click();
     const m=button.dataset.mode;
     const data=JSON.parse(document.querySelector('#data').textContent);
     for(const [i,row] of data.rows.entries()){
      const sel=document.querySelector('#choice');
      sel.value=i;sel.dispatchEvent(new Event('change'));
      const count=document.querySelectorAll('.receipt').length;
      if(document.querySelector('#doc').textContent!==row.id || count!==row[m].posted.length) throw Error(m+' '+row.id);
      if(document.documentElement.scrollWidth>window.innerWidth+1) throw Error('Overflow '+window.innerWidth+' '+row.id);
      const scores=Array.from(document.querySelectorAll('#counts strong'),s=>Number(s.textContent));
      const ref=data.summary[m];
      if(scores.join()!==[ref.clean,ref.wrong,ref.extra,ref.held].join()) throw Error('mismatch');
      checked++;
     }
    }
    return checked;
   });
   assert.equal(checks,4*report.rows.length);assert.deepEqual(errors,[]);
   console.log('VERIFIED Chrome',width,checks,'views');
   await page.close();
  }
 } finally {await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
