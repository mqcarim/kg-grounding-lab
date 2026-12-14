// The canonical form of a result table, computed the same way in the browser and by `kglab site`
// (kglab.site.canonical_rows): one line per row, cells in column order as N-Triples terms ("" when unbound),
// separated by tabs, lines sorted. A column named "graphs" holds a space-separated list whose order the engine
// does not fix, so it is written as its items, sorted, instead of as a term. Equal digests mean the browser computed the same answer as the
// Python build.

export function canonicalLines(vars, rows) {
  const lines = rows.map((row) =>
    row
      .map((cell, i) => {
        if (!cell) return "";
        if (vars[i] === "graphs" && cell.k === "Literal") {
          return cell.v.split(" ").sort(byCodePoint).join(" ");
        }
        return cell.s;
      })
      .join("\t"),
  );
  return lines.sort(byCodePoint);
}

// Python sorts strings by code point; JavaScript's default sort compares UTF-16 units, which differ above U+FFFF.
export function byCodePoint(a, b) {
  const x = [...a];
  const y = [...b];
  const n = Math.min(x.length, y.length);
  for (let i = 0; i < n; i++) {
    const d = x[i].codePointAt(0) - y[i].codePointAt(0);
    if (d !== 0) return d;
  }
  return x.length - y.length;
}

export async function digest(vars, rows) {
  const text = canonicalLines(vars, rows).join("\n");
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
