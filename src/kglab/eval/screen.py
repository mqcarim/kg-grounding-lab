"""The write-time screen of a model's answer: what a cached record may hold (D-001 items 4 and 8).

World Bank document text is local-use only (DATA_SOURCES.md section 2a), and no answer may hold a person's
name or contact (D-001 item 8). An arm that shows document text (``vector``, ``hybrid_ppr``) can have it
copied into an answer, and the committed runs are the only copy of the test split's answers, so the check
runs when a record is written, not only at commit time. An answer that breaks a rule is written as
``refused``, with its answer withheld and the rules it broke as its error, and scores as a failure: 0
everywhere, (f) included (EVAL_DESIGN section 3). The call is not repeated. The rules, each deterministic:

- **length**: each ``answer`` and ``citations`` string holds at most :data:`ANSWER_WORDS` words. An answer is
  a value (instruction.txt), and a citation a source id; a longer string is a passage, not either.
  ``quotes`` keep their own caps (:func:`kglab.eval.cache.quote_problems`).
- **overlap**: no ``answer`` or ``citations`` string shares a run of :data:`kglab.overlap.N` words with the
  local-use text the call showed (the source blocks the arm passes as ``local``), the same test as the
  commit hook's (:mod:`kglab.overlap`), so a record that passes here passes there. A run the rest of the
  prompt also holds (the question, the instructions, ``hybrid_ppr``'s facts from the open tables) is exempt:
  those words are not local-use. ``quotes`` are exempt as in the hook: they are capped instead.
- **names**: no ``answer``, ``citations`` or ``quotes`` string breaks a rule of :mod:`kglab.eval.names`
  (an e-mail address, a phone number, an honorific or a role before a name, a listed IATI contact).

A reason names the field, the string's place and the rule, never the text. The screen's settings (the
caps, and a hash of the contact list, which is personal data and is never written) are part of the run's
manifest, so a resume with another screen is refused.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from kglab import overlap
from kglab.eval import canonical, names, sha256_text

ANSWER_WORDS = 25  # per answer or citation string; the per-quote cap (EVAL_DESIGN section 3)
SCREENED = ("answer", "citations")  # the length and overlap rules
NAMED = ("answer", "citations", "quotes")  # the name rules


@dataclass(frozen=True)
class Screen:
    """The rules a record's answer must keep. ``known`` is the IATI contact list (empty without data/raw)."""

    known: frozenset[str] = frozenset()

    @classmethod
    def load(cls) -> Screen:
        return cls(names.known_names(names.RAW_IATI))

    @property
    def settings(self) -> dict[str, Any]:
        return {
            "answer_words": ANSWER_WORDS,
            "overlap_words": overlap.N,
            "name_rules": sorted(names.RULES),
            "known_names": len(self.known),
            "known_names_sha256": sha256_text(canonical(sorted(self.known))),
        }

    def problems(self, answer: Mapping[str, Any], *, local: str = "", shown: str = "") -> list[str]:
        """Why ``answer`` may not be kept, if it may not. ``local`` is the local-use text the call showed;
        ``shown`` is all the text of its messages, of which the part outside ``local`` is exempt."""
        found: list[str] = []
        shared = _shingles(local) - _shingles(shown.replace(local, "\n")) if local else set()
        for key in NAMED:
            for i, value in enumerate(answer.get(key) or ()):
                text, where = str(value), f"{key} {i + 1}"
                if key in SCREENED:
                    if (n := len(overlap.words(text))) > ANSWER_WORDS:
                        found.append(f"{where} has {n} words (cap {ANSWER_WORDS})")
                    if shared and not shared.isdisjoint(_shingles(text)):
                        found.append(f"{where} shares {overlap.N} words in a row with a source shown")
                found.extend(
                    f"{where} breaks the name rule {rule}" for rule in names.rules_hit(text, self.known)
                )
        return found


def _shingles(text: str) -> set[str]:
    return set(overlap.shingles(overlap.words(text)))
