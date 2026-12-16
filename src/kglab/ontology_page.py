"""The ontology as a page: what ``https://w3id.org/kg-grounding-lab/ont#Project`` opens.

The ontology's IRIs live under w3id.org, which redirects them to this page on the explorer's website
(D-017), written by ``kglab site`` into ``ont/index.html``: one section per class and property, its anchor the
term's local name, with the label, the definition, the super-classes, domain and range as the ontology states
them, and how many resources of each class the published graph holds. The Turtle file itself is published
beside it.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field

import pyoxigraph as ox

from kglab.namespaces import BASE, KGL
from kglab.namespaces import ONTOLOGY_GRAPH as _ONTOLOGY_GRAPH

ONT = str(KGL)
# Scripts only from the site's own files (the theme, and the find box), never inline or from elsewhere.
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none';"
    " form-action 'none'"
)
SCRIPTS = '<script src="../theme.js"></script>\n<script src="../filter.js" defer></script>'
PAGES = (("../", "Explorer"), ("../ont/", "Ontology"), ("../er/", "Proposed merges"))


# A link's shorter name, shown instead of the full one on the narrowest screens (style.css, .nav-short).
NAV_SHORT = {"Proposed merges": "Merges"}


def _nav_label(name: str) -> str:
    short = NAV_SHORT.get(name)
    if short is None:
        return name
    return f'<span class="nav-long">{name}</span><span class="nav-short">{short}</span>'


def site_nav(current: str) -> str:
    """The site's pages, as in the explorer's masthead, with the current one marked."""
    mark = ' aria-current="page"'
    links = "".join(
        f'<a href="{href}"{mark if name == current else ""}>{_nav_label(name)}</a>' for href, name in PAGES
    )
    code = '<a href="https://github.com/mqcarim/kg-grounding-lab">Code</a>'
    theme = (
        '<button class="theme" id="theme" type="button" hidden>Theme</button>'  # theme.js shows and runs it
    )
    return f'<div class="site-bar"><nav class="site-nav" aria-label="Pages">{links}{code}</nav>{theme}</div>'


def find_box(what: str, none: str) -> str:
    """A box that narrows the page to the sections that mention a word; filter.js shows and runs it.

    ``none`` is what the page says when nothing matches, shown in place of the sections."""
    return (
        f'<p class="find" id="find" hidden><label for="find-input">Find {what}</label>'
        '<input id="find-input" type="search" autocomplete="off" spellcheck="false">'
        '<span id="find-count" class="num" aria-live="polite"></span></p>'
        f'<p class="find-none" id="find-none" hidden>{none}</p>'
    )


ONTOLOGY_IRI = BASE + "ont"
ONTOLOGY_GRAPH = str(_ONTOLOGY_GRAPH)
OWL = "http://www.w3.org/2002/07/owl#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
KINDS = (
    ("Class", "Classes"),
    ("ObjectProperty", "Object properties"),
    ("DatatypeProperty", "Datatype properties"),
    ("AnnotationProperty", "Annotation properties"),
)
KNOWN = {
    "http://www.w3.org/ns/prov#": "prov:",
    "http://www.w3.org/2004/02/skos/core#": "skos:",
    "http://www.w3.org/2001/XMLSchema#": "xsd:",
    "http://www.w3.org/2000/01/rdf-schema#": "rdfs:",
    "http://www.w3.org/2002/07/owl#": "owl:",
    "http://www.w3.org/ns/dcat#": "dcat:",
    "http://purl.org/dc/terms/": "dct:",
    "http://www.w3.org/ns/org#": "org:",
}


@dataclass
class Term:
    iri: str
    kind: str
    label: str = ""
    comment: str = ""
    parents: list[str] = field(default_factory=list)
    domain: list[str] = field(default_factory=list)
    range: list[str] = field(default_factory=list)
    instances: int = 0

    @property
    def name(self) -> str:
        return self.iri.removeprefix(ONT)


def _rows(store: ox.Store, query: str) -> list[dict[str, str]]:
    result = store.query(query, use_default_graph_as_union=True)
    if not isinstance(result, ox.QuerySolutions):  # pragma: no cover - SELECT queries give solutions
        raise TypeError(type(result))
    names = [v.value for v in result.variables]
    return [{n: s[n].value for n in names if s[n] is not None} for s in result]


def read_terms(store: ox.Store) -> list[Term]:
    """Every class and property the ontology graph defines in ``kgl:``, sorted by kind and name."""
    terms: dict[str, Term] = {}
    for kind, _ in KINDS:
        query = (
            f"SELECT ?t WHERE {{ GRAPH <{ONTOLOGY_GRAPH}> {{ ?t a <{OWL}{kind}> }}"
            f' FILTER(STRSTARTS(STR(?t), "{ONT}")) }}'
        )
        for row in _rows(store, query):
            terms.setdefault(row["t"], Term(row["t"], kind))
    links = {"subClassOf": "parents", "subPropertyOf": "parents", "domain": "domain", "range": "range"}
    for row in _rows(store, f"SELECT ?t ?p ?o WHERE {{ GRAPH <{ONTOLOGY_GRAPH}> {{ ?t ?p ?o }} }}"):
        term = terms.get(row["t"])
        if term is None:
            continue
        p = row["p"].removeprefix(RDFS)
        if p == "label":
            term.label = row["o"]
        elif p == "comment":
            term.comment = row["o"]
        elif p in links:
            getattr(term, links[p]).append(row["o"])
    for row in _rows(store, "SELECT ?c (COUNT(DISTINCT ?x) AS ?n) WHERE { ?x a ?c } GROUP BY ?c"):
        if row["c"] in terms:
            terms[row["c"]].instances = int(row["n"])
    order = {kind: i for i, (kind, _) in enumerate(KINDS)}
    for t in terms.values():
        t.parents.sort()
        t.domain.sort()
        t.range.sort()
    return sorted(terms.values(), key=lambda t: (order[t.kind], t.name.lower()))


def _ref(iri: str) -> str:
    """A link to another term: an anchor on this page for ``kgl:`` terms, the IRI itself for others."""
    if iri.startswith(ONT):
        name = iri.removeprefix(ONT)
        return f'<a href="#{html.escape(name)}"><code>kgl:{html.escape(name)}</code></a>'
    for ns, prefix in KNOWN.items():
        if iri.startswith(ns):
            local = html.escape(iri.removeprefix(ns))
            return f'<a href="{html.escape(iri)}"><code>{prefix}{local}</code></a>'
    return f'<a href="{html.escape(iri)}"><code>{html.escape(iri)}</code></a>'


def _section(t: Term) -> str:
    facts = []
    if t.parents:
        word = "Narrower than" if t.kind == "Class" else "Sub-property of"
        facts.append(f"<dt>{word}</dt><dd>{', '.join(_ref(p) for p in t.parents)}</dd>")
    if t.domain:
        facts.append(f"<dt>Domain</dt><dd>{', '.join(_ref(d) for d in t.domain)}</dd>")
    if t.range:
        facts.append(f"<dt>Range</dt><dd>{', '.join(_ref(r) for r in t.range)}</dd>")
    if t.kind == "Class":
        facts.append(f'<dt>In the graph</dt><dd class="num">{t.instances:,}</dd>')
    name = html.escape(t.name)
    return (
        f'<section class="term" id="{name}">\n'
        f'<h3><a class="anchor" href="#{name}">kgl:{name}</a>'
        f' <span class="term-label">{html.escape(t.label)}</span></h3>\n'
        f"<p>{html.escape(t.comment)}</p>\n"
        f"<dl>{''.join(facts)}</dl>\n"
        "</section>"
    )


def render(store: ox.Store, *, quads: int) -> str:
    """The whole page: static HTML, with the site's own theme and find-box scripts and no other."""
    terms = read_terms(store)
    about = f"SELECT ?p ?o WHERE {{ GRAPH <{ONTOLOGY_GRAPH}> {{ <{ONTOLOGY_IRI}> ?p ?o }} }}"
    meta = {r["p"]: r["o"] for r in _rows(store, about)}
    title = meta.get("http://purl.org/dc/terms/title", "kg-grounding-lab ontology")
    description = meta.get("http://purl.org/dc/terms/description", "")
    version = meta.get(f"{OWL}versionInfo", "")
    toc, body = [], []
    for kind, heading in KINDS:
        members = [t for t in terms if t.kind == kind]
        if not members:
            continue
        slug = heading.lower().replace(" ", "-")
        links = " ".join(f'<a href="#{html.escape(t.name)}">{html.escape(t.name)}</a>' for t in members)
        count = f'<span class="num">{len(members)}</span>'
        toc.append(f'<li><a href="#{slug}">{heading}</a> {count}<p>{links}</p></li>')
        body.append(f'<h2 id="{slug}">{heading}</h2>\n' + "\n".join(_section(t) for t in members))
    return f"""<!doctype html>
<html lang="en" data-theme="library">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../style.css">
<link rel="alternate" type="text/turtle" href="kgl.ttl">
{SCRIPTS}
</head>
<body class="ontology">
<header class="masthead">
  <div class="mast-inner">
    <p class="kicker"><a href="../">kg-grounding-lab<span class="kicker-sub">
      · graph explorer</span></a>
      <span class="kicker-tail">· ontology</span></p>
    {site_nav("Ontology")}
    <h1>{html.escape(title)}</h1>
    <p class="lede">{html.escape(description)}</p>
    <p class="ont-meta"><code>{ONTOLOGY_IRI}</code> · version {html.escape(version)} · {len(terms)} terms ·
    <a href="kgl.ttl">Turtle</a> · the published graph holds {quads:,} quads</p>
  </div>
</header>
<main class="ont-layout">
<nav class="ont-toc" aria-label="Contents"><ol>{"".join(toc)}</ol></nav>
<div class="ont-body">
{find_box("a term", "No class or property mentions these words.")}
{chr(10).join(body)}
</div>
</main>
</body>
</html>
"""
