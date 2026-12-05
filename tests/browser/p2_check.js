const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require('playwright');

const port = process.argv[2];
const artifacts = process.argv[3];
const baseline = process.argv.includes("--baseline");
const sidebarLabel = baseline ? "현재 범위" : "현재 조회 범위";
const base = `http://127.0.0.1:${port}`;

async function verify(browser, width) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(base);
  const sidebar = page.getByTestId('stSidebar');
  const full = sidebar.getByText('전체 스캔 (전종목)');
  const expand = page.locator('[data-testid="stExpandSidebarButton"], [data-testid="collapsedControl"]').first();
  const collapse = sidebar.getByTestId('stSidebarCollapseButton').getByRole('button');
  if (width === 390) await expand.click();
  await full.click();
  const upper = sidebar.getByRole('slider').nth(1);
  const waitRange = value => page.waitForFunction(
    ({ label, max }) => document.querySelector('[data-testid="stSidebar"]').innerText.includes(`${label}: 50 ~ ${max}점`),
    { label: sidebarLabel, max: value },
  );
  await waitRange(70);
  for (const next of [75, 80, 85, 90, 95, 100]) {
    await upper.press('ArrowRight');
    await waitRange(next);
  }
  const lower = sidebar.getByRole('slider').first();
  await lower.press('Home');
  await page.waitForFunction(label => document.body.innerText.includes(`${label}: 0 ~ 100점`), sidebarLabel);
  await sidebar.getByText('빠른 스캔 (후보군)').click();
  await sidebar.getByText('후보군 종목 수').waitFor();
  await full.click();
  await page.waitForFunction(label => document.body.innerText.includes(`${label}: 0 ~ 100점`), sidebarLabel);
  if (width === 390) await collapse.click();
  await page.getByRole('button', { name: /전체 스캔 시작/ }).click();
  await page.getByText(/마지막 갱신 .* KST/).first().waitFor();
  await page.getByText(/중간 저장 완료:? 5 \/ 24/).first().waitFor();
  await page.waitForFunction(isBaseline => {
    const text = document.body.innerText;
    return /중간 저장 완료:? 5 \/ 24/.test(text) && (
      isBaseline
        ? text.includes('(7 / 24)')
        : text.includes('현재 분석 중: 7번째 종목') && text.includes('처리 완료') && text.includes('6 / 24건')
    );
  }, baseline);
  if (artifacts) await page.screenshot({ path: path.join(artifacts, `p2-${width}-running.png`), fullPage: true });
  await page.getByText('스캔 완료 — 결과를 확인하세요.').first().waitFor({ timeout: 45000 });
  assert.equal(await page.getByText(/첫 종목의 시세 데이터 수집/).count(), 0);
  if (width === 390) await expand.click();
  for (const max of [95, 90, 85]) {
    await upper.press('ArrowLeft');
    await page.waitForFunction(
      ({ label, value }) => document.body.innerText.includes(`${label}: 0 ~ ${value}점`),
      { label: sidebarLabel, value: max },
    );
  }
  await upper.press('End');
  await page.waitForFunction(label => document.body.innerText.includes(`${label}: 0 ~ 100점`), sidebarLabel);
  if (width === 390) await collapse.click();
  if (!baseline) {
    assert.equal(await page.getByText(/현재 조회 범위 .* · 시작 범위/).count(), 1);
    assert.equal(await sidebar.getByText(/시작 범위/).count(), 0);
    assert.equal(await page.getByText(/현재 분석 중:/).count(), 0);
  }
  const hint = page.getByText('표를 좌우로 스크롤해서 나머지 열을 확인할 수 있습니다.');
  await hint.waitFor({ state: width === 390 ? 'visible' : 'hidden' });
  const grid = page.getByTestId('stDataFrame').last().locator('.dvn-scroller');
  await grid.waitFor();
  const geometry = await grid.evaluate(el => ({ content: el.scrollWidth, viewport: el.clientWidth }));
  const clipped = await page.getByTestId('stMetricValue').evaluateAll(elements =>
    elements.filter(el => {
      const value = el.firstElementChild || el;
      return value.scrollWidth > value.clientWidth + 1;
    }).map(el => el.textContent)
  );
  assert.deepEqual(clipped, [], `clipped metrics at ${width}px`);
  assert.equal(geometry.content > geometry.viewport + 1, width === 390);
  assert.equal(await page.getByTestId('stException').count(), 0);
  assert.deepEqual(errors, []);
  if (artifacts) await page.screenshot({ path: path.join(artifacts, `p2-${width}.png`), fullPage: true });
  console.log(JSON.stringify({ width, sliderInputs: 11, persistedRange: [0, 100], grid: geometry, clipped }));
  await page.close();
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
  try {
    await verify(browser, 1280);
    await verify(browser, 390);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
