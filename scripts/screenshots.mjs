import { execFileSync } from 'node:child_process';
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
    const capture=await page.screenshot({fullPage:true,animations:'disabled'});
    execFileSync(process.env.SCREENSHOT_PYTHON || 'python', ['-c', [
      'import sys',
      'from PIL import Image',
      'from io import BytesIO',
      'Image.open(BytesIO(sys.stdin.buffer.read())).save(sys.argv[1], lossless=True, method=6)',
    ].join('\n'), 'docs/workspace-' + name + '.webp'], {input:capture});
    await page.close();
  }
} finally {
  await browser.close();
}
