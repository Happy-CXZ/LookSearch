import { chromium } from "playwright";

const url = process.argv[2] || "http://127.0.0.1:5174/?demo=1";
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();
await page.goto(url, { waitUntil: "networkidle", timeout: 30000 });
await page.fill("#username", "demo");
await page.fill("#password", "demo");
await page.click("#btn-login");
await page.waitForSelector('li[data-table="demo_患者信息"]', { timeout: 15000 });
await page.click('li[data-table="demo_患者信息"]');
await page.waitForSelector(".tabulator-col[tabulator-field]", { timeout: 15000 });

const field = await page
  .locator(".tabulator-col[tabulator-field]")
  .first()
  .getAttribute("tabulator-field");
await page.evaluate((f) => {
  const col = document.querySelector(`.tabulator-col[tabulator-field="${f}"]`);
  col?.dispatchEvent(
    new MouseEvent("contextmenu", {
      bubbles: true,
      cancelable: true,
      view: window,
      clientX: 200,
      clientY: 200,
    })
  );
}, field);
await page.waitForSelector("#header-ctx-menu", { timeout: 5000 });
await page.click('#header-ctx-menu [data-act="hide"]');
await page.waitForTimeout(500);

const result = await page.evaluate(() => {
  const el = document.querySelector("#col-hidden-notice");
  const row = document.querySelector("#hospital-row");
  return {
    text: el?.textContent || "",
    display: el ? getComputedStyle(el).display : null,
    rect: el?.getBoundingClientRect(),
    rowHtml: row?.outerHTML?.slice(0, 500),
    bundle: [...document.querySelectorAll("script[src*='/assets/index-']")].map((s) => s.getAttribute("src")),
  };
});
console.log(JSON.stringify(result, null, 2));
await browser.close();
process.exit(result.text ? 0 : 1);
