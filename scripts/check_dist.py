"""Check the built distributions: the wheel is self-contained and the sdist carries nothing private.

The wheel must ship the ontology (shapes, vocabularies, rules) inside the package and the ``py.typed``
marker, so an installed ``kglab`` validates data without a source checkout. The sdist is built from an
explicit include list; this check guards that list: ``docs/`` may hold only the documents ``pyproject.toml``
names (the folder can also hold private working files that must never be redistributed), and no distribution
may hold secrets, caches or raw data.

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

SDIST_REQUIRED = ("pyproject.toml", "LICENSE", "README.md", "ontology/kgl.ttl", "src/kglab/__init__.py")

# Never in any distribution.
FORBIDDEN = (
    "*.env",
    "*.env.*",
    "*/.env",
    "*/docs/_input/*",
    "*/data/raw/*",
    "*/data/cache/*",
    "*/data/store/*",
    "*/__pycache__/*",
    "*.pyc",
    "*/.hypothesis/*",
)


def allowed_docs(pyproject: Path = REPO / "pyproject.toml") -> frozenset[str]:
    """The documents under ``docs/`` that the sdist include list names: the only ones it may contain."""
    config = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    include = config["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]
    return frozenset(i for i in include if i.startswith("docs/"))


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
