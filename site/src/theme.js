// Runs in the head of every page, before the first paint: the theme the reader chose, or the system's. Once the
// page is parsed it wires the switch beside the pages, which names the theme in use and offers the other.
try {
  const saved = localStorage.getItem("kglab-theme");
  const light = matchMedia("(prefers-color-scheme: light)").matches;
  document.documentElement.dataset.theme = saved === "paper" || saved === "library" ? saved : light ? "paper" : "library";
} catch {}

document.addEventListener("DOMContentLoaded", () => {
  const root = document.documentElement;
  const b = document.getElementById("theme");
  if (!b) return;
  const apply = (t) => {
    root.dataset.theme = t;
    const other = t === "library" ? "paper" : "library";
    b.textContent = `Theme: ${t}`;
    b.title = `Switch to the ${other} theme`;
    b.setAttribute("aria-label", `Theme: ${t}. Switch to the ${other} theme`);
  };
  apply(root.dataset.theme === "paper" ? "paper" : "library");
  b.hidden = false;
  b.addEventListener("click", () => {
    const t = root.dataset.theme === "library" ? "paper" : "library";
    apply(t);
    try {
      localStorage.setItem("kglab-theme", t);
    } catch {}
  });
});
