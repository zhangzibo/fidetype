// Drive the installed typing page. Never print decoded text or browser state.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { findBrowser, openBrowser } from "../../../tests/js/cdp_browser.mjs";

const [url, mode] = process.argv.slice(2);
const guard = JSON.parse(readFileSync(0, "utf8"));
const count = guard.length;
assert.ok(count > 0);
const browser = await openBrowser(findBrowser());
try {
  await browser.navigate(url);
  await browser.waitFor(`document.querySelectorAll("#entries li.card").length === ${count}`, "decision cards", 30000);
  const cards = await browser.evaluate(`Array.from(document.querySelectorAll("#entries li.card"), el => ({
    id: Number(el.dataset.entry), kind: el.classList[1], label: el.querySelector(".badge").textContent,
    visible: el.getBoundingClientRect().height > 0,
    committed: el.querySelector(".ctext")?.textContent,
    choices: Array.from(el.querySelectorAll(".choices button"), b => b.textContent.replace(/^\\d+\\. /, ""))
  })).sort((a, b) => a.id - b.id)`);
  assert.ok(cards.every(c => c.visible));
  const committed = [];
  for (const [i, card] of cards.entries()) {
    const {action, shown} = guard[i];
    if (action === "COMMIT") {
      assert.ok(card.kind === "full" && typeof shown[0] === "string" && shown[0].length > 0);
      assert.ok(card.committed === shown[0], "card differs from guarded commit");
      committed.push(shown[0]);
    } else if (action === "OFFER") {
      assert.ok(card.kind === "offer" && card.choices.length === shown.length &&
        shown.every((s, j) => card.choices[j] === s), "card differs from guarded choices");
    } else {
      assert.ok(action === "ABSTAIN" && card.kind === "abstain" && !card.committed && !card.choices.length);
    }
  }
  if (mode === "synthetic") {
    assert.deepEqual(cards.map(c => c.kind), ["offer", "full", "abstain", "full"]);
    assert.ok(new Set(committed).size === 2, "expected two distinct generated commits");
    assert.ok(cards.find(c => c.kind === "abstain").label.includes("nothing typed"));
  }
  const composition = () => browser.evaluate('document.querySelector("#text").textContent');
  assert.ok(await composition() === (committed.join(" ") || "Nothing typed yet."),
    "composition differs from chronological guard output");
  const id = (cards.find(c => c.kind === "full") || cards[0]).id;
  await browser.evaluate(`document.querySelector('[data-focus="correct-${id}"]').click()`);
  await browser.waitFor(`!!document.getElementById("fix-${id}")`, "correction form");
  await browser.evaluate(`(() => {
    const input = document.getElementById("fix-${id}");
    input.value = "generated session correction";
    input.dispatchEvent(new Event("input", {bubbles: true}));
    input.form.requestSubmit();
  })()`);
  await browser.waitFor('document.querySelector("#text").textContent.includes("generated session correction")',
    "visible correction");
  const corrected = cards.map((c, i) => c.id === id ? "generated session correction" :
    (guard[i].action === "COMMIT" ? guard[i].shown[0] : "")).filter(Boolean);
  assert.ok(await composition() === corrected.join(" "), "correction changed a different entry");
  console.log(JSON.stringify({id, kinds: cards.map(c => c.kind)}));
} finally {
  await browser.close();
}
