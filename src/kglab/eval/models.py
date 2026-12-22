"""The pinned local models (``eval/models.json``, EVAL_DESIGN section 1) and the check before a run.

A run uses a model only if the server's ``GET /api/tags`` answer lists it under the digest pinned here. A
model that is missing or carries another digest is refused: the lab never pulls or replaces a model to make
the check pass.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.eval import EvalError

MODELS_FILE = paths.REPO / "eval" / "models.json"


class ModelPinError(EvalError):
    """A model is not pinned, not on the server, or on the server under another digest."""


@dataclass(frozen=True)
class PinnedModel:
    name: str
    digest: str
    role: str

    @property
    def ref(self) -> str:
        """The model as the cache key names it: ``name@digest`` (D-001 item 1)."""
        return f"{self.name}@{self.digest}"


@dataclass(frozen=True)
class Pins:
    models: tuple[PinnedModel, ...]
    server_version: str

    def get(self, name: str) -> PinnedModel:
        for m in self.models:
            if m.name == name:
                return m
        known = ", ".join(m.name for m in self.models)
        msg = f"{name} is not pinned in eval/models.json (pinned: {known})"
        raise ModelPinError(msg)


def load(path: Path = MODELS_FILE) -> Pins:
    data = json.loads(path.read_text(encoding="utf-8"))
    models = tuple(PinnedModel(m["name"], _bare(m["digest"]), m["role"]) for m in data["models"])
    return Pins(models=models, server_version=str(data["server"]["version"]))


def _bare(digest: str) -> str:
    """A digest without its ``sha256:`` prefix, if it has one."""
    return digest.removeprefix("sha256:")


def served_digests(tags: Mapping[str, Any]) -> dict[str, str]:
    """Each model the server lists, by name (and by its ``model`` field, when that differs), to its digest."""
    found: dict[str, str] = {}
    for entry in tags.get("models") or []:
        digest = _bare(str(entry.get("digest", "")))
        for field in ("name", "model"):
            if isinstance(entry.get(field), str):
                found[entry[field]] = digest
    return found


def check(
    tags: Mapping[str, Any], *, names: Iterable[str] | None = None, pins: Pins | None = None
) -> dict[str, str]:
    """Compare each pinned model (or only those ``names``) with the server's ``/api/tags`` answer.

    Returns name to digest. Raises :class:`ModelPinError` naming every model that is missing or whose digest
    differs; nothing is pulled or changed."""
    pins = pins or load()
    wanted = [pins.get(n) for n in names] if names is not None else list(pins.models)
    served = served_digests(tags)
    problems = []
    for m in wanted:
        if m.name not in served:
            problems.append(f"{m.name} is not on the server (pinned digest {m.digest[:12]})")
        elif served[m.name] != m.digest:
            problems.append(
                f"{m.name} has digest {served[m.name][:12]} on the server, pinned {m.digest[:12]}"
            )
    if problems:
        raise ModelPinError("; ".join(problems) + ". Refused: the lab does not pull or replace models.")
    return {m.name: m.digest for m in wanted}
