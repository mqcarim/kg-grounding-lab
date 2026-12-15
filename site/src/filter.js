// The find box of the ontology and merges pages: it keeps the sections that mention the words typed, the contents
// entries that point to them and the headings that still have one, and says so when nothing matches. A section
// may name what it is found by (data-find: a merge group's names, not its publishers). Without this script the
// box stays hidden and every section shows.
const box = document.getElementById("find");
if (box) {
  const input = document.getElementById("find-input");
  const count = document.getElementById("find-count");
  const none = document.getElementById("find-none");
  const sections = [...document.querySelectorAll("section.term")];
  const text = new Map(sections.map((s) => [s, (s.dataset.find || s.textContent).toLowerCase()]));
  const target = (a) => document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)));
  // Each contents link to a section, and each group of them under a heading's own link.
  const links = [...document.querySelectorAll('.ont-toc a[href^="#"]')].map((a) => [a, target(a)]).filter(([, t]) => t && t.matches("section.term"));
  const groups = [...document.querySelectorAll(".ont-toc li")];
  // Each heading of the body, with the sections under it up to the next heading.
  const headings = [...document.querySelectorAll(".ont-body h2")].map((h) => {
    const under = [];
    for (let n = h.nextElementSibling; n && n.tagName !== "H2"; n = n.nextElementSibling) if (n.matches("section.term")) under.push(n);
    return [h, under];
  });
  box.hidden = false;
  input.addEventListener("input", () => {
    const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const s of sections) {
      const keep = words.every((w) => text.get(s).includes(w));
      s.hidden = !keep;
      if (keep) shown += 1;
    }
    for (const [a, t] of links) (a.parentElement.matches("li") && a.parentElement.firstElementChild === a ? a.parentElement : a).hidden = t.hidden;
    for (const li of groups) {
      const own = [...li.querySelectorAll("p a")];
      if (own.length) li.hidden = own.every((a) => a.hidden);
    }
    for (const [h, under] of headings) h.hidden = under.length > 0 && under.every((s) => s.hidden);
    count.textContent = words.length ? `${shown} of ${sections.length}` : "";
    if (none) none.hidden = !(words.length && shown === 0);
    document.body.classList.toggle("searching", words.length > 0);
  });
}

// On a phone each merge group shows its title and counts, and its names open on a tap; the group an address
// names opens by itself.
if (matchMedia("(max-width: 40rem)").matches) {
  const named = decodeURIComponent(location.hash.slice(1));
  for (const d of document.querySelectorAll("details.group-names")) d.open = d.closest("section").id === named;
}

// An address that names nothing on this page (ont/#NoSuchTerm, er/#gone) says so, instead of opening the top of
// the page without a word.
const body = document.querySelector(".ont-body");
if (body) {
  const note = document.createElement("p");
  note.className = "missing";
  note.setAttribute("role", "status");
  note.hidden = true;
  body.prepend(note);
  const check = () => {
    let id = "";
    try {
      id = decodeURIComponent(location.hash.slice(1));
    } catch {
      id = location.hash.slice(1);
    }
    const gone = id !== "" && !document.getElementById(id);
    note.hidden = !gone;
    note.textContent = gone ? `Nothing on this page is named “${id}”. The find box below searches every name.` : "";
  };
  check();
  addEventListener("hashchange", check);
}
