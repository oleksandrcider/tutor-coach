// tutor-coach: small progressive enhancements. Everything works without this file.
(() => {
  const form = document.getElementById("answer-form");
  if (form) {
    const rows = [...form.querySelectorAll("label.step")];
    const picked = document.getElementById("picked");
    const mark = (i) => {
      rows.forEach((r) => r.classList.toggle("is-pick", r.dataset.step === String(i)));
      if (picked) picked.innerHTML = `Step <b>${i}</b> marked.`;
    };
    form.addEventListener("change", (e) => {
      if (e.target.name === "step") mark(e.target.value);
    });
    // number keys pick a step when not typing
    document.addEventListener("keydown", (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (/^(TEXTAREA|INPUT)$/.test(document.activeElement?.tagName) && document.activeElement.type !== "radio") return;
      const input = document.getElementById(`step-${e.key}`);
      if (input) { input.checked = true; input.focus(); mark(e.key); }
    });
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type=submit]");
      if (!btn) return;
      btn.setAttribute("aria-busy", "true");
      btn.firstChild.textContent = btn.dataset.busy + " ";
      setTimeout(() => (btn.disabled = true), 0);   // after the form data is collected
    });
  }
  // presentation: a deck of fixed-size sheets. Arrow keys, space, swipe, the rail and #n in the address move it.
  const deck = document.querySelector(".deck");
  if (deck) {
    const stage = deck.querySelector(".stage");
    const slides = [...stage.querySelectorAll(".slide")];
    const secs = [];
    slides.forEach((s, i) => {
      if (!secs.length || secs.at(-1).name !== s.dataset.sec) secs.push({ name: s.dataset.sec, first: i, n: 0 });
      secs.at(-1).n += 1;
    });
    const rail = deck.querySelector(".rail-secs");
    const count = deck.querySelector(".rail-count");
    const [prev, next] = deck.querySelectorAll(".rail-btn");
    secs.forEach((sec) => {
      const li = document.createElement("li");
      const b = document.createElement("button");
      b.type = "button";
      b.append(sec.name);
      if (sec.n > 1) {
        const dots = document.createElement("i");
        dots.setAttribute("aria-hidden", "true");
        for (let k = 0; k < sec.n; k += 1) dots.append(document.createElement("u"));
        b.append(dots);
      }
      b.addEventListener("click", () => go(sec.first));
      sec.button = b;
      li.append(b);
      rail.append(li);
    });
    let at = -1;
    const fit = () => deck.style.setProperty("--k", Math.min(window.innerWidth / 1440, window.innerHeight / 900));
    function go(i, still) {
      i = Math.max(0, Math.min(slides.length - 1, i));
      if (i === at) return;
      stage.classList.toggle("is-still", !!still);
      slides.forEach((s, k) => {
        s.classList.toggle("is-on", k === i);
        s.classList.toggle("is-past", k < i);
        s.inert = k !== i;
      });
      at = i;
      secs.forEach((sec) => {
        const here = i >= sec.first && i < sec.first + sec.n;
        sec.button.toggleAttribute("aria-current", here);
        sec.button.querySelectorAll("u").forEach((u, k) => u.classList.toggle("on", here && k === i - sec.first));
      });
      count.textContent = `${i + 1} / ${slides.length}`;
      prev.disabled = i === 0;
      next.disabled = i === slides.length - 1;
      if (!still) history.replaceState(null, "", `#${i + 1}`);
    }
    const fromHash = () => (Number(location.hash.slice(1)) || 1) - 1;
    fit();
    go(fromHash(), true);
    window.addEventListener("resize", fit);
    window.addEventListener("hashchange", () => go(fromHash()));
    prev.addEventListener("click", () => go(at - 1));
    next.addEventListener("click", () => go(at + 1));
    document.addEventListener("keydown", (e) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const onControl = /^(BUTTON|A|INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
      const k = e.key;
      let to = null;
      if (k === "ArrowRight" || k === "PageDown" || (k === " " && !e.shiftKey && !onControl)) to = at + 1;
      else if (k === "ArrowLeft" || k === "PageUp" || (k === " " && e.shiftKey && !onControl)) to = at - 1;
      else if (k === "Home") to = 0;
      else if (k === "End") to = slides.length - 1;
      if (to === null) return;
      e.preventDefault();
      go(to);
    });
    // touch: a finger moving left brings the next sheet, as in any slide app
    let x0 = null, y0 = 0;
    deck.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; }, { passive: true });
    deck.addEventListener("touchend", (e) => {
      if (x0 === null) return;
      const dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0;
      x0 = null;
      if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.5) go(at + (dx < 0 ? 1 : -1));
    }, { passive: true });
    // trackpad: a horizontal two-finger swipe, one sheet per gesture
    let sum = 0, quietUntil = 0;
    window.addEventListener("wheel", (e) => {
      if (Math.abs(e.deltaX) <= Math.abs(e.deltaY)) return;
      const now = Date.now();
      if (now < quietUntil) { sum = 0; quietUntil = now + 140; return; }
      sum += e.deltaX;
      if (Math.abs(sum) > 70) { go(at + (sum > 0 ? 1 : -1)); sum = 0; quietUntil = now + 500; }
    }, { passive: true });
  }
})();
