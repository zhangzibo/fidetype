// node tests/js/site_layout_cdp.mjs <browser executable> <local site build directory>
import assert from "node:assert/strict";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { openBrowser } from "./cdp_browser.mjs";

const [executable, site] = process.argv.slice(2);
if (!executable || !site) throw new Error("Expected a browser and a local site directory");
const browser = await openBrowser(executable);
function luminance(rgb) {
  const [r, g, b] = rgb.map(value => {
    const s = value / 255;
    return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
try {
  await browser.send("Emulation.setEmulatedMedia", { features: [
    { name: "prefers-reduced-motion", value: "reduce" },
    { name: "prefers-color-scheme", value: "dark" },
  ] });
  for (const width of [320, 390, 1440]) {
    await browser.send("Emulation.setDeviceMetricsOverride", {
      width, height: 900, mobile: false, deviceScaleFactor: 1,
    });
    await browser.navigate(pathToFileURL(resolve(site, "index.html")).href);
    assert.ok(await browser.evaluate("document.documentElement.scrollWidth <= innerWidth"), "home overflow");
    if (width < 480) {
      for (const scene of [0, 1, 2]) {
        await browser.evaluate(`document.querySelector('[data-scene="${scene}"]').click()`);
        assert.ok(await browser.evaluate(
          "Array.from(document.querySelectorAll('.cand .t')).every(t => t.clientWidth > 0 && t.scrollWidth <= t.clientWidth)"
        ), "truncated candidate");
      }
    }
    await browser.evaluate("document.getElementById('alpha').focus()");
    await browser.send("Input.dispatchKeyEvent", { type: "rawKeyDown", key: "Tab", windowsVirtualKeyCode: 9 });
    await browser.send("Input.dispatchKeyEvent", { type: "keyUp", key: "Tab", windowsVirtualKeyCode: 9 });
    assert.ok(await browser.evaluate(`(() => {
      const button = document.activeElement;
      const style = getComputedStyle(button);
      return button.matches(".seg button:focus-visible") && style.outlineStyle !== "none" &&
        parseFloat(style.outlineWidth) > 0 && getComputedStyle(button.parentElement).overflow === "visible";
    })()`), "keyboard focus ring clipped by segment group");

    await browser.navigate(pathToFileURL(resolve(site, "how-it-works.html")).href);
    assert.ok(await browser.evaluate("document.documentElement.scrollWidth <= innerWidth"), "how page overflow");
    assert.ok(await browser.evaluate(`(() => {
      const label = document.querySelector(".split .a3");
      label.scrollIntoView({block:"center"});
      const range = document.createRange();
      range.selectNodeContents(label.firstChild);
      const box = label.getBoundingClientRect();
      return Array.from(range.getClientRects()).every(r => r.left >= box.left - 1 &&
        r.right <= box.right + 1 && r.bottom <= box.bottom + 1);
    })()`), "clipped calibration label");
  }
  for (const theme of ["light", "dark"]) {
    await browser.send("Emulation.setEmulatedMedia", { features: [
      { name: "prefers-reduced-motion", value: "reduce" },
      { name: "prefers-color-scheme", value: theme },
    ] });
    await browser.navigate(pathToFileURL(resolve(site, "index.html")).href);
    for (const [scene, action] of ["commit", "offer", "withhold"].entries()) {
      await browser.evaluate(`document.querySelector('[data-scene="${scene}"]').click()`);
      const selector = JSON.stringify(`#s-${action}.on`);
      await browser.waitFor(`document.querySelector(${selector})`, `active ${action} slot`);
      const [surface, ink] = await browser.evaluate(`(async () => {
        const slot = document.querySelector(${selector});
        const nextFrame = () => new Promise(resolve => requestAnimationFrame(resolve));
        for (let quietFrames = 0; quietFrames < 2;) {
          await nextFrame();
          const animations = slot.getAnimations({subtree:true});
          await Promise.all(animations.map(animation => animation.finished));
          quietFrames = animations.length ? 0 : quietFrames + 1;
        }
        const caption = getComputedStyle(slot.querySelector("small"));
        const ctx = document.createElement("canvas").getContext("2d");
        const pixel = () => Array.from(ctx.getImageData(0, 0, 1, 1).data);
        ctx.fillStyle = getComputedStyle(slot).backgroundColor;
        ctx.fillRect(0, 0, 1, 1);
        const surface = pixel();
        ctx.globalAlpha = Number(caption.opacity);
        ctx.fillStyle = caption.color;
        ctx.fillRect(0, 0, 1, 1);
        return [surface, pixel()];
      })()`);
      assert.equal(surface[3], 255, "expected an opaque active slot surface");
      const levels = [luminance(surface), luminance(ink)].sort((a, b) => a - b);
      const ratio = (levels[1] + 0.05) / (levels[0] + 0.05);
      assert.ok(ratio >= 4.5, `${theme} active ${action} caption contrast: ${ratio.toFixed(2)}:1`);
    }
  }
} finally {
  await browser.close();
}
