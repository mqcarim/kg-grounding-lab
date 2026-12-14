from __future__ import annotations

import os

import pytest
import rdflib
from hypothesis import settings

from tests._paths import FIXTURE

# "ci" is deterministic (derandomised) so a red build reproduces exactly; "dev" explores new examples.
settings.register_profile("ci", derandomize=True, print_blob=True, deadline=None)
settings.register_profile("dev", deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))


@pytest.fixture
def fixture_dataset() -> rdflib.Dataset:
    """A fresh copy of the synthetic fixture for each test (tests mutate it)."""
    ds = rdflib.Dataset()
    ds.parse(FIXTURE, format="trig")
    return ds
