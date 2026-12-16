"""The one draw device of D-022: order candidates by the SHA-256 of the seed, a purpose and a stable id."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable

SEED = 20261216


def digest(purpose: str, stable_id: str) -> str:
    """The SHA-256 hex digest of the UTF-8 string ``20261216|<purpose>|<stable id>``."""
    return hashlib.sha256(f"{SEED}|{purpose}|{stable_id}".encode()).hexdigest()


def ordered[T](purpose: str, items: Iterable[T], key: Callable[[T], str]) -> list[T]:
    """The items in draw order, by the digest of their stable id; the id breaks a (never seen) tie."""
    return sorted(items, key=lambda item: (digest(purpose, key(item)), key(item)))
