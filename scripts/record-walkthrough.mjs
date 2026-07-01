// Records the task-oriented evaluation walkthrough of the deployed seanc-has build.
// Drives the app via its own global JS functions (robust against DOM churn).
//
// Prerequisites:
//   npm i playwright && npx playwright install chromium
//   # serve the deployed build (has test-documents/manifest.json):
//   (cd REAM_EESH/Evaluation && python3 -m http.server 8765)
// Run:
//   node scripts/record-walkthrough.mjs      # -> out/*.webm
//   ffmpeg -y -i out/*.webm -c:v libx264 -pix_fmt yuv420p -movflags +faststart writing/walkthrough.mp4
import { chromium } from 'playwright';

const APP_URL = process.env.SEANC_URL || 'http://localhost:8765/seanc-has.html';
const OUT = process.env.SEANC_OUT || './out';

const cap = async (page, text) => {
  await page.evaluate(t => {
    let c = document.getElementById('capbar');
    if (!c) {
      c = document.createElement('div'); c.id = 'capbar';
      c.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:99999;background:rgba(40,28,15,.93);' +
        'color:#fdf8ef;font:600 21px/1.45 -apple-system,BlinkMacSystemFont,sans-serif;padding:16px 26px;text-align:center;' +
        'box-shadow:0 -2px 14px rgba(0,0,0,.3)';
      document.body.appendChild(c);
    }
    c.textContent = t;
  }, text);
};
const wait = (p, ms) => p.waitForTimeout(ms);
const step = async (name, fn) => { try { await fn(); } catch (e) { console.log(`  [skip] ${name}: ${e.message.split('\n')[0]}`); } };

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1280, height: 800 },
  recordVideo: { dir: OUT, size: { width: 1280, height: 800 } },
});
const page = await context.newPage();
await page.goto(APP_URL, { waitUntil: 'networkidle' });
await wait(page, 1200);

await cap(page, 'seanc-has — how to complete the two evaluation tasks');
await wait(page, 2600);

// ── Task 1: load and inspect ────────────────────────────────────────
await cap(page, '1.  On the home screen, click “Load test documents”.');
await wait(page, 2600);
await step('load test docs', async () => {
  await page.evaluate(() => loadTestDocuments());
  await page.waitForFunction(() => typeof allPages !== 'undefined' && allPages.length > 0, { timeout: 15000 });
});
await wait(page, 2200);
await cap(page, 'Your test pages load instantly — nothing is uploaded, everything stays on your computer.');
await wait(page, 2600);

const idx1 = await page.evaluate(() => allPages.findIndex(p => (p.pathSegs || []).join('/').includes('one-column')));
const idx2 = await page.evaluate(() => allPages.findIndex(p => (p.pathSegs || []).join('/').includes('two-column')));

await cap(page, 'Task 1 — open a one-column page. The scan is on the left, the transcription on the right.');
await step('open 1-col', async () => { await page.evaluate(i => openFromPreview(i), idx1 >= 0 ? idx1 : 0); });
await wait(page, 3200);
await cap(page, 'Each line is numbered in the order the tool thinks it should be read.');
await wait(page, 2600);

await cap(page, 'Overlay view — the numbers placed on the scan itself.');
await step('overlay', async () => { await page.evaluate(() => setMode('edit')); });
await wait(page, 3000);
await cap(page, 'Table view — the columns laid out as a grid.');
await step('table', async () => { await page.evaluate(() => setMode('table')); });
await wait(page, 3000);
await step('back to view', async () => { await page.evaluate(() => setMode('view')); });
await wait(page, 1200);

await cap(page, 'Click a line’s tag to mark it: Unreviewed → Verified → Corrected → Uncertain.');
await step('status chip', async () => {
  await page.evaluate(() => { const s = document.querySelectorAll('.status-badge'); if (s[1]) s[1].click(); if (s[3]) s[3].click(); });
});
await wait(page, 2800);
await cap(page, 'The column buttons (1–5) let you change the reading order by hand.');
await step('col buttons t1', async () => {
  await page.evaluate(() => { const b = [...document.querySelectorAll('#col-btns .col-btn')].find(x => x.textContent.trim() === '2'); if (b) b.click(); });
});
await wait(page, 2800);

// ── Task 2: correct a document ──────────────────────────────────────
await cap(page, 'Task 2 — open a two-column page and check the reading order.');
await step('open 2-col', async () => { await page.evaluate(i => openFromPreview(i), idx2 >= 0 ? idx2 : 1); await page.evaluate(() => setMode('view')); });
await wait(page, 3200);
await cap(page, 'If the numbers don’t follow how you’d read the page, fix it with the column buttons.');
await step('col buttons t2', async () => {
  await page.evaluate(() => { const b = [...document.querySelectorAll('#col-btns .col-btn')].find(x => x.textContent.trim() === '2'); if (b) b.click(); });
});
await wait(page, 3200);

await cap(page, 'Fix a transcription error — click a line’s text and edit it.');
await step('edit line', async () => {
  const line = page.locator('.line-content').first();
  await line.click(); await page.keyboard.press('End'); await page.keyboard.type('  ·', { delay: 90 });
});
await wait(page, 2800);
await cap(page, 'Save your work — it is kept safely in your browser.');
await step('save', async () => { await page.evaluate(() => triggerSave()); });
await wait(page, 2800);

await cap(page, 'Version history — bring back the original, then return to your latest version.');
await step('history', async () => { await page.locator('#history-toggle').click({ timeout: 4000 }); });
await wait(page, 3200);
await step('close history', async () => { await page.locator('#history-toggle').click({ timeout: 3000 }); });
await wait(page, 800);

await cap(page, 'Export a copy — an image, a web page, or the corrected transcription file.');
await step('export', async () => { await page.locator('.export-toggle-btn').click({ timeout: 4000 }); });
await wait(page, 3000);
await cap(page, 'That’s both tasks. Then answer the short questions in the form. Thank you!');
await wait(page, 3200);

await context.close();
await browser.close();
console.log('recorded. indices:', { idx1, idx2 });
