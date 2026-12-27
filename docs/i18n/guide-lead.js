/* Progressive enhancement of the home page's lead figure. */
(() => {
  "use strict";
  const figure = document.querySelector(".lead-figure");
  if (figure) {
    const replay = document.getElementById("lead-replay");
    const reading = document.getElementById("lead-reading");
    const label = reading.querySelector(".reading-label");
    const cells = [...reading.querySelectorAll(".reading-year bdi")];
    const original = [label, ...cells].map(node => node.textContent);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const tracks = [...figure.querySelectorAll(".rank-track")];
    const buttons = [...figure.querySelectorAll(".legend-key")];
    let visible = !("IntersectionObserver" in window);
    let paused = false, pinned = null, hovered = null, focused = null;

    function update() {
      const active = hovered ?? focused ?? pinned;
      figure.toggleAttribute("data-idle", !visible || document.hidden || reduced.matches);
      figure.toggleAttribute("data-paused", paused);
      figure.toggleAttribute("data-inspecting", active !== null);
      replay.hidden = reduced.matches;
      replay.textContent = paused ? replay.dataset.play : replay.dataset.pause;
      buttons.forEach((button, i) => {
        tracks[i].classList.toggle("is-inspected", i === active);
        button.classList.toggle("is-inspected", i === active);
        button.setAttribute("aria-pressed", String(i === pinned));
      });
      const data = buttons[active]?.dataset;
      label.textContent = data?.label ?? original[0];
      cells[0].textContent = data?.first ?? original[1];
      cells[1].textContent = data?.last ?? original[2];
    }

    for (const [i, button] of buttons.entries()) {
      for (const node of [button, tracks[i].querySelector(".rank-hit")]) {
        node.addEventListener("pointerenter", event => {
          if (event.pointerType !== "touch") { hovered = i; update(); }
        });
        node.addEventListener("pointerleave", () => {
          if (hovered === i) { hovered = null; update(); }
        });
        node.addEventListener("click", () => {
          pinned = pinned === i ? null : i;
          update();
        });
      }
      button.addEventListener("focus", () => {
        if (button.matches(":focus-visible")) { focused = i; update(); }
      });
      button.addEventListener("blur", () => { focused = null; update(); });
    }
    figure.addEventListener("keydown", event => {
      if (event.key === "Escape") {
        pinned = hovered = focused = null;
        update();
      }
    });
    replay.addEventListener("click", () => { paused = !paused; update(); });
    document.addEventListener("visibilitychange", update);
    reduced.addEventListener("change", update);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([entry]) => {
        visible = entry.intersectionRatio >= .2;
        update();
      }, { threshold: .2 }).observe(figure);
    }
    figure.setAttribute("data-ready", "");
    update();
  }

  for (const button of document.querySelectorAll(".guide-code button")) {
    const snippet = document.getElementById(button.getAttribute("aria-controls"));
    const copy = button.textContent;
    if (!snippet) continue;
    button.hidden = false;
    let timer;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(snippet.textContent);
        button.textContent = button.dataset.success;
        clearTimeout(timer);
        timer = setTimeout(() => { button.textContent = copy; }, 1800);
      } catch {
        const range = document.createRange();
        range.selectNodeContents(snippet);
        const selection = getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        button.textContent = "Ctrl / ⌘ + C";
      }
    });
  }
})();
