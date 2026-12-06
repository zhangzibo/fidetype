"use strict";

(() => {
  const byId = id => document.getElementById(id);
  const slider = byId("session-step");
  const play = byId("session-play");
  const views = [byId("sentences"), byId("sessions")];
  let days;
  let timer;
  let loading = false;

  function stop() {
    clearInterval(timer);
    timer = undefined;
    play.textContent = "Play sessions";
  }

  function plot(id, series, maximum) {
    const plot = byId(id);
    days.forEach(day => {
      const column = document.createElement("span");
      column.className = "session-column";
      series(day).forEach((fraction, index) => {
        const bar = document.createElement("i");
        if (index === 1) bar.className = "frozen";
        bar.style.height = (100 * fraction / maximum) + "%";
        column.appendChild(bar);
      });
      plot.appendChild(column);
    });
    const axis = document.createElement("div");
    axis.className = "session-axis";
    axis.setAttribute("aria-hidden", "true");
    for (const label of ["Day 8", "Day 23"]) {
      const tick = document.createElement("span");
      tick.textContent = label;
      axis.appendChild(tick);
    }
    plot.after(axis);
  }

  function showDay() {
    const index = Number(slider.value) - Number(slider.min);
    const day = days[index];
    byId("session-number").textContent = day.session;
    slider.setAttribute("aria-valuetext", "Session " + day.session);
    const pct = (n, total) => (100 * n / total).toFixed(1) + "%";
    byId("feedback-per").textContent = pct(day.feedbackEdits, day.phones);
    byId("frozen-per").textContent = pct(day.frozenEdits, day.phones);
    const among = day.commits ? day.wrong + " wrong among " + day.commits + " commits."
      : "Zero commits. Accuracy among commits is undefined.";
    byId("risk-reading").textContent = day.wrong + " / " + day.items + " items (" +
      pct(day.wrong, day.items) + "). " + among;
    const update = "Day " + day.session + " update " + (day.accepted ? "accepted. " : "refused. ");
    const compared = day.betterOnly + day.worseOnly ?
      "Of " + day.checkItems + " check items, the new decoder alone was right on " +
        day.betterOnly + " and the old decoder alone was right on " + day.worseOnly + "." :
      "Both decoders agreed on correctness for all " + day.checkItems + " check items.";
    byId("update-reading").textContent = update + compared;
    for (const plot of [byId("phones-plot"), byId("risk-plot")]) {
      Array.from(plot.children).forEach((col, i) => col.classList.toggle("selected", i === index));
    }
  }

  async function loadDays() {
    if (loading || days) return;
    loading = true;
    try {
      const response = await fetch("session-replay.json");
      if (!response.ok) throw new Error();
      days = await response.json();
      plot("phones-plot", d => [d.feedbackEdits / d.phones, d.frozenEdits / d.phones], 1);
      plot("risk-plot", d => [d.wrong / d.items], 0.06);
      showDay();
      slider.disabled = play.disabled = false;
      byId("session-status").textContent = "";
    } catch {
      byId("session-status").textContent = "Could not load session measurements. Reload the page to try again.";
    } finally {
      loading = false;
    }
  }

  slider.addEventListener("input", () => { stop(); showDay(); });
  play.addEventListener("click", () => {
    if (timer) { stop(); return; }
    if (slider.value === slider.max) slider.value = slider.min;
    showDay();
    play.textContent = "Pause";
    timer = setInterval(() => {
      slider.stepUp();
      showDay();
      if (slider.value === slider.max) stop();
    }, 1200);
  });
  function selectView() {
    const sessions = location.hash === "#sessions";
    views[0].hidden = sessions;
    views[1].hidden = !sessions;
    for (const [id, active] of [["sentence-link", !sessions], ["session-link", sessions]]) {
      if (active) byId(id).setAttribute("aria-current", "page");
      else byId(id).removeAttribute("aria-current");
    }
    if (sessions) loadDays();
    else stop();
  }
  window.addEventListener("hashchange", selectView);
  selectView();
})();
