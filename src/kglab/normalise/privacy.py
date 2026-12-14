"""Personal data in free text: sentences that name staff are removed before anything is stored.

The fetchers never request the World Bank's team-leader fields, and the IATI normaliser never reads
``contact-info``. But free text can still name people: three in-scope World Bank development objectives say
"Mr. <name> is the co-task leader of this project" (RESEARCH_NOTES F5). Such a sentence carries no project
information, so it is dropped whole rather than masked.

A sentence is dropped when it contains an honorific followed by a capitalised word, or a task-leader phrase.
The rule is deliberately narrow and measured on the data (the profiles report how many sentences it removes);
it is a backstop, not a general name detector.
"""

from __future__ import annotations

import re

# Split after . ! or ? followed by whitespace and a capital, but never after an honorific's full stop.
_SENTENCE_END = re.compile(
    r"(?<=[.!?])(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bMrs\.)(?<!\bProf\.)\s+(?=[A-Z0-9\"'(])"
)
_PERSON = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+[A-Z][a-z]+|\btask[- ](?:team[- ])?lead(?:er)?s?\b|\bTTLs?\b",
)


def drop_named_people(text: str | None) -> tuple[str | None, int]:
    """The text without its sentences that name people, and how many sentences were dropped."""
    if text is None:
        return None, 0
    sentences = _SENTENCE_END.split(text)
    kept = [s for s in sentences if not _PERSON.search(s)]
    dropped = len(sentences) - len(kept)
    if dropped == 0:
        return text, 0
    return (" ".join(kept).strip() or None), dropped
