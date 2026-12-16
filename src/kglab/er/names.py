"""Name canonicalisation: normalised names, words, short forms, lists of bodies and canonical names.

Plain functions of a name's text, with no knowledge of records or the model: what the rules, the model's
features and the sample compare.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

STOPWORDS = frozenset({"of", "and", "the", "for", "in", "on", "de", "la", "le", "du", "des", "et", "d", "l"})
# "Germany: ", "Uk: ", "Ec: ": the World Bank prefixes a donor's country to its co-financier lines.
_DONOR_PREFIX = re.compile(r"^[A-Z][A-Za-z]*(?: [A-Z][A-Za-z]*)?:\s+")
_PARENS = re.compile(r"\(([^()]*)\)")
_LETTERS = re.compile(r"[^A-Za-z]")


def normalise_name(name: str) -> str:
    """Case-folded, accents removed, ``&`` read as ``and``, punctuation to spaces, a leading "the" dropped."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    text = re.sub(r"[\W_]+", " ", text.replace("&", " and ")).strip()
    return text.removeprefix("the ")


def core_name(name: str) -> str:
    """The name without a donor-country prefix or parenthesised text: what the words are compared on."""
    return re.sub(r"\s+", " ", _PARENS.sub(" ", _DONOR_PREFIX.sub("", name))).strip()


def tokens(normalised: str) -> list[str]:
    """The significant words of a normalised name, in order, without repeats."""
    return list(dict.fromkeys(t for t in normalised.split() if t not in STOPWORDS))


def _subsequence(short: str, long: str) -> bool:
    it = iter(long)
    return all(c in it for c in short)


def abbreviations(name: str) -> list[str]:
    """Upper-case short forms a name carries or implies, for blocking and comparison.

    * the first word of a parenthesis, if it spells the initials of the core name, is three or more of those
      initials in order, or is written with two or more capitals ("Nordic Development Fund (Ndf)": NDF;
      "British Department For International Development (Dfid)": DFID; "(KfW - German Development Bank)": KFW;
      "Thika Power Company (Pvt)": nothing);
    * a core name of one word with two or more capitals ("KfW", "NEPRA");
    * the initials of a core name of three or more significant words ("Kenya Power and Lighting Company":
      KPLC).
    """
    core = core_name(name)
    initials = "".join(t[0] for t in tokens(normalise_name(core))).upper()
    out = declared_short_forms(name)
    bare = bare_short_form(name)
    if bare is not None:
        out.append(bare)
    if len(initials) >= 3:
        out.append(initials)
    return list(dict.fromkeys(out))


def declared_short_forms(name: str) -> list[str]:
    """The short forms a name declares in parentheses (the first rule of :func:`abbreviations`)."""
    core = core_name(name)
    initials = "".join(t[0] for t in tokens(normalise_name(core))).upper()
    every_word = "".join(t[0] for t in normalise_name(core).split()).upper()  # "For" counts in DFID
    out: list[str] = []
    for inner in _PARENS.findall(_DONOR_PREFIX.sub("", name)):
        first = re.split(r"[\s\-\u2013\u2014/,]+", inner.strip(), maxsplit=1)[0]  # en and em dashes too
        letters = _LETTERS.sub("", first).upper()
        if not 2 <= len(letters) <= 10:
            continue
        capitals = sum(c.isupper() for c in first) >= 2
        spelt = letters in (initials, every_word)
        if spelt or (len(letters) >= 3 and _subsequence(letters, every_word)) or capitals:
            out.append(letters)
    return list(dict.fromkeys(out))


def bare_short_form(name: str) -> str | None:
    """The name, if it is only a short form: one word with two or more capitals ("TANESCO", "KfW")."""
    core = core_name(name)
    letters = _LETTERS.sub("", core)
    if len(core.split()) == 1 and sum(c.isupper() for c in core) >= 2 and 2 <= len(letters) <= 10:
        return letters.upper()
    return None


# Words that make a comma-separated part of a name a body in its own right (rule 4 of the labelling guide).
BODY_WORDS = frozenset(
    {
        "ministry", "department", "dept", "division", "directorate", "authority", "agency", "commission",
        "committee", "council", "office", "secretariat", "bureau", "board", "company", "corporation", "bank",
        "fund", "unit", "centre", "center", "organization", "organisation", "institute", "treasury", "cell",
        "pool", "programme", "program", "administration", "utility", "enterprise", "foundation",
        "association",
    }
)  # fmt: skip
LEGAL_FORMS = frozenset({"limited", "ltd", "llc", "jsc", "ojsc", "ojshc", "oshpc", "inc", "plc", "co"})
STATE_WORDS = frozenset({"government", "govt", "gov", "republic", "kingdom", "state"})


def _names_a_body(part: str) -> bool:
    words = set(normalise_name(_PARENS.sub(" ", part)).split())
    rest = words - LEGAL_FORMS
    if not rest:
        return False  # "Ltd", or nothing
    if rest & BODY_WORDS or words & LEGAL_FORMS:
        return True  # "Ministry of Water", "Kabeli Energy Limited"
    if words & STATE_WORDS:
        return False  # "Government of Sindh", "Republic of Rwanda": the state qualifies the body before it
    single = part.strip().split()
    return len(single) == 1 and sum(c.isupper() for c in single[0]) >= 2  # "TANESCO", "MoPM"


def lists_bodies(name: str) -> bool:
    """Whether a name lists two or more bodies, as World Bank implementing-agency fields often do.

    Parts are split on commas and semicolons outside parentheses. A part that names only the state, a
    government or a place qualifies the body before it ("Transport Department, Government of Balochistan" is
    one department), and a comma inside a ministry's portfolio does not split it ("Ministry of Transport,
    Highways and Urban Development" is one ministry). Guide rule 4 says such a name is the same only as a name
    listing exactly the same bodies; clustering joins a list only to its exact-name twins.
    """
    flat = _PARENS.sub(lambda m: m.group(0).replace(",", " ").replace(";", " "), name)
    return sum(_names_a_body(part) for part in re.split(r"[,;]", flat)) >= 2


# -------------------------------------------------------------------------------------------- canonical names

# Version 2 (D-013). The canonical name folds the ways of writing one organisation that labelling guide
# rules 1 and 3 say do not matter: legal forms, a short form or an aside in parentheses, "formerly ...",
# "represented by ...", and the many names of a state ("Government of the Republic of Kenya", "Kenya").
# A part that only names the state qualifies the body beside it and is dropped (rule 3). A state is recognised
# only by the names below: "Government of Sindh" is a province's government and stays as it is, and so does
# "Bank of Tanzania", whose "of Tanzania" is not a state form.
COUNTRY_NAMES: dict[str, str] = {
    "nepal": "NPL", "kenya": "KEN", "uganda": "UGA", "pakistan": "PAK", "bangladesh": "BGD",
    "ethiopia": "ETH", "tanzania": "TZA", "rwanda": "RWA", "kazakhstan": "KAZ", "uzbekistan": "UZB",
    "tajikistan": "TJK", "sri lanka": "LKA", "kyrgyz": "KGZ", "kyrgyzstan": "KGZ",
    # donor states named on co-financier lines
    "netherlands": "NLD", "united kingdom": "GBR", "uk": "GBR", "germany": "DEU", "japan": "JPN",
    "korea": "KOR", "france": "FRA", "norway": "NOR", "sweden": "SWE", "denmark": "DNK", "finland": "FIN",
    "switzerland": "CHE", "canada": "CAN", "united states": "USA", "usa": "USA", "australia": "AUS",
    "italy": "ITA", "spain": "ESP", "austria": "AUT", "belgium": "BEL", "ireland": "IRL", "china": "CHN",
    "india": "IND", "saudi arabia": "SAU", "kuwait": "KWT", "united arab emirates": "ARE", "qatar": "QAT",
    "luxembourg": "LUX", "new zealand": "NZL", "iceland": "ISL",
}  # fmt: skip
_COUNTRY_SHORT = {code: name for name, code in reversed(COUNTRY_NAMES.items())}  # the first name of each code
# Words that wrap a state's name. A prefix ends in "of"; a suffix follows the name ("Kyrgyz Republic
# Sovereign", "Tanzania, United Republic of", "Kenya Government").
STATE_PREFIXES = (
    "the", "government of", "govt of", "gov of", "federal democratic republic of",
    "democratic socialist republic of", "islamic republic of", "united republic of", "people s republic of",
    "peoples republic of", "federal republic of", "republic of", "kingdom of",
)  # fmt: skip
STATE_SUFFIXES = (
    "sovereign", "government", "republic", "republic of", "united republic of", "islamic republic of",
    "government of",
)  # fmt: skip
STATE_FORM_WORDS = frozenset({"government", "govt", "gov", "republic", "kingdom", "federal", "sovereign"})
LEGAL_PHRASES = (
    "limited liability partnership", "limited liability company", "public joint stock company",
    "open joint stock company", "closed joint stock company", "joint stock company",
    "public limited company", "private limited company", "private limited", "private ltd", "pvt ltd",
)  # fmt: skip
LEGAL_WORDS = frozenset(
    {"ltd", "limited", "llc", "llp", "jsc", "ojsc", "pjsc", "cjsc", "ojshc", "oshpc", "plc", "inc", "pvt"}
)
SPELLINGS = {
    "co": "company", "corp": "corporation", "dept": "department", "govt": "government", "gov": "government",
    "natl": "national", "intl": "international", "rep": "republic",
}  # fmt: skip
# Trailing words naming a financing instrument on a co-financier line: "Strategic Climate Fund Grant" and
# "Strategic Climate Fund Credit" are one fund; "International Finance Corporation - Syndicated Loan-Private"
# is the IFC.
INSTRUMENT_WORDS = frozenset(
    {"grant", "grants", "credit", "credits", "loan", "loans", "syndicated", "private", "parallel"}
)
_ASIDE = re.compile(
    r"^(formerly|former|previously|now|ex|acting through|represented by|under)\b", re.IGNORECASE
)
_REPRESENTED = re.compile(r"\s+(represented by|acting through)\b.*$", re.IGNORECASE)
_DONOR_LINE = re.compile(r"^([^:()]{2,40}):\s+(.+)$")
# "Switzerland, Govt. Of", "Korea, Rep Of": a state's name written inverted, read the usual way round.
_INVERTED = re.compile(
    r"^([^,:()]+),\s*((?:govt|gov|government|rep|republic|united republic|islamic republic)\.?\s+of)\b\.?"
    r"(?=\s*(?:$|[:(]))",  # only where "of" ends the state's name
    re.IGNORECASE,
)
_PART_SPLIT = re.compile(r"\s*[,;]\s*|\s+[-\u2013\u2014]\s+")  # commas, semicolons, spaced dashes
_BRACKETS = re.compile(r"[\(\[]([^()\[\]]*)[\)\]]")


def _words(text: str) -> str:
    """Normalised text with legal forms removed and common short spellings written out."""
    text = re.sub(r"\bco (financ|operat)", r"co\1", f" {normalise_name(text)} ")  # "co-financing"
    for phrase in LEGAL_PHRASES:
        text = text.replace(f" {phrase} ", " ")
    words = [SPELLINGS.get(w, w) for w in text.split() if w not in LEGAL_WORDS]
    return " ".join(words)


def _strip_state_forms(text: str) -> str:
    changed = True
    while changed and text:
        changed = False
        for prefix in STATE_PREFIXES:
            if text == prefix or text.startswith(prefix + " "):
                text, changed = text[len(prefix) :].strip(), True
        for suffix in STATE_SUFFIXES:
            if text == suffix or text.endswith(" " + suffix):
                text, changed = text[: -len(suffix)].strip(), True
    return text


def state_of(text: str) -> str | None:
    """The state a normalised name designates ("government of the republic of kenya": KEN), or None."""
    return COUNTRY_NAMES.get(_strip_state_forms(text))


def _without_state_tail(text: str) -> str:
    """A body's name without a trailing "of / under <a state, named with a state form>".

    "ministry of finance of the republic of uzbekistan" becomes "ministry of finance"; "bank of tanzania" is
    kept, because a bare country name may be part of a body's own name.
    """
    words = text.split()
    for i, word in enumerate(words[1:], start=1):
        if word not in ("of", "under"):
            continue
        tail = " ".join(words[i + 1 :])
        if STATE_FORM_WORDS & set(tail.split()) and state_of(tail) is not None:
            return " ".join(words[:i])
    return text


def _keep_aside(inner: str, name: str) -> bool:
    """Whether parenthesised text carries words of the name: not a short form, a legal form or an aside."""
    if _ASIDE.match(inner.strip()):
        return False
    if not set(_words(inner).split()) - {"private"}:
        return False  # "(Pvt.)", "(Ltd)", "(Private)"
    first = re.split(r"[\s\-\u2013\u2014/,]+", inner.strip(), maxsplit=1)[0]  # en and em dashes too
    letters = _LETTERS.sub("", first).upper()
    return not (letters and letters in abbreviations(name))


def canonical_name(name: str, roles: Iterable[str] = ()) -> str:
    """The name as version 2 compares it (D-013); ``state:<ISO3>`` for a name that designates a state.

    ``roles`` are the roles the name appears in: instrument words are dropped from a co-financier's name only.
    """
    text = _INVERTED.sub(
        lambda m: f"{m.group(2)} {m.group(1)}" if state_of(_words(m.group(1))) else m.group(0),
        _REPRESENTED.sub("", name).strip(),
    )
    while _BRACKETS.search(text):  # innermost first: "(acting through Economic Affairs Division [EAD])"
        text = _BRACKETS.sub(lambda m: f" {m.group(1)} " if _keep_aside(m.group(1), name) else " ", text)
    donor = _DONOR_LINE.match(text.strip())
    prefix = ""
    if donor and state_of(_words(donor.group(1))) is not None:
        prefix = _COUNTRY_SHORT[state_of(_words(donor.group(1))) or ""]  # rule 9: the donor stays in the name
        text = donor.group(2)
        if _words(text).startswith(prefix + " "):
            prefix = ""  # "Japan: Japan International Cooperation Agency" names the country once
    parts = [_words(p) for p in _PART_SPLIT.split(text)]
    states = [state_of(p) for p in parts]
    bodies = [
        _without_state_tail(p)
        for p, s in zip(parts, states, strict=True)
        if p and s is None and _strip_state_forms(p)
    ]
    if not bodies:
        found = {s for s in states if s is not None}
        if len(found) == 1 and not prefix:
            return f"state:{found.pop()}"
        bodies = [p for p in parts if p]
    key = " ".join(bodies).removeprefix("the ")
    # "Federal Ministry of Finance" is the country's Ministry of Finance
    if key.startswith("federal ministry "):
        key = key.removeprefix("federal ")
    if set(roles) == {"cofinancier"}:
        words = key.split()
        while len(words) > 1 and words[-1] in INSTRUMENT_WORDS:
            words.pop()
        key = " ".join(words)
    return f"{prefix} {key}".strip() if prefix else key
