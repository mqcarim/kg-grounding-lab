"""The mutation runner's hang limit (scripts/logic_mutation.py): each mutant gets HANG_FACTOR times what its
own test targets took in the baseline, at least MIN_SECONDS, never the whole shard's time (which outran CI's
job limit and had the job cancelled)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

REPO = Path(__file__).resolve().parents[1]


def _runner() -> ModuleType:
    spec = importlib.util.spec_from_file_location("logic_mutation", REPO / "scripts" / "logic_mutation.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look their module up by name
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.modules[spec.name]
    return module


LM = _runner()

REPORT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="5">
<testcase classname="tests.test_er" name="test_a" time="40.0" />
<testcase classname="tests.test_er" name="test_b" time="20.5" />
<testcase classname="tests.test_er_apply" name="test_c" time="300.0" />
<testcase classname="tests.normalise.test_wb.TestRows" name="test_d" time="30.0" />
<testcase classname="tests.normalise.test_wb" name="test_e" time="" />
</testsuite></testsuites>
"""


def test_times_sums_each_class_name(tmp_path: Path) -> None:
    path = tmp_path / "baseline.xml"
    path.write_text(REPORT, encoding="utf-8")
    assert LM.times(path) == {
        "tests.test_er": 60.5,
        "tests.test_er_apply": 300.0,
        "tests.normalise.test_wb.TestRows": 30.0,
        "tests.normalise.test_wb": 0.0,
    }


def test_a_limit_counts_only_its_own_targets() -> None:
    seconds = {
        "tests.test_er": 60.0,
        "tests.test_er_apply": 300.0,
        "tests.normalise.test_wb.TestRows": 30.0,
        "tests.normalise.test_wb": 10.0,
    }
    factor, floor = LM.HANG_FACTOR, LM.MIN_SECONDS
    # test_er is not a prefix of test_er_apply: the slow file does not lengthen test_er's mutants
    assert LM.limit_for(("tests/test_er.py",), seconds) == max(floor, factor * 60.0)
    assert LM.limit_for(("tests/test_er.py", "tests/test_er_apply.py"), seconds) == factor * 360.0
    assert LM.limit_for(("tests/normalise",), seconds) == max(floor, factor * 40.0)  # a folder: its classes
    assert LM.limit_for(("tests/test_er_apply.py::test_c",), seconds) == factor * 300.0  # a node id: its file
    assert LM.limit_for(("tests/test_unknown.py",), seconds) == floor


def test_every_mutant_target_is_a_test_file_or_folder() -> None:
    """A target that names nothing would get only the floor, so a slow file could pass as hung."""
    targets = {t.split("::")[0] for m in LM.MUTANTS for t in m.tests}
    assert targets
    assert [t for t in sorted(targets) if not (REPO / t).exists()] == []
