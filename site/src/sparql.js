// What the explorer refuses to run, decided before the engine sees the text.
//
// usesService is a line-for-line port of kglab.serve.uses_service, and a test runs both on the same generated
// queries: the browser and the Python server refuse exactly the same text. It matters here because Oxigraph in
// the browser runs "SERVICE SILENT <x> { ... }" as an empty match and returns a row, an answer that would look
// real; refusing the keyword outright means a federated query never produces anything.

// Everything that is not SPARQL code: escapes in prefixed names (PN_LOCAL_ESC, so ex:a\' opens no string),
// string literals (long forms first), IRI references and comments.
const NOT_CODE = new RegExp(
  [
    String.raw`\\[_~.\-!$&'()*+,;=/?#@%]`,
    String.raw`'''(?:[^'\\]|\\[\s\S]|'(?!''))*'''`,
    String.raw`"""(?:[^"\\]|\\[\s\S]|"(?!""))*"""`,
    String.raw`'(?:[^'\\\n\r]|\\[\s\S])*'`,
    String.raw`"(?:[^"\\\n\r]|\\[\s\S])*"`,
    String.raw`<[^<>"{}|^${"`"}\\\x00-\x20]*>`,
    String.raw`#[^\n\r]*`,
  ].join("|"),
  "gu",
);
// The keyword, not a variable (?service), a prefixed name (service:x, ex:service) or part of a longer name.
// Python's \w is Unicode-aware; \p{L}\p{N}_ is the same class here.
const W = String.raw`\p{L}\p{N}_`;
const SERVICE = new RegExp(String.raw`(?<![${W}?$:.\-])service(?![${W}:.\-])`, "iu");
// SPARQL code-point escapes, which the parser decodes before it tokenises: a keyword can be spelt with them.
const ESCAPE = /\\u([0-9A-Fa-f]{4})|\\U([0-9A-Fa-f]{8})/g;

function decode(match, four, eight) {
  const code = parseInt(four || eight, 16);
  return code <= 0x10ffff ? String.fromCodePoint(code) : match;
}

export function usesService(text) {
  return [text, text.replace(ESCAPE, decode)].some((t) => SERVICE.test(t.replace(NOT_CODE, " ")));
}

// FROM <iri> (not FROM NAMED): here the default graph is the union of every graph, which FROM does not change.
const FROM = new RegExp(String.raw`(?<![${W}?$:.\-])from(?![${W}:.\-])(?!\s*named(?![${W}:.\-]))`, "iu");
export function usesFrom(text) {
  return FROM.test(text.replace(NOT_CODE, " "));
}
export const FROM_NOTE = "FROM is not applied here: the default graph is the union of every graph. Use GRAPH <iri> { … } to read one graph.";

// The SPARQL 1.1 Update operations. Anything else that is not a query goes to the parser, which says what is wrong.
const UPDATE_FORMS = new Set(["insert", "delete", "load", "clear", "drop", "create", "add", "move", "copy", "with"]);

// The query form after the prologue (PREFIX and BASE lines), read with strings, IRIs and comments blanked.
export function queryForm(text) {
  const code = text.replace(NOT_CODE, " ");
  const m = /^\s*(?:(?:PREFIX\s+[^\s:]*:|BASE)\s*)*([A-Za-z]+)/iu.exec(code);
  return m ? m[1].toLowerCase() : "";
}

// A sentence saying why the text is not run, or "" when it may run. The engine's query parser cannot run an
// update in any case; this gives the reason in words before it tries.
export function refusal(text) {
  if (usesService(text)) {
    return "Federated queries (SERVICE) are not run: this graph is queried offline, in your browser, and a remote endpoint could not be traced to a source file.";
  }
  const form = queryForm(text);
  if (form && UPDATE_FORMS.has(form)) {
    return `Only queries run here (SELECT, ASK, CONSTRUCT, DESCRIBE). "${form.toUpperCase()}" would change the graph, and this copy of it is read-only.`;
  }
  return "";
}

// Prefixed names the text uses (kgl:Project, dct:title) without a PREFIX line for them, in order of first use.
// Strings, IRIs and comments are blanked first, so <http://x> or "12:30" never count as a use.
const DECLARED = /PREFIX\s+([^\s:]*):/giu;
const USED = new RegExp(String.raw`(?<![${W}?$:.\-])([A-Za-z][${W}\-.]*)?:(?![/:])`, "gu");
export function undeclaredPrefixes(text) {
  const code = text.replace(NOT_CODE, " ");
  const declared = new Set([...code.matchAll(DECLARED)].map((m) => m[1]));
  const out = [];
  for (const m of code.replace(DECLARED, " ").matchAll(USED)) {
    const name = m[1] || "";
    if (!declared.has(name) && !out.includes(name)) out.push(name);
  }
  return out;
}

// The text with a PREFIX line put in front for each undeclared prefix the page knows ([name:, namespace] pairs),
// and the names added. A prefix the page does not know is left for the parser, and the page names it.
export function withKnownPrefixes(text, known) {
  const table = new Map(known.map(([p, ns]) => [p.replace(/:$/, ""), ns]));
  const added = undeclaredPrefixes(text).filter((name) => table.has(name));
  if (!added.length) return { text, added };
  return { text: added.map((name) => `PREFIX ${name}: <${table.get(name)}>\n`).join("") + text, added };
}

// SELECT * leaves the column order to the engine, which sorts the names (o, p, s). The order a reader expects is
// the order the pattern first names them: this gives that order for vars, or null when the query names its columns.
export function starOrder(text, vars) {
  const code = text.replace(NOT_CODE, " ");
  if (!/\bSELECT\s+(?:(?:DISTINCT|REDUCED)\s+)?\*/iu.test(code)) return null;
  const at = (v) => {
    const m = new RegExp(String.raw`[?$]${v.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![${W}])`, "u").exec(code);
    return m ? m.index : Infinity;
  };
  return [...vars].map((v, i) => [v, i, at(v)]).sort((a, b) => a[2] - b[2] || a[1] - b[1]).map(([v]) => v);
}
