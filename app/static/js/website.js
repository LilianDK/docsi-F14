/* Ein Release als Website: ZIP mit einer Seite je Kapitel, läuft nach dem Entpacken per Doppelklick, ohne Server und Internet.
   Entsteht wie das PDF im Browser, aus dem eingefrorenen Inhalt. Kommentare, Namen von Bearbeitenden und andere Bücher kommen nicht hinein.
   Aussehen: dieselben Dateien wie in der App, dazu website/stil.css. Was die Seiten können, steht in website/seite.js. */
const Website = {
  STYLES: ["books", "reader", "tables", "format", "diagrams", "pages", "diff"],
  SCRIPTS: ["website/seite.js", "js/copy.js", "js/abbr-tip.js", "js/table-search.js"]
};
{
  const { esc } = Links, FRONT = "index.html", DELTA = "aenderungen.html", LISTS = "verzeichnisse.html";
  const load = async url => { const r = await fetch(url); if (!r.ok) throw { text: T("Eine Datei für die Website fehlt: {a}", { a: url }) }; return r; };
  const text = async url => (await load(url)).text(), raw = async url => new Uint8Array(await (await load(url)).arrayBuffer());
  const bare = css => css.replace(/\/\*[^]*?\*\//g, "").replace(/\n\s*\n+/g, "\n").trim() + "\n";
  const SUFFIX = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/svg+xml": "svg" };

  // Bilder zum Mitnehmen: Quelle -> { file, w, h }, fehlt bei Kaputtem
  async function pictures(b, files) {
    const found = new Map(); let n = 0;
    for (const source of new Set(Diagrams.ofBook(b))) {
      const r = await Diagrams.render(source, true, b.shelf || b.id); n++;
      if (r.error) continue;
      const { blob } = r, file = `bilder/abbildung-${n}.${SUFFIX[blob.type.split(";")[0]] || "png"}`;
      files.push({ name: file, data: new Uint8Array(await blob.arrayBuffer()) });
      found.set(source, { file, w: r.w, h: r.h });
    }
    return found;
  }

  // Fertiges HTML aus der App für die Website anpassen: Bilder als Dateien, defekte Links als Text
  function settle(html, shots, b) {
    const box = new DOMParser().parseFromString(`<body>${html}`, "text/html").body;
    for (const fig of box.querySelectorAll(".figure[data-diagram]")) {
      const source = fig.dataset.diagram, shot = shots.get(source), caption = esc(Diagrams.caption(source, b));
      fig.outerHTML = shot ? `<figure class="figure" data-picture><div class="drawing"><img src="${shot.file}" width="${shot.w}" height="${shot.h}" alt="${esc(Diagrams.alt(source))}"></div>
        <figcaption><span>${caption}</span><a href="${shot.file}" target="_blank" aria-label="${T("{a} vergrößern, öffnet einen neuen Tab", { a: caption })}">${T("Vergrößern")}</a></figcaption></figure>` : `<p class="text empty">${caption} ${T("(Bild fehlt)")}</p>`;
    }
    for (const x of box.querySelectorAll(".broken")) x.replaceWith(x.textContent);
    return box.innerHTML;
  }

  const changes = c => {
    const piece = s => s.op ? `<${s.op}>${esc(s.t)}</${s.op}>` : esc(s.t), { was, renumbered, real } = Releases;
    if (!c) return `<p>${T("Erste Version. Es gibt noch kein früheres Release zum Vergleichen.")}</p>`;
    const small = s => s ? `<p class="was">${esc(s)}</p>` : "";
    return `<p>${c.list.length ? `${esc(Changes.counted(c.summary))}. ` : c.title || c.cover || c.layout || c.abbr || c.concepts ? "" : T("Keine Änderungen.") + " "}${T("Verglichen mit")} Release ${esc(c.from.n)} ${T("vom {a}.", { a: esc(T.day(c.from.at)) })}</p>
      ${c.title ? `<p>${T("Das Buch hieß vorher „{a}“.", { a: esc(c.title) })}</p>` : ""}${c.cover ? `<p>${T("Das Deckblatt wurde geändert.")}</p>` : ""}${c.layout ? `<p>${T("Das Layout wurde geändert.")}</p>` : ""}${c.abbr ? `<p>${T("Das Abkürzungsverzeichnis wurde geändert.")}</p>` : ""}${c.concepts ? `<p>${esc(Changes.concepts(c.concepts))}</p>` : ""}
      ${c.list.some(t => t.lines.length) ? `<p>${T("Im Text:")} <del>${T("entfernt")}</del>, <ins>${T("neu")}</ins></p>` : ""}
      ${c.list.filter(real).map(t => `<section class="change"><h2>${t.nr ? `<a href="#${esc(t.id)}">${esc(t.nr)} ${esc(t.title)}</a>` : `${esc(t.was.nr)} ${esc(t.was.title)}`}</h2>
        <p class="kinds">${t.kinds.map(k => `<span class="kind ${k}">${T(Changes.KINDS[k])}</span>`).join(" ")}</p>${t.was && t.nr ? small(was(t)) : ""}${t.lines.map(Changes.readable).map(l => `<p class="text line">${l.map(piece).join("")}</p>`).join("")}</section>`).join("")}
      ${small(renumbered(c))}`;
  };

  // Alle Seiten: [{ file, title, html, id }], dazu der Text für die Suche
  function pages(b, shots) {
    const chapters = Releases.numbered(b), file = new Map(chapters.flatMap(c => [[c.id, `${c.id}.html`], ...c.sections.map(s => [s.id, `${c.id}.html#${s.id}`])])), site = { ...b, site: id => file.get(id) };
    const out = [], index = [], read = t => settle(Chapter.reading(t, site), shots, b) || `<p class="text empty">${T("Noch kein Text.")}</p>`;
    const words = t => [...t.text.filter(p => !Tables.spot(p) && !Diagrams.inPara(p).length).map(p => Links.plain(Markdown.bare(p))), ...Diagrams.ofTopic(t).map(s => Diagrams.caption(s, b)), ...Tables.of(t).flatMap(x => Tables.lines(x)).map(p => Links.plain(p))].join(" ").replace(/\s+/g, " ").trim();
    const cover = Covers.of(b), body = `<div class="topic"><div class="content">`;
    out.push({ file: FRONT, title: cover.title, html: `<h1 class="unseen">${esc(cover.title)}, Release ${esc(b.release.n)}</h1><div class="front">${Covers.html(b).replace(/<(\/?)h1/g, "<$1p").replace("<p>", '<p class="sheet-title">').replace('<p class="long">', '<p class="sheet-title long">')}</div>
      <h2>${T("Inhalt")}</h2><ol class="contents"><li><a href="${DELTA}">${T("Änderungen")}${b.release.changes ? ` ${T("gegenüber Release {a}", { a: esc(b.release.changes.from.n) })}` : ""}</a></li>${chapters.map(c => `<li><a href="${file.get(c.id)}">${c.nr} ${esc(c.title)}</a>${c.sections.length ? `<ol>${c.sections.map(s => `<li><a href="${file.get(s.id)}">${s.nr} ${esc(s.title)}</a></li>`).join("")}</ol>` : ""}</li>`).join("")}</ol>` });
    out.push({ file: DELTA, title: T("Änderungen") + (b.release.changes ? ` ${T("gegenüber Release {a}", { a: b.release.changes.from.n })}` : ""), html: changes(b.release.changes).replace(/href="#([\w-]+)"/g, (all, id) => file.has(id) ? `href="${file.get(id)}"` : all) });
    for (const c of chapters) {
      out.push({ file: file.get(c.id), id: c.id, title: `${c.nr} ${c.title}`, html: `${body}${c.sections.length && !c.text.length && !Tables.of(c).length ? "" : read(c)}</div></div>${c.sections.map(s => `<section class="topic" aria-labelledby="${s.id}"><div class="content"><h2 id="${s.id}" tabindex="-1">${s.nr} ${esc(s.title)}</h2>${read(s)}</div></section>`).join("")}` });
      for (const t of [c, ...c.sections]) index.push([file.get(t.id), `${t.nr} ${t.title}`, words(t)]);
    }
    const lists = Lists.html(b, "h2", id => file.get(id));
    if (lists) out.push({ file: LISTS, title: T("Verzeichnisse"), html: lists });
    return { out, index, chapters, file, cover };
  }

  const MENU = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
  function page(p, all, { chapters, file, cover, logo, name }) {
    const at = all.indexOf(p), here = f => f === p.file ? ' aria-current="page"' : "", turn = (x, label, cls) => x ? `<a${cls} href="${x.file}"><small>${label}</small>${esc(x.title)}</a>` : "";
    const nav = `<li><a href="${FRONT}"${here(FRONT)}>${T("Deckblatt und Inhalt")}</a></li><li><a href="${DELTA}"${here(DELTA)}>${T("Änderungen")}</a></li>
      ${chapters.map(c => `<li><a href="${file.get(c.id)}"${here(file.get(c.id))}><span class="num">${c.nr}</span> <span>${esc(c.title)}</span></a>${c.id === p.id && c.sections.length ? `<ul>${c.sections.map(s => `<li><a href="#${s.id}"><span class="num">${s.nr}</span> <span>${esc(s.title)}</span></a></li>`).join("")}</ul>` : ""}</li>`).join("")}
      ${all.at(-1).file === LISTS ? `<li><a href="${LISTS}"${here(LISTS)}>${T("Verzeichnisse")}</a></li>` : ""}`;
    return `<!DOCTYPE html>
<html lang="${T.language}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(p.file === FRONT ? "" : `${p.title}, `)}${esc(cover.title)}, Release ${esc(name.n)}</title>
<link rel="icon" href="design/bilder/symbol.svg"><link rel="stylesheet" href="design/theme.css"><link rel="stylesheet" href="design/stil.css"><script src="design/hell-dunkel.js"></script></head>
<body><a class="skip" href="#inhalt">${T("Zum Text springen")}</a>
<div class="site"><header class="side"><div class="hold">
<p class="mark"><a href="${FRONT}">${logo ? `<img src="${logo}" alt="${esc(cover.brand || cover.title)}">` : esc(cover.brand || cover.title)}</a></p>
<p class="book-name">${esc(cover.title)}<small>${esc([`Release ${name.n}, ${T.day(name.at)}`, cover.level].filter(Boolean).join(", "))}</small></p>
<div class="tools-row"><button type="button" id="menu" aria-expanded="false" aria-controls="nav" hidden>${MENU}<span>${T("Inhalt")}</span></button><button type="button" id="mode" hidden></button></div>
<form id="find" role="search" hidden><label for="q" class="unseen">${T("In diesem Buch suchen")}</label><input id="q" type="search" placeholder="${T("Suchen")}" autocomplete="off"></form>
<p id="found" class="found" role="status"></p><ul id="hits" class="hits" hidden></ul>
<nav id="nav" aria-label="${T("Inhalt")}"><ul>${nav}</ul></nav></div></header>
<main id="inhalt" tabindex="-1">${p.file === FRONT ? "" : `<h1>${esc(p.title)}</h1>`}
${p.html}
<nav class="pager" aria-label="${T("Blättern")}">${turn(all[at - 1], T("Zurück"), "")}${turn(all[at + 1], T("Weiter"), ' class="next"')}</nav></main></div>
<script src="design/seite.js"></script></body></html>
`;
  }

  // Die Skripte der Website mit den Wörtern, die in ihnen vorkommen
  async function scripts(code) {
    const source = (await Promise.all(Website.SCRIPTS.map(text))).join(""), words = Object.fromEntries(Object.entries(T.wordsOf(code)).filter(([k]) => source.includes(`T(${JSON.stringify(k)}`)));
    return `const WORTE = ${JSON.stringify(words)}, T = (text, values = {}) => (WORTE[text] || text).replace(/\\{(\\w+)\\}/g, (all, key) => values[key] ?? all);\n${source}`;
  }

  Website.build = async b => {
    const code = b.language || "de", files = [], shots = await pictures(b, files), look = T.inExport(code, () => Covers.of(b)), logo = look.logo && `bilder/logo.${/\.(\w+)$/.exec(look.logo)?.[1] || "png"}`;
    // Bilder vom Deckblatt: aus dem Ordner design oder hochgeladen, dann sagt erst der Server, was es ist
    const own = new Map();
    for (const [url, name] of [[look.image, "deckblatt"], [look.logo, "logo"]]) {
      if (!url) continue;
      const blob = await (await load(url)).blob(), file = `bilder/${name}.${SUFFIX[blob.type.split(";")[0]] || "png"}`;
      files.push({ name: file, data: new Uint8Array(await blob.arrayBuffer()) }); own.set(url, file);
    }
    const made = T.inExport(code, () => {
      const s = pages(b, shots), more = { ...s, logo: logo && own.get(look.logo), name: b.release };
      for (const [url, file] of own) s.out[0].html = s.out[0].html.replaceAll(`src="${esc(url)}"`, `src="${file}"`);
      return { index: s.index, pages: s.out.map(p => ({ name: p.file, data: page(p, s.out, more) })) };
    });
    const theme = bare(await text("design/theme.css"));
    for (const [, url] of new Set([...theme.matchAll(/url\("([^":]+)"\)/g)].map(m => m[1])).entries()) files.push({ name: `design/${url}`, data: await raw(`design/${url}`) });
    for (const name of ["schriften/lesen-LIZENZ.txt", "schriften/bedienung-LIZENZ.txt", "bilder/symbol.svg"]) files.push({ name: `design/${name}`, data: await raw(`design/${name}`) });
    files.push({ name: "design/theme.css", data: theme });
    files.push({ name: "design/stil.css", data: (await Promise.all([...Website.STYLES.map(n => `css/${n}.css`), "website/stil.css"].map(text))).map(bare).join("") });
    files.push({ name: "design/hell-dunkel.js", data: await text("website/hell-dunkel.js") });
    files.push({ name: "design/seite.js", data: await scripts(code) });
    files.push({ name: "design/suche.js", data: `const SUCHE = ${JSON.stringify(made.index)};\n` });
    files.push({ name: "LIESMICH.txt", data: `${look.title}, Release ${b.release.n}\n\n${T.inExport(code, () => T("Zum Lesen index.html öffnen. Ein Server oder Internet ist nicht nötig."))}\n` });
    return Zip.make([...made.pages, ...files], b.release.at);
  };
  Website.keep = async (b, project) => Api.keep(await Website.build(b), `${project} ${b.title} Release ${b.release.n} Website${b.language === "en" ? " en" : ""}.zip`.replace(/[\\/:*?"<>|]/g, "-"));
}
