"""A run uses a model only under the digest pinned in eval/models.json."""

from __future__ import annotations

import pytest

from kglab.eval import models
from tests._eval_fake import PINS, QWEN, tags_answer


def test_the_pins_are_read_from_models_json() -> None:
    assert [m.name for m in PINS.models] == ["qwen3:8b", "qwen2.5:3b"]
    assert QWEN.ref == f"qwen3:8b@{QWEN.digest}"
    assert QWEN.digest.startswith("500a1f06")
    assert PINS.server_version == "0.40.22"


def test_matching_digests_pass() -> None:
    assert models.check(tags_answer()) == {m.name: m.digest for m in PINS.models}
    assert models.check(tags_answer(), names=["qwen3:8b"]) == {"qwen3:8b": QWEN.digest}


def test_a_sha256_prefix_on_the_server_is_the_same_digest() -> None:
    assert models.check(tags_answer({"qwen3:8b": f"sha256:{QWEN.digest}"}), names=["qwen3:8b"])


def test_a_digest_mismatch_is_refused() -> None:
    tags = tags_answer({m.name: m.digest for m in PINS.models} | {"qwen3:8b": "f" * 64})
    with pytest.raises(
        models.ModelPinError, match=r"qwen3:8b has digest ffffffffffff on the server, pinned 500a"
    ):
        models.check(tags)


def test_a_missing_model_is_refused_and_every_problem_is_named() -> None:
    with pytest.raises(models.ModelPinError) as info:
        models.check({"models": []})
    assert "qwen3:8b is not on the server" in str(info.value)
    assert "qwen2.5:3b is not on the server" in str(info.value)
    assert "does not pull" in str(info.value)


def test_only_the_named_model_is_checked() -> None:
    tags = tags_answer({"qwen3:8b": QWEN.digest})  # the continuity model is absent
    assert models.check(tags, names=["qwen3:8b"]) == {"qwen3:8b": QWEN.digest}


def test_an_unpinned_model_is_refused() -> None:
    with pytest.raises(models.ModelPinError, match=r"qwen2\.5-coder:7b is not pinned"):
        models.check(tags_answer(), names=["qwen2.5-coder:7b"])
