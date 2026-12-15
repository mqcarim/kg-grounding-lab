"""The proposed-merges page (``er/index.html``): every group of organisation names the resolver would merge.

Nothing on this page is applied to the graph. The groups are the clusters of ``kglab er`` (D-010), read
from the committed files in ``data/er/``. Their precision is unknown until the hand-labelled gold sample is
scored, and the page says so before it lists any group. For each group it shows the names as each publisher
wrote them and the evidence that joined them: a registry organisation's labels, an exact-name rule, or a
model score.

Static HTML. Its only scripts are the site's own theme and find-box files; its CSP allows nothing else.
"""

from __future__ import annotations

import html
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from kglab.ontology_page import CSP, SCRIPTS, find_box, site_nav

BASE = "https://mqcarim.github.io/kg-grounding-lab/"
PUBLISHERS = {
    "world-bank": "World Bank",
    "adb": "ADB via IATI",
    "afdb": "AfDB via IATI",
    "ebrd": "EBRD via IATI",
    "gcf": "GCF via IATI",
    "registry": "the lab's registry",
}
METHODS = {"exact-name-1": "same name", "splink-1": "model"}


class ErPageError(ValueError):
    """The entity-resolution files are missing or do not fit together."""


@dataclass
class Group:
    id: str
    members: list[dict[str, object]]
    links: list[dict[str, object]] = field(default_factory=list)

    @property
    def mentions(self) -> int:
        return sum(int(str(m["mentions"])) for m in self.members)

    @property
    def organisation(self) -> str | None:
        """The registry organisation the group reaches, if any (at most one: the resolver refuses two)."""
        orgs = sorted({str(m["organisation"]) for m in self.members if m.get("organisation")})
        return orgs[0] if orgs else None

    @property
    def title(self) -> str:
        """The name most mentions use; ties go to the shorter name, then to code-point order."""
        counts: Counter[str] = Counter()
        for m in self.members:
            counts[str(m["name"])] += int(str(m["mentions"]))
        return min(counts, key=lambda n: (-counts[n], len(n), n))


def _jsonl(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        msg = f"{path} is missing: run `uv run kglab er`"
        raise ErPageError(msg)
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def read_groups(er_dir: Path) -> tuple[list[Group], dict[str, object]]:
    """The groups of two or more records, largest first by mentions, and the run's summary."""
    summary_path = er_dir / "summary.json"
    if not summary_path.is_file():
        msg = f"{summary_path} is missing: run `uv run kglab er`"
        raise ErPageError(msg)
    summary: dict[str, object] = json.loads(summary_path.read_text(encoding="utf-8"))
    threshold = float(str(summary["cluster_threshold"]))
    records = {str(r["record_id"]): r for r in _jsonl(er_dir / "records.jsonl")}
    members: dict[str, list[dict[str, object]]] = defaultdict(list)
    where: dict[str, str] = {}
    for row in _jsonl(er_dir / "clusters.jsonl"):
        rid, cid = str(row["record_id"]), str(row["cluster"])
        if rid not in records:
            msg = f"cluster {cid} names record {rid}, which records.jsonl does not hold"
            raise ErPageError(msg)
        members[cid].append(records[rid])
        where[rid] = cid
    groups = {cid: Group(cid, ms) for cid, ms in members.items() if len(ms) > 1}
    for pair in _jsonl(er_dir / "pairs.jsonl"):
        left, right = str(pair["left"]), str(pair["right"])
        group = groups.get(where.get(left, ""))
        if group and where.get(right) == group.id and float(str(pair["match_probability"])) >= threshold:
            group.links.append(pair)
    for g in groups.values():
        g.members.sort(key=lambda m: (-int(str(m["mentions"])), str(m["name"]), str(m["source"])))
        g.links.sort(key=lambda p: (-float(str(p["match_probability"])), str(p["left"]), str(p["right"])))
    ordered = sorted(groups.values(), key=lambda g: (-g.mentions, g.title, g.id))
    return ordered, summary


def _describe(iri: str) -> str:
    return "../#describe=" + quote(iri, safe="-_.!~*'()")


def _org_link(org: str) -> str:
    """A link to the explorer's description of a registry organisation."""
    return f'<a href="{html.escape(_describe(f"{BASE}id/organisation/{org}"))}">{html.escape(org)}</a>'


def _member_row(m: dict[str, object]) -> str:
    name = html.escape(str(m["name"]))
    if m.get("source") == "registry":
        link = _org_link(str(m["organisation"]))
        cell = f'<td colspan="4" data-label="Registry">a label of {link} in the registry</td>'
        return f'<tr class="registry"><td data-label="Name as written">{name}</td>{cell}</tr>'
    raw_roles = m.get("roles")
    roles = ", ".join(str(r) for r in raw_roles) if isinstance(raw_roles, list) and raw_roles else "—"
    country = str(m.get("country") or "—")
    publisher = PUBLISHERS.get(str(m["source"]), str(m["source"]))
    return (
        f'<tr><td data-label="Name as written">{name}</td>'
        f'<td data-label="Publisher">{html.escape(publisher)}</td>'
        f'<td data-label="Role">{html.escape(roles)}</td><td data-label="Country">{html.escape(country)}</td>'
        f'<td class="num" data-label="Mentions">{int(str(m["mentions"])):,}</td></tr>'
    )


def _why(g: Group, names: dict[str, str]) -> str:
    items = []
    if sum(1 for m in g.members if m.get("source") == "registry") > 1:
        items.append("<li>The registry lists these labels as one organisation.</li>")
    for p in g.links:
        left, right = html.escape(names[str(p["left"])]), html.escape(names[str(p["right"])])
        method = str(p["method"])
        if method == "exact-name-1":
            items.append(f"<li><q>{left}</q> and <q>{right}</q>: the same name once normalised.</li>")
        else:
            prob = float(str(p["match_probability"]))
            items.append(
                f'<li><q>{left}</q> and <q>{right}</q>: the model gives <span class="num">{prob:.3f}</span>'
                f' <span class="method">({html.escape(method)})</span>.</li>'
            )
    return f'<ul class="why">{"".join(items)}</ul>'


def _section(g: Group, names: dict[str, str]) -> str:
    org = g.organisation
    reach = f" · reaches {_org_link(org)}" if org else ""
    # The find box matches a group by its names, not by the publishers and roles its table also lists.
    find = " ".join([g.title, *(str(m["name"]) for m in g.members)])
    # A record is one name as one publisher writes it, so two publishers' records can share a name. The
    # registry's own labels are counted apart: they are names the registry lists, not mentions in the data.
    n, distinct = len(g.members), len({str(m["name"]) for m in g.members})
    labels = sum(1 for m in g.members if m.get("source") == "registry")
    published = n - labels
    spelled = "1 distinct name" if distinct == 1 else f"{distinct} distinct names"
    counted = f"{published} record{'' if published == 1 else 's'}"
    if labels:
        counted += f" · {labels} registry label{'' if labels == 1 else 's'}"
    mentions = f"{g.mentions:,} mention{'' if g.mentions == 1 else 's'}"
    show = f"Show all {n} names" if labels else f"Show the {n} records"
    return (
        f'<section class="term group" id="{html.escape(g.id)}" data-find="{html.escape(find)}">\n'
        f'<h3><a class="anchor" href="#{html.escape(g.id)}">{html.escape(g.title)}</a></h3>\n'
        f'<p class="group-meta">{counted} · {spelled} · {mentions}{reach}</p>\n'
        # On a phone filter.js closes the names until the reader opens them; elsewhere the summary is hidden.
        f'<details class="group-names" open><summary>{show}</summary>\n'
        '<div class="table-scroll"><table class="group-table"><thead><tr>'
        "<th>Name as written</th><th>Publisher</th><th>Role</th>"
        '<th>Country</th><th class="num">Mentions</th></tr></thead><tbody>'
        f"{''.join(_member_row(m) for m in g.members)}</tbody></table></div>\n"
        f"<details><summary>Why these were grouped</summary>{_why(g, names)}</details>\n"
        "</details>\n</section>"
    )


def render(er_dir: Path) -> str:
    """The whole page."""
    groups, summary = read_groups(er_dir)
    names = {str(m["record_id"]): str(m["name"]) for g in groups for m in g.members}
    threshold = float(str(summary["cluster_threshold"]))
    sample = summary.get("gold_sample")
    pairs = sample.get("pairs") if isinstance(sample, dict) else None
    grouped = sum(len(g.members) for g in groups)
    toc = "".join(
        f'<li><a href="#{html.escape(g.id)}">{html.escape(g.title)}</a>'
        f' <span class="num">{len(g.members)}</span></li>'
        for g in groups
    )
    body = "\n".join(_section(g, names) for g in groups)
    return f"""<!doctype html>
<html lang="en" data-theme="library">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>kg-grounding-lab · proposed merges</title>
<meta name="description" content="Organisation names the entity resolver would merge. None is applied yet.">
<link rel="icon" href="../favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../style.css">
{SCRIPTS}
</head>
<body class="ontology">
<header class="masthead">
  <div class="mast-inner">
    <p class="kicker"><a href="../">kg-grounding-lab<span class="kicker-sub">
      · graph explorer</span></a>
      <span class="kicker-tail">· proposed merges</span></p>
    {site_nav("Proposed merges")}
    <h1>Which names are the same organisation?</h1>
    <p class="lede">The sources name one organisation many ways. The resolver proposes
    <strong class="num">{len(groups)}</strong> groups of names that it would merge, covering
    <strong class="num">{grouped:,}</strong> of {int(str(summary["records"])):,} records.
    A record is one name as one publisher writes it.</p>
    <p class="proposal" role="note"><strong>Proposals, not facts.</strong> None of these merges is applied to
    the graph, and the explorer shows each name as written. How often the resolver is right is not yet known:
    it is measured on {pairs if pairs is not None else "a sample of"} hand-labelled pairs first
    (<a href="https://github.com/mqcarim/kg-grounding-lab/blob/main/docs/DECISIONS.md">D-010</a>). A model
    pair joins a group at a match probability of {threshold:g} or more.</p>
  </div>
</header>
<main class="ont-layout">
<nav class="ont-toc" aria-label="Groups"><ol class="group-toc">{toc}</ol></nav>
<div class="ont-body">
{find_box("a name", "No proposed group has this name.")}
{body}
</div>
</main>
</body>
</html>
"""
