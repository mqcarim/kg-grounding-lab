"""One prefix table for the whole lab: data, queries, prompts and documentation agree on it."""

from __future__ import annotations

import re
import subprocess

import pytest
import rdflib

from kglab import namespaces
from kglab.namespaces import PREFIXES, sparql_prologue, turtle_prefixes
from tests._paths import FIXTURE, REPO

OLD_BASE = "https://mqcarim.github.io/kg-grounding-lab/"  # the IRIs' home before 0.5.0 (D-017)


def test_every_iri_the_lab_mints_is_under_w3id() -> None:
    """D-017: one breaking move to w3id.org; the website stays on GitHub Pages and w3id redirects to it."""
    assert namespaces.BASE == "https://w3id.org/kg-grounding-lab/"
    assert all(v.startswith(namespaces.BASE) for k, v in PREFIXES.items() if k in {"kgl", "kgv", "project"})


# Where the lab writes IRIs (not website links): none may still use the old base. The decision record, the
# reviews and the changelog's history keep it, because they record what was true then.
IRI_HOMES = ("ontology", "tests/cq", "tests/fixtures", "site/questions", "site/src", "src")


@pytest.mark.parametrize("folder", IRI_HOMES)
def test_no_iri_keeps_the_old_base(folder: str) -> None:
    found = []
    for path in sorted((REPO / folder).rglob("*")):
        if path.is_file() and path.suffix in {".ttl", ".rq", ".trig", ".js", ".py", ".nq"}:
            text = path.read_text(encoding="utf-8")
            found += [f"{path.relative_to(REPO)}: {iri}" for iri in _old_iris(text)]
    assert found == []


def _old_iris(text: str) -> list[str]:
    """Uses of the old base as an IRI: inside <...>, or followed by an IRI path the lab mints (id/, vocab/,
    ont, shapes). A bare link to the website (the explorer, its ontology or merges page) is allowed."""
    pattern = re.escape(OLD_BASE) + r"(?:id/|vocab/|ont(?:#|/\d|\b(?!/))|shapes)"
    return re.findall(r"<" + re.escape(OLD_BASE) + r"[^>]*>", text) + re.findall(pattern, text)


def test_the_old_base_check_finds_an_iri_and_spares_a_website_link() -> None:
    assert _old_iris(f"PREFIX kgl: <{OLD_BASE}ont#>") != []
    assert _old_iris(f'BASE = "{OLD_BASE}id/project/"') != []
    assert _old_iris(f'"{OLD_BASE}ont#Project"') != []
    assert _old_iris(f'SITE = "{OLD_BASE}"; href="{OLD_BASE}ont/"; "{OLD_BASE}er/"') == []


def test_git_tracks_no_old_base_iri_outside_the_record() -> None:
    """The same check over every file git tracks, less the decision record, the reviews and the changelog."""
    try:
        listed = subprocess.run(
            ["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True, timeout=60
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    skip = ("docs/DECISIONS.md", "docs/reviews/", "CHANGELOG.md", "tests/test_namespaces.py")
    found = []
    for name in listed.split("\0"):
        if not name or name.startswith(skip) or not (REPO / name).is_file():
            continue
        try:
            text = (REPO / name).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        found += [f"{name}: {iri}" for iri in _old_iris(text)]
    assert found == []


def test_turtle_and_sparql_prologues_declare_every_prefix_once() -> None:
    turtle = turtle_prefixes()
    sparql = sparql_prologue()
    assert len(turtle.splitlines()) == len(sparql.splitlines()) == len(PREFIXES)
    g = rdflib.Graph()
    g.parse(data=turtle + "project:wb-P1 kgl:hasStatus kgv:status-2 .", format="turtle")
    (s, p, o) = next(iter(g))
    assert (str(s), str(p), str(o)) == (
        PREFIXES["project"] + "wb-P1",
        PREFIXES["kgl"] + "hasStatus",
        PREFIXES["kgv"] + "status-2",
    )


def test_the_fixture_uses_the_canonical_prefixes() -> None:
    declared = dict(
        re.findall(r"^@prefix (\w+):\s+<([^>]+)>", FIXTURE.read_text(encoding="utf-8"), re.MULTILINE)
    )
    assert {k: v for k, v in declared.items() if PREFIXES.get(k) != v} == {}


def test_instance_namespaces_are_flat_and_distinct() -> None:
    instance = {k: v for k, v in PREFIXES.items() if "/id/" in v}
    assert len(set(instance.values())) == len(instance)
    assert all(v.endswith("/") for v in instance.values())
