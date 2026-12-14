"""Profile the cached IATI activity files: the numbers behind RESEARCH_NOTES F6.

Runs the normaliser over every cached activity of the four IATI publishers (no network) and prints a census
per source: activities, activities that fail to normalise (by element), why activities fall outside the
study scope, what is inside it (by country and sector group), and the format quirks the normaliser handles.
Every number the documents cite about the IATI data comes from this script, so anyone with the same cache
gets the same numbers.

Usage: uv run python scripts/profile_iati.py [--json]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.config import IatiSource, Scope, load_scope
from kglab.normalise import iati
from kglab.normalise.errors import NormaliseError
from kglab.normalise.privacy import drop_named_people


def _repeated_sector_codes(element: Any) -> bool:
    codes = [
        s.get("code")
        for s in element.findall("sector")
        if (s.get("vocabulary") or "1") == "1" and s.get("percentage")
    ]
    return len(codes) != len(set(codes))


def _escaped_twice(element: Any) -> bool:
    return any(
        n.text is not None and iati.decode_entities(n.text) != n.text for n in element.iter("narrative")
    )


def _sentences_naming_people(element: Any) -> int:
    texts = [
        n.text
        for tag in ("title", "description", "participating-org")
        for part in element.findall(tag)
        for n in part.findall("narrative")
    ]
    return sum(drop_named_people(iati.clean_text(t))[1] for t in texts)


def census_source(source: IatiSource, raw_dir: Path, scope: Scope) -> dict[str, Any]:
    files = [raw_dir / "iati" / source.id / f"{name}.xml" for name in source.files]
    missing = [f.name for f in files if not f.is_file()]
    errors: Counter[str] = Counter()
    exclusions: Counter[str] = Counter()
    by_country: Counter[str] = Counter()
    by_group: Counter[str] = Counter()
    currencies: Counter[str] = Counter()
    quirks: Counter[str] = Counter()
    identifiers: Counter[str] = Counter()
    projects: set[str] = set()
    in_scope = 0
    total = 0
    countries = {c for r in scope.regions if source.id in r.sources for c in r.countries}
    for path in files:
        if not path.is_file():
            continue
        for element in iati.iter_activity_elements(path):
            total += 1
            quirks["contact-info present (never read)"] += element.find("contact-info") is not None
            quirks["text escaped twice"] += _escaped_twice(element)
            quirks["a DAC5 code repeated with shares (added)"] += _repeated_sector_codes(element)
            quirks["sentences naming people (dropped)"] += _sentences_naming_people(element)
            try:
                activity = iati.normalise_activity(element, source.id)
            except NormaliseError as e:
                errors[e.field] += 1
                continue
            identifiers[activity.identifier] += 1
            reason = iati.scope_exclusion(activity, scope)
            if reason is not None:
                exclusions[reason] += 1
                continue
            in_scope += 1
            by_country.update(c.code for c in activity.countries if c.code in countries)
            by_group.update(scope.sector_groups_for_dac5({s.code for s in activity.sectors}))
            currencies.update(t.currency for t in activity.transactions)
            quirks["in scope: several recipient countries"] += len(activity.countries) > 1
            quirks["in scope: climate marker (6 or 7) significant"] += any(
                m.code in {"6", "7"} and m.significance in {"1", "2"} for m in activity.policy_markers
            )
            quirks["in scope: document links"] += len(activity.documents)
            quirks["in scope: commitments"] += sum(t.kind == "commitment" for t in activity.transactions)
            quirks["in scope: disbursements"] += sum(t.kind == "disbursement" for t in activity.transactions)
            quirks["in scope: negative transaction values"] += sum(t.value < 0 for t in activity.transactions)
            named_funder = any(o.role == "funding" for o in activity.orgs)
            quirks["in scope: no funding organisation named"] += not named_funder
            quirks["in scope: no funding organisation, commitment providers named (D-009)"] += bool(
                not named_funder and activity.commitment_providers
            )
            if activity.parent_project:
                projects.add(activity.parent_project)
    result: dict[str, Any] = {
        "activities": total,
        "normalise_errors_by_element": dict(sorted(errors.items())),
        "identifiers_in_two_files": sum(1 for n in identifiers.values() if n > 1),
        "excluded_by_reason": dict(exclusions.most_common()),
        "in_scope_activities": in_scope,
        "in_scope_by_country": dict(sorted(by_country.items())),
        "in_scope_by_sector_group": dict(sorted(by_group.items())),
        "in_scope_transaction_currencies": dict(currencies.most_common()),
        "quirks": dict(quirks),
    }
    if projects:
        result["in_scope_projects_grouping_activities"] = len(projects)
    if missing:
        result["missing_files"] = missing
    return result


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print the census as JSON")
    args = parser.parse_args(argv)
    scope = load_scope()
    raw_dir = paths.REPO / "data" / "raw"
    if not any((raw_dir / "iati" / s.id).is_dir() for s in scope.iati):
        print("no cached IATI files: run `uv run kglab fetch --sources iati` first")
        return 2
    result = {s.id: census_source(s, raw_dir, scope) for s in scope.iati}
    result["total"] = {
        "activities": sum(r["activities"] for r in result.values()),
        "normalise_errors": sum(sum(r["normalise_errors_by_element"].values()) for r in result.values()),
        "in_scope_activities": sum(r["in_scope_activities"] for r in result.values()),
    }
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for source, census in result.items():
            print(f"[{source}]")
            for key, value in census.items():
                print(f"  {key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
