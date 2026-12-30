// The phone nav: the pill lands on each tab, and the drawer opens, closes and leaves the page where it was.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const assert = require("node:assert/strict");
const BASE = process.env.BASE_URL || "http://localhost:3005";

async function run(browser, width, reducedMotion) {
  const context = await browser.newContext({ viewport: { width, height: 844 }, reducedMotion, hasTouch: true });
  const page = await context.newPage(), errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(BASE);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(700);
  const tabs = page.getByRole("navigation", { name: "Page sections" }), menuButton = page.getByRole("button", { name: "Open menu" });
  // A plain tap: locator.click() first scrolls a pinned button "into view", which moves the page.
  const menu = { click: async () => { const r = await menuButton.boundingBox(); await page.mouse.click(r.x + r.width / 2, r.y + r.height / 2); } };
  const drawer = page.getByRole("dialog", { name: "Menu" });
  const closed = () => page.waitForFunction(() => !document.querySelector(".mobile-drawer") && !document.documentElement.dataset.drawer);
  const settled = () => page.waitForFunction(() => document.querySelector(".portfolio-home").inert && document.querySelector(".portfolio-home").getAnimations().every(a => a.playState === "finished"));
  const card = () => page.locator(".portfolio-home").evaluate(e => { const r = e.getBoundingClientRect(); return { left: r.left, transform: getComputedStyle(e).transform }; });

  for (const name of ["Projects", "About", "Contact"]) {
    await tabs.getByRole("button", { name, exact: true }).click();
    assert.equal(await tabs.locator("[aria-current]").textContent(), name);
    await page.waitForFunction(() => {
      const tab = document.querySelector(".mobile-nav [aria-current]"), pill = document.querySelector(".mobile-nav-pill"), s = getComputedStyle(pill);
      return Math.abs(parseFloat(s.getPropertyValue("--pill-left")) - tab.offsetLeft) < 1
        && Math.abs(pill.offsetWidth - parseFloat(s.getPropertyValue("--pill-right")) - tab.offsetLeft - tab.offsetWidth) < 1;
    });
  }

  const y = await page.evaluate(() => { const el = document.querySelector("#projects"); scrollTo({ top: el.getBoundingClientRect().top + scrollY + 300, behavior: "instant" }); return new Promise(r => setTimeout(() => r(scrollY), 400)); });
  const heading = () => page.locator("#projects h2").first().evaluate(e => Math.round(e.getBoundingClientRect().top));
  const before = await heading();
  const ways = {
    "close button": () => page.getByRole("button", { name: "Close menu" }).click(),
    Escape: () => page.keyboard.press("Escape"),
    "tap on the page": () => page.mouse.click(width - 20, 420),
    "swipe left": () => drawer.evaluate(e => {
      const fire = (type, x) => { const t = new Touch({ identifier: 1, target: e, clientX: x, clientY: 300 }); e.dispatchEvent(new TouchEvent(type, { bubbles: true, touches: type === "touchend" ? [] : [t], targetTouches: type === "touchend" ? [] : [t], changedTouches: [t] })); };
      fire("touchstart", 220); fire("touchend", 90);
    }),
  };
  for (const [way, close] of Object.entries(ways)) {
    await menu.click();
    await drawer.waitFor();
    await settled();
    const pushed = await card();
    assert.ok(pushed.left > Math.min(width * 0.72, 320) - 4, `the page is pushed aside (${pushed.left})`);
    assert.equal(pushed.transform.startsWith("matrix3d"), reducedMotion !== "reduce", "the page only tilts with motion on");
    assert.equal(await page.evaluate(() => scrollY), y, "the window's scroll position never changes");
    if (reducedMotion === "reduce") assert.equal(await heading(), before, "the card shows the same part of the page");
    assert.ok(await page.evaluate(() => document.querySelector(".portfolio-home").inert && document.activeElement.closest(".mobile-drawer")), "focus moves into the drawer");
    for (let i = 0; i < 16; i++) { await page.keyboard.press("Tab"); assert.ok(await page.evaluate(() => !document.activeElement.closest(".portfolio-home")), "focus never reaches the page behind"); }
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "nothing scrolls sideways");
    await close();
    await closed();
    assert.equal(await page.evaluate(() => scrollY), y, `${way}: same scroll position`);
    assert.equal(await heading(), before, `${way}: same place on screen`);
    assert.equal(await page.evaluate(() => document.activeElement.id), "mobile-menu-button", `${way}: focus returns to the menu button`);
    assert.ok(await page.evaluate(() => { const h = document.querySelector(".portfolio-home"); return !h.inert && !h.style.width && !h.parentElement.style.height && !h.querySelector(".portfolio-shell").style.top; }), "nothing is left behind on the page");
  }

  // Closed again while still opening.
  await menu.click(); await page.waitForTimeout(120); await page.keyboard.press("Escape"); await closed();
  assert.equal(await page.evaluate(() => scrollY), y);

  await menu.click();
  await drawer.getByRole("button", { name: "Media" }).click();
  await closed();
  await page.waitForFunction(() => Math.abs(document.querySelector("#media h2").getBoundingClientRect().top - document.getElementById("mobile-nav").offsetHeight - 16) < 2);

  await menu.click();
  await drawer.getByRole("button", { name: "SSH terminal" }).click();
  await page.getByRole("button", { name: "Minimise", exact: true }).waitFor();
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.locator(".term-window").waitFor({ state: "detached" });

  await menu.click();
  await settled();
  await page.setViewportSize({ width: 1280, height: 844 });
  await closed();
  assert.equal(await page.locator("#mobile-nav").isVisible(), false);
  await page.setViewportSize({ width, height: 844 });
  await page.waitForTimeout(400); // a late resize event would close the drawer again, as it should

  await menu.click();
  await drawer.getByRole("button", { name: "Adventure Record" }).click();
  await page.locator(".adv-overlay").waitFor();
  assert.deepEqual(errors, []);
  await context.close();
  console.log(`${width}px ${reducedMotion}: pill, drawer, focus, scroll position and links passed`);
}

(async () => {
  const browser = await chromium.launch();
  try {
    await Promise.all([390, 768].flatMap(width => ["no-preference", "reduce"].map(motion => run(browser, width, motion))));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
