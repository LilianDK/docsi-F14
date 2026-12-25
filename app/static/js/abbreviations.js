/* Abkürzungen: Beim Lesen zeigt die erste Stelle in jedem Abschnitt, wofür eine Abkürzung steht. Welche gelten, sagt der Server (b.abbr).
   Dazu Vorschläge für die Wortliste. Was als Vorkommen zählt, steht auch in app/abbreviations.py. */
const Abbr = {
  // Buch für genau einen Abschnitt: merkt sich, was darin schon erklärt ist
  once: b => b?.abbr?.length ? { ...b, seen: new Set() } : b,
  literal: s => s.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&"),
  html(text, b) {
    const { esc } = Links;
    if (!b?.seen) return esc(text);
    const known = new Map(b.abbr.map(a => [a.short, a])), names = [...known.keys()].sort((x, y) => y.length - x.length).map(this.literal);
    let out = "", last = 0;
    for (const m of text.matchAll(new RegExp(`(?<![\\p{L}\\p{N}_])(${names.join("|")})s?(?![\\p{L}\\p{N}_])`, "gu"))) {
      const a = known.get(m[1]);
      if (b.seen.has(a.short)) continue;
      b.seen.add(a.short);
      // Steht die Langform direkt dabei, erklärt sich die Stelle selbst
      if (text.includes(`${a.long} (${a.short})`) || text.includes(`${a.short} (${a.long})`)) continue;
      out += `${esc(text.slice(last, m.index))}<span class="abbr" role="button" tabindex="0" aria-label="${esc(`${m[0]}: ${this.full(a)}`)}" data-tip="${esc(this.full(a))}">${esc(m[0])}</span>`;
      last = m.index + m[0].length;
    }
    return out + esc(text.slice(last));
  },
  full: a => a.long + (a.note ? `. ${a.note}` : ""),
  // Ausgeschriebene Form nur, wenn sie im Text steht: „Langform (KURZ)“ oder „KURZ (Langform)“
  longFor(short, text) {
    const at = this.literal(short), fits = words => {
      const letters = words.join(" ").toLowerCase(); let i = 0;
      for (const ch of short.toLowerCase()) { i = letters.indexOf(ch, i) + 1; if (!i) return false; }
      return letters[0] === short[0].toLowerCase();
    };
    for (const m of text.matchAll(new RegExp(`((?:[\\p{L}\\d-]+ ){0,7}[\\p{L}\\d-]+) \\(${at}\\)|(?<![\\p{L}\\p{N}_])${at} \\(([\\p{L}\\d -]{3,80})\\)`, "gu"))) {
      if (m[2]) { if (fits(m[2].split(" "))) return m[2]; continue; }
      const words = m[1].split(" ");
      for (let n = 1; n <= words.length; n++) if (fits(words.slice(-n))) return words.slice(-n).join(" ");
    }
    return "";
  },
  // Großbuchstaben-Wörter aus den Büchern, die noch keinen Eintrag haben, häufigste zuerst: [{ short, long, count }]
  suggest(books, terms) {
    const known = new Set(terms.map(t => t.short)), count = new Map(), all = [];
    for (const b of books) for (const t of b.chapters.flatMap(c => [c, ...(c.sections || [])])) {
      const text = [...t.text.filter(p => !/^\s*(`{3}|~{3})/.test(p)).map(p => Links.plain(Markdown.bare(p.replace(/`[^`\n]+`/g, " ")))), ...Tables.of(t).flatMap(x => [x.caption, ...x.rows.flat().filter(c => c && !c.m).map(c => c.t)])].join("\n");
      all.push(text);
      for (const [w] of text.matchAll(/(?<![\p{L}\p{N}_./-])[A-ZÄÖÜ](?:[A-ZÄÖÜ0-9]|[a-z](?=[A-ZÄÖÜ])){1,9}(?![\p{L}\p{N}_/]|\.\p{L})/gu)) if (!known.has(w) && /[A-ZÄÖÜ].*[A-ZÄÖÜ]/.test(w)) count.set(w, (count.get(w) || 0) + 1);
    }
    const text = all.join("\n");
    return [...count].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "de")).slice(0, 30).map(([short, n]) => ({ short, long: this.longFor(short, text), count: n }));
  }
};
{
  // Erklärung bei Zeigen, Fokus und Antippen. Sie bleibt stehen, solange der Zeiger darauf liegt, und verschwindet mit Escape
  const tip = Object.assign(document.createElement("div"), { id: "abbr-tip", className: "abbr-tip", hidden: true });
  tip.setAttribute("aria-hidden", "true");   // Vorleseprogramme lesen die Erklärung am Wort selbst
  document.body.append(tip);
  let at = null, wait;
  const hide = () => { clearTimeout(wait); tip.hidden = true; at = null; };
  const later = () => { clearTimeout(wait); wait = setTimeout(hide, 200); };
  const show = el => {
    clearTimeout(wait);
    if (at === el) return;
    at = el; tip.textContent = el.dataset.tip; tip.hidden = false; tip.style.left = tip.style.top = "0";
    const r = el.getClientRects()[0], w = tip.offsetWidth, h = tip.offsetHeight, up = r.top - h - 6;
    tip.style.left = `${scrollX + Math.max(8, Math.min(r.left, document.documentElement.clientWidth - w - 8))}px`;
    tip.style.top = `${scrollY + (up > 60 ? up : r.bottom + 6)}px`;
  };
  const word = e => e.target.closest?.(".abbr");
  document.addEventListener("pointerover", e => { if (word(e)) show(word(e)); else if (e.target === tip) clearTimeout(wait); else if (at && at !== document.activeElement) later(); });
  document.addEventListener("focusin", e => { if (word(e)) show(word(e)); else if (at) hide(); });
  document.addEventListener("focusout", e => { if (word(e)) later(); });
  document.addEventListener("click", e => { if (word(e)) show(word(e)); else if (at && e.target !== tip) hide(); });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && at) { hide(); e.stopPropagation(); }
    else if ((e.key === "Enter" || e.key === " ") && word(e)) { e.preventDefault(); show(word(e)); }
  }, true);
  addEventListener("hashchange", hide);
}
