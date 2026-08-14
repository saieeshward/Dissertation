import { chromium } from 'playwright';
const OUT = process.env.OUT || './out-app';
const caps = [];
let t0;
const now = () => (Date.now() - t0) / 1000;
const wait = (p, ms) => p.waitForTimeout(ms);
const step = async (name, fn) => { try { await fn(); } catch (e) { console.log(`  [skip] ${name}: ${e.message.split('\n')[0]}`); } };
const mark = (text) => caps.push({ t: now(), text });

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: OUT, size: { width: 1920, height: 1080 } } });
const page = await context.newPage();
t0 = Date.now();
await page.goto('http://localhost:5112/', { waitUntil: 'networkidle' });
await wait(page, 1500);

mark('seanc-has · the desktop app · one page, start to finish');
await wait(page, 2800);

mark('1 · Load a folder. Everything stays local, nothing is uploaded.');
await wait(page, 1800);
await step('load', async () => {
  await page.evaluate(() => loadTestDocuments());
  await page.waitForFunction(() => typeof allPages !== 'undefined' && allPages.length > 0, { timeout: 20000 });
});
await wait(page, 3000);

const idxDGZ = await page.evaluate(() => allPages.findIndex(p => ((p.pathSegs || []).join('/') + p.name).includes('DGZ')));
const idxRoD = await page.evaluate(() => allPages.findIndex(p => ((p.pathSegs || []).join('/') + p.name).includes('RoD')));
console.log('indices', { idxDGZ, idxRoD });

mark('2 · The engine numbers the lines column-major, automatically.');
await step('open DGZ', async () => { await page.evaluate(i => openFromPreview(i), idxDGZ >= 0 ? idxDGZ : 0); });
await wait(page, 3800);
mark('Two columns detected on this Gazette page: down the left column, then the right.');
await step('overlay', async () => { await page.evaluate(() => setMode('edit')); });
await wait(page, 3600);
await step('back', async () => { await page.evaluate(() => setMode('view')); });
await wait(page, 1000);

mark('3 · Wrong? This one-column page was split into three. The column buttons fix it.');
await step('open RoD', async () => { await page.evaluate(i => openFromPreview(i), idxRoD >= 0 ? idxRoD : 1); await page.evaluate(() => setMode('view')); });
await wait(page, 3800);
await step('fix cols', async () => {
  await page.evaluate(() => { const b = [...document.querySelectorAll('#col-btns .col-btn')].find(x => x.textContent.trim() === '1'); if (b) b.click(); });
});
mark('One click: a single column. The order now reads as a person would.');
await wait(page, 3400);

mark('4 · Inline-edit the text; mark each line Verified / Corrected / Uncertain.');
await step('edit line', async () => {
  const line = page.locator('.line-content').first();
  await line.click({ clickCount: 3 });
  await page.keyboard.type('ABSTRACTS OF WILLS', { delay: 85 });
  await page.keyboard.press('Tab');
});
await wait(page, 1500);
await step('statuses', async () => {
  await page.evaluate(() => { const s = document.querySelectorAll('.status-badge'); if (s[1]) s[1].click(); if (s[2]) { s[2].click(); s[2].click(); s[2].click(); } });
});
await wait(page, 3200);

mark('5 · Every save is snapshotted: the et-has store keeps every version, in the folder itself.');
await step('save', async () => { await page.evaluate(() => triggerSave()); });
await wait(page, 3600);

mark('6 · Restore any version, including the untouched Original. Export valid PAGE XML.');
await step('history', async () => { await page.locator('#history-toggle').click({ timeout: 5000 }); });
await wait(page, 3200);
await step('restore original', async () => {
  await page.locator('text=Original (imported)').first().waitFor({ timeout: 4000 });
  await page.locator('button:has-text("Restore")').last().click({ timeout: 4000 });
});
await wait(page, 3200);
await step('close history', async () => { await page.locator('#history-toggle').click({ timeout: 3000 }); });
await wait(page, 700);
await step('export menu', async () => { await page.locator('.export-toggle-btn').click({ timeout: 5000 }); });
await wait(page, 3600);

mark('No install. No upload. No training data.   saieeshward.github.io/seanc-has');
await wait(page, 3200);
caps.push({ t: now(), text: '' });

await context.close();
await browser.close();
console.log('CAPTIONS_JSON=' + JSON.stringify(caps));
