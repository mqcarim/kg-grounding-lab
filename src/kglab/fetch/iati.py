"""IATI activity files from the IATI Bulk Data Service.

Keyless; each file's licence is checked against the allow-list.

The service's index lists each publisher file with the licence the publisher declared and a hash. A file is
fetched only if it is named in ``config/scope.toml`` *and* its declared licence is on the source's allow-list.
The index's hash is recorded next to our own SHA-256.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from io import BytesIO
from typing import Any
from xml.etree import ElementTree as ET

from kglab.config import IATI_LICENCES, IatiSource
from kglab.fetch.cache import RawCache
from kglab.fetch.http import PoliteClient

INDEX_URL = "https://bulk-data.iatistandard.org/datasets-minimal"
INDEX_KEY = "iati/index/datasets-minimal.json"
INDEX_LICENCE = "https://creativecommons.org/licenses/by/4.0/"  # IATI Standard metadata


class LicenceNotAllowedError(RuntimeError):
    """A file's declared licence is not on the allow-list for its source."""


@dataclass(frozen=True)
class IatiFile:
    source: str
    short_name: str
    licence_id: str
    licence: str
    url: str
    index_hash: str
    cache_key: str


def parse_index(body: bytes) -> dict[str, dict[str, object]]:
    """The bulk index's datasets by short name. ValueError for anything else."""
    try:
        data: Any = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        msg = f"not the IATI bulk index: {exc}"
        raise ValueError(msg) from exc
    datasets = data.get("datasets") if isinstance(data, dict) else None
    if not isinstance(datasets, list) or not all(isinstance(d, dict) and "short_name" in d for d in datasets):
        msg = "not the IATI bulk index: no list of named datasets"
        raise ValueError(msg)
    return {str(d["short_name"]): d for d in datasets}


def check_activities(body: bytes) -> None:
    """ValueError unless ``body`` is well-formed XML whose root element is ``iati-activities`` (an error page,
    an HTML page or a truncated download is not). The whole file is read, element by element."""
    root = None
    try:
        for event, element in ET.iterparse(BytesIO(body), events=("start", "end")):
            if root is None:
                root = element
                if element.tag != "iati-activities":
                    msg = f"not an IATI activity file: the root element is <{element.tag}>"
                    raise ValueError(msg)
            elif event == "end":
                element.clear()  # keep memory flat on files of tens of megabytes
    except ET.ParseError as exc:
        msg = f"not an IATI activity file: {exc}"
        raise ValueError(msg) from exc


def load_index(client: PoliteClient | None, cache: RawCache) -> dict[str, dict[str, object]]:
    if INDEX_KEY not in cache:
        if client is None:
            msg = f"offline and not cached: {INDEX_KEY}"
            raise LookupError(msg)
        response = client.get(INDEX_URL)
        parse_index(response.body)
        cache.put(INDEX_KEY, response, source="iati-index", licence=INDEX_LICENCE)
    return parse_index(cache.get(INDEX_KEY))


def select_files(index: dict[str, dict[str, object]], source: IatiSource) -> list[IatiFile]:
    """The scope's files for one source, with licences checked. Raises if a file is missing or not open."""
    out = []
    for name in source.files:
        if name not in index:
            msg = f"{source.id}: file {name} is not in the IATI bulk index"
            raise LookupError(msg)
        entry = index[name]
        publisher = entry.get("reporting_org_short_name")
        if publisher != source.publisher:
            msg = f"{source.id}: file {name} is published by {publisher!r}, expected {source.publisher!r}"
            raise ValueError(msg)
        licence_id = str(entry.get("licence_id") or "")
        if licence_id not in source.licence_ids:
            msg = (
                f"{source.id}: file {name} declares licence {licence_id!r}, not in {list(source.licence_ids)}"
            )
            raise LicenceNotAllowedError(msg)
        good = entry["last_known_good_dataset"]
        assert isinstance(good, dict)
        out.append(
            IatiFile(
                source=source.id,
                short_name=name,
                licence_id=licence_id,
                licence=IATI_LICENCES[licence_id],
                url=str(good["cached_dataset_url_xml"]),
                index_hash=str(good.get("hash", "")),
                cache_key=f"iati/{source.id}/{name}.xml",
            )
        )
    return out


def fetch_file(client: PoliteClient | None, cache: RawCache, f: IatiFile) -> bytes:
    if f.cache_key not in cache:
        if client is None:
            msg = f"offline and not cached: {f.cache_key}"
            raise LookupError(msg)
        response = client.get(f.url)
        check_activities(response.body)
        cache.put(f.cache_key, response, source=f.source, licence=f.licence)
    return cache.get(f.cache_key)
