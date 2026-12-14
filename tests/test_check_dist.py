"""The distribution check catches a missing ontology file and any private or secret file."""

from __future__ import annotations

import importlib.util
import io
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

from tests._paths import REPO


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_dist", REPO / "scripts" / "check_dist.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_dist = _load()
GOOD_WHEEL = [*check_dist.WHEEL_REQUIRED, "kglab/ontology/rules/label.rq"]


def _wheel(tmp: Path, names: list[str]) -> Path:
    path = tmp / "kg_grounding_lab-0.0.0-py3-none-any.whl"
    with zipfile.ZipFile(path, "w") as zf:
        for n in names:
            zf.writestr(n, "x")
    return path


def _sdist(tmp: Path, names: list[str]) -> Path:
    path = tmp / "kg_grounding_lab-0.0.0.tar.gz"
    with tarfile.open(path, "w:gz") as tf:
        for n in names:
            info = tarfile.TarInfo(f"kg_grounding_lab-0.0.0/{n}")
            info.size = 1
            tf.addfile(info, io.BytesIO(b"x"))
    return path


def test_complete_wheel_passes(tmp_path: Path) -> None:
    assert check_dist.check_wheel(_wheel(tmp_path, GOOD_WHEEL)) == []


@pytest.mark.parametrize("missing", [*check_dist.WHEEL_REQUIRED])
def test_wheel_missing_file_fails(tmp_path: Path, missing: str) -> None:
    wheel = _wheel(tmp_path, [n for n in GOOD_WHEEL if n != missing])
    assert check_dist.check_wheel(wheel) == [f"{wheel.name}: missing {missing}"]


def test_wheel_without_rules_fails(tmp_path: Path) -> None:
    wheel = _wheel(tmp_path, [n for n in GOOD_WHEEL if not n.endswith(".rq")])
    assert check_dist.check_wheel(wheel) == [f"{wheel.name}: no file matches kglab/ontology/rules/*.rq"]


@pytest.mark.parametrize(
    "private",
    [
        ".env",
        "docs/.env.local",
        "docs/_input/notes.txt",
        "data/raw/wb/projects.json",
        "data/cache/x.json",
        "data/store/oxigraph.db",
        "src/kglab/__pycache__/cli.cpython-312.pyc",
        "tests/.hypothesis/examples/x",
    ],
)
def test_private_file_in_sdist_fails(tmp_path: Path, private: str) -> None:
    good = list(check_dist.SDIST_REQUIRED)
    assert check_dist.check_sdist(_sdist(tmp_path, good)) == []
    sdist = _sdist(tmp_path, [*good, private])
    expected = [f"{sdist.name}: forbidden file {private}"]
    if private.startswith("docs/"):  # also not one of the listed documents
        expected.append(f"{sdist.name}: document not in the include list: {private}")
    assert [p.split(" (matches")[0] for p in check_dist.check_sdist(sdist)] == expected


@pytest.mark.parametrize("doc", ["docs/private-notes.md", "docs/brief.md", "docs/sub/anything.txt"])
def test_document_not_in_the_include_list_fails(tmp_path: Path, doc: str) -> None:
    sdist = _sdist(tmp_path, [*check_dist.SDIST_REQUIRED, doc])
    assert check_dist.check_sdist(sdist) == [f"{sdist.name}: document not in the include list: {doc}"]


def test_listed_documents_pass(tmp_path: Path) -> None:
    docs = sorted(check_dist.allowed_docs())
    assert "docs/ONTOLOGY.md" in docs
    assert check_dist.check_sdist(_sdist(tmp_path, [*check_dist.SDIST_REQUIRED, *docs])) == []


def test_main_requires_exactly_one_of_each(tmp_path: Path) -> None:
    assert check_dist.main([str(tmp_path)]) == 2
    _wheel(tmp_path, GOOD_WHEEL)
    _sdist(tmp_path, list(check_dist.SDIST_REQUIRED))
    assert check_dist.main([str(tmp_path)]) == 0
    _sdist(tmp_path, [*check_dist.SDIST_REQUIRED, ".env"])
    assert check_dist.main([str(tmp_path)]) == 1
