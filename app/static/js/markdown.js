/* Einfaches Markdown im Text: Zwischenüberschriften, Listen, Hinweiskästen, Codeblöcke und Auszeichnungen, dazu die Links aus links.js.
   **fett**, *kursiv*, ~~durchgestrichen~~, `Code` und [Text]{u rot auf-grau} für Unterstreichung und Farben. \* steht für das Zeichen selbst.
   Alles andere bleibt wörtlich stehen. HTML entsteht nur hier und immer aus maskiertem Text. Dieselben Regeln stehen in app/marks.py. */
const Markdown = {
  INKS: { tuerkis: T("Türkis"), gruen: T("Grün"), rot: T("Rot"), violett: T("Violett"), grau: T("Grau") },   // Farben dazu in design/theme.css
  TONES: { hinweis: "Hinweis", tipp: "Tipp", achtung: "Achtung" },
  // Absätze. Leerzeilen in einem Codeblock trennen nicht
  paras(text) {
    const out = []; let block = [], fence = "";
    for (const line of String(text || "").split("\n")) {
      const m = /^\s*(`{3,}|~{3,})/.exec(line);
      if (m) fence = fence ? m[1].startsWith(fence) ? "" : fence : m[1];
      if (line.trim() || fence) block.push(line);
      else if (block.length) { out.push(block.join("\n")); block = []; }
    }
    return block.length ? [...out, block.join("\n")] : out;
  },
  // Womit eine Zeile beginnen muss, damit sie mehr ist als Text. Ein \ davor hebt das auf
  START: /^\\*(?:#{1,6}\s|\s*(?:[-*•]|\d{1,4}[.)])\s|\s*(?:`{3}|~{3})|>)/,
  // Ein Absatz als Blöcke: { kind: "p" | "h" | "code", t }, { kind: "ul" | "ol", items, start } oder { kind: "note", tone, t }. n ist die erste Zeile
  blocks(p) {
    const out = [], lines = p.split("\n");
    for (let i = 0, n = 0; i < lines.length; n = ++i) {
      let line = lines[i]; const fence = /^\s*(`{3,}|~{3,})\s*([\w+#.-]*)/.exec(line), last = out.at(-1);
      if (fence) { const code = []; while (++i < lines.length && !lines[i].trim().startsWith(fence[1])) code.push(lines[i]); out.push({ kind: "code", t: code.join("\n"), lang: fence[2], n }); continue; }
      const h = /^#{1,6}\s+(.+)/.exec(line), li = /^\s*(?:([-*•])|(\d{1,4})[.)])\s+(.*)/.exec(line), tone = /^>\s*\[!(\w+)\]\s*$/.exec(line)?.[1].toLowerCase();
      if (h) out.push({ kind: "h", t: h[1], n });
      else if (tone && this.TONES[tone]) out.push({ kind: "note", tone, t: "", n });
      else if (line[0] === ">" && last?.kind === "note") last.t += (last.t && "\n") + line.replace(/^>\s?/, "");
      else if (li) { const kind = li[1] ? "ul" : "ol"; if (last?.kind === kind) last.items.push(li[3]); else out.push({ kind, items: [li[3]], start: +li[2] || 1, n }); }
      else if (last?.items && /^\s{2,}\S/.test(line)) last.items[last.items.length - 1] += "\n" + line.trim();
      else {
        if (line[0] === "\\" && this.START.test(line)) line = line.slice(1);
        if (last?.kind === "p") last.t += "\n" + line; else out.push({ kind: "p", t: line, n });
      }
    }
    return out;
  },
  // Stücke einer Zeile: { t, b: fett, i: kursiv, u: unterstrichen, s: durchgestrichen, m: Code, c: Farbe, g: Hintergrund, to: Linkziel, raw }
  pieces(text, on = {}) {
    const out = []; let at = 0, plain = "";
    const flush = () => { if (plain) out.push({ t: plain, ...on }); plain = ""; };
    const hit = re => { re.lastIndex = at; return re.exec(text); };
    const inner = (m, marks) => { flush(); out.push(...this.pieces(m[1], { ...on, ...marks })); at += m[0].length; };
    while (at < text.length) {
      const ch = text[at]; let m;
      if (ch === "\\" && (m = hit(/\\([*~`[\]]|\\(?=[*~`[\]\\]))/y))) { plain += m[1]; at += 2; }
      else if (ch === "`" && (m = hit(/`([^`\n]+)`/y))) { flush(); out.push({ t: m[1], ...on, m: 1 }); at += m[0].length; }
      else if (ch === "[" && (m = hit(this.LINK))) { flush(); out.push({ t: m[1], ...on, to: m[2], raw: m[0] }); at += m[0].length; }
      else if (ch === "[" && (m = hit(/\[((?:\\.|[^[\]\\\n]|\\|\[[^[\]\n]+\]\([^\s()]+\))+?)\]\{([a-z -]+)\}/y)) && this.names(m[2])) inner(m, this.names(m[2]));
      else if (ch === "*" && (m = hit(/\*\*\*(?=[^\s*])((?:\\.|[^\n])+?)(?<!\s)\*\*\*/y))) inner(m, { b: 1, i: 1 });
      else if (ch === "*" && (m = hit(/\*\*(?=\S)((?:\\.|[^\n])+?)(?<!\s)\*\*(?!\*(?!\*))/y))) inner(m, { b: 1 });
      else if (ch === "~" && (m = hit(/~~(?=\S)((?:\\.|[^\n])+?)(?<!\s)~~/y))) inner(m, { s: 1 });
      else if (ch === "*" && !/[\p{L}\p{N}_*]$/u.test(plain) && (m = hit(/\*(?=[^\s*])((?:\\.|[^*\n\\]|\\)+?)(?<!\s)\*(?![\p{L}\p{N}_*])/uy))) inner(m, { i: 1 });
      else { plain += ch; at++; }
    }
    flush();
    return out;
  },
  LINK: /\[([^[\]\n]+)\]\((#[\w-]+|(?:https?:\/\/|mailto:)[^\s()<>"]+)\)/y,
  // Was in den geschweiften Klammern steht. Unbekanntes macht aus der Stelle wieder gewöhnlichen Text
  names(list) {
    const on = {};
    for (const n of list.trim().split(/ +/)) {
      if (/^[bius]$/.test(n)) on[n] = 1; else if (Object.hasOwn(this.INKS, n)) on.c = n; else if (n.startsWith("auf-") && Object.hasOwn(this.INKS, n.slice(4))) on.g = n.slice(4); else return null;
    }
    return on;
  },
  // Ohne Auszeichnung, Links bleiben als [Text](Ziel) stehen, Codeblöcke wie sie sind. Für Suche, Chat und Vergleich
  bare(text) {
    let fence = "", note = false;
    return String(text).split("\n").map(line => {
      const m = /^\s*(`{3,}|~{3,})/.exec(line), open = fence;
      if (m) fence = fence ? m[1].startsWith(fence) ? "" : fence : m[1];
      if (m || open) return line;
      const tone = this.TONES[/^>\s*\[!(\w+)\]\s*$/.exec(line)?.[1].toLowerCase()];
      if (tone) { note = true; return `${tone}:`; }
      note &&= line[0] === ">";
      if (note) line = line.replace(/^>\s?/, ""); else if (line[0] === "\\" && this.START.test(line)) line = line.slice(1);
      return this.pieces(line).map(p => p.raw || p.t).join("");
    }).join("\n");
  },
  dress(p, html) {
    if (p.s) html = `<s>${html}</s>`;
    if (p.i) html = `<em>${html}</em>`;
    if (p.b) html = `<strong>${html}</strong>`;
    if (p.u) html = `<u>${html}</u>`;
    const names = [p.c && `ink-${p.c}`, p.g && `wash-${p.g}`].filter(Boolean).join(" ");
    return names ? `<span class="${names}">${html}</span>` : html;
  },
  inline: (text, b) => Markdown.pieces(text).map(p => Markdown.dress(p, p.m ? `<code>${Links.esc(p.t)}</code>` : p.to ? Links.html(p.raw, b) : Abbr.html(p.t, b))).join(""),
  code: text => `<div class="snippet"><pre class="code" tabindex="0">${Links.esc(text)}</pre><button type="button" class="copy" aria-label="${T("Code kopieren")}" title="${T("Code kopieren")}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 9h11v11H9zM15 9V4H4v11h5"/></svg></button></div>`,
  html: (p, b) => Markdown.blocks(p).map(x => x.kind === "h" ? `<h3 class="sub">${Markdown.inline(x.t, b && { ...b, seen: null })}</h3>` : x.kind === "code" ? Diagrams.is(x) ? Diagrams.html(x.t, b) : Markdown.code(x.t)
    : x.kind === "note" ? `<blockquote class="callout ${x.tone}"><b>${T.d(Markdown.TONES[x.tone])}</b><p class="text">${Markdown.inline(x.t, b)}</p></blockquote>`
    : x.items ? `<${x.kind}${x.kind === "ol" && x.start > 1 ? ` start="${x.start}"` : ""}>${x.items.map(i => `<li>${Markdown.inline(i, b)}</li>`).join("")}</${x.kind}>` : `<p class="text">${Markdown.inline(x.t, b)}</p>`).join("")
};
