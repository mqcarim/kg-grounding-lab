"""Filesystem locations.

Two roots, resolved independently:

* the **ontology** (ontology, shapes, vocabularies, rules) ships inside the package when it is installed as a
  wheel (``kglab/ontology``, force-included at build time), and is read from the source tree otherwise;
* the **project root** holds configuration and data (``config/``, ``data/``). It is ``$KGLAB_ROOT`` if set,
  else the source checkout this module was imported from, else the current directory.
"""

from __future__ import annotations

import os
from pathlib import Path

_PACKAGE_DIR = Path(__file__).resolve().parent
_SOURCE_ROOT = _PACKAGE_DIR.parents[1]


def _project_root() -> Path:
    if env := os.environ.get("KGLAB_ROOT"):
        return Path(env).resolve()
    if (_SOURCE_ROOT / "pyproject.toml").is_file():
        return _SOURCE_ROOT
    return Path.cwd()


def _ontology_dir() -> Path:
    packaged = _PACKAGE_DIR / "ontology"
    return packaged if packaged.is_dir() else _SOURCE_ROOT / "ontology"


REPO = _project_root()
ONTOLOGY_DIR = _ontology_dir()
ONTOLOGY_FILE = ONTOLOGY_DIR / "kgl.ttl"
SHAPES_FILE = ONTOLOGY_DIR / "shapes.ttl"
VOCAB_DIR = ONTOLOGY_DIR / "vocab"
RULES_DIR = ONTOLOGY_DIR / "rules"


def vocab_files() -> list[Path]:
    """The lab's vocabulary files, in a stable order."""
    return sorted(VOCAB_DIR.glob("*.ttl"))


def model_cache() -> Path:
    """Where local models are kept: KGLAB_MODELS, else a folder in the user's cache, never in the repo."""
    if env := os.environ.get("KGLAB_MODELS"):
        return Path(env)
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "kglab" / "models"


def runs_root() -> Path:
    """Where evaluation runs are written (``kglab eval``): ``data/runs`` under the project root."""
    return REPO / "data" / "runs"
