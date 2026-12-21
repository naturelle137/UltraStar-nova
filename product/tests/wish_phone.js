// SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
// SPDX-License-Identifier: EUPL-1.2
// The phone side of wish_shots.py (#833): Playwright drives the helper's page like a guest, at 390 px
// (phone) and 1440 px, searches, wishes a song and saves screenshots; fails on a console error or a
// page wider than the phone. Usage: node wish_phone.js URL OUTDIR PLAYWRIGHT_PACKAGE CHROME_BINARY
const assert = require("node:assert");
const path = require("node:path");
const [url, out, pkg, chrome] = process.argv.slice(2);
const { chromium } = require(pkg);

(async () => {
  const browser = await chromium.launch({ executablePath: chrome });
  for (const [width, height, tag, wish] of [[1440, 900, "1440", false], [390, 844, "390", true]]) {
    const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: width === 390 ? 2 : 1 });
    const page = await context.newPage();
    const errors = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    page.on("pageerror", (e) => errors.push(String(e)));
    await page.goto(url);
    await page.fill("#name", "Eva");
    await page.screenshot({ path: path.join(out, `phone-${tag}-1-start.png`) });
    await page.fill("#q", "queen");
    await page.waitForSelector("#results li");
    await page.waitForFunction(() => {
      const c = document.querySelector("#results .cover");
      return c && getComputedStyle(c).backgroundImage !== "none";
    });
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(out, `phone-${tag}-2-search.png`) });
    if (wish) {
      await page.click("#results li:first-child button");
      await page.waitForSelector("#status.ok");
      await page.waitForTimeout(200);
      await page.screenshot({ path: path.join(out, `phone-${tag}-3-added.png`) });
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "the page is wider than the phone");
    }
    assert.deepStrictEqual(errors, []);
    await context.close();
  }
  await browser.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
