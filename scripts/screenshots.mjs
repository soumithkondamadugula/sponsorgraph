import { chromium } from 'playwright';

const url = process.env.WORKSPACE_URL || 'http://127.0.0.1:4173';
const executablePath=process.env.CHROMIUM_EXECUTABLE;
const browser=await chromium.launch(executablePath ? {executablePath} : {});
try {
  for (const target of [
    {name:'desktop',viewport:{width:1440,height:1000},deviceScaleFactor:2},
    {name:'mobile',viewport:{width:390,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true},
  ]) {
    const {name,...options}=target;
    const page=await browser.newPage(options);
    await page.goto(url,{waitUntil:'networkidle'});
    await page.getByRole('heading',{name:'Fit research',exact:true}).waitFor();
    await page.screenshot({path:`docs/workspace-${name}.png`,fullPage:true,animations:'disabled'});
    await page.close();
  }
} finally {
  await browser.close();
}
