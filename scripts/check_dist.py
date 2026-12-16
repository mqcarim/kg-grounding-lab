"""Check the built distributions: the wheel is self-contained and the sdist carries nothing private.

The wheel must ship the ontology (shapes, vocabularies, rules) inside the package and the ``py.typed``
marker, so an installed ``kglab`` validates data without a source checkout. The sdist is built from an
explicit include list; this check guards that list: the sdist must carry what the tests read (they are the
lab's evidence and must pass from the unpacked tree), ``docs/`` may hold only the documents ``pyproject.toml``
names (the folder can also hold private working files that must never be redistributed), and no distribution
may hold secrets, caches, raw data, local chunk lists, labelling workspaces or document text.

Usage: uv run python scripts/check_dist.py [DIST_DIR]    (default: dist/)
"""

from __future__ import annotations

import sys
import tarfile
import tomllib
import zipfile
from fnmatch import fnmatch
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

WHEEL_REQUIRED = (
    "kglab/__init__.py",
    "kglab/py.typed",
    "kglab/ontology/kgl.ttl",
    "kglab/ontology/shapes.ttl",
    "kglab/ontology/vocab/schemes.ttl",
    "kglab/ontology/vocab/geography.ttl",
    "kglab/ontology/vocab/mappings.ttl",
)
WHEEL_REQUIRED_GLOBS = ("kglab/ontology/rules/*.rq",)

SDIST_REQUIRED = (
    "pyproject.toml",
    "LICENSE",
    "README.md",
    "ontology/kgl.ttl",
    "src/kglab/__init__.py",
    # what the tests read, so they pass from the unpacked sdist (they are the lab's evidence)
    "tests/conftest.py",
    "uv.lock",
    "docs/ENRICHMENT_GUIDE.md",
    "docs/LABELLING_GUIDE.md",
    "data/build/build-report.json",
    "data/normalised/tables.json",
    "data/er/gold-v2/labels.jsonl",
    "data/enrich/baseline.jsonl",
    "data/documents/worldbank.jsonl",
    "data/manifests/raw.jsonl",
    "data/feasibility/v1/gold-dataset.json",
    "tools/labelling/label.html",
    "site/src/index.html",
    "site/vendor.json",
)

# Never in any distribution.
FORBIDDEN = (
    "*.env",
    "*.env.*",
    "*/.env",
    "*/docs/_input/*",
    "*/data/raw/*",
    "*/data/cache/*",
    "*/data/store/*",
    "*/data/interim/*",  # the local chunk lists
    "*/documents/text/*",  # local-use document text (DATA_SOURCES.md section 2a)
    "*/labels/*",  # labelling workspaces
    "*/.100x/*",
    "*/__pycache__/*",
    "*.pyc",
    "*/.hypothesis/*",
)


def allowed_docs(pyproject: Path = REPO / "pyproject.toml") -> frozenset[str]:
    """The documents under ``docs/`` that the sdist include list names: the only ones it may contain."""
    return frozenset(i for i in sdist_include(pyproject) if i.startswith("docs/"))


def sdist_include(pyproject: Path = REPO / "pyproject.toml") -> list[str]:
    """The sdist include list, each entry relative to the root (the list anchors them with a leading "/")."""
    config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return [i.removeprefix("/") for i in config["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]]


def _problems(names: list[str], required: tuple[str, ...], globs: tuple[str, ...], kind: str) -> list[str]:
    out = [f"{kind}: missing {r}" for r in required if r not in names]
    out += [f"{kind}: no file matches {g}" for g in globs if not any(fnmatch(n, g) for n in names)]
    for name in names:
        bad = next((p for p in FORBIDDEN if fnmatch(name, p) or fnmatch("/" + name, p)), None)
        if bad is not None:
            out.append(f"{kind}: forbidden file {name} (matches {bad})")
    return out


def check_wheel(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
    return _problems(names, WHEEL_REQUIRED, WHEEL_REQUIRED_GLOBS, path.name)


def check_sdist(path: Path) -> list[str]:
    with tarfile.open(path) as tf:
        members = [m.name for m in tf.getmembers() if m.isfile()]
    # Strip the "<name>-<version>/" top folder.
    names = [m.split("/", 1)[1] for m in members if "/" in m]
    docs = allowed_docs()
    unlisted = [
        f"{path.name}: document not in the include list: {n}" for n in names if _is_unlisted_doc(n, docs)
    ]
    return _problems(names, SDIST_REQUIRED, (), path.name) + unlisted


def _is_unlisted_doc(name: str, docs: frozenset[str]) -> bool:
    return name.startswith("docs/") and name not in docs


def main(argv: list[str]) -> int:
    dist = Path(argv[0]) if argv else REPO / "dist"
    wheels = sorted(dist.glob("*.whl"))
    sdists = sorted(dist.glob("*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        print(f"expected one wheel and one sdist in {dist}, found {len(wheels)} and {len(sdists)}")
        return 2
    problems = check_wheel(wheels[0]) + check_sdist(sdists[0])
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print(f"ok: {wheels[0].name} and {sdists[0].name}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
