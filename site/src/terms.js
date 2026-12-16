// RDF terms as the page uses them: { k: kind, v: value, l: language, d: datatype, s: N-Triples form }.
//
// The N-Triples form is what pyoxigraph's str() gives, byte for byte, so the page and the Python build reduce
// an answer to the same lines (canon.js). quoted() follows Oxigraph's own writer: the short escapes for
// backspace, tab, newline, form feed, carriage return, quote and backslash; \uXXXX (upper-case hex) for every
// other control character, DEL and the two noncharacters U+FFFE and U+FFFF; everything else as itself. A test
// compares it with Oxigraph's toString() on generated strings and on every code point Oxigraph escapes.

const XSD_STRING = "http://www.w3.org/2001/XMLSchema#string";

// The base of every IRI the lab mints (kglab.namespaces.BASE, D-017). The website is on GitHub Pages; w3id
// redirects an IRI's /id/... and /vocab/... to the explorer's #describe=<path>, the path relative to BASE.
export const BASE = "https://w3id.org/kg-grounding-lab/";
export const IRI = /^https?:\/\/[^\s<>"{}|\\^`]+$/; // what may be put between < and > in a query
const RELATIVE = /^(?:id|vocab)\/[^\s<>"{}|\\^`]+$/; // a path under BASE, as w3id's redirect writes it

// The IRI that #describe=<value> names: an absolute IRI as it is, or id/... or vocab/... resolved against BASE.
// Anything else names nothing (null).
export function describeTarget(value) {
  if (IRI.test(value)) return value;
  const path = value.replace(/^\//, "");
  return RELATIVE.test(path) ? BASE + path : null;
}
const SHORT = new Map([
  [8, "\\b"],
  [9, "\\t"],
  [10, "\\n"],
  [12, "\\f"],
  [13, "\\r"],
  [34, '\\"'],
  [92, "\\\\"],
]);

export function quoted(text) {
  let out = '"';
  for (const ch of text) {
    const c = ch.codePointAt(0);
    if (SHORT.has(c)) out += SHORT.get(c);
    else if (c <= 0x1f || c === 0x7f || c === 0xfffe || c === 0xffff) out += "\\u" + c.toString(16).toUpperCase().padStart(4, "0");
    else out += ch;
  }
  return out + '"';
}

// One binding of a SPARQL JSON result.
export function fromJson(b) {
  if (!b) return null;
  if (b.type === "uri") return { k: "NamedNode", v: b.value, s: `<${b.value}>` };
  if (b.type === "bnode") return { k: "BlankNode", v: b.value, s: `_:${b.value}` };
  if (b.type === "literal") {
    const lang = b["xml:lang"];
    if (lang) {
      const dir = b["its:dir"] ? `--${b["its:dir"]}` : "";
      return { k: "Literal", v: b.value, l: lang, s: `${quoted(b.value)}@${lang}${dir}` };
    }
    const d = b.datatype || XSD_STRING;
    const s = d === XSD_STRING ? quoted(b.value) : `${quoted(b.value)}^^<${d}>`;
    return { k: "Literal", v: b.value, d, s };
  }
  // an RDF 1.2 triple term: shown as its JSON, never compared (no stored question returns one)
  return { k: "Other", v: JSON.stringify(b), s: JSON.stringify(b) };
}

// One term object from the engine (CONSTRUCT and DESCRIBE results).
export function fromTerm(t) {
  if (t === undefined || t === null) return null;
  const out = { k: t.termType, v: t.value, s: t.toString() };
  if (t.termType === "Literal") {
    if (t.language) out.l = t.language;
    else out.d = t.datatype.value;
  }
  return out;
}
