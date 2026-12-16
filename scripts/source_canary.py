"""Source canary: has a source changed the shape of what it serves, its licence or its access rules?

One polite request per source (``PoliteClient``: honest User-Agent, robots.txt, one request a second per host,
blocks recorded and never worked around), each checked by the parser the fetcher runs before it caches:

- the World Bank Projects API: one small page for one in-scope country, with the allow-listed fields
  (``worldbank.parse_page``); no personal field may come back;
- the IATI bulk index (``iati.parse_index``), and every file the scope names still published by its publisher
  under an allowed licence (``iati.select_files``);
- one IATI code list (``codelists.parse``);
- the World Bank country list (``codelists.parse_worldbank_countries``), holding every in-scope country;
- the Documents & Reports API for one in-scope project (``kglab.fetch.documents.parse_metadata``), listing at
  least one core document.

It never writes to the raw cache or its manifest: it reads bytes, checks them and forgets them. The monthly
workflow (``.github/workflows/scheduled.yml``) runs it and opens an issue when it fails.

Usage: uv run python scripts/source_canary.py
Exit 0 when every source answers as the fetcher expects; else exit 1, with one ``FAIL`` line per failing
source.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass

from kglab import documents
from kglab.config import Scope, load_scope
from kglab.fetch import codelists, iati, worldbank
from kglab.fetch import documents as wds
from kglab.fetch.http import PoliteClient

CODE_LIST = "Sector"
PROJECT_ROWS = "10"  # a full page is 500 projects (megabytes); the shape of ten is the same


@dataclass(frozen=True)
class Probe:
    source: str
    check: Callable[[PoliteClient, Scope], str]  # returns a one-line summary; raises on any failure


def _projects(client: PoliteClient, scope: Scope) -> str:
    iso2 = scope.countries[0]
    params = {**worldbank.params_for(iso2, 0), "rows": PROJECT_ROWS}
    page = worldbank.parse_page(client.get(worldbank.API, params).body)
    projects = page.get("projects") or {}
    if int(page["total"]) <= 0 or not projects:
        msg = f"no projects listed for {iso2}"
        raise ValueError(msg)
    returned = {k for record in projects.values() if isinstance(record, dict) for k in record}
    if leaked := sorted(returned & worldbank.PERSONAL_FIELDS):
        msg = f"the API returned personal fields it was not asked for: {', '.join(leaked)}"
        raise ValueError(msg)
    if extra := sorted(returned - set(worldbank.FIELDS)):
        msg = f"the API ignored the field list (fl): it returned {', '.join(extra[:5])}"
        raise ValueError(msg)
    return f"{page['total']} projects for {iso2}"


def _iati_index(client: PoliteClient, scope: Scope) -> str:
    index = iati.parse_index(client.get(iati.INDEX_URL).body)
    files = [f for source in scope.iati for f in iati.select_files(index, source)]
    return f"{len(index)} datasets; the scope's {len(files)} files keep their publishers and licences"


def _code_list(client: PoliteClient, _scope: Scope) -> str:
    codes = codelists.parse(client.get(f"{codelists.BASE_URL}{CODE_LIST}.json").body, CODE_LIST)
    return f"{CODE_LIST}: {len(codes)} codes"


def _countries(client: PoliteClient, scope: Scope) -> str:
    body = client.get(codelists.WB_COUNTRIES_URL, params={"format": "json", "per_page": "400"}).body
    countries = codelists.parse_worldbank_countries(body)
    if missing := sorted(set(scope.countries) - countries.keys()):
        msg = f"in-scope countries missing from the list: {', '.join(missing)}"
        raise ValueError(msg)
    return f"{len(countries)} countries, all {len(scope.countries)} in scope present"


def first_indexed_project() -> str:
    """The project of the first document in the committed index (metadata only)."""
    with documents.INDEX.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                return str(json.loads(line)["project"])
    msg = f"no document in {documents.INDEX}"
    raise LookupError(msg)


def _documents(client: PoliteClient, _scope: Scope) -> str:
    project = first_indexed_project()
    docs = wds.parse_metadata(client.get(wds.API, wds.params_for(project)).body, project)
    if not docs:
        msg = f"{project}: no core document listed (the committed index has at least one)"
        raise ValueError(msg)
    return f"{project}: {len(docs)} core documents"


PROBES: tuple[Probe, ...] = (
    Probe("worldbank-projects", _projects),
    Probe("iati-index", _iati_index),
    Probe("iati-codelists", _code_list),
    Probe("worldbank-countries", _countries),
    Probe("worldbank-documents", _documents),
)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def run(client: PoliteClient, scope: Scope) -> list[str]:
    """Every probe once; the failures, one line each (and an ``ok`` line on stdout for each success)."""
    failures = []
    for probe in PROBES:
        try:
            summary = probe.check(client, scope)
        except Exception as exc:  # any failure of a source is reported, never raised: the next one still runs
            failures.append(f"FAIL {probe.source}: {type(exc).__name__}: {_one_line(str(exc))}")
        else:
            print(f"ok   {probe.source}: {summary}")
    return failures


def main(client: PoliteClient | None = None) -> int:
    own = client is None
    polite = PoliteClient() if client is None else client
    try:
        failures = run(polite, load_scope())
    finally:
        if own:
            polite.close()
    for line in failures:
        print(line, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
