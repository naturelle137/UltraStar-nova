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
      await page.waitForSelector("#status.ok", { timeout: 8000 }).catch(async (e) => { console.error("status:", await page.textContent("#status"), await page.getAttribute("#status", "class")); throw e; });
      await page.waitForTimeout(200);
      await page.screenshot({ path: path.join(out, `phone-${tag}-3-added.png`) });
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "the page is wider than the phone");
    }
    if (wish) {
      // the queue with something sung and a song that is not prepared yet (synthetic, as the game would send it)
      const queue = {
        now: { a: "ABBA", t: "Dancing Queen", ready: true },
        next: [
          { a: "Queen", t: "Bohemian Rhapsody", ready: true },
          { a: "Nena", t: "99 Luftballons", ready: false },
          { a: "Falco", t: "Rock Me Amadeus", ready: true },
        ],
        total: 5,
      };
      await page.route("**/api/queue*", (route) => route.fulfill({ json: queue }));
      await page.fill("#q", "");
      await page.waitForSelector("#now .title");
      await page.waitForFunction(() => document.querySelectorAll("#next .badge").length === 1);
      assert.strictEqual(await page.textContent("#now .title"), "Dancing Queen");
      assert.strictEqual(await page.locator("#next li").count(), 4, "three entries and the 'and 2 more' line");
      assert((await page.textContent("#next li:nth-child(2)")).includes("noch nicht vorbereitet"));
      await page.evaluate(() => window.scrollTo(0, 0));
      await page.screenshot({ path: path.join(out, `phone-${tag}-4-queue.png`) });
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "the queue is wider than the phone");
    }
    assert.deepStrictEqual(errors, []);
    await context.close();
  }
  await browser.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
