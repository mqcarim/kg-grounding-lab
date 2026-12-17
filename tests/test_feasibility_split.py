"""The split of an entity (D-022, F2): records, ADB projects, documents, organisations and concepts."""

from __future__ import annotations

import dataclasses
import json
from collections import Counter

import pyoxigraph as ox
import pytest

from kglab import documents, feasibility, tables
from kglab.config import load_scope
from kglab.feasibility import countries as fc
from kglab.feasibility import split as fs
from kglab.feasibility.draw import digest
from kglab.namespaces import ID, KGL
from tests.test_build import tables as synthetic_tables

DEV = frozenset({"RW", "PK", "KZ"})


@pytest.mark.parametrize(
    ("countries", "side"),
    [({"RW"}, "dev"), ({"RW", "PK"}, "dev"), ({"RW", "KE"}, "test"), ({"KE"}, "test"), (set(), "test")],
)
def test_a_record_is_dev_only_if_every_study_country_is(countries: set[str], side: str) -> None:
    assert fs.side_of_countries(countries, DEV) == side


@pytest.mark.parametrize(
    ("sides", "side"),
    [
        (["dev", "dev"], "dev"),
        (["test"], "test"),
        (["dev", "test"], "both"),
        (["both"], "both"),
        ([], "test"),
    ],
)
def test_an_entity_that_follows_several_is_on_their_side_or_both(sides: list[fs.Side], side: str) -> None:
    assert fs.side_of_sides(sides) == side


def test_a_lone_concept_splits_by_its_digest() -> None:
    for code in ("LX", "WA", "23110", "311"):
        expected = "dev" if int(digest("concept", f"sector:{code}")[:8], 16) % 5 == 0 else "test"
        assert fs.concept_side("sector", code) == expected
    sides = Counter(fs.concept_side("theme", str(i)) for i in range(2000))
    assert 0.15 < sides["dev"] / 2000 < 0.25  # one in five, by construction


def test_the_split_of_every_kind_of_entity() -> None:
    records = {
        "wb-1": frozenset({"RW"}),
        "wb-2": frozenset({"KE"}),
        "wb-3": frozenset({"RW", "KE"}),  # names both sides: test, scoped to a test country
        "iati-a1": frozenset({"PK"}),
        "iati-a2": frozenset({"BD"}),  # the second activity of ADB project 9 is in a test country
        "iati-b1": frozenset({"KZ"}),
    }
    got = fs.split(
        DEV,
        records,
        adb_activities={"iati-a2": "9", "iati-a1": "9", "iati-b1": "10"},  # the test-country activity first
        documents={"d1": frozenset({"wb-1"}), "d2": frozenset({"wb-1", "wb-2"}), "d3": frozenset({"wb-3"})},
        organisations={
            "o1": frozenset({"wb-1", "iati-b1"}),
            "o2": frozenset({"wb-1", "wb-2"}),
            "o3": frozenset({"wb-3"}),
        },
    )
    assert got.records == {
        "iati-a1": "test",  # follows ADB project 9, which names Bangladesh
        "iati-a2": "test",
        "iati-b1": "dev",
        "wb-1": "dev",
        "wb-2": "test",
        "wb-3": "test",
    }
    assert got.adb_projects == {"9": "test", "10": "dev"}
    assert got.documents == {"d1": "dev", "d2": "both", "d3": "test"}  # d2 is unusable
    assert got.organisations == {"o1": "dev", "o2": "both", "o3": "test"}
    assert got.summary()["documents"] == {"dev": 1, "test": 1, "both": 1}


def test_the_loaders_read_the_tables_the_index_and_the_build() -> None:
    base = synthetic_tables()
    other = next(r for r in base.iati if r.activity.source != "adb")
    numbered = dataclasses.replace(other, activity=dataclasses.replace(other.activity, parent_project="77"))
    t = dataclasses.replace(base, iati=(*(r for r in base.iati if r is not other), numbered))
    adb = fs.adb_activities(t)
    assert "77" not in adb.values()  # only ADB numbers its projects this way
    assert all(k.startswith("iati-") for k in adb)
    assert set(adb.values()) == {
        r.activity.parent_project for r in t.iati if r.activity.source == "adb" and r.activity.parent_project
    }
    rec = documents.DocumentRecord(
        id="wds-1", project="P1", doc_type="", title="", date="", url="", text_url="", source_file="",
        text_key="", sha256="", bytes=0, chunks=0, chunks_sha256="",
    )  # fmt: skip
    two = dataclasses.replace(rec, project="P2")
    assert fs.document_projects([rec, two]) == {"wds-1": frozenset({"wb-P1", "wb-P2"})}
    store = ox.Store()
    p, x, m, o, x2, m2, c = (
        ox.NamedNode(f"{ID}{n}")
        for n in ("project/wb-P1", "x", "m", "organisation/org-1", "x2", "m2", "organisation/er/r-1")
    )
    store.extend(
        [
            ox.Quad(p, ox.NamedNode(str(KGL.hasParticipation)), x),
            ox.Quad(x, ox.NamedNode(str(KGL.orgMention)), m),
            ox.Quad(m, ox.NamedNode(str(KGL.resolvedTo)), o),
            ox.Quad(p, ox.NamedNode(str(KGL.hasParticipation)), x2),
            ox.Quad(x2, ox.NamedNode(str(KGL.orgMention)), m2),
            ox.Quad(m2, ox.NamedNode(str(KGL.resolvedTo)), c),
        ]
    )
    # keyed as answers and slots spell an organisation: a resolver cluster keeps its er/ path (it once lost
    # it, and then no cluster had a side)
    assert fs.organisation_records(store) == {"org-1": frozenset({"wb-P1"}), "er/r-1": frozenset({"wb-P1"})}


def test_the_split_of_the_committed_data() -> None:
    """F2's assertions on the real data: no document serves projects on both sides; dev holds 299 records."""
    t = tables.read_tables()
    dev = frozenset(
        json.loads((feasibility.FEASIBILITY_DIR / fc.OUTPUT).read_text(encoding="utf-8"))["dev_countries"]
    )
    records = fc.record_countries(t, load_scope())
    got = fs.split(dev, records, fs.adb_activities(t), fs.document_projects(documents.read_index()), {})
    assert got.summary()["records"] == {"dev": 299, "test": 1105, "both": 0}
    assert got.summary()["documents"]["both"] == 0  # K's claim, asserted as F2 asks
    assert all(
        got.records[r] == got.adb_projects[p] for r, p in fs.adb_activities(t).items()
    )  # an activity follows its project
