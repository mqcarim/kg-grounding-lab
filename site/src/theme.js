// Runs in the head of every page, before the first paint: the theme the reader chose, or the system's.
try {
  const saved = localStorage.getItem("kglab-theme");
  const light = matchMedia("(prefers-color-scheme: light)").matches;
  document.documentElement.dataset.theme = saved === "paper" || saved === "library" ? saved : light ? "paper" : "library";
} catch {}
