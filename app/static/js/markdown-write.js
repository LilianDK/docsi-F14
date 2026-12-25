/* Der Rückweg zu markdown.js: aus formatiertem Text wieder die gespeicherte Schreibweise machen.
   Eine Zeile ist { kind: "p" | "h" | "code" | "ul" | "ol" | "note", runs, lang, tone, start }, runs sind Stücke wie in Markdown.pieces.
   Jede Zeile wird zur Probe zurückgelesen. So geht nichts verloren, auch wenn jemand Sternchen oder Klammern als Text schreibt. */
{
  const MARKS = ["b", "i", "u", "s", "m", "c", "g", "to"];
  const like = (a, b) => MARKS.every(k => (a[k] || "") === (b[k] || ""));
  const clean = r => { const o = { t: r.t }; for (const k of MARKS) if (r[k]) o[k] = r[k]; return o; };
  // Gleiche Nachbarn zusammenziehen, Leeres weglassen
  const merge = runs => runs.reduce((out, r) => { if (!r.t) return out; const last = out.at(-1); if (last && like(last, r)) last.t += r.t; else out.push(clean(r)); return out; }, []);

  // Leerraum am Rand einer Auszeichnung gehört nicht dazu: **fett **und wird zu **fett** und
  function trim(runs) {
    const parts = runs.flatMap(r => r.m || r.to ? [r] : r.t.split(/^(\s+)|(\s+)$/).filter(Boolean).map(t => ({ ...r, t })));
    const solid = (i, step) => { for (i += step; parts[i]; i += step) if (parts[i].t.trim()) return parts[i]; return {}; };
    return merge(parts.map((r, i) => {
      if (r.t.trim()) return r;
      const a = solid(i, -1), b = solid(i, 1), o = { t: r.t };
      for (const k of ["b", "i", "u", "s", "c", "g"]) if (r[k] && a[k] === r[k] && b[k] === r[k]) o[k] = r[k];
      return o;
    }));
  }
  const SIGN = { b: "**", i: "*", s: "~~" }, look = r => [r.u && "u", r.c, r.g && "auf-" + r.g].filter(Boolean).join(" ");
  const core = (r, lit) => r.m ? "`" + r.t + "`" : r.to ? `[${r.t}](${r.to})` : lit(r.t);
  // Verschachteln: außen steht, was am weitesten reicht
  function nest(runs, lit) {
    let out = "";
    for (let i = 0; i < runs.length;) {
      const r = runs[i], reach = same => { let e = i + 1; while (e < runs.length && same(runs[e])) e++; return e; };
      const ways = [...Object.keys(SIGN).filter(k => r[k]).map(k => [reach(x => x[k]), k]), ...(look(r) ? [[reach(x => look(x) === look(r)), "look"]] : [])].sort((a, b) => b[0] - a[0]);
      if (!ways.length) { out += core(r, lit); i++; continue; }
      const [end, k] = ways[0], part = runs.slice(i, end);
      out += k === "look" ? `[${nest(part.map(x => ({ ...x, u: 0, c: 0, g: 0 })), lit)}]{${look(r)}}` : SIGN[k] + nest(part.map(x => ({ ...x, [k]: 0 })), lit) + SIGN[k];
      i = end;
    }
    return out;
  }
  // Notlösung für verzwickte Stellen: jedes Stück für sich
  const single = (runs, lit) => runs.map(r => { const all = [r.b && "b", r.i && "i", r.s && "s", look(r)].filter(Boolean).join(" "); return all ? `[${core(r, lit)}]{${all}}` : core(r, lit); }).join("");
  // Ein \ am Ende eines Stücks wartet als END, denn erst das folgende Zeichen entscheidet, ob es verdoppelt werden muss
  const END = "\uE000", plain = t => t, safe = t => t.replace(/\\$/, END).replace(/[*~`[\]]|\\(?=[*~`[\]\\\uE000])/g, "\\$&");
  const settle = s => s.replace(/\uE000(?=([*~`[\]\\\uE000])?)/g, (_, next) => next ? "\\\\" : "\\");

  function line(runs) {
    runs = trim(merge(runs.map(r => ({ ...r, ...(r.m && /[`]/.test(r.t) && { m: 0 }), ...(r.to && { t: r.t.replace(/[[\]]/g, "") || r.to, m: 0 }) }))));
    const good = s => { const back = merge(Markdown.pieces(s)); return back.length === runs.length && back.every((r, i) => r.t === runs[i].t && like(r, runs[i])); };
    for (const [way, lit] of [[nest, plain], [nest, safe], [single, safe]]) { const s = settle(way(runs, lit)); if (good(s)) return s; }
    // Code mit Klammern kann keine Farbe tragen, dann zählt der Code
    return runs.some(r => r.m && (r.b || r.i || r.s || look(r))) ? line(runs.map(r => r.m ? { t: r.t, m: 1 } : r)) : settle(nest(runs.map(r => ({ t: r.t, to: r.to })), safe));
  }
  // Stücke an Zeilenumbrüchen teilen
  const split = runs => { const out = [[]]; for (const r of runs) r.t.split("\n").forEach((t, i) => { if (i) out.push([]); if (t) out.at(-1).push({ ...r, t }); }); return out; };
  const text = runs => runs.map(r => r.t).join("");

  // Aufeinanderfolgende Listenpunkte sind eine Zeile je Punkt und werden zusammen übergeben
  Markdown.write = lines => {
    const x = lines[0], rows = split(x.runs);
    if (x.kind === "code") {
      const t = text(x.runs), fence = "`".repeat(Math.max(3, ...(t.match(/^\s*`{3,}/gm) || []).map(f => f.trim().length + 1)));
      return `${fence}${x.lang || ""}\n${t ? t + "\n" : ""}${fence}`;
    }
    if (x.kind === "h") { const s = line(rows.flatMap((r, i) => i ? [{ t: " " }, ...r] : r)).trim(); return s && `### ${s}`; }
    if (x.kind === "note") return text(x.runs).trim() && `> [!${x.tone.toUpperCase()}]\n${rows.map(r => `> ${line(r)}`.trimEnd()).join("\n")}`;
    if (x.kind === "p") return rows.map(r => { const s = line(r).trimEnd(); return Markdown.START.test(s) ? "\\" + s : s; }).join("\n").replace(/^\n+|\n+$/g, "");
    let n = x.start || 1;
    return lines.map(l => split(l.runs).map(line).map(s => s.trim()).filter(Boolean).join("\n  ")).filter(Boolean).map(s => `${x.kind === "ul" ? "-" : `${n++}.`} ${s}`).join("\n");
  };
  Markdown.merge = merge;
}
