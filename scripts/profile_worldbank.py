"""Profile the cached World Bank project records: the numbers behind RESEARCH_NOTES F3, F5 and decision D-008.

Runs the normaliser over every cached record (no network) and prints a census: records that fail to normalise
(by field), the sector-share basis for all records and for the in-scope years, the theme-string repetition,
and text-quality counts. Every number the documents cite about the World Bank data comes from this script, so
anyone with the same cache gets the same numbers.

Usage: uv run python scripts/profile_worldbank.py [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from kglab import paths
from kglab.config import load_scope
from kglab.normalise import worldbank as wb
from kglab.normalise.errors import NormaliseError
from kglab.normalise.privacy import drop_named_people

_THEME_SPLIT = re.compile(r",(?=\d{6}\$)")


def cached_records(raw_dir: Path) -> Iterator[dict[str, Any]]:
    """Every cached project record, once, in id order (a project listed under two countries appears once)."""
    seen: dict[str, dict[str, Any]] = {}
    for page in sorted((raw_dir / "worldbank" / "projects").glob("*/page-*.json")):
        for pid, record in json.loads(page.read_text(encoding="utf-8")).get("projects", {}).items():
            seen.setdefault(pid, record)
    for pid in sorted(seen):
        yield seen[pid]


def census(records: list[dict[str, Any]]) -> dict[str, Any]:
    scope = load_scope()
    crosswalk = wb.build_crosswalk(records)
    errors: Counter[str] = Counter()
    basis_all: Counter[str] = Counter()
    basis_in_years: Counter[str] = Counter()
    in_scope: Counter[str] = Counter()
    uncoded_in_years: Counter[str] = Counter()
    theme_bytes = theme_distinct_bytes = 0
    theme_max_repeat = (0, "")
    replacement_chars = text_fields = 0
    people: Counter[str] = Counter()
    for record in records:
        for field in ("pdo", "borrower", "impagency"):
            value = record.get(field)
            people[field] += drop_named_people(value if isinstance(value, str) else None)[1]
        abstract = record.get("project_abstract")
        if isinstance(abstract, dict) and isinstance(abstract.get("cdata!"), str):
            people["project_abstract"] += drop_named_people(abstract["cdata!"])[1]
        try:
            project = wb.normalise_project(record, crosswalk)
        except NormaliseError as e:
            errors[e.field] += 1
            continue
        basis_all[project.sectors.basis] += 1
        in_years = (
            project.status not in scope.worldbank_excluded_statuses
            and project.approval_date is not None
            and project.approval_date.year >= scope.approved_from_year
        )
        if in_years:
            basis_in_years[project.sectors.basis] += 1
            if wb.scope_exclusion(project, scope) is None:
                in_scope[project.sectors.basis] += 1
            uncoded_in_years.update(s.name or "" for s in project.sectors.shares if s.code is None)
        themedata = record.get("themedata")
        if isinstance(themedata, str) and themedata:
            parts = Counter(_THEME_SPLIT.split(themedata))
            theme_bytes += len(themedata.encode("utf-8"))
            theme_distinct_bytes += len(",".join(parts).encode("utf-8"))
            top = max(parts.values())
            if top > theme_max_repeat[0]:
                theme_max_repeat = (top, project.id)
        for text in (
            project.title,
            project.pdo,
            project.abstract,
            project.borrower,
            project.implementing_agency,
        ):
            if text is not None:
                text_fields += 1
                replacement_chars += "�" in text
    return {
        "records": len(records),
        "normalise_errors_by_field": dict(sorted(errors.items())),
        "crosswalk_names": len(crosswalk),
        "sector_basis_all": dict(sorted(basis_all.items())),
        "sector_basis_in_scope_years": dict(sorted(basis_in_years.items())),
        "uncoded_sector_names_in_scope_years": dict(uncoded_in_years.most_common()),
        "in_scope_projects_by_sector_basis": dict(sorted(in_scope.items())),
        "in_scope_projects": sum(in_scope.values()),
        "themedata_mb": round(theme_bytes / 1e6, 1),
        "themedata_distinct_mb": round(theme_distinct_bytes / 1e6, 2),
        "themedata_max_repeat": {"times": theme_max_repeat[0], "project": theme_max_repeat[1]},
        "text_fields_with_replacement_char": f"{replacement_chars} of {text_fields}",
        "sentences_naming_people_dropped": dict(sorted(people.items())),
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print the census as JSON")
    args = parser.parse_args(argv)
    records = list(cached_records(paths.REPO / "data" / "raw"))
    if not records:
        print("no cached World Bank records: run `uv run kglab fetch --sources worldbank` first")
        return 2
    result = census(records)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for key, value in result.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
