"""The local leak check of DATA_SOURCES.md section 2a: no tracked file shares 12 words in a row with a
local-use document. The corpus here is synthetic text."""

from __future__ import annotations

import json
import subprocess
import unicodedata
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from kglab import cli, overlap, paths

DOC = (
    "The appraisal team found that the rural feeder roads programme would cut travel times to district "
    "markets by half within three years of completion, according to the baseline survey."
)
PASSAGE = " ".join(DOC.split()[3:17])  # 14 words of the document


def test_words_are_letters_and_digits_case_folded() -> None:
    assert overlap.words("The ROAD, km 12__x; état ___ --") == ["the", "road", "km", "12", "x", "état"]


def test_words_are_the_same_in_any_normal_form_and_through_escapes() -> None:
    composed = overlap.words("Café ﬁnal Straße")
    assert overlap.words("Cafe\u0301 final STRASSE") == composed  # NFD, a ligature, a case fold
    assert overlap.words("Caf\\u00e9 final\\nStraße") == composed  # JSON or Python escapes
    assert overlap.words("a\\tb") == ["a", "b"]


@given(st.lists(st.sampled_from(["a", "b", "c"]), max_size=30))
def test_there_is_one_sequence_per_start_with_twelve_words_after_it(ws: list[str]) -> None:
    got = list(overlap.shingles(ws))
    assert len(got) == max(0, len(ws) - overlap.N + 1)
    assert all(len(s.split()) == overlap.N for s in got)


def test_a_copied_passage_is_found_whatever_its_case_and_punctuation() -> None:
    tracked = {
        "notes.md": f"Context: {PASSAGE.upper()}!",
        "clean.md": "Nothing from the document here at all.",
    }
    [hit] = overlap.check(tracked, [("wds-1", DOC)])
    assert hit == overlap.Overlap("notes.md", 1, "wds-1", 3)


def test_a_hit_names_the_line_its_first_sequence_starts_on() -> None:
    text = "# Notes\n\nOwn words.\n" + "\n".join(PASSAGE.split()) + "\nend\n"  # one word a line
    assert overlap.check({"notes.md": text}, [("wds-1", DOC)])[0].line == 4
    rows = json.dumps({"a": "own"}) + "\n" + json.dumps({"b": PASSAGE}) + "\n"
    assert overlap.check({"rows.jsonl": rows}, [("wds-1", DOC)])[0].line == 2


@pytest.mark.parametrize(
    "hidden",
    [
        pytest.param(json.dumps({"text": PASSAGE.replace("e", "\u00e9")}), id="json-unicode-escape"),
        pytest.param(json.dumps(PASSAGE, ensure_ascii=True).replace(" ", "\\n"), id="json-newlines"),
        pytest.param(repr(PASSAGE.replace(" ", "\n")), id="python-string"),
    ],
)
def test_an_escaped_copy_is_still_a_copy(hidden: str) -> None:
    doc = DOC.replace("e", "é") if "u00e9" in hidden else DOC
    for path in ("notes.py", "data.json", "rows.jsonl"):
        assert overlap.check({path: hidden}, [("wds-1", doc)]), path


def test_a_decomposed_copy_is_still_a_copy() -> None:
    doc = DOC.replace("e", "é")
    nfd = unicodedata.normalize("NFD", " ".join(doc.split()[3:17]))
    assert overlap.check({"notes.md": nfd}, [("wds-1", doc)])


def test_eleven_words_are_not_a_leak() -> None:
    eleven = " ".join(DOC.split()[3:14])
    assert overlap.check({"notes.md": eleven}, [("wds-1", DOC)]) == []


def test_words_also_in_open_text_are_exempt() -> None:
    assert (
        overlap.check({"notes.md": PASSAGE}, [("wds-1", DOC)], exempt=[f"An open abstract: {PASSAGE}."]) == []
    )
    partly = " ".join(DOC.split()[5:17])  # 12 of the 14 words: the sequences of the passage that remain
    assert overlap.check({"notes.md": PASSAGE}, [("wds-1", DOC)], exempt=[partly])[0].count == 2


def test_json_lines_are_read_value_by_value() -> None:
    half, rest = DOC.split()[3:10], DOC.split()[10:17]
    joined = json.dumps({"a": " ".join(half), "b": " ".join(rest)})  # 14 words only across two values
    assert overlap.check({"rows.jsonl": joined}, [("wds-1", DOC)]) == []
    nested = json.dumps({"answer": {"parts": ["x", PASSAGE]}})
    assert [o.path for o in overlap.check({"rows.jsonl": nested}, [("wds-1", DOC)])] == ["rows.jsonl"]
    not_json = f"{PASSAGE}\n"
    assert overlap.check({"bad.jsonl": not_json}, [("wds-1", DOC)])[0].path == "bad.jsonl"


def test_a_json_file_is_read_value_by_value_and_urls_are_citations() -> None:
    half, rest = DOC.split()[3:10], DOC.split()[10:17]
    assert overlap.check({"a.json": json.dumps([" ".join(half), " ".join(rest)])}, [("wds-1", DOC)]) == []
    assert overlap.check({"a.json": json.dumps({"x": [PASSAGE]})}, [("wds-1", DOC)])
    assert overlap.check({"a.json": "{" + PASSAGE}, [("wds-1", DOC)])  # not JSON: read as text
    url = "https://example.org/" + "-".join(PASSAGE.split())
    assert overlap.check({"m.jsonl": json.dumps({"url": url})}, [("wds-1", DOC)]) == []
    assert overlap.check({"m.md": url}, [("wds-1", DOC)])  # in prose a URL is still read


def test_keys_are_not_words() -> None:
    row = json.dumps({"the appraisal team found that the rural": "feeder roads programme would cut travel"})
    assert overlap.check({"rows.jsonl": row}, [("wds-1", DOC)]) == []


def test_quotes_are_skipped_everywhere_and_titles_in_the_document_index_only() -> None:
    quoted = json.dumps({"answer": "own words", "quotes": [PASSAGE]})
    assert overlap.check({"answers.jsonl": quoted}, [("wds-1", DOC)]) == []
    titled = json.dumps({"id": "wds-1", "title": PASSAGE})
    assert overlap.check({"data/documents/worldbank.jsonl": titled}, [("wds-1", DOC)]) == []
    assert overlap.check({"other.jsonl": titled}, [("wds-1", DOC)])[0].path == "other.jsonl"


def test_open_strings_are_every_string_of_the_tables(tmp_path: Path) -> None:
    (tmp_path / "worldbank.jsonl").write_text(
        json.dumps({"project": {"title": "T", "pdo": PASSAGE, "n": 3}}) + "\n\n", encoding="utf-8"
    )
    (tmp_path / "notes.txt").write_text("not a table", encoding="utf-8")
    assert sorted(overlap.open_strings(tmp_path)) == sorted([PASSAGE, "T"])


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_tracked_files_are_what_git_would_commit(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_bytes(b"ignored/\n")
    (tmp_path / "ignored").mkdir()
    (tmp_path / "ignored" / "doc.txt").write_text(DOC, encoding="utf-8")
    (tmp_path / "staged.md").write_text("staged", encoding="utf-8")
    (tmp_path / "new.md").write_text("new", encoding="utf-8")
    (tmp_path / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00")
    (tmp_path / "wide.txt").write_bytes("\ufeffwide é".encode("utf-16"))
    (tmp_path / "legacy.txt").write_bytes("caf\u00e9 \u201cquoted\u201d".encode("cp1252"))
    _git(tmp_path, "add", "staged.md", ".gitignore")
    got = overlap.tracked_files(tmp_path)
    assert got.texts == {
        ".gitignore": "ignored/\n",
        "legacy.txt": "café \u201cquoted\u201d",
        "new.md": "new",
        "staged.md": "staged",
        "wide.txt": "\ufeffwide é",
    }
    assert got.binary == ["image.png"]


def test_bytes_are_text_unless_binary() -> None:
    assert overlap.as_text("é".encode("utf-16-le").join([b"\xff\xfe", b""])) == "é"
    assert overlap.as_text("é".encode("utf-16-be").join([b"\xfe\xff", b""])) == "é"
    assert overlap.as_text(b"a\x00b") is None
    assert overlap.as_text("naïve".encode()) == "naïve"


def test_a_huge_file_is_refused_not_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _git(tmp_path, "init", "-q")
    (tmp_path / "big.txt").write_text("x" * 100, encoding="utf-8")
    monkeypatch.setattr(overlap, "MAX_BYTES", 10)
    with pytest.raises(ValueError, match=r"big\.txt is over"):
        overlap.tracked_files(tmp_path)


def test_the_local_corpus_is_read_in_canonical_form(tmp_path: Path) -> None:
    (tmp_path / "wds-2.txt").write_bytes("Café\r\nend".encode())
    (tmp_path / "notes.md").write_text("not a document", encoding="utf-8")
    assert list(overlap.local_corpus(tmp_path)) == [("wds-2", "Café\nend")]


def test_the_cli_passes_without_a_corpus_and_fails_on_a_leak(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    tables = tmp_path / "tables"
    tables.mkdir()
    assert cli.main(["overlap", "--corpus", str(tmp_path / "none"), "--tables", str(tables)]) == 0
    assert "nothing to check" in capsys.readouterr().out
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "wds-1.txt").write_text(DOC, encoding="utf-8")
    tracked = overlap.Tracked({"notes.md": f"intro\n{PASSAGE}"}, ["logo.png"])
    monkeypatch.setattr(overlap, "tracked_files", lambda: tracked)
    assert cli.main(["overlap", "--corpus", str(corpus), "--tables", str(tables)]) == 1
    out = capsys.readouterr().out
    assert "notes.md:2: 3 sequence(s) of 12 words shared with document wds-1" in out
    assert "1 files checked against 1 local documents (1 binary files skipped)" in out
    assert not set(overlap.shingles(overlap.words(out))) & set(overlap.shingles(overlap.words(DOC)))
    (tables / "worldbank.jsonl").write_text(json.dumps({"abstract": PASSAGE}) + "\n", encoding="utf-8")
    assert cli.main(["overlap", "--corpus", str(corpus), "--tables", str(tables)]) == 0


def _leak_repo(tmp_path: Path, staged: str, worktree: str) -> Path:
    """A git repository whose index holds ``staged`` for notes.md, its working tree ``worktree``."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "notes.md").write_text(staged, encoding="utf-8")
    _git(root, "add", "notes.md")
    (root / "notes.md").write_text(worktree, encoding="utf-8")
    return root


def test_staged_files_are_the_staged_blobs_not_the_working_tree(tmp_path: Path) -> None:
    root = _leak_repo(tmp_path, f"intro\n{PASSAGE}\n", "clean now\n")
    (root / "untracked.md").write_text(PASSAGE, encoding="utf-8")  # not in the commit
    (root / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00")
    (root / "wide.txt").write_bytes("﻿wide é".encode("utf-16"))
    (root / "gone.md").write_text("staged, then deleted", encoding="utf-8")
    _git(root, "add", "image.png", "wide.txt", "gone.md")
    (root / "gone.md").unlink()  # still in the index, so still in the commit
    blob = (
        subprocess.run(
            ["git", "hash-object", "-w", "--stdin"],
            cwd=root,
            input=PASSAGE.encode(),
            capture_output=True,
            check=True,
        )
        .stdout.decode()
        .strip()
    )
    unmerged = "".join(f"100644 {blob} {stage}\tconflict.md\n" for stage in (1, 2, 3))
    subprocess.run(["git", "update-index", "--index-info"], cwd=root, input=unmerged.encode(), check=True)
    _git(root, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},submodule")  # a gitlink
    got = overlap.staged_files(root)
    assert got.texts == {
        "gone.md": "staged, then deleted",
        "notes.md": f"intro\n{PASSAGE}\n",
        "wide.txt": "﻿wide é",
    }
    assert got.binary == ["image.png"]
    assert overlap.check(got.texts, [("wds-1", DOC)]) == [overlap.Overlap("notes.md", 2, "wds-1", 3)]


def test_staged_files_of_an_empty_index_are_none(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    (tmp_path / "new.md").write_text(PASSAGE, encoding="utf-8")
    assert overlap.staged_files(tmp_path) == overlap.Tracked()


def test_a_huge_staged_blob_is_refused_not_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _leak_repo(tmp_path, "x" * 100, "small")
    monkeypatch.setattr(overlap, "MAX_BYTES", 10)
    with pytest.raises(ValueError, match=r"notes\.md is over"):
        overlap.staged_files(root)


@pytest.mark.parametrize(
    "case",
    [
        pytest.param((f"intro\n{PASSAGE}\n", "clean now\n", 1), id="staged-leak-clean-tree-fails"),
        pytest.param(("clean now\n", f"intro\n{PASSAGE}\n", 0), id="clean-index-leaky-tree-passes"),
    ],
)
def test_the_cli_staged_check_reads_the_index(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: tuple[str, str, int],
) -> None:
    staged, worktree, code = case
    root = _leak_repo(tmp_path, staged, worktree)
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "wds-1.txt").write_text(DOC, encoding="utf-8")
    tables = tmp_path / "tables"
    tables.mkdir()
    monkeypatch.setattr(paths, "REPO", root)
    tree = overlap.tracked_files(root)
    monkeypatch.setattr(overlap, "tracked_files", lambda: tree)
    args = ["overlap", "--corpus", str(corpus), "--tables", str(tables)]
    assert cli.main([*args, "--staged"]) == code
    out = capsys.readouterr().out
    assert "1 staged files checked against 1 local documents" in out
    assert cli.main(args) == 1 - code  # the working tree is the other way round
    assert "1 files checked" in capsys.readouterr().out
