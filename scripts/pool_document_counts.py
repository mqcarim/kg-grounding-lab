"""The counts behind the (f) dossier (docs/reviews/2026-12-17-pool-rulings): how many anchors have a document
that may state what an (f) question calls absent.

Regular expressions over the World Bank projects' local text and the IATI records' open text. It prints counts
only, never text: World Bank document text is local-use (DATA_SOURCES.md section 2a). It reads no template, no
binding and no split. The IATI counts are by publisher over the whole corpus; they are disclosed as counts by
source in the papers' checks.md, item 6.

    uv run python scripts/pool_document_counts.py
"""

from __future__ import annotations

import re
from collections import defaultdict

from kglab import documents, paths, tables

RAW_DIR = paths.REPO / "data" / "raw"

WORLD_BANK = {
    "a disbursement with an amount": r"disburs\w*[^.\n]{0,80}(US\$|USD|\$|SDR|XDR|million)",
    "an effectiveness date": (
        r"effective(ness)?\s+date|date of effectiveness|became effective|expected effectiveness"
    ),
    "DAC codes": r"\bDAC\b|purpose code|\bCRS\b",
    "an expected or planned effectiveness or start": (
        r"expected (date of )?effectiveness|planned (start|effectiveness)|effectiveness (is )?expected"
    ),
    "an actual effectiveness date": r"became effective|effectiveness date|date of effectiveness",
    "an accountable organisation or agency": r"accountable (organi[sz]ation|agency)",
}
IATI = {
    "an approval": r"\bapprov\w*",
    "a board approval": r"board[^.\n]{0,60}approv\w*|approv\w*[^.\n]{0,60}board",
    "a safeguard category": r"\bcategory\s+[ABC]\b|environmental (assessment )?categor|safeguard",
}


def main() -> None:
    t = tables.read_tables()
    by_project: dict[str, list[documents.DocumentRecord]] = defaultdict(list)
    for d in documents.read_index():
        by_project[d.project].append(d)
    texts: dict[str, str] = {}

    def text(d: documents.DocumentRecord) -> str:
        if d.id not in texts:
            f = RAW_DIR / d.text_key
            texts[d.id] = f.read_text(encoding="utf-8", errors="replace") if f.exists() else ""
        return texts[d.id]

    wb = [r.project.id for r in t.worldbank]
    print(f"World Bank projects: {len(wb)}; with a local document: {sum(1 for p in wb if by_project.get(p))}")
    for name, pattern in WORLD_BANK.items():
        rx = re.compile(pattern, re.IGNORECASE)
        n = sum(1 for p in wb if any(rx.search(text(d)) for d in by_project.get(p, [])))
        print(f"  local text states {name}: {n}")
    records: dict[str, int] = defaultdict(int)
    for r in t.iati:
        records[r.activity.source] += 1
    found: dict[tuple[str, str], set[str]] = defaultdict(set)
    for o in documents.open_texts(t.worldbank, t.iati):
        if o.project_source == "worldbank":
            continue
        for name, pattern in IATI.items():
            if re.search(pattern, o.text, re.IGNORECASE):
                found[o.project_source, name].add(o.project)
    for source in sorted(records):
        counts = ", ".join(f"{name} {len(found[source, name])}" for name in IATI)
        print(f"IATI {source}: {records[source]} records; open text mentions {counts}")


if __name__ == "__main__":
    main()
