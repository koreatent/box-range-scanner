const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const page = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await page.goto(`http://localhost:${process.argv[2] || 8615}/`, { waitUntil: 'networkidle' });
  await page.getByText('전체 스캔 (전종목)').click(); await page.waitForTimeout(1200);
  await page.getByRole('button', { name: /전체 스캔 시작/ }).click();
  const snap = () => page.evaluate(() => { const t = document.body.innerText;
    return { live: ([...t.matchAll(/\((\d+) \/ (\d+)\)/g)].map(x => x[1]).join(',')), waiting: t.includes('이전 실행을 정리하는 중'), running: t.includes('스캔 진행 중입니다'),
      stalled: t.includes('멈춘 것으로'), done: t.includes('스캔 완료 — 결과'), sum: (t.match(/정상 처리\s*\n?\s*([\d,]+)개[\s\S]*?실패\/스킵\s*\n?\s*([\d,]+)개/)||[]).slice(1).join('+') }; });
  const t0 = Date.now(); let last = '', moved = false, resumed = false;
  while (Date.now() - t0 < 120000) {
    const s = await snap(); const line = JSON.stringify(s);
    if (line !== last) { console.log(((Date.now() - t0) / 1000).toFixed(1), line); last = line; }
    if (!moved && (Date.now() - t0) > 7000) { moved = true; const th = page.getByRole('slider').nth(1); await th.focus(); await page.keyboard.press('ArrowRight'); console.log('>>> slider moved'); }
    if (moved && !resumed && s.stalled) { resumed = true; await page.getByRole('button', { name: /이어서 스캔 재개/ }).click(); console.log('>>> resume clicked'); }
    if (s.done && !s.running && !s.waiting) break;
    await page.waitForTimeout(250);
  }
  await b.close();
})();
