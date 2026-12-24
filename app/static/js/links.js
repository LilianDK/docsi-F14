/* Links im Text, gespeichert als [Text](#abschnitts-id) oder [Text](https://…).
   Die feste id übersteht Umbenennen und neue Nummern. Gültig sind nur Abschnitte desselben Buchs,
   alles andere gilt als defekt: So verrät ein Link nichts aus einem Buch, das jemand nicht öffnen darf. */
const Links = {
  RE: /\[([^[\]\n]+)\]\((#[\w-]+|(?:https?:\/\/|mailto:)[^\s()<>"]+)\)/g,
  esc: s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`),
  topics: b => b.chapters.flatMap((c, i) => [c, ...(c.sections || [])].map((t, j) => ({ id: t.id, title: t.title, nr: j ? `${i + 1}.${j}` : `${i + 1}`, text: [...t.text, ...Tables.of(t).flatMap(x => Tables.lines(x))] }))),

  // Text in Stücke zerlegen: { t } oder { t, to, at, raw }
  parse(text) {
    const out = []; let last = 0;
    for (const m of text.matchAll(this.RE)) {
      if (m.index > last) out.push({ t: text.slice(last, m.index) });
      out.push({ t: m[1], to: m[2], at: m.index, raw: m[0] });
      last = m.index + m[0].length;
    }
    if (last < text.length) out.push({ t: text.slice(last) });
    return out;
  },
  // Ziel eines Links: { href, web } oder { href, id, nr, title }; null = defekt
  target(b, to) {
    if (to[0] !== "#") return { href: to, web: true };
    const t = this.topics(b).find(t => t.id === to.slice(1));
    return t ? { ...t, href: b.release ? `#release-${b.release.id}-${t.id}` : `#${t.id}` } : null;
  },
  html(text, b) {
    return this.parse(text).map(p => {
      if (!p.to) return this.esc(p.t);
      const g = this.target(b, p.to);
      return !g ? `<span class="broken" title="Den verlinkten Abschnitt gibt es in diesem Buch nicht">${this.esc(p.t)}</span>`
        : g.web ? `<a class="web" href="${this.esc(g.href)}" target="_blank" rel="noopener noreferrer">${this.esc(p.t)}</a>`
        : `<a href="${this.esc(g.href)}" title="${this.esc(`${g.nr} ${g.title}`)}">${this.esc(p.t)}</a>`;
    }).join("");
  },
  // Als reiner Text; say(Ziel) sagt, was hinter dem Linktext steht. Ohne say nur der Linktext
  plain(text, b, say) {
    return this.parse(text).map(p => p.to && say ? `${p.t} (${say(this.target(b, p.to))})` : p.t).join("");
  },
  broken: b => Links.topics(b).flatMap(t => t.text.flatMap(p => Links.parse(p)).filter(p => p.to && !Links.target(b, p.to)).map(p => ({ id: t.id, nr: t.nr, title: t.title, t: p.t })))
};

// Fenster zum Verlinken: ein Feld für beides, Abschnitt suchen oder Webadresse einfügen
Links.open = (area, b) => {
  const $ = id => document.getElementById(id), box = $("link-box"), input = $("link-target"), value = area.value;
  let from = area.selectionStart, to = area.selectionEnd, text = value.slice(from, to).split("\n")[0];
  to = from + text.length;
  // Steht die Markierung in einem vorhandenen Link, wird dieser geändert
  let at = 0, old = null;
  for (const p of Links.parse(value)) { const end = at + (p.raw || p.t).length; if (p.to && from < end && (to > at || from > at)) { old = p; from = at; to = end; text = p.t; break; } at = end; }
  if (!old) { while (from < to && value[from] === " ") from++; while (to > from && value[to - 1] === " ") to--; text = value.slice(from, to).replace(/[[\]]/g, ""); }

  const list = Links.topics(b), now = old && Links.target(b, old.to);
  let choices = [];
  const web = q => {
    const s = /^(https?:\/\/|mailto:)/i.test(q) ? q : /^www\.\S+$/i.test(q) ? "https://" + q : /^[^\s@]+@[^\s@]+\.\w+$/.test(q) ? "mailto:" + q : "";
    const safe = s.replace(/^\w+/, x => x.toLowerCase()).replace(/[()<>"]/g, c => "%" + c.charCodeAt(0).toString(16).toUpperCase());
    return safe && !/\s/.test(safe) && /^(https?:\/\/[^/\s]+|mailto:.)/.test(safe) ? safe : "";
  };
  const draw = () => {
    const q = input.value.trim(), low = q.toLowerCase(), url = web(q);
    choices = url ? [{ to: url, t: q, label: `Webadresse ${url}` }]
      : list.filter(t => !low || t.nr.startsWith(low) || `${t.nr} ${t.title}`.toLowerCase().includes(low)).map(t => ({ to: "#" + t.id, t: t.title, label: `${t.nr} ${t.title}` }));
    $("link-list").innerHTML = choices.map((c, i) => `<li><button type="button" data-i="${i}"${old?.to === c.to ? ' aria-current="true"' : ""}>${Links.esc(c.label)}</button></li>`).join("");
    $("link-none").hidden = choices.length > 0;
  };
  const write = s => {
    box.close(); area.focus(); area.setSelectionRange(from, to);
    // execCommand hält „Rückgängig“ im Textfeld am Leben und löst das input-Ereignis aus
    if (!(s ? document.execCommand("insertText", false, s) : document.execCommand("delete"))) { area.setRangeText(s, from, to, "end"); area.dispatchEvent(new Event("input", { bubbles: true })); }
  };
  const pick = c => c && write(`[${text || c.t.replace(/[[\]]/g, "")}](${c.to})`);
  $("link-what").textContent = text ? `„${text}“ verlinken` : "Link einfügen";
  $("link-remove").hidden = !old;
  input.value = now?.web ? now.href : ""; draw();
  input.oninput = draw;
  $("link-list").onclick = e => pick(choices[e.target.closest("button")?.dataset.i]);
  $("link-remove").onclick = () => write(text);
  $("link-cancel").onclick = () => { box.close(); area.focus(); area.setSelectionRange(from, to); };
  $("link-form").onsubmit = e => { e.preventDefault(); if (input.value.trim()) pick(choices[0]); };
  box.showModal(); input.focus(); input.select();
};
