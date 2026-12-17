"""(f)'s audit by the owner (D-027, A2.4): the draw, the pack, the verdicts, the interval, the local read."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest

from kglab import chunks, cli
from kglab.feasibility import draw as d
from kglab.feasibility import faudit as fa
from kglab.feasibility import templates as tp
from kglab.feasibility.doccheck import DocumentCheck, Piece
from kglab.feasibility.surfaces import Surfaces
from tests.test_feasibility_doccheck import RAW, row, template


def item(t: str, project: str, currency: str = "USD") -> fa.Item:
    return fa.Item(t, (("project", project), ("currency", currency)))


def test_an_items_id_is_its_template_and_slot_values_in_the_templates_order() -> None:
    t = template("f-x")
    assert fa.item_of(t, {"currency": "EUR", "project": "wb-P1"}).id == "f-x|wb-P1|EUR"


def test_the_pool_is_the_drawn_f_instances_of_both_splits() -> None:
    pool = {"f-x": template("f-x"), "b-z": template("b-z", category="b")}
    rows: list[dict[str, Any]] = [
        {"template": "f-x", "slots": {"project": "wb-P1", "currency": "USD"}, "drawn": True, "split": "dev"},
        {"template": "f-x", "slots": {"project": "wb-P2", "currency": "USD"}, "drawn": True, "split": "test"},
        {"template": "f-x", "slots": {"project": "wb-P3", "currency": "USD"}, "drawn": False},  # reserve
        {"template": "f-x", "slots": {"project": "wb-P4", "currency": "USD"}, "failed": "document"},
        {"template": "b-z", "slots": {"project": "wb-P5", "currency": "USD"}, "drawn": True},
    ]
    assert [i.id for i in fa.drawn(rows, pool)] == ["f-x|wb-P1|USD", "f-x|wb-P2|USD"]


def test_the_draw_takes_one_item_per_template_per_turn_in_draw_order() -> None:
    items = (
        [item("f-a", f"p{i}") for i in range(5)]
        + [item("f-b", "q0")]
        + [item("f-c", f"r{i}") for i in range(3)]
    )
    found = fa.draw(items, size=6)
    order = d.ordered("f-audit-template", ["f-a", "f-b", "f-c"], key=lambda t: t)

    def queue(t: str) -> list[fa.Item]:
        return [x for x in d.ordered("f-audit", items, key=lambda i: i.id) if x.template == t]

    first = [queue(t)[0] for t in order]
    second = [queue(t)[1] for t in order if t != "f-b"]
    third = [queue(t)[2] for t in order if t != "f-b"][:1]
    assert found == first + second + third
    assert fa.draw(items) == fa.draw(list(reversed(items)))  # the input order plays no part
    assert len(fa.draw(items)) == len(items)  # under 30: every one
    assert d.digest("f-audit", "f-a|p0|USD") == d.digest("f-audit", items[0].id)  # 20261216|f-audit|<id>


def test_the_pack_is_ids_only_and_drawn_once(tmp_path: Path) -> None:
    path = tmp_path / "f-audit-pack.json"
    with pytest.raises(fa.AuditError, match="after the first counted census"):
        fa.write_pack([], path)
    items = [item("f-x", "wb-P1"), item("f-y", "wb-P2", "EUR")]
    fa.write_pack(items, path)
    assert fa.read_pack(path) == items
    assert json.loads(path.read_text(encoding="utf-8"))["items"][1] == {
        "id": "f-y|wb-P2|EUR",
        "template": "f-y",
        "slots": {"project": "wb-P2", "currency": "EUR"},
    }
    with pytest.raises(fa.AuditError, match="drawn once"):
        fa.write_pack(items, path)
    path.write_text(path.read_text(encoding="utf-8").replace('"f-y|wb-P2|EUR"', '"f-y|wb-P9|EUR"'))
    with pytest.raises(fa.AuditError, match="not its template and slot values"):
        fa.read_pack(path)
    assert fa.read_pack(tmp_path / "none.json") == []


def test_verdicts_are_one_of_three_on_items_of_the_pack_and_unsure_counts_as_stated(tmp_path: Path) -> None:
    path = tmp_path / "f-audit-verdicts.json"
    items = [item("f-x", "wb-P1"), item("f-x", "wb-P2"), item("f-x", "wb-P3")]
    assert fa.read_verdicts(items, path) == {}
    verdicts: dict[str, fa.Verdict] = {
        items[0].id: "stated",
        items[1].id: "unsure",
        items[2].id: "not stated",
    }
    fa.write_verdicts(verdicts, path)
    assert fa.read_verdicts(items, path) == verdicts
    assert fa.gold_errors(verdicts) == {items[0].id, items[1].id}
    for bad in ({"f-x|wb-P9|USD": "stated"}, {items[0].id: "maybe"}):
        path.write_text(json.dumps({"verdicts": bad}), encoding="utf-8")
        with pytest.raises(fa.AuditError, match="not a verdict on an item of the pack"):
            fa.read_verdicts(items, path)


def test_the_wilson_interval() -> None:
    low, high = fa.wilson(3, 30)
    assert (round(low, 4), round(high, 4)) == (0.0346, 0.2562)
    low, high = fa.wilson(0, 30)
    assert low == 0.0
    assert round(high, 4) == 0.1135
    assert round(fa.wilson(30, 30)[1], 12) == 1.0
    with pytest.raises(fa.AuditError):
        fa.wilson(0, 0)


@pytest.mark.parametrize(
    ("stated", "audited", "failed"),
    [(3, 30, False), (4, 30, True), (1, 10, False), (2, 15, True), (0, 1, False), (1, 1, True)],
)
def test_more_than_one_in_ten_stated_fails_the_audit(stated: int, audited: int, failed: bool) -> None:
    items = [item("f-x", f"p{i}") for i in range(30)]
    verdicts: dict[str, fa.Verdict] = {
        i.id: ("stated" if n < stated else "not stated") for n, i in enumerate(items[:audited])
    }
    found = fa.report(items, verdicts, [i.id for i in items])
    assert (found["audited"], found["stated"]) == (audited, stated)
    assert found["status"] == (fa.FAILED if failed else "audited")
    assert found["share"] == round(stated / audited, 4)


def test_the_report_before_verdicts_and_the_filled_items_not_audited() -> None:
    items = [item("f-x", "p1"), item("f-x", "p2")]
    filled = item("f-x", "p3").id
    assert fa.report(items, {}, [items[1].id, filled]) == {
        "drawn": 2,
        "audited": 0,
        "stated": 0,
        "not_audited": [filled],
        "status": fa.NOT_AUDITED,
    }


# ------------------------------------------------------------------------------------- the owner's local read


class _Printed:
    def printed(self, slot_type: str, surface: str, entity: str) -> str | None:
        return {"wb-P1": "P1", "USD": "US dollar"}.get(entity)


def test_the_question_is_the_frame_with_each_printed_surface() -> None:
    t = replace(template("f-x"), frame="When was {project} approved, in {currency}?")
    surfaces = cast(Surfaces, _Printed())
    assert (
        fa.question(t, {"project": "wb-P1", "currency": "USD"}, surfaces)
        == "When was P1 approved, in US dollar?"
    )
    with pytest.raises(fa.AuditError, match="no single printed"):
        fa.question(t, {"project": "wb-P9", "currency": "USD"}, surfaces)


def test_the_local_read_is_every_chunk_naming_the_anchor_each_document_once() -> None:
    index = [row("wds-1", RAW), row("wds-1", RAW, "P7"), row("wds-2", b"Nothing here.")]
    found = fa.local_naming(
        index, lambda x: RAW if x.id == "wds-1" else b"Nothing here.", {"r3": "P3", "r9": "P9"}
    )
    text = chunks.canonical(RAW)
    naming = [c for c in chunks.chunk(RAW) if "P3" in text[c.start : c.end]]
    assert found["r3"] == [Piece("wds-1", c.id, text[c.start : c.end]) for c in naming]
    assert found["r9"] == []
    with pytest.raises(fa.AuditError, match="not on this machine"):
        fa.local_naming(index, lambda _x: None, {"r3": "P3"})
    with pytest.raises(fa.AuditError, match="not the text the check read"):
        fa.local_naming(index, lambda _x: RAW + b" ", {"r3": "P3"})


def test_the_texts_shown_are_every_text_the_check_read() -> None:
    check = DocumentCheck(
        local=frozenset(),
        own={"wb-P1": ("Its abstract.",)},
        naming={"wb-P1": (Piece("iati-a-desc", "c0", "A record naming P1.", "iati-a"),)},
        local_hits={},
    )
    local = {"wb-P1": [Piece("wds-1", "c3", "A local chunk naming P1.")]}
    shown = fa.texts(template("f-x"), {"project": "wb-P1", "currency": "USD"}, check, local)
    assert shown == [
        ("wb-P1: its own open text", "Its abstract."),
        ("wb-P1: named in iati-a's open text, c0", "A record naming P1."),
        ("wb-P1: named in wds-1, c3", "A local chunk naming P1."),
    ]
    page = fa.show(item("f-x", "wb-P1"), "When?", shown)
    assert "Question: When?" in page
    assert all(t in page for _, t in shown)
    assert "no text" in fa.show(item("f-x", "wb-P1"), "When?", [])


def test_sitting_asks_each_unanswered_item_saves_after_each_and_stops_on_q() -> None:
    items = [item("f-x", f"p{i}") for i in range(4)]
    verdicts: dict[str, fa.Verdict] = {items[0].id: "not stated"}
    replies = iter(["maybe", "x", "S", "u", "q"])
    saved: list[dict[str, fa.Verdict]] = []
    shown: list[str] = []

    def answer(prompt: str) -> str:
        shown.append(prompt)
        return next(replies)

    left = fa.sit(items, verdicts, lambda i: i.id, answer, lambda v: saved.append(dict(v)))
    assert left == 1
    assert verdicts == {items[0].id: "not stated", items[1].id: "stated", items[2].id: "unsure"}
    assert saved == [{items[0].id: "not stated", items[1].id: "stated"}, verdicts]
    assert shown[0] == items[1].id  # the answered item is never shown again
    assert shown[1].startswith("Answer s, n, u or q")
    assert shown[2].startswith("Answer s, n, u or q")  # asked again until a verdict


def test_the_commands_refuse_before_the_counted_census_and_without_a_pack(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(tp, "counted", lambda _written: [])
    assert cli.main(["feasibility", "--f-audit-draw"]) == 2
    assert "drawn after the first counted census" in capsys.readouterr().err
    monkeypatch.setattr(fa, "read_pack", lambda: [])
    assert cli.main(["feasibility", "--f-audit"]) == 2
    assert "run `kglab feasibility --f-audit-draw` first" in capsys.readouterr().err
