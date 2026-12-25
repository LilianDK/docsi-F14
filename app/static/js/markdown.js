/* Einfaches Markdown im Text: Zwischenüberschriften, Listen, **fett**, `Code` und Codeblöcke, dazu die Links aus links.js.
   Alles andere bleibt wörtlich stehen. HTML entsteht nur hier und immer aus maskiertem Text. */
const Markdown = {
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
  // Ein Absatz als Blöcke: { kind: "p" | "h" | "code", t, lang } oder { kind: "ul" | "ol", items, start }
  blocks(p) {
    const out = [], lines = p.split("\n");
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i], fence = /^\s*(`{3,}|~{3,})/.exec(line), last = out.at(-1);
      if (fence) { const code = []; while (++i < lines.length && !lines[i].trim().startsWith(fence[1])) code.push(lines[i]); out.push({ kind: "code", t: code.join("\n"), lang: line.trim().slice(fence[1].length).trim().toLowerCase() }); continue; }
      const h = /^#{1,6}\s+(.+)/.exec(line), li = /^\s*(?:([-*•])|(\d{1,4})[.)])\s+(.*)/.exec(line);
      if (h) out.push({ kind: "h", t: h[1] });
      else if (li) { const kind = li[1] ? "ul" : "ol"; if (last?.kind === kind) last.items.push(li[3]); else out.push({ kind, items: [li[3]], start: +li[2] || 1 }); }
      else if (last?.items && /^\s{2,}\S/.test(line)) last.items[last.items.length - 1] += "\n" + line.trim();
      else if (last?.kind === "p") last.t += "\n" + line;
      else out.push({ kind: "p", t: line });
    }
    return out;
  },
  // Stücke einer Zeile: { t, b: fett, m: Code, to: Linkziel }
  pieces: text => Links.parse(text).flatMap(p => p.to ? [p] : p.t.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/).filter(Boolean).map(s => /^\*\*[^*]+\*\*$/.test(s) ? { t: s.slice(2, -2), b: 1 } : /^`[^`]+`$/.test(s) ? { t: s.slice(1, -1), m: 1 } : { t: s })),
  inline: (text, b) => Markdown.pieces(text).map(p => p.b ? `<strong>${Links.esc(p.t)}</strong>` : p.m ? `<code>${Links.esc(p.t)}</code>` : p.to ? Links.html(p.raw, b) : Links.esc(p.t)).join(""),
  code: text => `<div class="snippet"><pre class="code">${Links.esc(text)}</pre><button type="button" class="copy" aria-label="Code kopieren" title="Code kopieren"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 9h11v11H9zM15 9V4H4v11h5"/></svg></button></div>`,
  html: (p, b) => Markdown.blocks(p).map(x => x.kind === "h" ? `<h3 class="sub">${Markdown.inline(x.t, b)}</h3>` : x.kind === "code" ? x.lang === Diagrams.LANG ? Diagrams.html(x.t, b) : Markdown.code(x.t)
    : x.items ? `<${x.kind}${x.kind === "ol" && x.start > 1 ? ` start="${x.start}"` : ""}>${x.items.map(i => `<li>${Markdown.inline(i, b)}</li>`).join("")}</${x.kind}>` : `<p class="text">${Markdown.inline(x.t, b)}</p>`).join("")
};
