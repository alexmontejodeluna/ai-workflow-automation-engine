// Optional smoke test of the public, versioned demo. No account or real data.
const {chromium}=require('playwright-core');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME||undefined,channel:process.env.CHROME?undefined:'chrome'});
 try{
  const page=await browser.newPage();
  const url=process.argv[2];
  if(!url.startsWith('https://htmlpreview.github.io/?https://raw.githubusercontent.com/alexmontejodeluna/ai-workflow-automation-engine/'))throw Error('Expected the published viewer');
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url,{waitUntil:'domcontentloaded',timeout:20000});
  await page.locator('#result').filter({hasText:'Dos asientos'}).waitFor({timeout:18000});
  await page.locator('[data-case="1"]').click();
  await page.locator('#result').filter({hasText:'corrección del IVA'}).waitFor({timeout:4500});
  if(errors.length)throw Error(errors.join(' / '));
  console.log('VERIFIED live viewer F-01 and F-02 without JS errors');
 }finally{await browser.close()}
})().catch(err=>{console.error(err.message);process.exitCode=1});
