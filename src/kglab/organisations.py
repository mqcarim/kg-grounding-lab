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
    part_of: str | None = None  # org:subOrganizationOf (D-017): a lending window within its group
    entity_resolution: bool = True  # False: no registry records for the frozen resolver (D-017)


@dataclass(frozen=True)
class Window:
    """A World Bank lending window as its financing lines name it."""

    organisation: str
    prefixes: tuple[str, ...]
    names: frozenset[str]


@dataclass(frozen=True)
class Registry:
    organisations: tuple[Organisation, ...]
    windows: tuple[Window, ...]
    generic_names: frozenset[str]

    @property
    def own_names(self) -> frozenset[str]:
        return frozenset(n for w in self.windows for n in w.names)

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

    def window(self, name: str) -> str | None:
        """The organisation id of the Bank's own window a World Bank financing line names, if it names one."""
        for w in self.windows:
            if name in w.names or name.startswith(w.prefixes):
                return w.organisation
        return None

    def financier_kind(self, name: str) -> FinancierKind:
        """A World Bank financing line: the Bank's own window, a generic category, or a co-financier."""
        if self.window(name) is not None:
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
            part_of=o.get("part_of"),
            entity_resolution=o.get("entity_resolution", True),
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
    known = set(ids)
    for o in orgs:
        if o.part_of is not None and (o.part_of not in known or o.part_of == o.id):
            msg = f"{path.name}: {o.id} is part of {o.part_of!r}, which is not another organisation"
            raise ValueError(msg)
    fin = data["worldbank_financiers"]
    generic = frozenset(fin["generic_names"])
    windows = tuple(
        Window(org_id, tuple(w.get("prefixes", ())), frozenset(w.get("names", ())))
        for org_id, w in sorted(fin["windows"].items())
    )
    for w in windows:
        if w.organisation not in known:
            msg = f"{path.name}: window {w.organisation!r} is not an organisation"
            raise ValueError(msg)
    own = frozenset(n for w in windows for n in w.names)
    if generic & own:
        msg = f"{path.name}: names both own and generic: {sorted(generic & own)}"
        raise ValueError(msg)
    return Registry(orgs, windows, generic)
