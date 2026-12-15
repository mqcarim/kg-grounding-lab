// The find box of the ontology and merges pages: it keeps the sections that mention the words typed, and the
// contents entries that point to them. Without this script the box stays hidden and every section shows.
const box = document.getElementById("find");
if (box) {
  const input = document.getElementById("find-input");
  const count = document.getElementById("find-count");
  const sections = [...document.querySelectorAll("section.term")];
  const text = new Map(sections.map((s) => [s, s.textContent.toLowerCase()]));
  const toc = [...document.querySelectorAll(".ont-toc li")].map((li) => [li, li.querySelector('a[href^="#"]')]);
  box.hidden = false;
  input.addEventListener("input", () => {
    const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const s of sections) {
      const keep = words.every((w) => text.get(s).includes(w));
      s.hidden = !keep;
      if (keep) shown += 1;
    }
    for (const [li, a] of toc) {
      const target = a && document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)));
      li.hidden = Boolean(target && target.matches("section.term") && target.hidden);
    }
    count.textContent = words.length ? `${shown} of ${sections.length}` : "";
  });
}
