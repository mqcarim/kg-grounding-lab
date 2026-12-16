"""(e)'s frame kinds, as the chair ruled them (D-025, amending D-024 Q6).

A (document, kind) pair is a candidate (e) anchor when three things hold:

* the document's stratum, read from committed fields only (``doc_type`` and ``date`` from
  ``data/documents/worldbank.jsonl`` and the project's ``instrument_code`` from
  ``data/normalised/worldbank.jsonl``), lists the kind (:data:`LIST`);
* the heading rule (:func:`heading`) finds a heading in the document's local text that starts with one of the
  kind's patterns, scoped to the document type where :data:`PATTERNS` says so;
* the gold-writer later finds the section's body and confirms it bears on the question, and the slice check
  finds the gold not already stated in the project's open text (:data:`REPLACEMENT`).

No share and no minimum count decides a pair: the list follows the World Bank's guidelines and published
documents (``docs/reviews/2026-12-16-feasibility-tool/frame-kinds-ruling.md``). Patterns are edited by
removal or scoping only. :func:`design` gives the section of ``design.json``, with the hashes that make any
later edit a logged deviation.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from kglab.feasibility import draw

INVESTMENT = frozenset({"IPF", "SIL", "TAL", "APL", "LIL", "FIL", "ERL"})
DEVELOPMENT_POLICY = frozenset({"DPL", "PRC", "SAL"})
ESF = "2018-10-01"  # the Environmental and Social Framework: a PID from this date has its E&S section

# Every kind, defined by what is asked (the ruling's Q4). The no-value rule applies to each.
KINDS: dict[str, str] = {
    "context-problem": (
        "PID and PAD: the country and sector context and the problem the operation addresses. Program"
        " document: the country and macroeconomic context and the policy problem. Asked as what problem or"
        " why, never as a statistic."
    ),
    "implementation-arrangements": (
        "How implementation is organised: the institutional set-up, coordination, flow of funds and"
        " monitoring arrangements. Never who implements."
    ),
    "appraisal-risks": "The named risks to the operation and their mitigations. Never a risk rating.",
    "safeguards-design": (
        "The environmental and social issues the operation raises and the measures it plans. Never the"
        " category or risk rating."
    ),
    "design-lessons": "The lessons of earlier operations that the design states it reflects.",
    "change-description": "What a restructuring or an additional financing changes in the operation.",
    "change-rationale": "Why the restructuring or additional financing is made.",
    "achievement": (
        "What the operation achieved against its objectives, and the evidence given. Never a rating."
    ),
    "implementation-factors": "The factors the completion report says affected implementation and outcome.",
    "bank-performance": (
        "What is said of the Bank's performance in preparing and supervising the operation. Never a rating."
    ),
    "me-quality": "How monitoring and evaluation was designed, implemented and used. Never a rating.",
    "compliance": "Environmental, social and fiduciary compliance during implementation.",
    "sustainability-risk": (
        "The stated risks to the development outcome and their reasoning, in any vintage; a pre-2006"
        " 'Sustainability' section is the same kind. Never a rating."
    ),
    "completion-lessons": "The lessons the completion report or its review draws.",
}

NO_VALUE_RULE = (
    "No (e) question and no gold fact may be a rating, grade or category; the environmental and social"
    " classification (EA category or ESF risk rating); or a value the graph holds for the project: an"
    " organisation in a role (implementing agency, borrower, financier), a date, an amount, a sector or"
    " theme, or the development objective. The question names the document type and the frame; correct"
    " facts from outside the section are not errors."
)

REPLACEMENT = {
    "section not found": (
        "The gold-writer cannot find the section's body, or it does not bear on the question (a contents-list"
        " hit alone never yields gold). The anchor is logged and replaced by the next one in draw order."
    ),
    "slice-answerable": (
        "Every gold fact is stated in the project's open text slice (abstract, development objective, IATI"
        " descriptions). The instance is logged and replaced by the next one in draw order."
    ),
}

# Patterns the precision audit removed (the ruling's step 3: more than 1 in 5 of its sampled hits failed).
REMOVED_PATTERNS = {
    "change-rationale": (
        r"rationale\b",
        "3 of 5 sampled hits were not a change's rationale (a new project's rationale, a table header)",
    ),
}

REMOVED = {
    "components": "The open text slice holds it: 291 of the 362 World Bank abstracts describe components.",
    "policy-actions": "The open text slice holds it: 28 to 53 of 58 development-policy abstracts give it.",
}

# (document type, instrument group, first date or None, kinds): the ruling's 25 pairs.
LIST: tuple[tuple[str, str, str | None, tuple[str, ...]], ...] = (
    ("pid", "investment", None, ("context-problem", "implementation-arrangements")),
    ("pid", "investment", ESF, ("safeguards-design",)),
    (
        "pad",
        "investment",
        None,
        (
            "context-problem",
            "implementation-arrangements",
            "appraisal-risks",
            "safeguards-design",
            "design-lessons",
        ),
    ),
    ("program-document", "development-policy", None, ("context-problem", "appraisal-risks")),
    ("project-paper", "investment", None, ("change-description", "change-rationale")),
    (
        "icr",
        "investment",
        None,
        (
            "achievement",
            "implementation-factors",
            "bank-performance",
            "me-quality",
            "compliance",
            "sustainability-risk",
            "completion-lessons",
        ),
    ),
    (
        "icr-review",
        "investment",
        None,
        (
            "achievement",
            "bank-performance",
            "me-quality",
            "compliance",
            "sustainability-risk",
            "completion-lessons",
        ),
    ),
)

# A heading: an optional number ("IV.", "B.", "3.2", "Section 4:"), then the name, on a short line.
PREFIX = r"^\s*(?:(?:section\s+)?(?:[ivxl]+|[a-h]|\d+(?:\.\d+)*)[.:)]?\s+)?"
MAX_LINE = 110
NUMBER = re.compile(PREFIX, re.IGNORECASE)
LEADER = re.compile(r"[\s.·…_]+\d{1,3}$")  # dot leaders and a page number, in a contents list
SMALL = frozenset({"and", "of", "the", "to", "for", "in", "on", "by", "with", "or", "a", "an", "its", "at"})

# kind -> ((pattern, the document types it is scoped to, or None for every type), ...)
PATTERNS: dict[str, tuple[tuple[str, tuple[str, ...] | None], ...]] = {
    "context-problem": (
        (r"sectoral and institutional context", None),
        (r"country and sector (?:issues|background)", None),
        (r"sector(?:al)? (?:issues|context|background)", None),
        (r"country context", None),
        (r"strategic context", None),
        (r"(?:country|program|project) context", None),
        (r"macroeconomic policy framework", None),
    ),
    "implementation-arrangements": (
        (r"(?:institutional and )?implementation(?: and institutional)? arrangements", None),
        (r"implementation$", ("pid",)),
    ),
    "appraisal-risks": (
        (r"key risks", None),
        (r"critical risks", None),
        (r"(?:summary of )?risks? and (?:risk )?mitigation", None),
        (r"benefits and risks", None),
        (r"(?:major |main )?risks?$", None),
    ),
    "safeguards-design": (
        (r"safeguard policies", None),
        (r"safeguards?$", None),
        (r"environmental and social(?: \(including safeguards\))?$", None),
        (r"environmental, social and legal operational policies", None),
        (r"summary of screening of environmental", None),
        (r"summary of assessment of environmental and social", None),
        (r"initial environmental and social screening", None),
        (r"environmental and social standards", None),
        (r"environment(?:al)? aspects", None),
    ),
    "design-lessons": ((r"lessons learned", None), (r"lessons\b", None)),
    "change-description": (
        (r"description of (?:the )?proposed changes", None),
        (r"summary of project status and proposed changes", None),
        (r"proposed project restructuring", None),
        (r"detailed changes", None),
        (r"proposed changes", None),
        (r"description of (?:the )?additional financing", None),
        (r"summary of changes", None),
    ),
    "change-rationale": (
        (r"rationale for (?:the )?(?:restructuring|additional financing)", None),
        (r"project status and rationale", None),
        (r"background and rationale", None),
    ),
    "achievement": (
        (r"achievement of (?:the )?(?:project(?:/program)? |program )?(?:development )?objectives", None),
        (r"achievement of (?:the )?pdos?", None),
        (r"assessment of (?:the )?outcomes?\b", None),
        (r"efficacy", None),
    ),
    "implementation-factors": ((r"key factors (?:that )?affect(?:ing|ed)? implementation", None),),
    "bank-performance": (
        (r"(?:assessment of )?bank (?:and borrower )?performance", None),
        (r"bank performance", None),
    ),
    "me-quality": ((r"(?:quality of )?monitoring (?:and|&) evaluation", None), (r"m\s?&\s?e\b", None)),
    "compliance": (
        (r"safeguards?(?:,)? (?:and )?fiduciary compliance", None),
        (r"environmental(?:,)? social(?:,)? (?:and )?fiduciary compliance", None),
        (r"other issues", None),
        (r"fiduciary compliance", None),
    ),
    "sustainability-risk": (
        (r"(?:rationale for )?(?:assessment of )?risk to development outcomes?", None),
        (r"sustainability\b", ("icr", "icr-review")),
    ),
    "completion-lessons": ((r"lessons\b", None),),
}

# The bare patterns the precision audit samples on their own (the ruling's step 3).
BARE = {
    "pid|implementation-arrangements": r"implementation$",
    "icr|sustainability-risk": r"sustainability\b",
}


def compiled(pattern: str) -> re.Pattern[str]:
    """A pattern as matched: older PDFs lose the spaces between words, so a space matches none or more."""
    return re.compile(pattern.replace(" ", r"\s*"), re.IGNORECASE)


def heading(line: str) -> str | None:
    """The heading a line reads as, without its number or page, or None for a sentence or a table row.

    A heading has at most 12 words and does not end like a sentence. It is numbered and short (older
    templates write headings in sentence case), or capitalised, or at most three words. A label followed
    by its value ("Rating : Moderate") is a table row.
    """
    line = line.strip()
    if not line or len(line) > 2 * MAX_LINE:
        return None
    bare = NUMBER.sub("", line, count=1)
    numbered = len(bare) < len(line)
    body = " ".join(LEADER.sub("", bare).strip(" :-\u2013").split())
    words = body.split()
    if not 0 < len(words) <= 12 or len(body) > MAX_LINE or body.endswith((".", ",", ";")):
        return None
    if re.search(r":\s*\S", body):
        return None
    content = [w for w in words if w.lower() not in SMALL and w[:1].isalpha()]
    capitalised = sum(1 for w in content if w[:1].isupper())
    if len(words) <= 3 or (numbered and len(body) <= 70):
        return body
    return body if content and capitalised / len(content) >= 0.6 else None


def headings(text: str) -> list[str]:
    """Every line of a document that reads as a heading, normalised."""
    return [h for h in map(heading, text.splitlines()) if h]


def patterns_for(doc_type: str, kind: str) -> list[str]:
    """The kind's patterns that apply to a document type."""
    return [p for p, scope in PATTERNS[kind] if scope is None or doc_type in scope]


def matching(doc_type: str, kind: str, found: Iterable[str]) -> list[str]:
    """The headings that start with one of the kind's patterns for this document type."""
    rx = [compiled(p) for p in patterns_for(doc_type, kind)]
    return [h for h in found if any(r.match(h) for r in rx)]


def group(instrument_code: str | None) -> str | None:
    """The instrument group of a project: investment, development-policy, or None (P4R or no code)."""
    if instrument_code in INVESTMENT:
        return "investment"
    if instrument_code in DEVELOPMENT_POLICY:
        return "development-policy"
    return None


def kinds_for(doc_type: str, date: str | None, instrument_code: str | None) -> tuple[str, ...]:
    """The kinds the list gives a document, from its committed fields only."""
    g = group(instrument_code)
    out: list[str] = []
    for kind_type, kind_group, first, kinds in LIST:
        if doc_type == kind_type and g == kind_group and (first is None or (date or "") >= first):
            out.extend(kinds)
    return tuple(out)


def stratum(doc_type: str, date: str | None, instrument_code: str | None) -> str | None:
    """A name for the document's stratum, or None when the list gives it no kind."""
    if not kinds_for(doc_type, date, instrument_code):
        return None
    name = f"{doc_type}/{group(instrument_code)}"
    return f"{name}/esf" if doc_type == "pid" and (date or "") >= ESF else name


def instrument_codes(normalised: Path) -> dict[str, str | None]:
    """Each World Bank project's ``instrument_code``, from the normalised records."""
    codes: dict[str, str | None] = {}
    for line in normalised.read_text(encoding="utf-8").splitlines():
        project = json.loads(line)["project"]
        codes[project["id"]] = project.get("instrument_code")
    return codes


def _sha(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def design(inputs: Mapping[str, Path]) -> dict[str, Any]:
    """The (e) section of ``design.json``: the list, the rules and the hashes that freeze them."""
    rule = "\n".join(
        [
            PREFIX,
            str(MAX_LINE),
            LEADER.pattern,
            " ".join(sorted(SMALL)),
            inspect.getsource(heading),
            inspect.getsource(compiled),
        ]
    )
    strata = "\n".join(inspect.getsource(f) for f in (group, kinds_for, stratum))
    pairs = [
        {"doc_type": t, "instrument_group": g, "from_date": first, "kind": k}
        for t, g, first, kinds in LIST
        for k in kinds
    ]
    return {
        "decision": "D-025 (amends D-024 Q6); docs/reviews/2026-12-16-feasibility-tool/frame-kinds-ruling.md",
        "kinds": KINDS,
        "removed": REMOVED,
        "removed_patterns": {k: {"pattern": p, "reason": r} for k, (p, r) in REMOVED_PATTERNS.items()},
        "no_value_rule": NO_VALUE_RULE,
        "replacement": REPLACEMENT,
        "instrument_groups": {
            "investment": sorted(INVESTMENT),
            "development-policy": sorted(DEVELOPMENT_POLICY),
            "none": "P4R, or no instrument_code",
        },
        "pairs": pairs,
        "patterns": {
            k: [{"pattern": p, "scope": list(s) if s else None} for p, s in v] for k, v in PATTERNS.items()
        },
        "sha256": {
            "patterns": _sha({k: [[p, list(s) if s else None] for p, s in v] for k, v in PATTERNS.items()}),
            "heading_rule": _sha(rule),
            "stratum_function": _sha(strata),
            **{name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sorted(inputs.items())},
        },
    }


DESIGN = "design.json"


def design_text(inputs: Mapping[str, Path]) -> str:
    """``design.json`` as committed: the seed and (e)'s frame kinds, so far (FEASIBILITY.md section 1)."""
    payload = {"seed": draw.SEED, "e_frame_kinds": design(inputs)}
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
