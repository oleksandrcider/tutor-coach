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
})();
