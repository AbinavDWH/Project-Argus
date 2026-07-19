const puppeteer = require('puppeteer');

(async () => {
  const browser = await puppeteer.launch({
    args: ['--no-sandbox', '--disable-setuid-sandbox']
  });
  const page = await browser.newPage();
  
  // Set viewport to a good size
  await page.setViewport({ width: 1280, height: 800 });
  
  // Navigate and wait for network idle
  await page.goto('http://localhost:3000/impact.html', {
    waitUntil: 'networkidle0',
    timeout: 30000
  });
  
  // Wait a bit extra just in case there are some slow animations or charts
  await new Promise(resolve => setTimeout(resolve, 2000));
  
  await page.screenshot({ path: 'screenshot.png', fullPage: true });
  
  await browser.close();
})();
