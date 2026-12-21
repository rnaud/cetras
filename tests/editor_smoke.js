// Headless smoke test of tools/editor/index.html, driven by tests/test_editor.py.
// usage: node editor_smoke.js PAGE_DIR OUT_DIR OTHER_GAME_JSON
// Paints one tile, adds one object, saves the merge patch and game.json, then
// opens another game.json through the file picker. Prints a JSON report.
const { chromium } = require("playwright");
const path = require("path");

(async () => {
  const [dir, out, other] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ acceptDownloads: true });
  const errors = [];
  page.on("pageerror", e => errors.push(String(e)));
  page.on("console", m => m.type() === "error" && errors.push(m.text()));
  await page.goto("file://" + path.resolve(dir, "index.html"));
  const report = { status: await page.textContent("#status") };

  // Paint: choose the spike tile, click cell (2, 1) of room 0.
  await page.click('#tiles button[data-char="^"]');
  const box = await page.locator("#map").boundingBox();
  await page.mouse.click(box.x + 2 * 24 + 12, box.y + 1 * 24 + 12);

  // Objects: add one at canvas pixel (24*5, 24*3), i.e. game pixel (80, 48).
  await page.click("#mode-objects");
  await page.mouse.click(box.x + 120, box.y + 72);
  report.selected = await page.evaluate(() => window.cetrasEditor.state.selected);

  async function save(button, name) {
    const [download] = await Promise.all([page.waitForEvent("download"), page.click(button)]);
    const to = path.join(out, name);
    await download.saveAs(to);
    return to;
  }
  report.patch = await save("#save-patch", "patch.json");
  report.game = await save("#save-game", "game.json");

  // Open another game through the picker.
  await page.setInputFiles("#file", other);
  // The picker reads the file asynchronously: wait until the status line no
  // longer shows the save above.
  await page.waitForFunction(() => !document.querySelector("#status").textContent.startsWith("Saved"),
                             null, { timeout: 15000 });
  report.other_status = await page.textContent("#status");
  report.other_tiles = await page.$$eval("#tiles button", bs => bs.map(b => b.dataset.char));
  await page.screenshot({ path: path.join(out, "editor.png") });
  report.errors = errors;
  console.log(JSON.stringify(report));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
