// 스캔 중 슬라이더 조작(V2 재현): 사용 node slider_mid.js <port> <label>
const { chromium } = require('playwright');
const port = process.argv[2], label = process.argv[3];
(async () => {
  const b = await chromium.launch(); const page = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await page.goto(`http://localhost:${port}/`, { waitUntil: 'networkidle' });
  await page.getByText('전체 스캔 (전종목)').click(); await page.waitForTimeout(1200);
  await page.getByRole('button', { name: /전체 스캔 시작/ }).click();
  const snap = () => page.evaluate(() => { const t = document.body.innerText;
    return { live: ([...t.matchAll(/\((\d+) \/ (\d+)\)/g)].map(x => x[1]).join(',')), running: t.includes('스캔 진행 중입니다'),
      stalled: t.includes('멈춘 것으로'), resumeBtn: t.includes('이어서 스캔 재개'), done: t.includes('스캔 완료 — 결과'), stale: document.querySelectorAll('[data-stale="true"]').length }; });
  const t0 = Date.now(); let moved = false, last = '';
  while (Date.now() - t0 < 20000) {
    const s = await snap(); const line = JSON.stringify(s);
    if (line !== last) { console.log(label, ((Date.now() - t0) / 1000).toFixed(1), line); last = line; }
    if (!moved && (Date.now() - t0) > 4200) { moved = true; const th = page.getByRole('slider').nth(1); await th.focus(); await page.keyboard.press('ArrowRight'); console.log(label, '>>> slider moved during scan'); }
    await page.waitForTimeout(250);
  }
  await page.screenshot({ path: `${label}_after_slider.png` }); await b.close();
})();
