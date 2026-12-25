/* LaTeX-Tabellen lesen und schreiben. Gelesen werden tabular, tabular*, tabularx und longtable mit
   multicolumn, multirow, booktabs, Farben und gängigen Textbefehlen. Unbekannte Befehle fallen weg, ihr Text bleibt;
   fromLatex nennt sie in dropped, damit nichts unbemerkt verloren geht. */
{
  // Farben 1–5 der App und die nächstliegenden LaTeX-Namen
  const COLORS = ["", "D5ECF5", "D5F2E3", "FFF1C4", "FCE1DE", "E6EAED"];
  const NAMES = [[/cyan|blue|teal/, 1], [/green|lime|olive/, 2], [/yellow|orange|brown/, 3], [/red|pink|magenta|purple|violet/, 4], [/gr[ae]y|black/, 5]];
  const near = (model, v) => {
    if (/^(?:HTML|rgb|RGB|gray)$/.test(model || "")) {
      const p = model === "HTML" ? v.match(/../g)?.map(h => parseInt(h, 16)) : model === "gray" ? [v * 255, v * 255, v * 255] : v.split(",").map(x => model === "rgb" ? x * 255 : +x);
      if (!p || p.length !== 3 || p.some(isNaN)) return 0;
      if (Math.min(...p) > 250) return 0;
      const spread = Math.max(...p) - Math.min(...p);
      if (spread < 12) return 5;
      const [r, g, b] = p;
      return r >= g && r >= b ? (g - b > (r - b) * .5 ? 3 : 4) : g >= b ? 2 : 1;
    }
    return /white/.test(v) && !/!/.test(v) ? 0 : NAMES.find(([re]) => re.test(v.toLowerCase()))?.[1] || 0;
  };
  // Ab s[i] === "{" bis zur passenden Klammer: [Inhalt, Position dahinter]
  const group = (s, i, open = "{", close = "}") => {
    while (/\s/.test(s[i] || "")) i++;
    if (s[i] !== open) return null;
    let d = 0;
    for (let k = i; k < s.length; k++) {
      if (s[k] === "\\") { k++; continue; }
      if (s[k] === open) d++; else if (s[k] === close && !--d) return [s.slice(i + 1, k), k + 1];
    }
    return null;
  };
  const args = (s, i, n) => { const out = []; for (let k = 0; k < n; k++) { const g = group(s, i); if (!g) return null; out.push(g[0]); i = g[1]; } return [out, i]; };
  const ACCENT = { '"': "\u0308", "'": "\u0301", "`": "\u0300", "^": "\u0302", "~": "\u0303", c: "\u0327", v: "\u030c" };
  const SIGN = { ss: "ß", ldots: "…", dots: "…", textbackslash: "\\", textasciitilde: "~", textasciicircum: "^", textbar: "|", textless: "<", textgreater: ">", euro: "€", texteuro: "€", EUR: "€", textdegree: "°", times: "×", pm: "±", leq: "≤", le: "≤", geq: "≥", ge: "≥", neq: "≠", approx: "≈", rightarrow: "→", to: "→", leftarrow: "←", Rightarrow: "⇒", checkmark: "✓", cdot: "·", bullet: "•", textbullet: "•", alpha: "α", beta: "β", gamma: "γ", delta: "δ", Delta: "Δ", mu: "µ", sigma: "σ", Sigma: "Σ", infty: "∞", quad: " ", qquad: " ", AE: "Æ", ae: "æ", o: "ø", O: "Ø", aa: "å", AA: "Å", S: "§", glqq: "„", grqq: "“", glq: "‚", grq: "‘", flqq: "«", frqq: "»", newline: "\n", linebreak: "\n", par: "\n" };
  const QUIET = new Set(["centering", "raggedright", "raggedleft", "arraybackslash", "small", "footnotesize", "scriptsize", "tiny", "normalsize", "large", "Large", "noindent", "strut", "relax", "left", "right", "displaystyle", "hfill", "protect", "leavevmode", "itshape", "sffamily", "rmfamily", "normalfont", "selectfont", "xspace", "null"]);
  const KEEP = new Set(["emph", "textit", "textsf", "textrm", "textnormal", "text", "mathrm", "mbox", "hbox", "textsc", "underline", "textsl", "textup", "mathit", "ensuremath", "textmd", "operatorname"]);

  Tables.fromLatex = source => {
    const dropped = new Set(), src = source.replace(/\r\n?/g, "\n").replace(/(^|[^\\])((?:\\\\)*)%[^\n]*\n?\s*/g, "$1$2");
    const start = /\\begin\{(tabular\*?|tabularx|longtable)\}/.exec(src);
    if (!start) return { table: null, dropped: [], error: T("Keine Tabelle gefunden. Erwartet wird {a} … {b}.", { a: "\\begin{tabular}", b: "\\end{tabular}" }) };
    let i = start.index + start[0].length;
    if (start[1] === "tabular*" || start[1] === "tabularx") i = group(src, i)?.[1] ?? i;
    i = group(src, i, "[", "]")?.[1] ?? i;
    const spec = group(src, i);
    if (!spec) return { table: null, dropped: [], error: T("Die Spaltenangabe hinter {a} fehlt oder ist nicht geschlossen.", { a: `\\begin{${start[1]}}` }) };
    const end = src.indexOf(`\\end{${start[1]}}`, spec[1]);
    if (end < 0) return { table: null, dropped: [], error: T("{a} fehlt.", { a: `\\end{${start[1]}}` }) };

    // Zellinhalt in Text; cell sammelt Ausrichtung, Fett, Farbe
    const text = (s, cell) => {
      let out = "", k = 0;
      while (k < s.length) {
        const ch = s[k];
        if (ch === "{" ) { const g = group(s, k); if (g) { out += text(g[0], cell); k = g[1]; continue; } k++; continue; }
        if (ch === "}" || ch === "$") { k++; continue; }
        if (ch === "~") { out += "\u00a0"; k++; continue; }
        if (ch === "\n") { out += " "; k++; continue; }
        if (s.startsWith("---", k)) { out += "—"; k += 3; continue; }
        if (s.startsWith("--", k)) { out += "–"; k += 2; continue; }
        if (s.startsWith("``", k)) { out += "“"; k += 2; continue; }
        if (s.startsWith("''", k)) { out += "”"; k += 2; continue; }
        if (s.startsWith('"`', k)) { out += "„"; k += 2; continue; }
        if (s.startsWith("\"'", k)) { out += "“"; k += 2; continue; }
        if (ch !== "\\") { out += ch; k++; continue; }
        const nx = s[k + 1];
        if (nx === "\\") { out += "\n"; k += 2; k = group(s, k, "[", "]")?.[1] ?? k; continue; }
        if (nx && "&%_#${}".includes(nx)) { out += nx; k += 2; continue; }
        if (nx && ACCENT[nx] && !/[a-z]/.test(nx)) { const g = group(s, k + 2), base = g ? g[0].replace("\\i", "i") : s[k + 2] || ""; out += (base[0] || "") .concat(ACCENT[nx]).normalize("NFC") + base.slice(1); k = g ? g[1] : k + 3; continue; }
        if (nx && ",;:! /()[]-@".includes(nx)) { if (", ;:".includes(nx)) out += " "; k += 2; continue; }
        const m = /^\\([a-zA-Z]+)\*?/.exec(s.slice(k));
        if (!m) { k++; continue; }
        const name = m[1]; k += m[0].length;
        if ((name === "c" || name === "v") && group(s, k)) { const g = group(s, k); out += (g[0] + ACCENT[name]).normalize("NFC"); k = g[1]; continue; }
        if (name === "textbf" || name === "mathbf") { const g = group(s, k); if (g) { const inner = text(g[0], cell); if (!out.trim() && !s.slice(g[1]).replace(/\\[a-zA-Z]+|\s/g, "")) cell.b = 1; out += inner; k = g[1]; } continue; }
        if (name === "bfseries" || name === "bf") { cell.b = 1; while (s[k] === " ") k++; continue; }
        if (name === "texttt" || name === "ttfamily" || name === "verb") { const g = group(s, k); cell.m = 1; if (g) { out += text(g[0], cell); k = g[1]; } continue; }
        if (name === "cellcolor" || name === "rowcolor" || name === "columncolor") {
          const o = group(s, k, "[", "]"), g = group(s, o?.[1] ?? k);
          if (g) { cell[name === "rowcolor" ? "row" : "f"] = near(o?.[0], g[0]); k = g[1]; } continue;
        }
        if (name === "color" || name === "textcolor" || name === "fontsize") { dropped.add("\\" + name); const o = group(s, k, "[", "]"), g = group(s, o?.[1] ?? k); if (g) k = g[1]; continue; }
        if (name === "href") { const a = args(s, k, 2); if (a) { const t = text(a[0][1], cell).replace(/[[\]\n]/g, " "), u = a[0][0].replace(/\\([%#&_~])/g, "$1").replace(/[()<>"\s]/g, c => "%" + c.charCodeAt(0).toString(16).toUpperCase()); out += /^(https?:\/\/|mailto:)/.test(u) ? `[${t}](${u})` : t; k = a[1]; } continue; }
        if (name === "url") { const g = group(s, k); if (g) { out += g[0]; k = g[1]; } continue; }
        if (name === "makecell" || name === "thead" || name === "shortstack") { const o = group(s, k, "[", "]"), g = group(s, o?.[1] ?? k); if (g) {
          // Jede Zeile hat ihren eigenen Befehl; fett ist die Zelle nur, wenn es alle Zeilen sind
          const parts = [""]; let d = 0;
          for (let q = 0; q < g[0].length; q++) { const x = g[0][q]; if (x === "\\" ) { if (!d && g[0][q + 1] === "\\") { parts.push(""); q++; continue; } parts[parts.length - 1] += x + (g[0][++q] ?? ""); continue; } if (x === "{") d++; if (x === "}") d--; parts[parts.length - 1] += x; }
          const own = parts.map(x => { const c = {}; return [text(x.trim(), c), c]; }), full = own.filter(([x]) => x.trim());
          out += own.map(([x]) => x).join("\n"); k = g[1];
          if (full.length && full.every(([, c]) => c.b)) cell.b = 1;
          if (full.some(([, c]) => c.m)) cell.m = 1;
        } continue; }
        if (name === "parbox") { let o = k; for (let q; q = group(s, o, "[", "]");) o = q[1]; const a = args(s, o, 2); if (a) { out += text(a[0][1], cell); k = a[1]; } continue; }
        if (name === "item") { out += (out.trim() ? "\n" : "") + "• "; k = group(s, k, "[", "]")?.[1] ?? k; while (/\s/.test(s[k] || "")) k++; continue; }
        if (name === "rotatebox" || name === "scalebox") { dropped.add("\\" + name); let o = group(s, k, "[", "]")?.[1] ?? k; const a = args(s, o, 2); if (a) { out += text(a[0][1], cell); k = a[1]; } continue; }
        if (name === "frac") { const a = args(s, k, 2); if (a) { out += `${text(a[0][0], cell)}/${text(a[0][1], cell)}`; k = a[1]; } continue; }
        if (["vspace", "hspace", "label", "rule", "fontfamily", "setlength", "phantom", "vphantom", "hphantom"].includes(name)) { const g = group(s, k); if (g) k = g[1]; if (name === "rule" || name === "setlength") k = group(s, k)?.[1] ?? k; continue; }
        if (SIGN[name] !== undefined) { out += SIGN[name]; if (s.startsWith("{}", k)) k += 2; else if (s[k] === " " && /\p{L}$/u.test(SIGN[name])) k++; continue; }
        if (QUIET.has(name)) { while (s[k] === " ") k++; continue; }
        if (!KEEP.has(name)) { dropped.add("\\" + name); k = group(s, k, "[", "]")?.[1] ?? k; }
      }
      return out;
    };
    const clean = t => t.replace(/[ \t]+/g, " ").replace(/ *\n */g, "\n").trim();

    // Spaltenangabe
    const cols = [], unit = { cm: 1, mm: .1, in: 2.54, pt: .0351, em: .35, ex: .15 };
    const readSpec = (s, into) => {
      for (let k = 0; k < s.length;) {
        const ch = s[k];
        if (ch === "*") { const a = args(s, k + 1, 2); if (!a) break; for (let n = Math.min(+a[0][0] || 0, 100); n--;) readSpec(a[0][1], into); k = a[1]; continue; }
        if (">@!<".includes(ch)) { const g = group(s, k + 1); if (!g) break; if (ch === ">") into.next = g[0]; k = g[1]; continue; }
        if (/[a-zA-Z]/.test(ch)) {
          const c = { a: ch === "c" || ch === "C" ? "c" : ch === "r" || ch === "R" || ch === "S" ? "r" : "" }; k++;
          const o = ch === "S" || ch === "D" ? group(s, k, "[", "]") : null; if (o) k = o[1];
          const g = group(s, k);
          if (g && /[pmbLCRwW]/.test(ch)) { const m = /^([\d.]*)\s*(\\(?:text|line|column)width|\\hsize|[a-z]{2})/.exec(g[0].trim()); if (m) c.w = m[2][0] === "\\" ? (m[1] === "" ? 1 : +m[1]) * 16 : m[1] * (unit[m[2]] || 0); k = g[1]; }
          if (into.next) { if (/\\centering/.test(into.next)) c.a = "c"; if (/\\raggedleft/.test(into.next)) c.a = "r"; if (/\\bfseries/.test(into.next)) c.b = 1; if (/\\ttfamily/.test(into.next)) c.m = 1; const f = /\\columncolor(?:\[(\w+)\])?\{([^}]*)\}/.exec(into.next); if (f) c.f = near(f[1], f[2]); into.next = ""; }
          into.push(c); continue;
        }
        k++;
      }
      return into;
    };
    readSpec(spec[0], cols);

    // Körper in Zeilen und Zellen schneiden; Linien und Kopfende merken
    const body = src.slice(spec[1], end), g = []; let caption = "", head = 0, cells = [""], depth = 0, seen = 0, rowFill = 0, titled = false;
    const rowsDone = () => g.length;
    // Hinter \caption{…} beendet \\ keine Zeile; am Schluss zählt nur, was noch Inhalt hat
    const finish = last => {
      const none = cells.length === 1 && !cells[0].trim();
      if (none && (last || titled)) { cells = [""]; titled = false; return; }
      titled = false;
      const row = g[g.length] = [];
      for (const raw of cells) {
        let s = raw.trim(), base = cols[row.length] || {}, cell = { t: "", c: 1, r: 1, a: base.a, b: base.b, m: base.m, f: base.f };
        for (let again = true; again;) {
          again = false; let m;
          if (m = /^\\multicolumn/.exec(s)) { const a = args(s, m[0].length, 3); if (a) { const sp = readSpec(a[0][1], [])[0] || {}; cell.c = Math.max(1, Math.min(+a[0][0] || 1, 60)); cell.a = sp.a; if (sp.b) cell.b = 1; s = a[0][2].trim() + s.slice(a[1]); again = true; } }
          else if (m = /^\\multirow/.exec(s)) {
            let k = m[0].length; k = group(s, k, "[", "]")?.[1] ?? k;
            const n = group(s, k); if (!n) break; k = n[1]; k = group(s, k, "[", "]")?.[1] ?? k;
            const w = group(s, k); if (w) k = w[1]; else if (s[k] === "*" || s[k] === "=") k++; else break;
            k = group(s, k, "[", "]")?.[1] ?? k;
            const t = group(s, k); if (!t) break;
            if (+n[0] < 0) dropped.add(T("{a} mit negativer Zeilenzahl", { a: "\\multirow" })); else cell.r = Math.max(1, +n[0] || 1);
            s = t[0].trim() + s.slice(t[1]); again = true;
          }
          else if (m = /^\\(cellcolor|rowcolor)/.exec(s)) { const o = group(s, m[0].length, "[", "]"), c = group(s, o?.[1] ?? m[0].length); if (!c) break; if (m[1] === "rowcolor") rowFill = near(o?.[0], c[0]); else cell.f = near(o?.[0], c[0]); s = s.slice(c[1]).trim(); again = true; }
        }
        cell.t = clean(text(s, cell));
        if (cell.row) rowFill = cell.row; delete cell.row;
        row.push(cell); for (let n = 1; n < cell.c; n++) row.push(null);
      }
      if (rowFill) for (const c of row) if (c && !c.f) c.f = rowFill;
      rowFill = 0; cells = [""];
    };
    for (let k = 0; k < body.length;) {
      const ch = body[k], add = s => { cells[cells.length - 1] += s; };
      if (ch === "{") depth++; if (ch === "}") depth--;
      if (!depth && ch === "&") { cells.push(""); k++; continue; }
      if (!depth && ch === "\\") {
        const s = body.slice(k), rule = /^\\(hline|toprule|midrule|bottomrule|specialrule|cline|cmidrule|addlinespace|noalign|endfirsthead|endhead|endfoot|endlastfoot|tabularnewline|caption|label|morecmidrules|hhline|rowcolors)(?![a-zA-Z])/.exec(s);
        if (s.startsWith("\\begin{")) { const e = /^\\begin\{([^}]*)\}/.exec(s); const z = e && body.indexOf(`\\end{${e[1]}}`, k); if (z > 0) { dropped.add(`\\begin{${e[1]}}`); add(body.slice(k + e[0].length, z).replace(/\\\\/g, "\\newline ").replace(/&/g, " ")); k = z + `\\end{${e[1]}}`.length; continue; } }
        if (s.startsWith("\\\\") || rule?.[1] === "tabularnewline") { k += rule ? rule[0].length : 2; if (body[k] === "*") k++; const o = /^\s*\[[^\]]*\]/.exec(body.slice(k)); if (o) k += o[0].length; finish(); continue; }
        if (rule && !cells.slice(1).length && !cells[0].trim()) {
          const name = rule[1]; k += rule[0].length;
          if (name === "endfirsthead") { head = rowsDone(); seen = 2; }
          if (name === "endhead") { if (seen === 2) g.length = head; else head = rowsDone(); seen = 2; }
          if (name === "endfoot" || name === "endlastfoot") { g.length = Math.min(g.length, head); }
          if (name === "midrule" && seen < 2 && !head) head = rowsDone();
          if (name === "hline" && !seen && !head && rowsDone()) { head = rowsDone(); }
          if (name === "caption") { const o = group(body, k, "[", "]"), c = group(body, o?.[1] ?? k); if (c) { if (!caption) caption = clean(text(c[0], {})); k = c[1]; } titled = true; continue; }
          for (let o; o = group(body, k, "[", "]") || group(body, k, "(", ")");) k = o[1];
          for (let n = { cline: 1, cmidrule: 1, noalign: 1, label: 1, specialrule: 3, hhline: 1, rowcolors: 3 }[name] || 0; n--;) k = group(body, k)?.[1] ?? k;
          continue;
        }
        add(body.slice(k, k + 2)); k += 2; continue;
      }
      add(ch); k++;
    }
    finish(true);
    if (!g.length) return { table: null, dropped: [], error: T("Die Tabelle enthält keine Zeilen.") };
    const out = /\\caption(?:\[[^\]]*\])?/.exec(src.slice(0, start.index) + src.slice(end));
    if (!caption && out) { const all = src.slice(0, start.index) + src.slice(end), c = group(all, out.index + out[0].length); if (c) caption = clean(text(c[0], {})); }
    // multirow: die Plätze darunter sind in LaTeX leere Zellen
    g.forEach((r, i) => r.forEach((c, j) => { if (c?.r > 1) { c.r = Math.min(c.r, g.length - i); for (let a = 1; a < c.r; a++) for (let b = 0; b < c.c; b++) if (g[i + a]) { const x = g[i + a][j + b]; if (x?.t) dropped.add(T("Text unter {a} („{b}“)", { a: "\\multirow", b: x.t })); g[i + a][j + b] = null; } } }));
    const n = Math.max(...g.map(r => r.length)), w = cols.length === n && cols.every(c => c.w > 0) ? Tables.share(cols.map(c => c.w)) : [];
    const wide = /\\begin\{(landscape|sidewaystable\*?)\}/.test(src);
    return { table: Tables.norm({ caption, head, widths: w, wide, rows: g.map(r => Array.from(r, c => c === undefined ? Tables.cell() : c)) }), dropped: [...dropped] };
  };

  const ESC = { "\\": "\\textbackslash{}", "&": "\\&", "%": "\\%", "$": "\\$", "#": "\\#", _: "\\_", "{": "\\{", "}": "\\}", "~": "\\textasciitilde{}", "^": "\\textasciicircum{}", "\u00a0": "~", "<": "\\textless{}", ">": "\\textgreater{}", "|": "\\textbar{}", "…": "\\ldots{}", "€": "\\texteuro{}", "→": "$\\rightarrow$", "≤": "$\\leq$", "≥": "$\\geq$", "≠": "$\\neq$", "×": "$\\times$", "✓": "$\\checkmark$" };
  const lit = s => s.replace(/[\\&%$#_{}~^\u00a0<>|…€→≤≥≠×✓]/g, c => ESC[c]);
  // Links auf Abschnitte haben in LaTeX kein Ziel und werden normaler Text
  const say = s => Links.parse(s).map(p => p.to && p.to[0] !== "#" ? `\\href{${p.to.replace(/[%#&_]/g, "\\$&")}}{${lit(p.t)}}` : lit(p.t)).join("");
  Tables.toLatex = t => {
    const n = t.rows[0].length, need = new Set(["booktabs"]), side = c => c.a || "l", long = t.rows.length > 40;
    // Ausrichtung der Spalte ist die häufigste ihrer Inhaltszellen, Abweichungen stehen als multicolumn an der Zelle
    const col = Array.from({ length: n }, (_, j) => { const k = { l: 0, c: 0, r: 0 }; for (const r of t.rows.slice(t.head)) if (r[j] && !r[j].c) k[side(r[j])]++; return Object.entries(k).sort((a, b) => b[1] - a[1])[0][0]; });
    const width = (j, k = 1) => (t.widths.slice(j, j + k).reduce((a, b) => a + b, 0) * .0094).toFixed(3) + "\\linewidth";
    const kind = (a, w) => w ? (need.add("array"), `${a === "l" ? ">{\\raggedright\\arraybackslash}" : a === "c" ? ">{\\centering\\arraybackslash}" : ">{\\raggedleft\\arraybackslash}"}p{${w}}`) : a;
    const spec = col.map((a, j) => kind(a, t.widths.length && width(j))).join("");
    const row = (r, i) => {
      const out = [];
      for (let j = 0; j < n;) {
        const c = r[j];
        if (!c) { const [a, b] = Tables.origin(t.rows, i, j), o = t.rows[a][b], k = o.c || 1; const f = o.f ? `\\cellcolor[HTML]{${COLORS[o.f]}}` : ""; out.push(k > 1 ? `\\multicolumn{${k}}{${kind(side(o), t.widths.length && width(j, k))}}{${f}}` : f); j += k; continue; }
        let s = c.t.split("\n").map(say);
        const mark = x => { if (c.m) x = `\\texttt{${x}}`; if (c.b) x = `\\textbf{${x}}`; return x; };
        if (s.length > 1) { need.add("makecell"); s = `\\makecell[${side(c)}]{${s.map(x => x && mark(x)).join(" \\\\ ")}}`; } else s = s[0] && mark(s[0]);
        if (c.r) { need.add("multirow"); s = `\\multirow{${c.r}}{${t.widths.length && !c.c ? "=" : "*"}}{${s}}`; }
        if (c.f) { need.add("[table]{xcolor}"); s = `\\cellcolor[HTML]{${COLORS[c.f]}}${s}`; }
        if (c.c || side(c) !== col[j]) s = `\\multicolumn{${c.c || 1}}{${kind(side(c), t.widths.length && width(j, c.c || 1))}}{${s}}`;
        out.push(s); j += c.c || 1;
      }
      return "  " + out.join(" & ") + " \\\\";
    };
    const body = t.rows.map(row), cap = t.caption ? `\\caption{${say(t.caption)}}` : "", head = body.slice(0, t.head), rest = body.slice(t.head);
    if (/\\href\{/.test(body.join("") + cap)) need.add("hyperref");
    if (/\\texteuro/.test(body.join("") + cap)) need.add("textcomp");
    if (/[„‚«»]/.test(body.join("") + cap)) need.add("[T1]{fontenc}");
    if (/\\checkmark/.test(body.join("") + cap)) need.add("amssymb");
    let lines;
    if (long) { need.add("longtable"); lines = [`\\begin{longtable}{${spec}}`, ...(cap ? [cap + " \\\\"] : []), "\\toprule", ...head, ...(t.head ? ["\\midrule", "\\endhead"] : []), ...rest, "\\bottomrule", "\\end{longtable}"]; }
    else lines = ["\\begin{table}[htbp]", "\\centering", ...(cap ? [cap] : []), `\\begin{tabular}{${spec}}`, "\\toprule", ...head, ...(t.head ? ["\\midrule"] : []), ...rest, "\\bottomrule", "\\end{tabular}", "\\end{table}"];
    if (t.wide) { need.add("pdflscape"); lines = ["\\begin{landscape}", ...lines, "\\end{landscape}"]; }
    return [...[...need].map(p => `% \\usepackage${p[0] === "[" ? p : `{${p}}`}`), ...lines].join("\n");
  };
}
