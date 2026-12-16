"""The open deposit (D-016 item 7): redaction, the committed manifest, restore, chunk list and packer."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from kglab import archive, cli
from kglab import documents as kdocs
from kglab.fetch.cache import CacheCorruptError, RawCache

REPO = Path(__file__).resolve().parents[1]

IATI = (
    b'<?xml version="1.0" encoding="UTF-8"?>\r\n<iati-activities version="2.03">\r\n'
    b"  <iati-activity>\r\n    <iati-identifier>XM-1</iati-identifier>\r\n"
    b'    <contact-info type="1">\r\n      <person-name><narrative>A Person</narrative></person-name>\r\n'
    b"      <email>a.person@example.org</email>\r\n    </contact-info>\r\n"
    b"    <title><narrative>Roads</narrative></title>\r\n  </iati-activity>\r\n"
    b"  <iati-activity>\r\n    <iati-identifier>XM-2</iati-identifier>\r\n"
    b'    <contact-info type="1"/>\r\n  </iati-activity>\r\n</iati-activities>\r\n'
)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def test_iati_contact_info_is_cut_with_its_line_and_nothing_else_changes() -> None:
    out, n = archive.redact_iati(IATI)
    assert n == 2
    assert b"contact-info" not in out and b"example.org" not in out and b"A Person" not in out
    assert out == (
        b'<?xml version="1.0" encoding="UTF-8"?>\r\n<iati-activities version="2.03">\r\n'
        b"  <iati-activity>\r\n    <iati-identifier>XM-1</iati-identifier>\r\n"
        b"    <title><narrative>Roads</narrative></title>\r\n  </iati-activity>\r\n"
        b"  <iati-activity>\r\n    <iati-identifier>XM-2</iati-identifier>\r\n"
        b"  </iati-activity>\r\n</iati-activities>\r\n"
    )


def test_iati_redaction_refuses_a_cut_that_misses_an_element() -> None:
    # A contact-info inside a comment is not an element: the regex would cut it and the counts disagree.
    tricky = IATI.replace(b"<title>", b"<!-- <contact-info/> --><title>")
    with pytest.raises(archive.ArchiveError, match="contact-info"):
        archive.redact_iati(tricky)


def test_iati_redaction_refuses_input_or_output_that_does_not_parse() -> None:
    with pytest.raises(archive.ArchiveError, match="file does not parse"):
        archive.redact_iati(IATI.replace(b"</contact-info>", b"</contact-info><x>", 1))
    # The cut stops at the first closing tag, even one inside a CDATA section, and leaves broken XML.
    cdata = IATI.replace(b"<email>", b"<email><![CDATA[</contact-info>]]>", 1)
    with pytest.raises(archive.ArchiveError, match="redacted file does not parse"):
        archive.redact_iati(cdata)


def test_worldbank_page_without_names_is_kept_byte_for_byte() -> None:
    page = b'{"projects": {"P1": {"pdo": "Improve roads. Build schools."}}}'
    assert archive.redact_worldbank_page(page) == (page, 0)


def test_worldbank_page_drops_sentences_that_name_staff_everywhere() -> None:
    page = json.dumps(
        {"projects": {"P1": {"pdo": "Improve roads. Mr. Smith is the co-task leader.", "x": ["Dr. Jones"]}}}
    ).encode()
    out, n = archive.redact_worldbank_page(page)
    assert n == 2
    rec = json.loads(out)["projects"]["P1"]
    assert rec == {"pdo": "Improve roads.", "x": [None]}
    assert b"Smith" not in out and b"Jones" not in out


@pytest.mark.parametrize(
    ("key", "source", "how"),
    [
        ("iati/adb/a.xml", "adb", archive.REDACTION_IATI),
        ("iati/codelists/Sector.json", "iati-codelists", archive.REDACTION_NONE),
        ("worldbank/countries.json", "worldbank-countries", archive.REDACTION_NONE),
        ("worldbank/projects/KE/page-0000.json", "worldbank", archive.REDACTION_WB),
    ],
)
def test_redact_routes_each_file_by_source_and_key(key: str, source: str, how: str) -> None:
    data = IATI if key.endswith(".xml") else b'{"a": "Mr. Smith"}'
    assert archive.redact(key, source, data)[1] == how
    if key.startswith("worldbank/projects/"):
        assert archive.redact(key, source, b'{"a": "Roads."}') == (
            b'{"a": "Roads."}',
            archive.REDACTION_NONE,
            0,
        )


def _raw(tmp_path: Path) -> tuple[Path, Path]:
    raw = tmp_path / "raw"
    files = {
        "iati/adb/a.xml": ("adb", IATI),
        "worldbank/projects/KE/page-0000.json": (
            "worldbank",
            b'{"projects":{"P1":{"pdo":"Mr. Smith left."}}}',
        ),
        "iati/codelists/Sector.json": ("iati-codelists", b'{"data": []}'),
    }
    rows = []
    for key, (source, body) in files.items():
        p = raw.joinpath(*key.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
        rows.append(
            {
                "bytes": len(body),
                "content_type": "x",
                "key": key,
                "licence": "https://creativecommons.org/licenses/by/4.0/",
                "retrieved_at": "2026-12-14T00:00:00Z",
                "sha256": _sha(body),
                "source": source,
                "url": f"https://example.org/{key}",
            }
        )
    manifest = tmp_path / "manifests" / "raw.jsonl"
    archive.write_jsonl(sorted(rows, key=lambda r: r["key"]), manifest)
    return raw, manifest


def _docs(tmp_path: Path) -> tuple[Path, Path]:
    chunks_dir = tmp_path / "chunks"
    chunks_dir.mkdir(parents=True)
    items = [
        {
            "doc": "d" * 64,
            "end": 9,
            "id": "c1",
            "page": 1,
            "section": "SECRET HEADING",
            "start": 0,
            "text_sha256": "a" * 64,
        },
        {
            "doc": "d" * 64,
            "end": 20,
            "id": "c2",
            "page": 2,
            "section": None,
            "start": 10,
            "text_sha256": "b" * 64,
        },
    ]
    archive.write_jsonl(items, chunks_dir / "wds-1.jsonl")
    digest = _sha("\n".join(f"{c['id']} {c['start']} {c['end']} {c['text_sha256']}" for c in items).encode())
    index = tmp_path / "index.jsonl"
    row = {"id": "wds-1", "chunks": 2, "chunks_sha256": digest}
    archive.write_jsonl(
        [row | {"project": "P1"}, row | {"project": "P2"}, {"id": "wds-2", "chunks": 0}], index
    )
    return chunks_dir, index


def test_build_then_restore_roundtrips_and_the_cache_accepts_only_the_recorded_copy(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    out = tmp_path / "deposit"
    entries = archive.build(raw, manifest, out, documents=_docs(tmp_path), version="9.9.9")
    by_key = {e.key: e for e in entries}
    assert by_key["iati/adb/a.xml"].removed == 2
    assert by_key["worldbank/projects/KE/page-0000.json"].redaction == archive.REDACTION_WB
    assert by_key["iati/codelists/Sector.json"].archive_sha256 == by_key["iati/codelists/Sector.json"].sha256
    chunk_rows = archive.read_manifest(out / archive.CHUNK_LIST)
    assert len(chunk_rows) == 2  # one document, listed once though it serves two projects
    assert all("section" not in r and "doc" not in r for r in chunk_rows)
    assert b"SECRET" not in (out / archive.CHUNK_LIST).read_bytes()
    readme = (out / "README.md").read_text(encoding="utf-8")
    assert "9.9.9" in readme and "iati-contact-info-removed (2)" in readme
    sums = (out / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    assert {line.split("  ", 1)[1] for line in sums} >= {"MANIFEST.jsonl", "README.md", archive.CHUNK_LIST}

    committed = manifest.with_name("archive.jsonl")
    archive.write_jsonl(archive.read_manifest(out / "MANIFEST.jsonl"), committed)
    restored = tmp_path / "restored"
    keys = archive.restore(out, committed, restored, index=_docs(tmp_path / "again")[1])
    assert sorted(keys) == sorted(by_key)
    cache = RawCache(restored, manifest)
    assert b"contact-info" not in cache.get("iati/adb/a.xml")
    (restored / "iati" / "adb" / "a.xml").write_bytes(IATI + b" ")
    with pytest.raises(CacheCorruptError):
        cache.get("iati/adb/a.xml")


def test_without_the_archive_manifest_the_cache_refuses_the_redacted_copy(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    redacted, _ = archive.redact_iati(IATI)
    (raw / "iati" / "adb" / "a.xml").write_bytes(redacted)
    with pytest.raises(CacheCorruptError):
        RawCache(raw, manifest).get("iati/adb/a.xml")


def test_restore_refuses_a_file_the_committed_manifest_does_not_record(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    out = tmp_path / "deposit"
    archive.build(raw, manifest, out)
    committed = tmp_path / "archive.jsonl"
    archive.write_jsonl(archive.read_manifest(out / "MANIFEST.jsonl"), committed)
    (out / "raw" / "iati" / "codelists" / "Sector.json").write_bytes(b'{"data": [1]}')
    with pytest.raises(archive.ArchiveError, match=r"Sector\.json"):
        archive.restore(out, committed, tmp_path / "r")
    (out / "raw" / "iati" / "codelists" / "Sector.json").unlink()
    with pytest.raises(archive.ArchiveError, match="missing"):
        archive.restore(out, committed, tmp_path / "r")


def test_restore_refuses_a_chunk_list_that_does_not_match_the_index(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    out = tmp_path / "deposit"
    chunks_dir, index = _docs(tmp_path)
    archive.build(raw, manifest, out, documents=(chunks_dir, index))
    committed = tmp_path / "archive.jsonl"
    archive.write_jsonl(archive.read_manifest(out / "MANIFEST.jsonl"), committed)
    rows = archive.read_manifest(out / archive.CHUNK_LIST)
    rows[1]["end"] = 21
    archive.write_jsonl(rows, out / archive.CHUNK_LIST)
    with pytest.raises(archive.ArchiveError, match="wds-1"):
        archive.restore(out, committed, tmp_path / "r", index=index)


def test_build_refuses_a_chunk_list_that_does_not_match_the_index(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    chunks_dir, index = _docs(tmp_path)
    rows = archive.read_manifest(index)
    rows[0]["chunks_sha256"] = "0" * 64
    archive.write_jsonl(rows, index)
    with pytest.raises(archive.ArchiveError, match="wds-1"):
        archive.build(raw, manifest, tmp_path / "deposit", documents=(chunks_dir, index))


def test_build_refuses_a_cached_file_that_drifted_and_a_folder_that_is_not_empty(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    (raw / "iati" / "codelists" / "Sector.json").write_bytes(b"{}")
    with pytest.raises(archive.ArchiveError, match="raw manifest"):
        archive.build(raw, manifest, tmp_path / "d1")
    (tmp_path / "d2").mkdir()
    (tmp_path / "d2" / "x").write_text("x", encoding="utf-8")
    with pytest.raises(archive.ArchiveError, match="not empty"):
        archive.build(raw, manifest, tmp_path / "d2")


def test_pack_is_reproducible(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    out = tmp_path / "kglab-sources"
    archive.build(raw, manifest, out)
    first = archive.pack(out, tmp_path / "a.tar.gz")
    second = archive.pack(out, tmp_path / "b.tar.gz")
    assert first == second == _sha((tmp_path / "a.tar.gz").read_bytes())


def test_cli_from_archive_needs_an_unpacked_deposit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["fetch", "--from-archive", str(tmp_path)]) == 2
    assert "no raw/ folder" in capsys.readouterr().err


def test_the_committed_archive_manifest_covers_every_raw_file_with_its_recorded_bytes() -> None:
    raw = {r["key"]: r for r in archive.read_manifest(REPO / "data" / "manifests" / "raw.jsonl")}
    deposited = {r["key"]: r for r in archive.read_manifest(REPO / "data" / "manifests" / "archive.jsonl")}
    assert set(deposited) == set(raw)
    for key, row in deposited.items():
        assert row["sha256"] == raw[key]["sha256"], key
        assert row["licence"] == raw[key]["licence"], key
        changed = row["archive_sha256"] != row["sha256"]
        assert changed == (row["redaction"] != archive.REDACTION_NONE), key
        if raw[key]["source"] in archive.IATI_SOURCES and key.endswith(".xml"):
            assert row["redaction"] == archive.REDACTION_IATI and row["removed"] > 0, key


def test_build_refuses_an_index_whose_chunk_count_disagrees_with_a_matching_digest(tmp_path: Path) -> None:
    raw, manifest = _raw(tmp_path)
    chunks_dir, index = _docs(tmp_path)
    rows = archive.read_manifest(index)
    rows[0]["chunks"] = 3
    archive.write_jsonl(rows, index)
    with pytest.raises(archive.ArchiveError, match="wds-1"):
        archive.build(raw, manifest, tmp_path / "deposit", documents=(chunks_dir, index))


def _patch_paths(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> tuple[Path, Path]:
    raw, manifest = _raw(tmp_path)
    chunks_dir, index = _docs(tmp_path)
    monkeypatch.setattr(cli, "RAW_DIR", raw)
    monkeypatch.setattr(cli, "RAW_MANIFEST", manifest)
    monkeypatch.setattr(kdocs, "CHUNKS_DIR", chunks_dir)
    monkeypatch.setattr(kdocs, "INDEX", index)
    monkeypatch.setattr(archive, "ARCHIVE_MANIFEST", manifest.with_name("archive.jsonl"))
    return raw, manifest


def test_cli_archive_then_from_archive_roundtrips(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw, _ = _patch_paths(monkeypatch, tmp_path)
    out, tarball = tmp_path / "kglab-sources-x", tmp_path / "kglab-sources-x.tar.gz"
    assert cli.main(["archive", "--out", str(out), "--tarball", str(tarball)]) == 0
    said = capsys.readouterr().out
    assert (
        "3 files" in said
        and "iati-contact-info-removed 2" in said
        and "worldbank-named-people-dropped 1" in said
    )
    assert f"sha256 {_sha(tarball.read_bytes())}" in said
    assert archive.read_manifest(archive.ARCHIVE_MANIFEST) == archive.read_manifest(out / "MANIFEST.jsonl")
    for p in raw.rglob("*"):
        if p.is_file():
            p.unlink()
    assert cli.main(["fetch", "--from-archive", str(out)]) == 0
    assert "3 file(s) restored" in capsys.readouterr().out
    assert b"contact-info" not in (raw / "iati" / "adb" / "a.xml").read_bytes()


def test_cli_archive_and_restore_report_failures(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    raw, _ = _patch_paths(monkeypatch, tmp_path)
    out = tmp_path / "deposit"
    assert cli.main(["archive", "--out", str(out)]) == 0
    (out / "raw" / "iati" / "adb" / "a.xml").write_bytes(b"<x/>")
    assert cli.main(["fetch", "--from-archive", str(out)]) == 1
    assert "a.xml" in capsys.readouterr().err
    (raw / "iati" / "adb" / "a.xml").write_bytes(b"<x/>")
    assert cli.main(["archive", "--out", str(tmp_path / "again")]) == 1
    assert "raw manifest" in capsys.readouterr().err
    archive.ARCHIVE_MANIFEST.unlink()
    assert cli.main(["fetch", "--from-archive", str(out)]) == 2
    assert "no deposit manifest" in capsys.readouterr().err
