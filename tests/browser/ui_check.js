const { chromium } = require('playwright');
const port = process.argv[2];
(async () => {
  const browser = await chromium.launch();
  for (const vp of [{ width: 1280, height: 900, tag: 'desk' }, { width: 390, height: 844, tag: 'phone' }]) {
    const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await ctx.newPage();
    await page.goto(`http://localhost:${port}/`, { waitUntil: 'networkidle' });
    if (vp.tag === 'phone') { const b = page.locator('[data-testid="stExpandSidebarButton"], [data-testid="collapsedControl"]'); if (await b.count()) await b.first().click(); }
    await page.getByText('전체 스캔 (전종목)').click(); await page.waitForTimeout(1200);
    // 점수 범위 0~100: 슬라이더 손잡이를 키보드로 끝까지
    const thumbs = page.getByRole('slider');
    await thumbs.nth(0).focus(); for (let i = 0; i < 12; i++) await page.keyboard.press('ArrowLeft');
    await thumbs.nth(1).focus(); for (let i = 0; i < 8; i++) await page.keyboard.press('ArrowRight');
    await page.waitForTimeout(1200);
    if (vp.tag === 'phone') { await page.keyboard.press('Escape'); const c = page.locator('[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebarCollapseButton"]'); if (await c.count()) { await c.first().click().catch(()=>{}); } await page.waitForTimeout(500); }
    await page.getByRole('button', { name: /전체 스캔 시작/ }).click();
    await page.waitForFunction(() => document.body.innerText.includes('스캔 완료') && !document.querySelector('[data-stale="true"]') && !document.body.innerText.includes('스캔 진행 중입니다'), null, { timeout: 60000 });
    await page.waitForTimeout(1500);
    const r = await page.evaluate(() => {
      const md = [...document.querySelectorAll('[data-testid="stMarkdownContainer"]')];
      const visibleStars = md.filter(e => e.innerText.includes('**')).map(e => e.innerText.slice(0, 80));
      const dels = md.flatMap(e => [...e.querySelectorAll('del, s')]).map(e => e.innerText.slice(0, 60));
      const tildes = md.filter(e => /\d~\d/.test(e.innerText)).map(e => e.innerText.slice(0, 70));
      const grids = [...document.querySelectorAll('[data-testid="stDataFrame"]')].map(g => {
        const sc = g.querySelector('.dvn-scroller'); return sc ? { scrollW: sc.scrollWidth, clientW: sc.clientWidth } : null; });
      const metrics = [...document.querySelectorAll('[data-testid="stMetricValue"]')].map(m => {
        const t = m.querySelector('div') || m; return { text: m.innerText, truncated: t.scrollWidth > t.clientWidth + 1 }; });
      const deltas = [...document.querySelectorAll('[data-testid="stMetricDelta"]')].map(d => d.innerText);
      return { visibleStars, dels, tildes, grids, metrics, deltas };
    });
    console.log(vp.tag, JSON.stringify(r, null, 0));
    await page.screenshot({ path: `ui_${vp.tag}.png`, fullPage: true });
    await ctx.close();
  }
  await browser.close();
})();
