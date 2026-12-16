"""The citation and dataset metadata name the package version, and the Croissant file pins every file to it.

`test_versions_agree` (test_ontology.py) covers the package, ontology, shapes, vocabularies and CHANGELOG.
This covers the files written for the archive and the dataset: CITATION.cff, .zenodo.json and croissant.json.
croissant.json is rewritten for each release by scripts/make_croissant.py (docs/MAINTAINING.md, section 3).
"""

from __future__ import annotations

import json
import re
import tomllib
from typing import Any

from tests._paths import REPO

GITHUB = "https://github.com/mqcarim/kg-grounding-lab"
RAW = "https://raw.githubusercontent.com/mqcarim/kg-grounding-lab/"
ASSETS = "https://github.com/mqcarim/kg-grounding-lab/releases/download/"


def _version() -> str:
    with (REPO / "pyproject.toml").open("rb") as fh:
        return str(tomllib.load(fh)["project"]["version"])


def _croissant() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((REPO / "croissant.json").read_text(encoding="utf-8"))
    return data


def test_citation_and_zenodo_name_the_version() -> None:
    version = _version()
    cff = (REPO / "CITATION.cff").read_text(encoding="utf-8")
    assert re.search(rf"^version: {re.escape(version)}$", cff, re.MULTILINE)
    zenodo = json.loads((REPO / ".zenodo.json").read_text(encoding="utf-8"))
    assert zenodo["version"] == version
    links = [r["identifier"] for r in zenodo["related_identifiers"] if r["identifier"].startswith(GITHUB)]
    pinned = [
        link
        for link in links
        if re.match(rf"{re.escape(GITHUB)}/(?:tree|blob)/v{re.escape(version)}(?:/|$)", link)
    ]
    assert links
    assert pinned == links, sorted(set(links) - set(pinned))


def test_croissant_names_the_version() -> None:
    version = _version()
    meta = _croissant()
    assert meta["version"] == version
    assert f"version = {{{version}}}" in meta["citeAs"]


def test_croissant_pins_every_file_to_the_release_tag() -> None:
    """Each file is a blob at the tag or an asset of the release: no branch, no commit and no Pages URL."""
    tag = f"v{_version()}"
    files = [d for d in _croissant()["distribution"] if d["@type"] == "cr:FileObject"]
    assert files
    wrong, missing = [], []
    for f in files:
        url = f["contentUrl"]
        assert re.fullmatch(r"[0-9a-f]{64}", f["sha256"]), f["@id"]
        if url.startswith(RAW + tag + "/"):
            if not (REPO / url.removeprefix(RAW + tag + "/")).is_file():
                missing.append(url)
        elif not url.startswith(ASSETS + tag + "/"):
            wrong.append(url)
    assert wrong == []
    assert missing == []
    assets = {f["contentUrl"].rsplit("/", 1)[1] for f in files if f["contentUrl"].startswith(ASSETS)}
    assert assets == {f"graph-{tag[1:]}.nq.gz", f"kglab-sources-{tag[1:]}.tar.gz"}
