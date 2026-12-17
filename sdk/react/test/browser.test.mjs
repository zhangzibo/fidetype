// The React component in a real browser: headless Edge or Chrome over the DevTools protocol (tests/js/cdp_browser.mjs,
// no Playwright or Puppeteer). It loads the demo page (examples/browser/), feeds trust decisions, and uses real
// mouse and keyboard input. Each state is scanned with axe-core for WCAG 2.2 level AA (the pinned copy in
// tests/js/axe, the same as the typing page scan).
//
//   npm run build && npm run test:browser
//   (once: npm ci --ignore-scripts --prefix ../../tests/js/axe)
//
// Without a browser or axe-core the tests are skipped with a message. FIDETYPE_REQUIRE_BROWSER=1 (CI) makes them
// fail instead. FIDETYPE_BROWSER=<path> picks the browser.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
import { openBrowser, findBrowser, sleep } from "../../../tests/js/cdp_browser.mjs";
import { startDemoServer } from "../examples/browser/serve.mjs";

const repo = fileURLToPath(new URL("../../../", import.meta.url));
// The pinned axe-core: version and SHA-256 come from the typing page scan, so there is one place to update.
const axeScript = readFileSync(repo + "tests/js/typing_page_axe.mjs", "utf8");
const AXE_VERSION = /const AXE_VERSION = "([^"]+)"/.exec(axeScript)[1];
const AXE_SHA256 = /const AXE_SHA256 = "([0-9a-f]{64})"/.exec(axeScript)[1];
const AXE_PATH = repo + "tests/js/axe/node_modules/axe-core/axe.min.js";
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

const required = process.env.FIDETYPE_REQUIRE_BROWSER === "1";
const browserExe = findBrowser();
let why = null;
if (!browserExe) why = "no Chromium browser (Edge or Chrome) found; set FIDETYPE_BROWSER=<path>";
else if (!existsSync(AXE_PATH)) why = "axe-core is not installed: run `npm ci --ignore-scripts --prefix ../../tests/js/axe`";
else if (typeof WebSocket === "undefined") why = "needs Node 22 or later (built-in WebSocket)";
if (why && required) {
  test("the real-browser test can run (FIDETYPE_REQUIRE_BROWSER=1)", () => assert.fail(why));
} else if (why) {
  console.log(`# browser tests skipped: ${why}`);
}
const browserTest = { skip: why ? `skipped: ${why}` : false, timeout: 90000 };

let server = null;
let b = null;
let axeSource = null;
const axeReport = {};

before(async () => {
  if (browserTest.skip) return;
  axeSource = readFileSync(AXE_PATH, "utf8");
  const sha = createHash("sha256").update(axeSource).digest("hex");
  assert.equal(sha, AXE_SHA256, `axe.min.js SHA-256 (axe-core ${AXE_VERSION})`);
  server = await startDemoServer();
  try {
    b = await openBrowser(browserExe);
  } catch (e) {
    await server.close();
    server = null;
    throw new Error(`the browser ${browserExe} did not start: ${e.message}`);
  }
}, { timeout: 45000 });

after(async () => {
  if (b) await b.close();
  if (server) await server.close();
  if (Object.keys(axeReport).length) {
    const n = Object.values(axeReport).reduce((a, r) => a + r.violations.length, 0);
    console.log(`# axe-core ${AXE_VERSION} (${TAGS.join(", ")}): ${Object.keys(axeReport).length} states scanned, ` +
      `${n} violations`);
    for (const [name, r] of Object.entries(axeReport)) {
      console.log(`#   ${name}: ${r.violations.length} violations, ${r.incomplete.length} to check by hand` +
        (r.incomplete.length ? ` (${r.incomplete.map((v) => `${v.id}: ${v.nodes.map((x) => x.split(" | ")[0]).join("; ")}`).join(", ")})` : ""));
    }
  }
});

// --- page helpers ------------------------------------------------------------------------------------------

const js = (v) => JSON.stringify(v);
const ev = (expr) => b.evaluate(expr);

/** Load a fresh demo page (new React state) and wait until the component has rendered. */
async function load({ scheme = "light", width = null, showCorrection = false } = {}) {
  await b.send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: scheme }] });
  if (width) await b.send("Emulation.setDeviceMetricsOverride", { width, height: 800, deviceScaleFactor: 1, mobile: true });
  else await b.send("Emulation.clearDeviceMetricsOverride");
  await b.navigate(showCorrection ? server.url + "?showCorrection" : server.url);
  await b.waitFor(`!!window.ftDemo && !!document.querySelector(".ft-typing h2")`, "the rendered component");
  const hasStyles = await ev(`!!getComputedStyle(document.querySelector(".ft-typing")).getPropertyValue("--ft-bg").trim()`);
  assert.ok(hasStyles, "the component stylesheet is applied");
}

/** Push decisions built in the page: calls is a JS expression list using `m` (the builders) and `push`. */
async function push(code, until, what) {
  await ev(`(function () { var m = ftDemo.make, push = ftDemo.push; ${code}; return true; })()`);
  if (until) await b.waitFor(until, what || until);
}

const textOf = () => ev(`document.querySelector('[data-ft="text"]').textContent`);
const visibleText = () => ev(`document.querySelector('[data-ft="text"]').innerText.trim()`);
const bodyText = () => ev(`document.body.innerText`);
const live = () => ev(`document.querySelector('[data-ft="announce"]').textContent`);
const state = () => ev(`({ text: ftDemo.text, entries: ftDemo.entries, feedback: ftDemo.feedback, ignored: ftDemo.ignored })`);
const cardCount = (n) => `document.querySelectorAll("li.ft-card").length === ${n}`;
/** The entry id of the newest card of a kind. */
const newest = (kind) => ev(`(function () { var c = document.querySelector("li.ft-card.ft-${kind}"); return c ? Number(c.getAttribute("data-ft-entry")) : null; })()`);
const choiceSel = (id, i) => `document.querySelectorAll('[data-ft-entry="${id}"] .ft-choice')[${i}]`;
const activeEntry = () => ev(`(function () { var a = document.activeElement; return a && a.hasAttribute("data-ft-entry") ? Number(a.getAttribute("data-ft-entry")) : (a ? a.tagName + ":" + a.textContent : null); })()`);

/** Centre of an element (scrolled into view), in CSS pixels of the viewport. */
async function centre(sel) {
  const p = await ev(`(function () { var e = ${sel}; if (!e) return null; e.scrollIntoView({ block: "center" });
    var r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()`);
  assert.ok(p, `no element for ${sel}`);
  return p;
}
const mouse = (type, p) => b.send("Input.dispatchMouseEvent", { type, x: p.x, y: p.y, button: "left", clickCount: 1 });
/** A real mouse click (move, press, release) at the centre of the element. */
async function click(sel) {
  const p = await centre(sel);
  await mouse("mouseMoved", p);
  await mouse("mousePressed", p);
  await mouse("mouseReleased", p);
  await sleep(50);
}

const KEYS = { Escape: [27, "Escape"], Tab: [9, "Tab"], Enter: [13, "Enter"] };
/** A real key press (down and up) on the focused element. */
async function key(k) {
  let p;
  if (/^[0-9]$/.test(k)) p = { key: k, code: "Digit" + k, text: k, windowsVirtualKeyCode: 48 + Number(k) };
  else if (/^[a-z]$/.test(k)) p = { key: k, code: "Key" + k.toUpperCase(), text: k, windowsVirtualKeyCode: k.toUpperCase().charCodeAt(0) };
  else p = { key: k, code: KEYS[k][1], windowsVirtualKeyCode: KEYS[k][0], ...(k === "Enter" ? { text: "\r" } : {}) };
  await b.send("Input.dispatchKeyEvent", { type: p.text ? "keyDown" : "rawKeyDown", ...p });
  await b.send("Input.dispatchKeyEvent", { type: "keyUp", key: p.key, code: p.code, windowsVirtualKeyCode: p.windowsVirtualKeyCode });
  await sleep(50);
}

/** axe-core WCAG 2.2 AA scan of the page; fails on any violation. */
async function scan(name) {
  await sleep(100); // let a style change settle
  if (!(await ev(`typeof axe !== "undefined"`))) {
    await ev(axeSource + "\n;true");
    assert.equal(await ev("axe.version"), AXE_VERSION);
  }
  const r = await ev(`axe.run(document, { runOnly: { type: "tag", values: ${js(TAGS)} },
      resultTypes: ["violations", "incomplete"] }).then(function (r) {
    function brief(list) { return list.map(function (v) { return { id: v.id, impact: v.impact, help: v.help,
      nodes: v.nodes.slice(0, 5).map(function (n) { return n.target.join(" ") + " | " + (n.failureSummary || "").split("\\n").slice(0, 2).join(" "); }) }; }); }
    return { violations: brief(r.violations), incomplete: brief(r.incomplete) };
  })`);
  axeReport[name] = r;
  assert.deepEqual(r.violations, [], `axe-core WCAG 2.2 AA violations in state "${name}"`);
}

async function noPageErrors() {
  assert.deepEqual(await ev("ftDemo.errors"), [], "page errors or React warnings");
}

// --- tests --------------------------------------------------------------------------------------------------

test("empty view: heading, empty text, polite live region; WCAG scan", browserTest, async () => {
  await load();
  assert.match(await textOf(), /Nothing typed yet/);
  const r = await ev(`(function () { var l = document.querySelector('[data-ft="announce"]');
    return { role: l.getAttribute("role"), live: l.getAttribute("aria-live"), atomic: l.getAttribute("aria-atomic") }; })()`);
  assert.deepEqual(r, { role: "status", live: "polite", atomic: "true" });
  await scan("light: empty");
  await noPageErrors();
});

test("an offer is never typed without a click; a real click picks it; focus moves to the entry", browserTest, async () => {
  await load();
  await push(`push(m.offer(1, ["I need water", "I need a walk"]))`, cardCount(1), "the offer card");
  assert.match(await live(), /Not sure\. 2 choices to choose from\. Nothing typed\./);
  assert.deepEqual(await ev(`Array.from(document.querySelectorAll(".ft-choice"), choice => choice.textContent.trim())`),
    ["1 I need water", "2 I need a walk"]);
  await scan("light: offer shown");
  // Later decisions, hovering and focusing the choices do not type the offer.
  await push(`push(m.commit(2, "thanks")); push(m.abstain(3))`, cardCount(3), "three cards");
  const id = await newest("offer");
  const p = await centre(choiceSel(id, 1));
  await mouse("mouseMoved", p);
  await ev(`${choiceSel(id, 0)}.focus(); true`);
  await sleep(200);
  let s = await state();
  assert.equal(s.text, "thanks");
  assert.doesNotMatch(await textOf(), /need/);
  assert.deepEqual(s.feedback, []);
  // A real mouse click on choice 2.
  await click(choiceSel(id, 1));
  await b.waitFor(`ftDemo.text === "I need a walk thanks"`, "the chosen offer in the text");
  assert.equal(await visibleText(), "I need a walk thanks");
  assert.doesNotMatch(await textOf(), /water/);
  s = await state();
  assert.deepEqual(s.feedback.map((f) => [f.op, f.choice, f.text]), [["choose", 1, "I need a walk"]]);
  assert.match(await live(), /Chosen and typed: I need a walk/);
  assert.equal(await activeEntry(), id, "focus moves to the entry after the click");
  // The next Tab goes to the entry's own action (Undo).
  await key("Tab");
  assert.equal(await ev(`document.activeElement.textContent`), "Undo");
  assert.equal(await ev(`document.activeElement.closest("li").getAttribute("data-ft-entry")`), String(id));
  await scan("light: offer chosen");
  await noPageErrors();
});

test("number keys 1-9 choose, other keys do nothing, Escape dismisses; focus stays on the entry", browserTest, async () => {
  await load();
  const ten = Array.from({ length: 10 }, (_, i) => `choice ${i + 1}`);
  await push(`push(m.offer(1, ${js(ten)})); push(m.offer(2, ["alpha", "beta", "gamma"]))`, cardCount(2), "two offers");
  const big = (await state()).entries[0].id;
  const small = (await state()).entries[1].id;
  assert.equal(await ev(`${choiceSel(big, 8)}.getAttribute("aria-keyshortcuts")`), "9");
  assert.equal(await ev(`${choiceSel(big, 9)}.getAttribute("aria-keyshortcuts")`), null);
  // Out of range, 0 and letters do nothing.
  await ev(`${choiceSel(small, 0)}.focus(); true`);
  for (const k of ["7", "0", "x"]) await key(k);
  assert.equal((await state()).entries[1].state, "new");
  assert.equal(await ev("ftDemo.text"), "");
  // 3 picks the third choice; the focus goes to the entry.
  await key("3");
  await b.waitFor(`ftDemo.text === "gamma"`, "the third choice typed");
  assert.equal(await activeEntry(), small);
  assert.match(await live(), /Chosen and typed: gamma/);
  // 9 picks the ninth of ten.
  await ev(`${choiceSel(big, 0)}.focus(); true`);
  await key("9");
  await b.waitFor(`ftDemo.text === "choice 9 gamma"`, "the ninth choice typed");
  assert.equal(await activeEntry(), big);
  assert.deepEqual((await state()).feedback.map((f) => [f.op, f.choice]), [["choose", 2], ["choose", 8]]);
  // Escape dismisses an offer and types nothing.
  await push(`push(m.offer(3, ["left", "right"]))`, cardCount(3), "a third offer");
  const third = await newest("offer");
  await ev(`${choiceSel(third, 1)}.focus(); true`);
  await key("Escape");
  await b.waitFor(`ftDemo.entries[2].state === "dismissed"`, "the dismissed offer");
  assert.equal(await ev("ftDemo.text"), "choice 9 gamma");
  assert.doesNotMatch(await textOf(), /left|right/);
  assert.equal(await activeEntry(), third);
  assert.equal(await live(), "Dismissed. Nothing typed.");
  // Enter on a focused choice is a click (native button).
  await push(`push(m.offer(4, ["yes", "no"]))`, cardCount(4), "a fourth offer");
  const fourth = await newest("offer");
  await ev(`${choiceSel(fourth, 1)}.focus(); true`);
  await key("Enter");
  await b.waitFor(`ftDemo.text === "choice 9 gamma no"`, "the choice made with Enter");
  await scan("light: after keyboard choices and Escape");
  await noPageErrors();
});

test("a withheld decision shows nothing, not even its candidates", browserTest, async () => {
  await load();
  await push(`push(m.preview(1, ["secret guess"]))`, `!!document.querySelector('[data-ft="preview"]')`, "the preview");
  assert.match(await bodyText(), /secret guess/); // shown as a guess, apart from the text
  assert.doesNotMatch(await textOf(), /secret guess/);
  await push(`push(m.abstain(1, ["secret guess", "other guess"]))`, cardCount(1), "the withheld card");
  assert.doesNotMatch(await ev("document.documentElement.outerHTML"), /secret guess|other guess/);
  assert.match(await bodyText(), /Not sure: nothing typed/);
  assert.match(await textOf(), /Nothing typed yet/);
  assert.equal(await live(), "Not sure. Nothing typed.");
  // A commit of 0 words is withheld too.
  await push(`push(m.commit(2, "stop here", { n_words_committed: 0, n_words_top1: 2 }))`, cardCount(2), "two cards");
  assert.doesNotMatch(await bodyText(), /stop here/);
  assert.equal(await ev("ftDemo.text"), "");
  assert.equal(await ev(`document.querySelectorAll("li.ft-withheld").length`), 2);
  await scan("light: withheld shown");
  await noPageErrors();
});

test("a prefix commit types only n_words_committed words; accept, remove and undo", browserTest, async () => {
  await load();
  await push(`push(m.commit(1, "please call my mother", { complete: false, n_words_committed: 2, n_words_top1: 4 }))`,
    cardCount(1), "the prefix card");
  assert.equal(await ev("ftDemo.text"), "please call");
  assert.doesNotMatch(await ev("document.documentElement.outerHTML"), /my mother/);
  assert.match(await bodyText(), /First 2 of 4 words/);
  assert.match(await textOf(), /\(partial\)/); // screen-reader text
  assert.match(await live(), /^Partial, the rest was not sure\. Typed: please call$/);
  await scan("light: prefix shown");
  const id = await newest("prefix");
  await click(`document.querySelector('[data-ft-entry="${id}"] .ft-actions button')`); // Accept as it is
  await b.waitFor(`ftDemo.entries[0].state === "accepted"`, "the accepted prefix");
  assert.equal(await ev(`document.querySelector(".ft-partial")`), null);
  assert.equal(await activeEntry(), id);
  await click(`[...document.querySelectorAll('[data-ft-entry="${id}"] button')].find(function (x) { return x.textContent === "Remove"; })`);
  await b.waitFor(`ftDemo.text === ""`, "the removed prefix");
  assert.equal(await activeEntry(), id);
  await scan("light: prefix removed");
  await click(`[...document.querySelectorAll('[data-ft-entry="${id}"] button')].find(function (x) { return x.textContent === "Undo"; })`);
  await b.waitFor(`ftDemo.text === "please call"`, "the undone removal");
  assert.deepEqual((await state()).feedback.map((f) => f.op), ["accept", "veto", "undo"]);
  await noPageErrors();
});

test("duplicates are typed once", browserTest, async () => {
  await load();
  await push(`var d = m.commit(1, "dup"); push(d); push(d)`, `ftDemo.ignored === 1`, "one duplicate ignored");
  // A copy of the same final decision (new object, same session, utterance and seq) is dropped too.
  await push(`var d = m.commit(2, "again"); push(d); push(JSON.parse(JSON.stringify(d)))`, `ftDemo.ignored === 2`,
    "the copy ignored");
  assert.equal(await ev("ftDemo.text"), "dup again");
  assert.equal(await ev(`document.querySelectorAll("li.ft-card").length`), 2);
  // The same offer twice gives one card.
  await push(`var o = m.offer(3, ["one", "won"]); push(o); push(o)`, `ftDemo.ignored === 3`, "the offer copy ignored");
  assert.equal(await ev(`document.querySelectorAll("li.ft-offer").length`), 1);
  await noPageErrors();
});

test("the live region gets a new node per message and follows each action", browserTest, async () => {
  await load();
  await push(`push(m.abstain(1))`, cardCount(1), "one card");
  await ev(`document.querySelector('[data-ft="announce"]').firstElementChild.__old = true; true`);
  await push(`push(m.abstain(2))`, cardCount(2), "two cards");
  assert.equal(await live(), "Not sure. Nothing typed.");
  assert.equal(await ev(`!!document.querySelector('[data-ft="announce"]').firstElementChild.__old`), false,
    "a repeated message gets a new live-region node");
  await push(`push(m.commit(3, "hello world"))`, cardCount(3), "three cards");
  assert.equal(await visibleText(), "hello world");
  assert.equal(await live(), "Typed: hello world");
  const id = await newest("full");
  await click(`[...document.querySelectorAll('[data-ft-entry="${id}"] button')].find(function (x) { return x.textContent === "Mark as right"; })`);
  await b.waitFor(`ftDemo.entries[2].state === "accepted"`, "the accepted commit");
  assert.notEqual(await live(), "Typed: hello world");
  await noPageErrors();
});

test("a decision that arrives during a click never types a choice the user did not make", browserTest, async () => {
  await load();
  await push(`push(m.offer(1, ["red", "blue"]))`, cardCount(1), "the offer");
  const id = await newest("offer");
  // Press on "blue"; a new decision arrives and the newest-first list moves the cards; release at the same point.
  const p = await centre(choiceSel(id, 1));
  await mouse("mouseMoved", p);
  await mouse("mousePressed", p);
  await push(`push(m.commit(2, "a new sentence"))`, cardCount(2), "the new card");
  await mouse("mouseReleased", p);
  await sleep(100);
  let s = await state();
  assert.doesNotMatch(s.text, /red/, "the other choice is never typed");
  assert.match(s.text, /a new sentence/);
  const offerEntry = s.entries.find((e) => e.id === id);
  console.log(`# release after the cards moved: ${offerEntry.state === "chosen" ? "same button, chosen" : "no click, nothing chosen"}`);
  if (offerEntry.state === "chosen") {
    assert.equal(s.text, "blue a new sentence");
  } else {
    // The release landed elsewhere: no click, nothing chosen. The user clicks again.
    assert.equal(offerEntry.state, "new");
    assert.deepEqual(s.feedback, []);
    await click(choiceSel(id, 1));
    await b.waitFor(`ftDemo.text === "blue a new sentence"`, "the second click");
  }
  // A click and a push in the same task both take effect.
  await push(`push(m.offer(3, ["up", "down"]))`, cardCount(3), "a second offer");
  const id2 = await newest("offer");
  await ev(`${choiceSel(id2, 0)}.click(); ftDemo.push(ftDemo.make.commit(4, "more")); true`);
  await b.waitFor(`ftDemo.entries.length === 4`, "four entries");
  s = await state();
  assert.equal(s.text, "blue a new sentence up more");
  assert.deepEqual(s.feedback.map((f) => [f.op, f.text]), [["choose", "blue"], ["choose", "up"]]);
  await noPageErrors();
});

test("long suggestions, previews and real corrections fit narrow LTR and RTL cards", browserTest, async () => {
  await load({ width: 320, showCorrection: true });
  const long = "abcdefghij".repeat(12);
  const rtl = "مرحبا".repeat(20);
  const choices = [long, rtl, ...Array.from({ length: 8 }, (_, i) => "item" + i)];
  await push(`push(m.commit(1, "short")); push(m.offer(2, ${js(choices)})); push(m.preview(3, [${js(long)}]))`,
    `document.querySelectorAll(".ft-choice").length === 10 && !!document.querySelector(".ft-preview li")`);
  const id = await newest("full");
  const input = `document.querySelector('[data-ft-entry="${id}"] input')`;
  assert.equal(await ev(`${input}.labels[0].textContent.trim()`), `Correction for decision ${id}`);
  const offer = await newest("offer");
  assert.ok(await ev(`document.querySelector(".ft-choices").getAttribute("aria-label")
    .includes("decision ${offer}")`));
  const fits = () => ev(`Array.from(document.querySelectorAll(
    ".ft-typing, .ft-card, .ft-choice, .ft-preview, .ft-actions, .ft-text, .ft-ctext, .ft-card .ft-muted"
  )).every(el => el.scrollWidth <= el.clientWidth + 1 && el.getBoundingClientRect().width <= innerWidth)`);
  for (const dir of ["ltr", "rtl"]) {
    await ev(`document.querySelector(".ft-typing").dir = ${js(dir)}`);
    assert.ok(await fits(), dir);
    assert.ok(await ev("document.documentElement.scrollWidth <= innerWidth"), dir);
    assert.ok(await ev(`Array.from(document.querySelectorAll(".ft-typing input, .ft-typing button")).every(el => {
      const r = el.getBoundingClientRect();
      return r.height >= 44 && r.width >= 44;
    })`), "touch targets");
    const isRTL = dir === "rtl";
    assert.ok(await ev(`Array.from(document.querySelectorAll(".ft-choice")).every((choice, i) => {
      const num = choice.querySelector(".ft-num");
      const n = num.getBoundingClientRect(), text = choice.querySelector("bdi").getBoundingClientRect();
      return num.textContent === String(i + 1) && getComputedStyle(num).direction === "ltr" &&
        (${isRTL} ? text.right <= n.left : n.right <= text.left) &&
        getComputedStyle(choice.querySelector("bdi")).direction === (i === 1 ? "rtl" : "ltr");
    })`), `numbers stay on the ${dir} leading edge while suggestions use their own direction`);
    assert.ok(await ev(`(() => {
      const card = getComputedStyle(document.querySelector(".ft-card"));
      const list = getComputedStyle(document.querySelector(".ft-preview ul"));
      return card.border${isRTL ? "Right" : "Left"}Width === "6px" &&
        parseFloat(list.padding${isRTL ? "Right" : "Left"}) > 0;
    })()`), "card edge and preview indentation follow direction");
  }
  await click(input);
  await b.send("Input.insertText", { text: rtl });
  await b.waitFor(`${input}.value === ${js(rtl)}`, "the correction draft");
  assert.ok(await fits(), "the input stays inside its card");
  await key("Enter");
  await b.waitFor(`ftDemo.text === ${js(rtl)}`, "the saved correction");
  assert.ok(await fits(), "saved correction wraps in the text and card");
  assert.ok(await ev("document.documentElement.scrollWidth <= innerWidth"), "saved correction fits the demo page");
  await noPageErrors();
});

test("forced colors retain keyboard focus and visible control boundaries", browserTest, async () => {
  await load({ width: 320, showCorrection: true });
  try {
    await b.send("Emulation.setEmulatedMedia", { features: [{ name: "forced-colors", value: "active" }] });
    await b.waitFor('matchMedia("(forced-colors: active)").matches', "forced colors");
    await push('push(m.offer(1, ["one", "two"]))', cardCount(1));
    await ev(`document.querySelector(".ft-choice").focus(); true`);
    for (const selector of [".ft-choice", "input"]) {
      await key("Tab");
      assert.ok(await ev(`(() => {
        const el = document.activeElement, style = getComputedStyle(el);
        return el.matches(${js(selector)} + ":focus-visible") && style.outlineStyle === "solid" &&
          parseFloat(style.outlineWidth) >= 3 && style.outlineColor !== style.backgroundColor &&
          style.color !== style.backgroundColor && parseFloat(style.borderInlineStartWidth) > 0;
      })()`), `visible focus on ${selector}`);
    }
    assert.equal(await ev('getComputedStyle(document.querySelector(".ft-badge")).borderStyle'), "solid");
    await noPageErrors();
  } finally {
    await b.send("Emulation.setEmulatedMedia", { features: [] });
    await b.send("Emulation.clearDeviceMetricsOverride");
  }
});

test("WCAG scan: all four kinds in dark mode and at phone width", browserTest, async () => {
  const all = `push(m.commit(1, "hello world", { p_top1: 0.98 }));
    push(m.offer(2, ["I need water", "I need a walk"]));
    push(m.commit(3, "please call my mother", { complete: false, n_words_committed: 2, n_words_top1: 4 }));
    push(m.abstain(4, ["x"])); push(m.preview(5, ["still a guess"]))`;
  for (const [scheme, width] of [["light", null], ["dark", null], ["light", 360], ["dark", 360]]) {
    await load({ scheme, width });
    await push(all, cardCount(4), "four cards");
    await scan(`${scheme}${width ? `, ${width} px` : ""}: four kinds and a preview`);
    if (width) {
      assert.equal(await ev(`document.documentElement.scrollWidth <= window.innerWidth`), true, "no horizontal scroll");
    }
  }
  await click(choiceSel(await newest("offer"), 0));
  await b.waitFor(`ftDemo.feedback.length === 1`, "the choice");
  await scan("dark, 360 px: after a choice");
  await b.send("Emulation.clearDeviceMetricsOverride");
  await noPageErrors();
});
