// Browser check of the web arcade (docs/play) with a stubbed standard gamepad.
// Run through tools/check-arcade, which builds the site and serves it with a local
// copy of the pinned EmulatorJS. Usage: node tools/arcade_check.js BASE_URL OUT_DIR
const { chromium } = require("playwright");
const path = require("path");

const base = process.argv[2];
const out = process.argv[3];

// navigator.getGamepads() returns one standard-mapping pad whose buttons the test sets
// through window.__pad.press(index, down) and window.__pad.axis(index, value).
const STUB = `
(() => {
  const buttons = Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 }));
  const pad = { id: "CETRAS test pad (STANDARD GAMEPAD)", index: 0, connected: true,
                mapping: "standard", axes: [0, 0, 0, 0], buttons, timestamp: 0 };
  window.__pad = {
    press(i, down) { buttons[i] = { pressed: down, touched: down, value: down ? 1 : 0 }; pad.timestamp++; },
    axis(i, v) { pad.axes[i] = v; pad.timestamp++; }
  };
  navigator.getGamepads = () => [pad, null, null, null];
  window.addEventListener("load", () => {
    const ev = new Event("gamepadconnected");
    ev.gamepad = pad;
    window.dispatchEvent(ev);
  });
})();
`;

function fail(msg) {
  console.log(JSON.stringify({ ok: false, error: msg }));
  process.exit(1);
}

(async () => {
  const browser = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] });
  const context = await browser.newContext({ viewport: { width: 960, height: 640 } });
  await context.addInitScript(STUB);
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const result = { ok: true, checks: {} };

  // 1. The player loads a cartridge and runs it.
  const rom = "roms/Sunken-Crown.sfc";
  await page.goto(`${base}/player.html?rom=${rom}&title=SUNKEN%20CROWN&game=sunken-crown`);
  await page.waitForFunction(() => window.EJS_emulator && window.EJS_emulator.started === true,
                             null, { timeout: 60000 }).catch(() => fail("the emulator did not start: " + errors.join("; ")));
  await page.waitForTimeout(3000);
  const shot = path.join(out, "player.png");
  await page.screenshot({ path: shot });
  result.checks.player_runs = { screenshot: shot }; // tools/check-arcade counts its colours

  // 2. Each standard button reaches the SNES button in the same position.
  await page.evaluate(() => {
    window.__inputs = [];
    const gm = window.EJS_emulator.gameManager;
    const real = gm.simulateInput.bind(gm);
    gm.simulateInput = (player, index, value) => { window.__inputs.push([player, index, value]); return real(player, index, value); };
  });
  // standard index -> SNES index (EmulatorJS: 0 B, 1 Y, 2 Select, 3 Start, 4-7 D-pad, 8 A, 9 X, 10 L, 11 R)
  const expect = { 0: 0, 1: 8, 2: 1, 3: 9, 4: 10, 5: 11, 8: 2, 9: 3, 12: 4, 13: 5, 14: 6, 15: 7 };
  const got = {};
  for (const [std, snes] of Object.entries(expect)) {
    await page.evaluate((i) => { window.__inputs = []; window.__pad.press(i, true); }, Number(std));
    await page.waitForTimeout(80);
    await page.evaluate((i) => window.__pad.press(i, false), Number(std));
    await page.waitForTimeout(80);
    const inputs = await page.evaluate(() => window.__inputs);
    const down = inputs.find(([p, , v]) => p === 0 && v === 1);
    got[std] = down ? down[1] : null;
    if (got[std] !== snes) fail(`standard button ${std} gave SNES input ${got[std]}, expected ${snes}`);
  }
  result.checks.button_map = got;

  // 3. Holding SELECT + START returns to the shelf.
  await page.evaluate(() => { window.__pad.press(8, true); window.__pad.press(9, true); });
  await page.waitForURL(/index\.html\?game=sunken-crown/, { timeout: 5000 })
    .catch(() => fail("SELECT + START did not return to the shelf"));
  result.checks.back_to_shelf = page.url().replace(base, "");

  // 4. On the shelf, a controller press enters controller mode; the D-pad moves and A plays.
  await page.evaluate(() => { window.__pad.press(8, false); window.__pad.press(9, false); });
  await page.waitForTimeout(500);
  // Hold right until the focus moves, as a person would: a press that starts and ends
  // inside one busy stretch of the page (it is still loading) is never seen by the poll.
  const focusedId = () => page.evaluate(() => {
    const c = document.querySelector(".card.focused");
    return c ? c.dataset.id : null;
  });
  const right = async () => {
    const before = await focusedId();
    await page.evaluate(() => window.__pad.press(15, true));
    await page.waitForFunction((b) => {
      const c = document.querySelector(".card.focused");
      return c && c.dataset.id !== b;
    }, before, { timeout: 3000 }).catch(() => {});
    await page.evaluate(() => window.__pad.press(15, false));
    await page.waitForTimeout(150);
  };
  await right();
  await page.waitForFunction(() => document.body.classList.contains("pad-mode"), null, { timeout: 5000 })
    .catch(() => fail("the shelf did not enter controller mode"));
  const first = await focusedId();
  await right();
  const second = await focusedId();
  if (!first || !second || first === second) fail(`the D-pad did not move the focus (${first} -> ${second})`);
  await page.screenshot({ path: path.join(out, "shelf.png") });
  await page.evaluate(() => window.__pad.press(0, true));
  await page.waitForURL(new RegExp(`player\\.html\\?.*game=${second}`), { timeout: 5000 })
    .catch(() => fail("A on the shelf did not open the game"));
  result.checks.shelf = { first, second, opened: page.url().replace(base, "") };

  // Not faults of the page: EmulatorJS's update check (offline here) and its screen wake
  // lock, which headless Chromium refuses.
  const real = errors.filter((e) => !/Failed to fetch|Wake Lock/.test(e));
  if (real.length) fail("page errors: " + real.join("; "));
  console.log(JSON.stringify(result));
  await browser.close();
})().catch((e) => fail(String(e)));
