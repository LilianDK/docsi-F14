/* Abbildungen im Text: Diagramme (Codeblock ```mermaid) und Bilder (Codeblock ```bild mit datei, titel, beschreibung, siehe pictures.js).
   Bei Diagrammen stehen Titel und Beschreibung in den Zeilen accTitle und accDescr.
   Mermaid (vendor/mermaid.min.js) lädt erst, wenn ein Diagramm da ist, und zeichnet nur hier im Browser. Das Ergebnis wird als Bild
   eingesetzt: Skripte und Links darin laufen nicht, und sein Aussehen berührt die Seite nicht. Farben: design/theme.css, --figure-… */
const Diagrams = {
  LANGS: ["mermaid", "bild"],
  is: x => x.kind === "code" && Diagrams.LANGS.includes(x.lang),
  isPicture: source => /^\s*datei:/i.test(source),
  block: source => "```" + Diagrams.LANGS[+Diagrams.isPicture(source)] + "\n" + source + "\n```",
  // Quelltext -> { title, descr, code } oder bei Bildern { title, descr, file }; code ist, was gezeichnet wird
  parse(source) {
    if (this.isPicture(source)) { const get = k => new RegExp(`^[ \\t]*${k}:[ \\t]*(.*?)[ \\t]*$`, "im").exec(source)?.[1] || ""; return { file: get("datei"), title: get("titel"), descr: get("beschreibung"), code: "" }; }
    const out = { title: "", descr: "" };
    out.code = String(source).replace(/^[ \t]*accDescr\s*\{([^}]*)\}[ \t]*(?:\n|$)/m, (_, t) => { out.descr = t.replace(/\s+/g, " ").trim(); return ""; })
      .replace(/^[ \t]*acc(Title|Descr)\s*:[ \t]*(.*)(?:\n|$)/gm, (_, k, t) => { out[k === "Title" ? "title" : "descr"] = t.trim(); return ""; });
    return out;
  },
  // Titel und Beschreibung gehören hinter die erste Zeile (flowchart …), so versteht sie auch jedes andere Mermaid-Werkzeug
  write({ title, descr, code, file }) {
    const flat = s => s.replace(/\s+/g, " ").trim();
    if (file) return `datei: ${file}\ntitel: ${flat(title)}\nbeschreibung: ${flat(descr)}`;
    const rows = code.replace(/\s+$/, "").split("\n");
    let at = 0;
    if (rows[0]?.trim() === "---") { at = rows.findIndex((r, i) => i && r.trim() === "---") + 1; }
    while (at < rows.length - 1 && (!rows[at].trim() || rows[at].trim().startsWith("%%"))) at++;
    const own = [flat(title) && `    accTitle: ${flat(title)}`, flat(descr) && `    accDescr: ${flat(descr)}`].filter(Boolean);
    return [...rows.slice(0, at + 1), ...own, ...rows.slice(at + 1)].join("\n");
  },
  // Alle Diagramme eines Absatzes, eines Abschnitts (text: Absätze) oder eines Buchs, in Lesereihenfolge
  inPara: p => /mermaid|bild/i.test(p) ? Markdown.blocks(p).filter(Diagrams.is).map(x => x.t) : [],
  ofTopic: t => t.text.flatMap(p => Diagrams.inPara(p)),
  ofBook: b => b.chapters.flatMap(c => [c, ...(c.sections || [])]).flatMap(t => Diagrams.ofTopic(t)),
  number(source, b) { const n = b?.chapters ? this.ofBook(b).indexOf(source) + 1 : 0; return n ? `${T.d("Abbildung")} ${n}` : T.d("Abbildung"); },
  caption(source, b) { const { title } = this.parse(source); return this.number(source, b) + (title ? `: ${title}` : ""); }
};
{
  const { esc } = Links, root = document.documentElement;
  const alt = source => { const { title, descr } = Diagrams.parse(source); return descr || (title ? `${T.d("Abbildung")}: ${title}` : T.d("Abbildung ohne Beschreibung")); };
  Diagrams.alt = alt;
  Diagrams.html = (source, b) => `<figure class="figure" data-diagram="${esc(source)}" data-book="${esc(b?.id || "kern")}"${Diagrams.isPicture(source) ? " data-picture" : ""}><div class="drawing"></div><figcaption><span>${esc(Diagrams.caption(source, b))}</span><button type="button" class="link" data-zoom>${T("Vergrößern")}</button></figcaption></figure>`;

  // ---------- Zeichnen ----------
  let ready, busy = Promise.resolve(), count = 0;
  const done = new Map();   // Farben + Quelltext -> { url, svg, w, h } oder { error }
  const load = () => ready ||= new Promise((ok, no) => {
    const s = Object.assign(document.createElement("script"), { src: "vendor/mermaid.min.js", onload: ok, onerror: () => { ready = null; no(new Error(T("Das Zeichenprogramm ließ sich nicht laden."))); } });
    document.head.append(s);
  });
  // Werte aus theme.css, ausgerechnet für hell oder dunkel
  function colors(light) {
    const probe = document.body.appendChild(document.createElement("i"));
    if (light) probe.style.colorScheme = "light";
    const out = Object.fromEntries(["box", "edge", "text", "group", "note", "paper"].map(k => { probe.style.color = `var(--figure-${k})`; return [k, getComputedStyle(probe).color]; }));
    probe.remove();
    return out;
  }
  const mode = light => light ? "hell" : getComputedStyle(root).getPropertyValue("--figure-text") + (root.dataset.mode || root.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
  // Die Schrift der Bedienung wandert mit ins Bild, sonst passt der Text nicht in die Kästen
  let font;
  const fontRule = () => font ||= (async () => {
    const family = getComputedStyle(document.body).getPropertyValue("--font").split(",")[0].replace(/["']/g, "").trim();
    for (const sheet of document.styleSheets) for (const rule of sheet.cssRules) {
      if (!(rule instanceof CSSFontFaceRule) || rule.style.getPropertyValue("font-family").replace(/["']/g, "").trim() !== family) continue;
      const url = new URL(/url\(["']?([^"')]+)/.exec(rule.style.getPropertyValue("src"))[1], sheet.href || location.href);
      const data = await new Promise(async (ok, no) => { try { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(await (await fetch(url)).blob()); } catch (e) { no(e); } });
      return rule.cssText.replace(/url\([^)]*\)/, `url("${data}")`);
    }
    return "";
  })().catch(() => "");

  // Ein hochgeladenes Bild. Es kommt vom Server und sieht hell und dunkel gleich aus
  async function fetched(source, book) {
    const blob = await (await Api.send("GET", Store.picture(book, Diagrams.parse(source).file), null, { cache: "default" })).blob(), url = URL.createObjectURL(blob);
    if (blob.type.startsWith("image/svg")) {
      const svg = await blob.text(), el = new DOMParser().parseFromString(svg, "image/svg+xml").documentElement, box = el.getAttribute("viewBox")?.split(/[\s,]+/).map(Number);
      const size = (k, i) => /^[\d.]+(px)?$/.test(el.getAttribute(k) || "") ? parseFloat(el.getAttribute(k)) : box?.[i] || 600;
      return { url, blob, svg, w: Math.ceil(size("width", 2)), h: Math.ceil(size("height", 3)) };
    }
    const img = new Image(); img.src = url; await img.decode();
    return { url, blob, w: img.naturalWidth, h: img.naturalHeight };
  }

  async function draw(source, light) {
    await load();
    const c = colors(light), id = `figure-${++count}`, family = getComputedStyle(document.body).getPropertyValue("--font").trim();
    await document.fonts.load(`16px ${family}`).catch(() => {});
    window.mermaid.initialize({
      startOnLoad: false, securityLevel: "strict", suppressErrorRendering: true, htmlLabels: false, theme: "base", look: "classic", fontFamily: family, deterministicIds: true, deterministicIDSeed: "docsi",
      secure: ["secure", "securityLevel", "startOnLoad", "maxTextSize", "maxEdges", "suppressErrorRendering", "htmlLabels", "themeCSS", "fontFamily", "altFontFamily"],
      flowchart: { htmlLabels: false, curve: "basis", padding: 12, nodeSpacing: 32, rankSpacing: 38, wrappingWidth: 260 }, sequence: { mirrorActors: false, width: 130, actorMargin: 36, messageMargin: 30 }, er: { useMaxWidth: true },
      themeVariables: {
        fontFamily: family, fontSize: "15px", background: c.paper, mainBkg: c.box, primaryColor: c.box, primaryTextColor: c.text, primaryBorderColor: c.edge, nodeBorder: c.edge, lineColor: c.edge, textColor: c.text, titleColor: c.text,
        secondaryColor: c.group, secondaryTextColor: c.text, secondaryBorderColor: c.edge, tertiaryColor: c.group, tertiaryTextColor: c.text, tertiaryBorderColor: c.edge, clusterBkg: c.group, clusterBorder: c.edge, edgeLabelBackground: c.paper,
        noteBkgColor: c.note, noteTextColor: c.text, noteBorderColor: c.edge, actorBkg: c.box, actorBorder: c.edge, actorTextColor: c.text, actorLineColor: c.edge, signalColor: c.edge, signalTextColor: c.text,
        labelBoxBkgColor: c.group, labelBoxBorderColor: c.edge, labelTextColor: c.text, loopTextColor: c.text, activationBkgColor: c.group, activationBorderColor: c.edge, sequenceNumberColor: c.paper,
        attributeBackgroundColorOdd: c.paper, attributeBackgroundColorEven: c.group, rowOdd: c.paper, rowEven: c.group, classText: c.text
      }
    });
    const { svg } = await window.mermaid.render(id, Diagrams.parse(source).code);
    const doc = new DOMParser().parseFromString(svg, "image/svg+xml"), el = doc.documentElement;
    if (el.tagName !== "svg") throw new Error(T("Das Bild ist beschädigt."));
    const box = el.getAttribute("viewBox")?.split(/[\s,]+/).map(Number), w = Math.ceil(box?.[2] || parseFloat(el.getAttribute("width")) || 600), h = Math.ceil(box?.[3] || parseFloat(el.getAttribute("height")) || 400);
    el.setAttribute("width", w); el.setAttribute("height", h); el.style.maxWidth = "none";
    const style = doc.createElementNS("http://www.w3.org/2000/svg", "style"); style.textContent = await fontRule(); el.prepend(style);
    const text = new XMLSerializer().serializeToString(doc), blob = new Blob([text], { type: "image/svg+xml" });
    return { svg: text, blob, url: URL.createObjectURL(blob), w, h };
  }
  // Mermaid zeichnet immer nur eins nach dem anderen
  Diagrams.render = (source, light = false, book = "kern") => {
    const file = Diagrams.isPicture(source) && Diagrams.parse(source).file, key = file ? `${Store.project?.id} ${book} ${file}` : mode(light) + "\n" + source;
    if (!done.has(key)) {
      const job = file ? fetched(source, book).catch(e => { done.delete(key); return { error: e?.status === 404 ? T("Die Datei fehlt in diesem Buch.") : e?.text || T("Die Datei ist beschädigt.") }; }).then(r => { if (!r.error) done.set(key, r); return r; })
        : busy.then(() => draw(source, light)).catch(e => {
        document.getElementById(`dfigure-${count}`)?.remove();
        return { error: String(e?.message || e).split("\n").slice(0, 4).join("\n").slice(0, 400) };
      }).then(r => { done.set(key, r); if (done.size > 80) { const [old, was] = done.entries().next().value; done.delete(old); if (was.url) setTimeout(() => URL.revokeObjectURL(was.url), 60000); } return r; });
      if (!file) busy = job;
      done.set(key, job);
    }
    return done.get(key);
  };
  // Für das PDF: auf Papier, dreifach aufgelöst
  Diagrams.png = async (source, book) => {
    const r = await Diagrams.render(source, true, book);
    if (r.error) return r;
    const img = new Image(); img.src = r.svg ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(r.svg)}` : r.url; await img.decode();
    const scale = Math.min(r.svg ? 3 : 1, 6000 / Math.max(r.w, r.h)), canvas = Object.assign(document.createElement("canvas"), { width: r.w * scale, height: r.h * scale });
    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
    return { url: canvas.toDataURL("image/png"), w: r.w, h: r.h };
  };

  function show(fig, r) {
    const source = fig.dataset.diagram, at = fig.querySelector(".drawing");
    fig.classList.toggle("broken-figure", !!r.error);
    if (r.error) at.innerHTML = `<p class="bad">${Diagrams.isPicture(source) ? T("Dieses Bild lässt sich nicht zeigen.") : `${T("Dieses Diagramm lässt sich nicht zeichnen.")}</p>${Markdown.code(source)}<p>`}</p><p class="edited">${esc(r.error)}</p>`;
    else at.innerHTML = `<img src="${r.url}" width="${r.w}" height="${r.h}" alt="${esc(alt(source))}">`;
  }
  async function fill(fig) {
    const source = fig.dataset.diagram, now = fig.dataset.picture === undefined ? mode() : "bild";
    if (fig.dataset.done === now) return;
    fig.dataset.done = now;
    const r = Diagrams.render(source, false, fig.dataset.book);
    if (!(r instanceof Promise)) return show(fig, r);
    if (!fig.querySelector("img")) fig.querySelector(".drawing").innerHTML = `<p class="edited">${T("Abbildung wird geladen …")}</p>`;
    const out = await r;
    if (fig.isConnected && fig.dataset.done === now) show(fig, out);
  }
  // Beim Schreiben steht statt des Quelltexts das Bild. Es liegt neben dem Text (shadow), damit der Editor es nie als Text liest
  async function atom(pre) {
    const source = pre.dataset.src, now = mode(), box = pre.shadowRoot || pre.attachShadow({ mode: "open" });
    if (pre.dataset.lang === "bild" ? box.done : box.done === now) return;
    box.done = now;
    const css = `<style>:host { display: block; } div.on { outline: 2px solid var(--primary); outline-offset: 2px; } div { padding: 16px; border-radius: var(--radius); background: var(--figure-${pre.dataset.lang === "bild" ? "image" : "paper"}); } img { display: block; max-width: 100%; max-height: 420px; width: auto; height: auto; margin: auto; } p { margin: 6px 0 0; font: var(--size-small)/1.5 var(--font); color: var(--muted); white-space: normal; }</style>`;
    const r = await Diagrams.render(source, false, Docs.book()?.id);
    if (box.done === now) box.innerHTML = css + (r.error ? `<p>${esc(r.error)}</p>` : `<div><img src="${r.url}" width="${r.w}" height="${r.h}" alt=""></div>`) + `<p>${esc(Diagrams.caption(source, Docs.book()))}</p>`;
  }
  Diagrams.label = source => `${Diagrams.parse(source).title || T.d("Abbildung")}: ${alt(source)}`;
  const all = () => { document.querySelectorAll(".figure[data-diagram]").forEach(fill); document.querySelectorAll("div.atom").forEach(atom); };
  new MutationObserver(list => { if (list.some(m => m.addedNodes.length)) all(); }).observe(document.body, { childList: true, subtree: true });
  new MutationObserver(all).observe(root, { attributes: true, attributeFilter: ["data-mode", "data-theme"] });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", all);

  // ---------- Vergrößern ----------
  const zoom = document.getElementById("zoom-box"), area = document.getElementById("zoom-area"), title = document.getElementById("zoom-title");
  let scale = 1, size = null;
  const resize = next => {
    const img = area.firstElementChild, old = scale, x = (area.scrollLeft + area.clientWidth / 2) / old, y = (area.scrollTop + area.clientHeight / 2) / old;
    scale = Math.min(6, Math.max(.2, next)); img.style.width = size.w * scale + "px";
    area.scrollTo(x * scale - area.clientWidth / 2, y * scale - area.clientHeight / 2);
    document.getElementById("zoom-state").textContent = `${Math.round(scale * 100)} %`;
  };
  const fit = () => Math.min(3, (area.clientWidth - 8) / size.w, (area.clientHeight - 8) / size.h);
  document.addEventListener("click", async e => {
    const btn = e.target.closest?.("[data-zoom]"), img = btn ? null : e.target.closest?.(".figure .drawing img");
    if (!btn && !img) return;
    const fig = (btn || img).closest(".figure"), r = await Diagrams.render(fig.dataset.diagram, false, fig.dataset.book);
    if (r.error) return;
    area.classList.toggle("photo", fig.dataset.picture !== undefined);
    size = r; scale = 1; title.textContent = fig.querySelector("figcaption span").textContent;
    area.innerHTML = `<img src="${r.url}" alt="${esc(alt(fig.dataset.diagram))}">`;
    if (!zoom.open) zoom.showModal();
    resize(fit());
  });
  zoom.addEventListener("click", e => {
    const act = e.target.closest("button")?.dataset.act;
    if (e.target === zoom || act === "close") zoom.close();
    if (act === "in") resize(scale * 1.25);
    if (act === "out") resize(scale / 1.25);
    if (act === "fit") resize(fit());
  });
  zoom.addEventListener("keydown", e => { const by = { "+": 1.25, "-": .8 }[e.key]; if (by) { e.preventDefault(); resize(scale * by); } if (e.key === "0") resize(fit()); });
  area.addEventListener("wheel", e => { if (!e.ctrlKey) return; e.preventDefault(); resize(scale * (e.deltaY < 0 ? 1.12 : .89)); }, { passive: false });
  let grab = null;
  area.addEventListener("pointerdown", e => { if (e.pointerType !== "mouse" || e.button) return; grab = [e.clientX + area.scrollLeft, e.clientY + area.scrollTop]; area.setPointerCapture(e.pointerId); e.preventDefault(); area.focus({ preventScroll: true }); });
  area.addEventListener("pointermove", e => { if (grab) area.scrollTo(grab[0] - e.clientX, grab[1] - e.clientY); });
  for (const end of ["pointerup", "pointercancel"]) area.addEventListener(end, () => { grab = null; });

  // ---------- Fenster „Diagramm bearbeiten“ ----------
  const START = {
    prozess: [T("Prozess"), "flowchart LR\n    start([Antrag geht ein]) --> pruefen{Vollständig?}\n    pruefen -- ja --> bearbeiten[Bearbeiten]\n    pruefen -- nein --> rueckfrage[Rückfrage stellen]\n    rueckfrage --> pruefen\n    bearbeiten --> ende([Erledigt])"],
    bausteine: [T("Bausteine"), "flowchart LR\n    person([Person]) --> web[Weboberfläche]\n    subgraph server [Server]\n        web --> dienst[Dienst]\n        dienst --> daten[(Datenbank)]\n    end\n    dienst -. optional .-> extern[Anderes System]"],
    ablauf: [T("Ablauf zwischen Beteiligten"), "sequenceDiagram\n    actor Person\n    participant App\n    participant Datenbank\n    Person->>App: Suche starten\n    App->>Datenbank: Treffer lesen\n    Datenbank-->>App: Liste\n    App-->>Person: Ergebnis zeigen"],
    daten: [T("Datenmodell"), "erDiagram\n    KUNDE ||--o{ BESTELLUNG : gibt_auf\n    BESTELLUNG ||--|{ POSITION : enthaelt\n    KUNDE {\n        text name\n        text ort\n    }"],
    zustand: [T("Zustände"), "stateDiagram-v2\n    [*] --> Entwurf\n    Entwurf --> Pruefung: einreichen\n    Pruefung --> Entwurf: zurückgeben\n    Pruefung --> Fertig: freigeben\n    Fertig --> [*]"],
    c4: [T("C4: System im Umfeld"), "C4Context\n    Person(nutzer, \"Nutzer\", \"arbeitet mit dem System\")\n    System(system, \"Unser System\", \"erledigt die Aufgabe\")\n    System_Ext(extern, \"Anderes System\", \"liefert Daten\")\n    Rel(nutzer, system, \"nutzt\")\n    Rel(system, extern, \"fragt ab\")"]
  };
  const $ = id => document.getElementById(id), box = $("diagram-box"), kinds = $("diagram-kind"), code = $("diagram-code"), look = $("diagram-look");
  kinds.innerHTML = `<option value="">${T("Vorlage wählen")}</option>${Object.entries(START).map(([k, [name]]) => `<option value="${k}">${esc(name)}</option>`).join("")}`;
  let finish = null, wait, turn = 0;
  const now = () => Diagrams.write({ title: $("diagram-title").value, descr: $("diagram-descr").value, code: code.value });
  async function preview() {
    const mine = ++turn, source = now();
    if (!code.value.trim()) { look.innerHTML = ""; $("diagram-state").textContent = T("Wählen Sie eine Vorlage oder schreiben Sie Mermaid."); return; }
    const r = await Diagrams.render(source);
    if (mine !== turn || !box.open) return;
    // Bei einem Tippfehler bleibt das letzte Bild stehen
    if (r.error) { $("diagram-state").textContent = T("Noch nicht lesbar. {a}", { a: r.error }); return; }
    look.innerHTML = `<img src="${r.url}" width="${r.w}" height="${r.h}" alt="">`;
    $("diagram-state").textContent = $("diagram-descr").value.trim() ? "" : T("Bitte noch beschreiben, was zu sehen ist. Vorleseprogramme lesen diesen Satz vor.");
  }
  Diagrams.edit = (source, save) => {
    const p = Diagrams.parse(source || "");
    $("diagram-title").value = p.title; $("diagram-descr").value = p.descr; code.value = p.code; kinds.value = "";
    look.innerHTML = ""; finish = save;
    box.showModal(); (source ? code : kinds).focus();
    preview();
  };
  box.addEventListener("input", e => { if (e.target === kinds) return; clearTimeout(wait); wait = setTimeout(preview, 350); });
  kinds.addEventListener("change", () => {
    const pick = START[kinds.value]; if (!pick) return;
    // Eigenes bleibt stehen: Eine Vorlage ersetzt nur Leeres oder eine unveränderte Vorlage
    if (code.value.trim() && !Object.values(START).some(([, c]) => c === code.value)) { $("diagram-state").textContent = T("Im Feld steht schon ein eigenes Diagramm. Leeren Sie es zuerst, dann passt die Vorlage hinein."); kinds.value = ""; return; }
    code.value = pick[1]; preview();
  });
  code.addEventListener("keydown", e => { if (e.key === "Enter" && !e.ctrlKey) { const row = /^[ \t]*/.exec(code.value.slice(0, code.selectionStart).split("\n").at(-1))[0]; if (row) { e.preventDefault(); code.setRangeText("\n" + row, code.selectionStart, code.selectionEnd, "end"); code.dispatchEvent(new Event("input", { bubbles: true })); } } });
  $("diagram-cancel").addEventListener("click", () => box.close());
  $("diagram-form").addEventListener("submit", async e => {
    e.preventDefault();
    if (!code.value.trim()) return preview();
    const source = now().replace(/^\s*`{3,}.*$/gm, ""), r = await Diagrams.render(source);
    if (r.error) return preview();   // Kaputtes kommt nicht in den Text
    box.close(); finish?.(source);
  });
}
