"""The error a normaliser raises for a value it cannot parse."""

from __future__ import annotations


class NormaliseError(ValueError):
    """A field of one source record could not be normalised."""

    def __init__(self, record_id: str, field: str, problem: str) -> None:
        super().__init__(f"{record_id}: {field}: {problem}")
        self.record_id = record_id
        self.field = field
        self.problem = problem
