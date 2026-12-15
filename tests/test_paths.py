"""Where the ontology and the project data are found."""

from __future__ import annotations

from pathlib import Path

import pytest

from kglab import paths


def test_source_checkout_is_the_project_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KGLAB_ROOT", raising=False)
    assert paths._project_root() == Path(__file__).resolve().parents[1]


def test_kglab_root_overrides_the_project_root(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("KGLAB_ROOT", str(tmp_path))
    assert paths._project_root() == tmp_path.resolve()


def test_without_a_checkout_the_current_directory_is_the_root(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("KGLAB_ROOT", raising=False)
    monkeypatch.setattr(paths, "_SOURCE_ROOT", tmp_path / "not-a-checkout")
    monkeypatch.chdir(tmp_path)
    assert paths._project_root() == tmp_path


def test_a_packaged_ontology_wins_over_the_source_tree(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "ontology").mkdir()
    monkeypatch.setattr(paths, "_PACKAGE_DIR", tmp_path)
    assert paths._ontology_dir() == tmp_path / "ontology"


def test_the_source_tree_ontology_is_used_in_a_checkout() -> None:
    assert Path(__file__).resolve().parents[1] / "ontology" == paths.ONTOLOGY_DIR
    assert paths.ONTOLOGY_FILE.is_file()
    assert [f.name for f in paths.vocab_files()] == ["geography.ttl", "mappings.ttl", "schemes.ttl"]


def test_local_models_are_kept_outside_the_repository(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("KGLAB_MODELS", str(tmp_path / "models"))
    assert paths.model_cache() == tmp_path / "models"
    monkeypatch.delenv("KGLAB_MODELS")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    assert paths.model_cache() == tmp_path / "local" / "kglab" / "models"
    monkeypatch.delenv("LOCALAPPDATA")
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    assert paths.model_cache() == tmp_path / "home" / ".cache" / "kglab" / "models"
    assert paths.REPO not in paths.model_cache().parents
