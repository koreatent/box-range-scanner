// 사용: node observe.js <port> <label> [disconnectAtSec]
const { chromium } = require('playwright');
const port = process.argv[2], label = process.argv[3], cut = parseFloat(process.argv[4] || '0');
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage();
  await page.goto(`http://localhost:${port}/`, { waitUntil: 'networkidle' });
  await page.getByText('전체 스캔 (전종목)').click();
  await page.waitForTimeout(1500);
  const snap = async () => page.evaluate(() => {
    const t = document.body.innerText;
    const m = [...t.matchAll(/\((\d+) \/ (\d+)\)/g)].map(x => x[1]);
    const stale = document.querySelectorAll('[data-stale="true"]').length;
    const pm = (t.match(/현재 진행\s*\n?\s*([\d,]+) \/ ([\d,]+)/)||['',''])[1]; return { panel: pm, live: m.join(','), top5: t.includes('TOP 5'), done: t.includes('스캔 완료'),
             chunk: (t.match(/chunk (\d+) \/ (\d+)/) || [''])[0], stale,
             running: t.includes('스캔 진행 중입니다'), partial: t.includes('중간 결과'), stalled: t.includes('멈춘 것으로') };
  });
  const runScan = async (tag, maxSec) => {
    await page.getByRole('button', { name: /전체 스캔 시작/ }).click();
    const t0 = Date.now(); let last = '';
    while ((Date.now() - t0) / 1000 < maxSec) {
      const s = await snap(); const line = JSON.stringify(s);
      const sec = ((Date.now() - t0) / 1000).toFixed(1);
      if (line !== last) { console.log(`[${label}/${tag}] t=${sec}s ${line}`); last = line; }
      if (cut && tag === 'scan2' && Math.abs((Date.now()-t0)/1000 - cut) < 0.15) {
        console.log(`[${label}/${tag}] t=${sec}s >>> offline 8s`); await ctx.setOffline(true);
        await page.waitForTimeout(8000); await ctx.setOffline(false); console.log(`[${label}] >>> online`);
      }
      if (tag === 'scan2' && !global.shot && (Date.now()-t0) > 3500) { global.shot = 1; await page.screenshot({ path: `${label}_scan2_mid.png`, fullPage: true }); console.log('mid screenshot'); }
      if (s.done && !s.running && !s.chunk && s.stale === 0 && (Date.now()-t0) > 2000) break;
      await page.waitForTimeout(200);
    }
    await page.screenshot({ path: `${label}_${tag}_end.png`, fullPage: true });
  };
  await runScan('scan1', 60);
  await runScan('scan2', 60);
  await browser.close();
})();
