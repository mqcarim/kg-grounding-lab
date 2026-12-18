"""(f)'s audit by the owner (D-027, A2.4): the draw, the pack, the owner's verdicts and what they decide.

(f) is absent by rule (its gold query finds nothing) and by committed patterns (the document check finds no
sentence that states the value). The owner's 30 test the second half: for each audited instance the owner
reads the whole of the text the check read and says whether it states the asked value.

- **Draw**, after the first counted census. The pool is the drawn (f) instances of both splits. Within a
  template they are ordered by the SHA-256 of ``20261216|f-audit|<template id>|<slot values>`` (the values in
  the template's slot order, joined by ``|``); templates by that of ``20261216|f-audit-template|<template
  id>``. One item is taken per template per turn until 30, or until none is left.
- **Pack.** ``f-audit-pack.json`` holds ids only, and is drawn once: a second draw is refused.
- **Verdicts.** ``f-audit-verdicts.json`` holds, per item id, "stated", "not stated" or "unsure"; no text.
  "Unsure" counts as "stated". A stated item is a gold error. The census keeps it dealt and gives it, and
  every other template's binding of the same family and slot values (R9's siblings), the item
  ``audit:stated``, which no scenario holds: it is never available, the ladder's usual fill takes its place,
  and no sibling returns it as the same question. A placed (f) instance outside the pack is "not audited".
- **Scored** only once every item has its verdict; until then the status is "audit incomplete". A pack item
  that is no longer a valid (f) instance (its template dropped by a logged change) is "stale": listed, and its
  verdict still counts, since it judged the check's reading of that text.
- **Threshold.** More than one in ten stated (more than 3 of 30) heads every (f) table "the document check
  failed its audit", and H-S2 is not assessed. Nothing is retuned and nothing is rerun.
- **Default.** No verdicts by the pack's expiry: (f) is "absent by rule and by committed patterns; not audited
  by the owner", and H-S2 is not assessed.

The local command (:func:`show`) prints, for one item, the question and every text the check read: the
anchor's open text fields, the open-text chunks of other records that name it, and the chunks of local
documents that name it. It runs on the owner's machine only; nothing it prints is committed (DATA_SOURCES.md
section 2a).
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast, get_args

from kglab import chunks, feasibility
from kglab.documents import DocumentRecord
from kglab.feasibility import draw as d
from kglab.feasibility.doccheck import DocumentCheck, Namer, Piece, anchors
from kglab.feasibility.surfaces import Surfaces
from kglab.feasibility.templates import Template

PACK = feasibility.FEASIBILITY_DIR / "f-audit-pack.json"
VERDICTS = feasibility.FEASIBILITY_DIR / "f-audit-verdicts.json"
SIZE = 30
Verdict = Literal["stated", "not stated", "unsure"]
VERDICT_KEYS: dict[str, Verdict] = {"s": "stated", "n": "not stated", "u": "unsure"}
Z95 = 1.959963984540054
FAILED = "the document check failed its audit"
NOT_AUDITED = "absent by rule and by committed patterns; not audited by the owner"
STATED_ITEM = "audit:stated"  # no pack verifies it, so no scenario holds it
SEPARATOR = "|"


class AuditError(ValueError):
    pass


@dataclass(frozen=True)
class Item:
    template: str
    slots: tuple[tuple[str, str], ...]  # in the template's slot order

    @property
    def id(self) -> str:
        return SEPARATOR.join((self.template, *(v for _, v in self.slots)))


def item_of(template: Template, slots: Mapping[str, str]) -> Item:
    """The item of one binding; a value holding the separator would make two bindings one id, so it is
    refused."""
    values = tuple((s.name, slots[s.name]) for s in template.slots)
    if bad := [v for _, v in values if SEPARATOR in v]:
        msg = f"{template.id}: a slot value holds {SEPARATOR!r}: {bad[0]!r}"
        raise AuditError(msg)
    return Item(template.id, values)


def _unique(ids: Sequence[str], what: str) -> None:
    if len(set(ids)) != len(ids):
        msg = f"{what}: an item appears twice"
        raise AuditError(msg)


def drawn(rows: Iterable[Mapping[str, Any]], pool: Mapping[str, Template]) -> list[Item]:
    """The drawn (f) instances of both splits, from ``instances.jsonl``'s rows."""
    return [
        item_of(pool[str(r["template"])], r["slots"])
        for r in rows
        if r.get("drawn") is True and str(r["template"]) in pool and pool[str(r["template"])].category == "f"
    ]


def draw(items: Iterable[Item], size: int = SIZE) -> list[Item]:
    """A2.4's draw: one item per template per turn, templates and their items in draw order."""
    by_template: dict[str, list[Item]] = {}
    for item in items:
        by_template.setdefault(item.template, []).append(item)
    queues = [
        d.ordered("f-audit", by_template[t], key=lambda i: i.id)
        for t in d.ordered("f-audit-template", by_template, key=lambda t: t)
    ]
    out: list[Item] = []
    turn = 0
    while len(out) < size and any(turn < len(q) for q in queues):
        out += [q[turn] for q in queues if turn < len(q)][: size - len(out)]
        turn += 1
    return out


def pack(items: Sequence[Item]) -> dict[str, Any]:
    return {
        "decision": "D-027, A2.4",
        "about": (
            "The owner's audit of (f): drawn (f) instances of both splits, one per template per turn by the"
            " SHA-256 of 20261216|f-audit|<template>|<slot values> within a template and of"
            " 20261216|f-audit-template|<template> across them. Ids only."
        ),
        "items": [{"id": i.id, "template": i.template, "slots": dict(i.slots)} for i in items],
    }


def write_pack(items: Sequence[Item], path: Path | None = None) -> None:
    """Write the pack once: the draw is never redone."""
    path = PACK if path is None else path
    if path.exists():
        msg = f"{path.name} exists: the (f) audit is drawn once, never redone (D-027, A2.4)"
        raise AuditError(msg)
    if not items:
        msg = "no drawn (f) instance: the audit is drawn after the first counted census (D-027, A2.4)"
        raise AuditError(msg)
    _unique([i.id for i in items], "the draw")
    temporary = path.with_name(path.name + ".tmp")  # a draw stopped mid-write leaves no half a pack
    temporary.write_bytes((json.dumps(pack(items), indent=2, ensure_ascii=False) + "\n").encode())
    temporary.replace(path)


def _json(path: Path, key: str) -> Any:
    try:
        body = path.read_bytes().decode("utf-8")  # as written: read_text would turn CRLF into LF
        found = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        msg = f"{path.name}: not JSON ({exc})"
        raise AuditError(msg) from exc
    if "\r" in body:  # the census hashes it into design.json
        msg = f"{path.name} holds a carriage return; renormalise it to LF (git add --renormalize)"
        raise AuditError(msg)
    if not isinstance(found, dict) or key not in found:
        msg = f"{path.name}: no {key!r}"
        raise AuditError(msg)
    return found[key]


def read_pack(path: Path | None = None) -> list[Item]:
    """The pack, refused if an item is malformed, appears twice, or its id is not its template and slot
    values."""
    path = PACK if path is None else path
    if not path.is_file():
        return []
    rows = _json(path, "items")
    good = isinstance(rows, list) and all(
        isinstance(r, dict)
        and isinstance(r.get("id"), str)
        and isinstance(r.get("template"), str)
        and isinstance(r.get("slots"), dict)
        and all(isinstance(v, str) for v in r["slots"].values())
        for r in rows
    )
    if not good:
        msg = f"{path.name}: each item is an id, a template and its slot values, all text"
        raise AuditError(msg)
    items = [Item(r["template"], tuple(r["slots"].items())) for r in rows]
    if [r["id"] for r in rows] != [i.id for i in items]:
        msg = f"{path.name}: an item's id is not its template and slot values"
        raise AuditError(msg)
    _unique([i.id for i in items], path.name)
    return items


def check_pack(items: Sequence[Item], pool: Mapping[str, Template]) -> list[str]:
    """The pack's items whose template is no longer an (f) template of the pool, or whose slots are not
    the template's: stale, never silently matched to another binding."""
    stale = []
    for i in items:
        t = pool.get(i.template)
        if t is None or t.category != "f" or [n for n, _ in i.slots] != [s.name for s in t.slots]:
            stale.append(i.id)
    return stale


def read_verdicts(items: Sequence[Item], path: Path | None = None) -> dict[str, Verdict]:
    """The owner's verdicts, refused if one is not of the pack or not one of the three answers."""
    path = VERDICTS if path is None else path
    if not path.is_file():
        return {}
    found = _json(path, "verdicts")
    if not isinstance(found, dict):
        msg = f"{path.name}: the verdicts are not a mapping of item id to verdict"
        raise AuditError(msg)
    ids = {i.id for i in items}
    for k, v in found.items():
        if k not in ids or v not in get_args(Verdict):
            msg = f"{path.name}: {k!r}: {v!r} is not a verdict on an item of the pack"
            raise AuditError(msg)
    return {k: cast(Verdict, v) for k, v in found.items()}


def write_verdicts(verdicts: Mapping[str, Verdict], path: Path | None = None) -> None:
    """Write through a temporary file, so a sitting stopped mid-write leaves the last saved verdicts."""
    path = VERDICTS if path is None else path
    payload = {"decision": "D-027, A2.4", "verdicts": dict(sorted(verdicts.items()))}
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes((json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode())
    temporary.replace(path)


def gold_errors(verdicts: Mapping[str, Verdict]) -> frozenset[str]:
    """The items stated, "unsure" among them: each leaves (f) for every arm."""
    return frozenset(k for k, v in verdicts.items() if v != "not stated")


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """The Wilson score interval for k of n."""
    if not 0 <= k <= n or n == 0:
        msg = f"no interval for {k} of {n}"
        raise AuditError(msg)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def report(
    items: Sequence[Item],
    verdicts: Mapping[str, Verdict],
    placed_ids: Iterable[str],
    stale: Iterable[str] = (),
) -> dict[str, Any]:
    """What the table prints beside every (f) result. A pack item that is no longer an instance is "stale":
    with no verdict it can never be answered, so it leaves the count expected (one answered before it went
    stale still counts). The audit is scored once every expected item has its verdict; until then it is
    "incomplete", unless the items stated already pass a tenth of those expected, when it has failed whatever
    the rest say. With no verdict at all it is the ruling's default. A placed (f) instance outside the pack is
    "not audited" (one the fill takes in is among them)."""
    packed = {i.id for i in items}
    audited = len(verdicts)
    stated = len(gold_errors(verdicts))
    stale_ids = sorted(set(stale) & packed)
    expected = len(items) - len(set(stale_ids) - set(verdicts))
    out: dict[str, Any] = {
        "drawn": len(items),
        "expected": expected,
        "audited": audited,
        "stated": stated,
        "not_audited": sorted(set(placed_ids) - packed),
        "stale": stale_ids,
    }
    if not audited:
        return out | {"status": NOT_AUDITED}
    if audited < expected:
        if stated * 10 > expected:  # certain: even if every item left is not stated
            return out | {"status": FAILED}
        return out | {"status": f"audit incomplete: {audited} of {expected} answered"}
    low, high = wilson(stated, audited)
    failed = stated * 10 > audited
    return out | {
        "share": round(stated / audited, 4),
        "wilson95": [round(low, 4), round(high, 4)],
        "status": FAILED if failed else "audited",
    }


# ------------------------------------------------------------------------------------- the owner's local read


def question(template: Template, slots: Mapping[str, str], surfaces: Surfaces) -> str:
    """The frame with each slot's printed surface, as an arm reads it."""
    printed = {}
    for s in template.slots:
        value = surfaces.printed(s.type, s.surface, slots[s.name])
        if value is None:
            msg = f"{template.id}: {slots[s.name]} has no single printed {s.surface}"
            raise AuditError(msg)
        printed[s.name] = value
    return template.frame.format_map(printed)


def local_naming(
    index: Sequence[DocumentRecord],
    read: Callable[[DocumentRecord], bytes | None],
    identifiers: Mapping[str, str],
) -> dict[str, list[Piece]]:
    """Per anchor, the chunks of local documents that name its printed id, as the scan cut them: each document
    once, and only with the text the index (and so the scan) hashed."""
    namer = Namer(identifiers)
    out: dict[str, list[Piece]] = {a: [] for a in identifiers}
    for doc in sorted({x.id: x for x in index}.values(), key=lambda x: x.id):
        raw = read(doc)
        if raw is None:
            msg = f"{doc.id}: the text is not on this machine"
            raise AuditError(msg)
        if hashlib.sha256(raw).hexdigest() != doc.sha256:
            msg = f"{doc.id}: the text's SHA-256 is not the index's, so not the text the check read"
            raise AuditError(msg)
        text = chunks.canonical(raw)
        if not namer.named(text):
            continue
        for c in chunks.chunk(raw):
            piece = text[c.start : c.end]
            for record in sorted(namer.named(piece)):
                out[record].append(Piece(doc.id, c.id, piece))
    return out


def texts(
    template: Template, slots: Mapping[str, str], check: DocumentCheck, local: Mapping[str, Sequence[Piece]]
) -> list[tuple[str, str]]:
    """Every text the check read for this binding, each with a label: its anchors' own open text fields,
    other records' open-text chunks that name them, and local chunks that name them."""
    out: list[tuple[str, str]] = []
    for a in anchors(template, slots):
        out += [(f"{a}: its own open text", t) for t in check.own.get(a, ())]
        out += [(f"{a}: named in {p.owner}'s open text, {p.chunk}", p.text) for p in check.naming.get(a, ())]
        out += [(f"{a}: named in {p.doc}, {p.chunk}", p.text) for p in local.get(a, ())]
    return out


def show(item: Item, asked: str, read: Sequence[tuple[str, str]]) -> str:
    lines = [f"== {item.id}", f"Question: {asked}", ""]
    if not read:
        lines.append("(the check read no text for this anchor)")
    for label, text in read:
        lines += [f"-- {label}", text, ""]
    lines.append(
        "Does the text give the asked value for this anchor? [s]tated, [n]ot stated, [u]nsure, [q]uit"
    )
    return "\n".join(lines)


def sit(  # noqa: PLR0913 - the sitting and what it reports
    items: Sequence[Item],
    verdicts: dict[str, Verdict],
    view: Callable[[Item], str],
    answer: Callable[[str], str],
    save: Callable[[Mapping[str, Verdict]], None],
    *,
    unread: Callable[[Item, AuditError], None] = lambda _i, _e: None,
) -> int:
    """Ask for each unanswered item in pack order, saving after every answer; "q" stops. An item whose
    question cannot be printed is not asked (``unread`` is told): its binding fails the surface check, so it
    is no longer an instance and the census counts it stale. Returns the number still unanswered."""
    for item in items:
        if item.id in verdicts:
            continue
        try:
            page = view(item)
        except AuditError as exc:
            unread(item, exc)
            continue
        reply = answer(page).strip().lower()
        while reply not in VERDICT_KEYS and reply != "q":
            reply = answer("Answer s, n, u or q: ").strip().lower()
        if reply == "q":
            break
        verdicts[item.id] = VERDICT_KEYS[reply]
        save(verdicts)
    return sum(i.id not in verdicts for i in items)
