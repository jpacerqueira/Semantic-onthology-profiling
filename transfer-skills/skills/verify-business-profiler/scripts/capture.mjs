// Takes the README screenshots of a profiled ACME matter.
// node capture.mjs <output folder> <matter slug> [base address]
// Needs playwright-core beside this file, and Google Chrome.

import path from 'node:path';
import { chromium } from 'playwright-core';

const [out, matter, base = 'http://localhost:8080'] = process.argv.slice(2);
if (!out || !matter) {
  console.error('Usage: node capture.mjs <output folder> <matter slug> [base address]');
  process.exit(2);
}

const problems = [];
const browser = await chromium.launch({ channel: 'chrome' });
const page = await browser.newPage({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 1.5 });
page.on('console', (m) => m.type() === 'error' && problems.push(m.text()));
page.on('pageerror', (e) => problems.push(e.message));

const shot = async (name, height = 960) => {
  await page.setViewportSize({ width: 1440, height });
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(out, `${name}.png`) });
  console.log(name);
};
const open = async (query) => {
  await page.goto(`${base}/profile?matter=${encodeURIComponent(matter)}&${query}`);
  await page.locator('nav.tabs').waitFor();
  await page.waitForTimeout(1500); // charts draw after the page is ready
};

try {
  await page.goto(`${base}/?matter=${encodeURIComponent(matter)}`);
  await page.getByRole('button', { name: 'Open the business profile' }).waitFor({ timeout: 10_000 });
  if (await page.getByText('The files have changed since then').count()) throw new Error('The profile is older than the files. Choose Profile again first.');
  await shot('1-load-files');
  await open('tab=summary');
  await page.locator('details.find summary').first().click();
  await shot('2-summary', 1100);
  await open('tab=ontology');
  await shot('3-ontology', 1060);
  await open('tab=ontology&node=concept:Customer');
  await shot('4-ontology-customer', 1060);
  await open('tab=processes&process=order_to_cash');
  await shot('5-process', 1060);
  await open('tab=data');
  await shot('6-data', 1100);
  await open('tab=documents&doc=master_supply_agreement_coyote_industries_pdf');
  await shot('7-documents', 1060);
  await open('tab=agents');
  await page.locator('pre.out[role=status]').first().waitFor({ timeout: 130_000 }); // the first question indexes the pack
  await shot('8-agents', 820);
} catch (e) {
  problems.push(e.message);
} finally {
  await browser.close();
}
if (problems.length) {
  console.error('Problems:\n' + problems.join('\n'));
  process.exit(1);
}
