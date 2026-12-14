"""Canonical organisations known before entity resolution, and the World Bank financier rules.

Loaded from ``config/organisations.toml`` (decision D-009). Only exact rules resolve here; everything else is
left to probabilistic entity resolution, which is measured against a gold set.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from kglab import paths

ORGANISATIONS_FILE = paths.REPO / "config" / "organisations.toml"

FinancierKind = Literal["own", "generic", "cofinancier"]


@dataclass(frozen=True)
class Organisation:
    id: str
    label: str
    alt_labels: tuple[str, ...]
    iati_refs: tuple[str, ...]
    group: str
    reports: tuple[str, ...]  # the scope source ids this organisation publishes


@dataclass(frozen=True)
class Registry:
    organisations: tuple[Organisation, ...]
    own_prefixes: tuple[str, ...]
    own_names: frozenset[str]
    generic_names: frozenset[str]

    def by_ref(self, ref: str | None) -> Organisation | None:
        """The organisation with this exact IATI reference, if any."""
        if ref is None:
            return None
        return next((o for o in self.organisations if ref in o.iati_refs), None)

    def reporter(self, source: str) -> Organisation:
        """The organisation that publishes a scope source."""
        for o in self.organisations:
            if source in o.reports:
                return o
        msg = f"no organisation reports source {source!r}"
        raise LookupError(msg)

    def financier_kind(self, name: str) -> FinancierKind:
        """A World Bank financing line: the Bank's own window, a generic category, or a co-financier."""
        if name in self.own_names or name.startswith(self.own_prefixes):
            return "own"
        if name in self.generic_names:
            return "generic"
        return "cofinancier"


def load_registry(path: Path = ORGANISATIONS_FILE) -> Registry:
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    orgs = tuple(
        Organisation(
            id=o["id"],
            label=o["label"],
            alt_labels=tuple(o.get("alt_labels", ())),
            iati_refs=tuple(o.get("iati_refs", ())),
            group=o["group"],
            reports=tuple(o.get("reports", ())),
        )
        for o in data["organisations"]
    )
    ids = [o.id for o in orgs]
    refs = [r for o in orgs for r in o.iati_refs]
    reported = [s for o in orgs for s in o.reports]
    for kind, values in (("id", ids), ("IATI reference", refs), ("reported source", reported)):
        dupes = sorted({v for v in values if values.count(v) > 1})
        if dupes:
            msg = f"{path.name}: {kind} listed twice: {dupes}"
            raise ValueError(msg)
    fin = data["worldbank_financiers"]
    generic = frozenset(fin["generic_names"])
    own = frozenset(fin["own_names"])
    if generic & own:
        msg = f"{path.name}: names both own and generic: {sorted(generic & own)}"
        raise ValueError(msg)
    return Registry(orgs, tuple(fin["own_prefixes"]), own, generic)
