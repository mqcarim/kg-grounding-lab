"""Count, per document stratum, how many local World Bank documents have a heading for each (e) frame kind.

Local only: it reads the document text under data/raw, which DATA_SOURCES section 2a keeps on this machine.
It writes counts and the heading patterns, never text. The patterns are section names from the public
templates and published examples cited in docs/reviews/2026-12-16-feasibility-tool/frame-kinds.md.

    uv run python scripts/frame_kind_census.py [--out PATH] [--show-misses KIND DOC_TYPE]
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "data" / "documents" / "worldbank.jsonl"
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "feasibility" / "v1" / "frame-kinds-census.json"

# A heading: an optional number ("IV.", "B.", "3.2", "Section 4:"), then the name, on a short line.
PREFIX = r"^\s*(?:(?:section\s+)?(?:[ivxl]+|[a-h]|\d+(?:\.\d+)*)[.:)]?\s+)?"
MAX_LINE = 110

KINDS: dict[str, tuple[str, ...]] = {
    "context-problem": (
        r"sectoral and institutional context",
        r"country and sector (?:issues|background)",
        r"sector(?:al)? (?:issues|context|background)",
        r"country context",
        r"strategic context",
        r"(?:country|program|project) context",
        r"macroeconomic policy framework",
    ),
    "components": (
        r"(?:project )?components\b",
        r"project description\b",
        r"(?:concept|preliminary) description\b",
        r"(?:objectives and )?description$",
    ),
    "policy-actions": (
        r"prior actions",
        r"(?:the )?proposed (?:operation|program)",
        r"program description",
        r"(?:operation )?description of (?:the )?policy areas",
        r"operation description",
        r"policy (?:areas|and institutional|content)",
    ),
    "implementation-arrangements": (
        r"(?:institutional and )?implementation(?: and institutional)? arrangements",
        r"implementation$",
    ),
    "appraisal-risks": (
        r"key risks",
        r"critical risks",
        r"(?:summary of )?risks? and (?:risk )?mitigation",
        r"benefits and risks",
        r"(?:major |main )?risks?$",
    ),
    "safeguards-design": (
        r"safeguard policies",
        r"safeguards?$",
        r"environmental and social(?: \(including safeguards\))?$",
        r"environmental, social and legal operational policies",
        r"summary of screening of environmental",
        r"summary of assessment of environmental and social",
        r"initial environmental and social screening",
        r"environmental and social standards",
        r"environment(?:al)? aspects",
    ),
    "design-lessons": (r"lessons learned", r"lessons\b"),
    "change-description": (
        r"description of (?:the )?proposed changes",
        r"summary of project status and proposed changes",
        r"proposed project restructuring",
        r"detailed changes",
        r"proposed changes",
        r"description of (?:the )?additional financing",
        r"summary of changes",
    ),
    "change-rationale": (
        r"rationale for (?:the )?(?:restructuring|additional financing)",
        r"project status and rationale",
        r"background and rationale",
        r"rationale\b",
    ),
    "achievement": (
        r"achievement of (?:the )?(?:project(?:/program)? |program )?(?:development )?objectives",
        r"achievement of (?:the )?pdos?",
        r"assessment of (?:the )?outcomes?\b",
        r"efficacy",
    ),
    "implementation-factors": (r"key factors (?:that )?affect(?:ing|ed)? implementation",),
    "bank-performance": (r"(?:assessment of )?bank (?:and borrower )?performance", r"bank performance"),
    "me-quality": (
        r"(?:quality of )?monitoring (?:and|&) evaluation",
        r"m\s?&\s?e\b",
    ),
    "compliance": (
        r"safeguards?(?:,)? (?:and )?fiduciary compliance",
        r"environmental(?:,)? social(?:,)? (?:and )?fiduciary compliance",
        r"other issues",
        r"fiduciary compliance",
    ),
    "sustainability-risk": (
        r"(?:rationale for )?(?:assessment of )?risk to development outcomes?",
        r"sustainability\b",
    ),
    "completion-lessons": (r"lessons\b",),
}

# D-024's list: which kinds each document type is meant to answer.
PAIRS: dict[str, tuple[str, ...]] = {
    "pid": ("context-problem", "components", "implementation-arrangements", "safeguards-design"),
    "pad": (
        "context-problem",
        "components",
        "implementation-arrangements",
        "appraisal-risks",
        "safeguards-design",
        "design-lessons",
    ),
    "program-document": ("context-problem", "policy-actions", "appraisal-risks"),
    "project-paper": ("change-description", "change-rationale"),
    "icr": (
        "achievement",
        "implementation-factors",
        "bank-performance",
        "me-quality",
        "compliance",
        "sustainability-risk",
        "completion-lessons",
    ),
    "icr-review": (
        "achievement",
        "bank-performance",
        "me-quality",
        "compliance",
        "sustainability-risk",
        "completion-lessons",
    ),
}

ESF = "2018-10-01"  # the Environmental and Social Framework applies to projects from this date
IEG_2017 = "2017-07-01"  # M&E rated, risk to development outcome and borrower performance unrated
DPF = re.compile(
    r"development policy|\bdp[olf]s?\b|\bprsc\b|poverty reduction support|structural adjustment", re.I
)
STAGE = (
    ("concept", re.compile(r"concept\s+stage|concept\s+review|identification", re.I)),
    ("appraisal", re.compile(r"appraisal\s+stage|technical\s+design|updated\s+pid|appraisal\b", re.I)),
)


def compiled(patterns: tuple[str, ...]) -> re.Pattern[str]:
    # Older PDFs lose the spaces between words ("Lessonslearnedand..."), so a space matches none or more.
    return re.compile("(?:" + "|".join(p.replace(" ", r"\s*") for p in patterns) + ")", re.I)


MATCH = {kind: compiled(patterns) for kind, patterns in KINDS.items()}

NUMBER = re.compile(PREFIX, re.I)
LEADER = re.compile(r"[\s.\u00b7\u2026_]+\d{1,3}$")  # dot leaders and a page number, in a contents list
SMALL = {"and", "of", "the", "to", "for", "in", "on", "by", "with", "or", "a", "an", "its", "at"}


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
    return [h for h in map(heading, text.splitlines()) if h]


def stratum(row: dict[str, str], text: str) -> str:
    kind, date, title = row["doc_type"], row["date"] or "", row["title"] or ""
    head = "\n".join(text.splitlines()[:80])
    if kind == "pid":
        stage = next((name for name, rx in STAGE if rx.search(title) or rx.search(head)), "unstated")
        if re.search(r"additional financ", title, re.I):
            stage = "additional-financing"
        return f"pid/{stage}/{'esf' if date >= ESF else 'pre-esf'}"
    if kind == "project-paper":
        restructuring = bool(re.search(r"restructur", title, re.I))
        extra = bool(re.search(r"additional financ", title, re.I))
        sub = {(True, False): "restructuring", (False, True): "additional-financing"}.get(
            (restructuring, extra), "both" if restructuring else "unstated"
        )
        return f"project-paper/{sub}"
    if kind in {"icr", "icr-review"}:
        instrument = "dpf" if DPF.search(title) or DPF.search(head) else "ipf"
        return f"{kind}/{instrument}/{'2017+' if date >= IEG_2017 else 'pre-2017'}"
    if kind == "program-document":
        return f"program-document/{'dpf' if DPF.search(title) or DPF.search(head) else 'other'}"
    return f"{kind}/{'2017+' if date >= IEG_2017 else 'pre-2017'}"


def census() -> tuple[dict[str, dict[str, object]], dict[tuple[str, str], list[str]]]:
    seen: set[str] = set()
    found: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    misses: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
    for line in INDEX.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["id"] in seen:  # a document selected for two projects counts once
            continue
        seen.add(row["id"])
        path = RAW / row["text_key"]
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = headings(text)
        key = stratum(row, text)
        found[key]["documents"] += 1
        for kind in PAIRS[row["doc_type"]]:
            if any(MATCH[kind].match(x) for x in lines):
                found[key][kind] += 1
            else:
                misses[(kind, row["doc_type"])].append(row["id"])
    table = {
        key: {
            "documents": counts["documents"],
            "with_heading": {k: counts[k] for k in PAIRS[key.split("/")[0]]},
        }
        for key, counts in sorted(found.items())
    }
    return table, misses


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--show-misses", nargs=2, metavar=("KIND", "DOC_TYPE"))
    args = parser.parse_args()
    table, misses = census()
    if args.show_misses:
        print("\n".join(misses[tuple(args.show_misses)]))  # ids only
        return 0
    payload = {
        "about": "Documents per stratum with a heading for each (e) frame kind. Counts only; no text.",
        "heading_rule": {"prefix": PREFIX, "max_line": MAX_LINE},
        "patterns": KINDS,
        "pairs": PAIRS,
        "cut_dates": {"esf": ESF, "ieg_2017": IEG_2017},
        "strata": table,
    }
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    for key, cell in table.items():
        docs = cell["documents"]
        shares = " ".join(f"{k}={v / docs:.0%}" for k, v in cell["with_heading"].items())  # type: ignore[attr-defined]
        print(f"{key:40} n={docs:<4} {shares}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
