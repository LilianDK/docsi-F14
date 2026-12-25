/* Layout einstellen, Adresse #layout-<Buch>: links Bausteine und Seite, rechts die fertigen Seiten (js/layout.js).
   Alles geht mit der Tastatur. In der Vorschau lassen sich Bausteine zusätzlich anklicken und ziehen. */
Layout.current = null;
Layout.parse = hash => /^layout-([\w-]+)$/.exec(hash)?.[1] || null;
{
  const { $, esc, bookIcon } = Book, box = $("layout-body"), sheets = $("layout-pages");
  const TONES = { "": T("ohne"), tint: T("helle Fläche"), accent: T("Akzentfarbe"), line: T("Linie oben") }, GROUPS = ["page", "look", "lines", "saved"];
  const SUPPLIED = { klar: T("Klar"), kraeftig: T("Kräftig"), blatt: T("Produktblatt") }, SIZES = { A4: "A4", A5: "A5", LETTER: "Letter" };
  let chosen = "", past = [], saved = null, made = null, html = "", wait = 0, open = new Set(), drop = null, late = false, down = false;

  const book = () => Docs.books().find(b => b.id === Layout.current && b.layout), now = () => Layout.of(book()), can = () => Store.canEdit(Layout.current);
  const say = (text = "", bad = false) => { $("layout-state").textContent = text; $("layout-state").classList.toggle("bad", bad); };
  // undoable: die Stelle davor merken. Schnelles Tippen im selben Feld zählt als ein Schritt
  let typing = "";
  function put(change, field = "", delay = 0) {
    if (!can()) return;
    const { rev, ...before } = Store.data.layouts[Layout.current] || {};
    if (!field || field !== typing) past = [...past.slice(-49), before];
    typing = field;
    Store.put("layouts", Layout.current, { ...before, ...change, rev }, delay);
    say(); draw(); soon();
  }
  const blocks = () => Layout.get(Layout.current).blocks || [];
  const change = (id, more, field, delay) => put({ blocks: blocks().map(x => x.id === id ? { ...x, ...more } : x) }, field && `${id}/${field}`, delay);
  const name = (x, b) => { const t = x.source && Links.topics(b).find(t => t.id === x.source); return t ? t.title : Layout.KINDS[x.kind]; };

  // ---------- Formular ----------
  const off = () => can() ? "" : " disabled";
  const number = (key, label, value, min, max, unit = "", step = 1) => `<label>${label}${unit && ` (${unit})`}<input type="number" id="l-${key}" data-number="${key}" min="${min}" max="${max}" step="${step}" value="${value}"${off()}></label>`;
  const select = (key, label, value, options) => `<label>${label}<select id="l-${key}" data-pick="${key}"${off()}>${Object.entries(options).map(([k, v]) => `<option value="${esc(k)}"${k === String(value) ? " selected" : ""}>${esc(v)}</option>`).join("")}</select></label>`;
  const text = (key, label, value, max, rows = 0, hint = "") => `<label class="wide">${label}${rows ? `<textarea id="l-${key}" data-text="${key}" rows="${rows}" maxlength="${max}"${off()}>${esc(value)}</textarea>` : `<input id="l-${key}" data-text="${key}" maxlength="${max}" value="${esc(value)}" autocomplete="off"${off()}>`}${hint && `<small>${hint}</small>`}</label>`;
  const tick = (key, label, on) => `<label class="tick wide"><input type="checkbox" id="l-${key}" data-tick="${key}"${on ? " checked" : ""}${off()}> ${label}</label>`;
  const act = (what, label, no, more = "") => `<button type="button" class="link" id="l-act-${what}" data-act="${what}"${more}${no || !can() ? " disabled" : ""}>${label}</button>`;
  const image = (key, label, value, standard) => `<div class="pick wide" role="group" aria-label="${label}"><span>${label}</span>${standard ? `<button type="button" id="l-${key}-auto" data-image="${key}" data-set="" aria-pressed="${!value}"${off()}>${standard}</button>` : ""}<button type="button" id="l-${key}-file" data-image="${key}" data-file aria-pressed="${!!value && value !== "none"}"${off()}>${T("Eigenes hochladen")}</button>${key === "background" || key === "logo" ? `<button type="button" id="l-${key}-none" data-image="${key}" data-set="${key === "logo" ? "none" : ""}" aria-pressed="${key === "logo" ? value === "none" : !value}"${off()}>${T("Ohne")}</button>` : ""}</div>`;

  function tools(x, i, all, b, l) {
    const own = Object.fromEntries(Links.topics(b).map(t => [t.id, `${t.nr} ${t.title}`]));
    const fields = [];
    if (!["title", "logo", "qr"].includes(x.kind)) fields.push(select("source", T("Inhalt"), x.source, { "": T("Eigener Text"), ...(x.source && !own[x.source] && { [x.source]: T("Abschnitt fehlt") }), ...own }));
    fields.push(select("kind", T("Darstellung"), x.kind, Layout.KINDS));
    fields.push(number("width", T("Breite in Spalten, von {n}", { n: l.columns }), Math.min(x.width, l.columns), 1, l.columns), number("height", T("Mindesthöhe"), x.height, 0, 400, "mm"), number("scale", T("Größe"), x.scale, 60, 200, "%", 5));
    fields.push(select("tone", T("Fläche"), x.tone, TONES), select("align", T("Ausrichtung"), x.align, { "": T("links"), center: T("mittig") }));
    if (x.kind === "qr") fields.push(text("text", T("Adresse im QR-Code"), x.text, 2000, 0));
    else if (!x.source && !["title", "logo", "picture"].includes(x.kind)) fields.push(text("text", T("Eigener Text"), x.text, 2000, 4, x.kind === "contact" ? T("Leer heißt: Organisation und Ansprechpartner vom Deckblatt.") : ""));
    if (x.kind === "picture") fields.push(image("image", T("Bild"), x.image, x.source ? T("Aus dem Abschnitt") : ""), ...(x.image && x.image !== "none" ? [text("alt", T("Beschreibung für Menschen, die das Bild nicht sehen"), x.alt, 400, 2)] : []));
    if (x.source) fields.push(tick("heading", T("Überschrift zeigen"), x.heading));
    const t = Links.topics(b).find(t => t.id === x.source);
    return `<div class="otools ltools">${fields.join("")}<p class="acts wide">${act("up", T("Nach oben"), !i)}${act("down", T("Nach unten"), i === all.length - 1)}${act("hide", x.hidden ? T("Wieder zeigen") : T("Ausblenden"))}${act("remove", T("Entfernen"))}${t ? `<a class="link" href="#${esc(t.id)}">${T("Text bearbeiten")}</a>` : ""}</p></div>`;
  }
  const group = (key, label, inner) => `<details data-group="${key}"${open.has(key) ? " open" : ""}><summary id="l-group-${key}">${label}</summary><div class="lgroup">${inner}</div></details>`;
  function draw(focus) {
    const b = book();
    if (!b) return;
    const l = now(), empty = new Set(made?.notes.filter(x => x.empty).map(x => x.id)), standard = Layout.standard();
    const color = (key, label) => `<div class="lcolor"><label>${label}<input type="color" id="l-color-${key}" data-color="${key}" value="${l[key] || standard[key]}"${off()}></label>${l[key] ? `<button type="button" class="link" id="l-color-${key}-reset" data-uncolor="${key}" aria-label="${T("Standard für {a}", { a: label })}"${off()}>${T("Standard")}</button>` : ""}</div>`;
    const next = `<p class="from">${bookIcon(b)}<span${T.doc}>${esc(b.title)}</span></p><h1 id="layout-title" tabindex="-1">${T("Layout")}</h1>
      <p class="intro">${T("So sehen die Seiten im PDF aus. Die Texte stehen in den Kapiteln des Buchs, hier legen Sie fest, was wo und wie erscheint. Ein Release hält das Layout mit fest.")}</p>
      <p class="acts">${act("undo", T("Rückgängig"), !past.length)}<button type="button" class="link" id="l-act-pdf" data-act="pdf">${T("PDF des Entwurfs")}</button></p>
      <h2>${T("Bausteine")}</h2><p class="meta">${T("Sie füllen das Raster Zeile um Zeile. Die Reihenfolge ist auch die zum Vorlesen.")}</p>
      <ol class="outline lblocks">${l.blocks.map((x, i) => `<li${x.id === chosen ? ' class="on"' : ""}><div class="oline"><button type="button" class="oname" id="l-block-${x.id}" data-block="${x.id}" aria-expanded="${x.id === chosen}"><span${x.source ? T.doc : ""}>${esc(name(x, b))}</span><small>${[T("{a} von {b}", { a: Math.min(x.width, l.columns), b: l.columns }), x.hidden ? T("ausgeblendet") : empty.has(x.id) ? T("leer, erscheint nicht") : ""].filter(Boolean).join(", ")}</small></button></div>${x.id === chosen ? tools(x, i, l.blocks, b, l) : ""}</li>`).join("")}</ol>
      <form id="layout-add" class="ladd"><label>${T("Neuer Baustein")}<select id="l-new"${off()}>${Object.entries(Layout.KINDS).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></label><button type="submit" class="add" id="l-add"${off()}>${T("Hinzufügen")}</button></form>
      ${group("page", T("Seite"), select("size", T("Format"), l.size, SIZES) + select("landscape", T("Ausrichtung"), l.landscape ? "1" : "", { "": T("hoch"), 1: T("quer") }) + number("top", T("Rand oben"), l.top, 5, 60, "mm") + number("bottom", T("Rand unten"), l.bottom, 5, 60, "mm") + number("left", T("Rand links"), l.left, 5, 60, "mm") + number("right", T("Rand rechts"), l.right, 5, 60, "mm") + number("columns", T("Spalten im Raster"), l.columns, 1, 12) + number("gap", T("Abstand der Bausteine"), l.gap, 0, 20, "mm"))}
      ${group("look", T("Farben und Schriften"), color("text", T("Text")) + color("accent", T("Akzent")) + color("tint", T("Helle Fläche")) + color("paper", T("Hintergrund")) + image("background", T("Bild im Hintergrund"), l.background, "") + image("logo", T("Logo"), l.logo, T("Vom Deckblatt")) + select("heading_font", T("Schrift für Überschriften"), l.heading_font, Layout.FONTS) + select("text_font", T("Schrift für Text"), l.text_font, Layout.FONTS) + number("title_size", T("Titel"), l.title_size, 12, 80, "pt") + number("heading_size", T("Überschriften"), l.heading_size, 7, 30, "pt", .5) + number("body_size", T("Text"), l.body_size, 6, 16, "pt", .5) + number("line", T("Zeilenabstand"), l.line, 1, 2, "", .05))}
      ${group("lines", T("Kopf- und Fußzeile"), text("header", T("Kopfzeile"), l.header, 160) + text("footer", T("Fußzeile"), l.footer, 160, 0, T("{titel}, {version} und {datum} füllt docsi aus.", { titel: "{titel}", version: "{version}", datum: "{datum}" })) + tick("numbers", T("Seitenzahlen"), l.numbers))}
      ${group("saved", T("Vorlagen"), `<p class="wide meta">${T("Eine Vorlage ersetzt das ganze Layout. Die Texte im Buch bleiben, eigene Texte und Bilder in Bausteinen gehen verloren. „Rückgängig“ holt alles zurück.")}</p><ul class="wide lsaved">${(saved || []).map(t => `<li><span>${esc(SUPPLIED[t.id] || t.name)}</span><span>${act("use", T("Anwenden"), false, ` data-template="${t.id}" aria-label="${T("Anwenden")}: ${esc(t.name)}"`).replace("l-act-use", `l-use-${t.id}`)}${t.own ? act("drop", T("Löschen"), false, ` data-template="${t.id}" aria-label="${T("Löschen")}: ${esc(t.name)}"`).replace("l-act-drop", `l-drop-${t.id}`) : ""}</span></li>`).join("")}</ul>
        <form id="layout-keep" class="ladd wide"><label>${T("Dieses Layout als Vorlage speichern")}<input id="l-name" maxlength="60" autocomplete="off" placeholder="${T("Name")}"${off()}></label><button type="submit" class="add" id="l-keep"${off()}>${T("Speichern")}</button><small>${T("Gilt für alle Projekte, ohne Texte und Bilder.")}</small></form>`)}
      <input id="layout-file" type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml" hidden>`;
    if (next === html && box.firstChild) return;
    const active = box.contains(document.activeElement) ? document.activeElement : null, at = focus || active?.id;
    // Wer gerade tippt oder klickt, behält sein Feld. Nachgeholt wird es beim Verlassen oder Loslassen
    late = !focus && !!html && (down || !!active?.matches("textarea, input:not([type=checkbox])"));
    if (late) return;
    const kept = $("l-name")?.value || "";
    box.innerHTML = html = next;
    if (kept) $("l-name").value = kept;
    if (at && document.activeElement?.id !== at) ($(at) || $("layout-title")).focus({ preventScroll: true });
  }

  // ---------- Vorschau ----------
  const soon = () => { clearTimeout(wait); wait = setTimeout(preview, 250); };
  let turn = 0, drawn = "";
  async function preview() {
    const b = book(), mine = ++turn;
    if (!b || S.view !== "layout") return;
    try { const next = await Layout.make(b); if (mine !== turn) return; made = next; } catch (e) { if (mine === turn) sheets.innerHTML = `<p class="bad">${esc(e?.text || T("Die Vorschau ließ sich nicht erstellen."))}</p>`; return; }
    const notes = [...new Map(made.notes.filter(x => x.text).map(x => [`${x.id}${x.text}`, x])).values()], l = now();
    const list = notes.map(x => { const at = l.blocks.find(y => y.id === x.id); return `<li${x.bad ? ' class="bad"' : ""}>${at ? `<button type="button" class="link" data-goto="${x.id}">${esc(name(at, b))}</button>: ` : ""}${esc(x.text)}</li>`; }).join("");
    if ($("layout-notes").innerHTML !== list) $("layout-notes").innerHTML = list;
    const pages = made.pages.map((_, i) => `<figure class="lpage${i >= l.limit ? " over" : ""}">${Layout.svg(made, i, chosen)}<figcaption>${T("Seite {a} von {b}", { a: i + 1, b: made.pages.length })}${i >= l.limit ? `, ${T("zu viel")}` : ""}</figcaption></figure>`).join("");
    if (pages !== drawn) sheets.innerHTML = drawn = pages;
    draw();
  }
  const mark = () => { for (const r of sheets.querySelectorAll(".spot")) r.classList.toggle("on", r.dataset.block === chosen); };
  function choose(id, focus) { chosen = id; draw(focus || `l-block-${id}`); mark(); if (id) $(`l-block-${id}`)?.scrollIntoView({ block: "nearest" }); }
  Layout.refresh = () => { if (book()) { draw(); soon(); } };
  Layout.show = () => {
    chosen = ""; past = []; typing = ""; html = drawn = ""; made = null; saved = null; sheets.innerHTML = ""; $("layout-notes").innerHTML = ""; say(); draw(); preview();
    const id = Layout.current;
    Api.json("GET", Store.url(`/books/${id}/layout-templates`)).then(r => { if (id === Layout.current) { saved = r; draw(); } }, () => {});
  };

  // ---------- Bedienung ----------
  const BLOCK = new Set(Object.keys(Layout.BLOCK).concat("kind")), field = (key, value, typed) => BLOCK.has(key) ? change(chosen, { [key]: value }, typed && key, typed ? 600 : 0) : put({ [key]: value }, typed && key, typed ? 600 : 0);
  const move = (id, to) => { const list = blocks(), from = list.findIndex(x => x.id === id), rest = list.filter(x => x.id !== id); if (from < 0 || to < 0 || to > rest.length || to === from) return; rest.splice(to, 0, list[from]); put({ blocks: rest }); };
  box.addEventListener("input", e => {
    const { text, color } = e.target.dataset;
    if (text) field(text, e.target.value, text);
    if (color) put({ [color]: e.target.value }, color, 400);
  });
  box.addEventListener("change", e => {
    const { number, pick, tick } = e.target.dataset, el = e.target;
    if (number) {
      const step = +el.step, v = Math.min(+el.max, Math.max(+el.min, Math.round((+el.value || +el.min) / step) * step));
      el.value = +v.toFixed(2); field(number, +v.toFixed(2)); html = ""; draw(el.id);
    }
    if (pick) field(pick, pick === "landscape" ? !!el.value : el.value);
    if (tick) field(tick, el.checked);
    if (el.id === "layout-file" && el.files[0]) upload(el.dataset.key, el.files[0]);
  });
  const again = () => setTimeout(() => { if (late && S.view === "layout") draw(); }, 0);
  box.addEventListener("focusout", again);
  box.addEventListener("pointerdown", () => { down = true; });
  for (const e of ["pointerup", "pointercancel"]) addEventListener(e, () => { if (down) { down = false; again(); } });
  box.addEventListener("toggle", e => { const key = e.target.dataset?.group; if (key) { if (e.target.open) open.add(key); else open.delete(key); } }, true);
  box.addEventListener("submit", async e => {
    e.preventDefault();
    if (e.target.id === "layout-add") {
      const id = "b" + Api.id(6), kind = $("l-new").value;
      put({ blocks: [...blocks(), { id, kind, width: kind === "qr" ? 1 : now().columns }] }); choose(id);
    } else {
      const label = $("l-name").value.trim();
      if (!label) return $("l-name").focus();
      try { await Store.flush(); saved = await Api.json("POST", Store.url(`/books/${Layout.current}/layout-templates`), { name: label }); $("l-name").value = ""; html = ""; draw("l-name"); say(T("Vorlage gespeichert.")); } catch (x) { say(x.text, true); }
    }
  });
  box.addEventListener("click", async e => {
    const el = e.target.closest("button");
    if (!el) return;
    const { act: what, block, image: key, set, uncolor, template } = el.dataset, at = blocks().findIndex(x => x.id === chosen);
    if (block) return choose(chosen === block ? "" : block, `l-block-${block}`);
    if (uncolor) { put({ [uncolor]: "" }); return draw(`l-color-${uncolor}`); }
    if (key && set !== undefined) return field(key, set);
    if (key) { const f = $("layout-file"); f.dataset.key = key; f.value = ""; return f.click(); }
    if (what === "up" || what === "down") { move(chosen, at + (what === "up" ? -1 : 1)); const same = $(el.id); if (!same || same.disabled) $(`l-block-${chosen}`).focus(); say(T("Platz {a} von {b}.", { a: blocks().findIndex(x => x.id === chosen) + 1, b: blocks().length })); }
    if (what === "hide") change(chosen, { hidden: !blocks()[at].hidden });
    if (what === "remove") { const rest = blocks().filter(x => x.id !== chosen); put({ blocks: rest }); choose("", rest.length ? `l-block-${rest[Math.min(at, rest.length - 1)].id}` : "l-new"); say(T("Baustein entfernt. „Rückgängig“ holt ihn zurück.")); }
    if (what === "undo") { const before = past.pop(); typing = ""; if (before) { Store.put("layouts", Layout.current, { ...before, rev: Store.data.layouts[Layout.current]?.rev }); html = ""; draw(past.length ? "l-act-undo" : "layout-title"); soon(); say(T("Letzte Änderung zurückgenommen.")); } }
    if (what === "use") { const t = saved.find(t => t.id === template); chosen = ""; const { rev, ...old } = Store.data.layouts[Layout.current]; past.push(old); typing = ""; Store.put("layouts", Layout.current, { ...t.settings, rev }); html = ""; draw(el.id); soon(); say(T("Vorlage angewendet.")); }
    if (what === "drop") try { await Api.send("DELETE", `layout-templates/${template}`); saved = saved.filter(t => t.id !== template); draw("l-name"); say(T("Vorlage gelöscht.")); } catch (x) { say(x.text, true); }
    if (what === "pdf") {
      say(T("PDF wird erstellt …"));
      try { const b = book(); Api.keep((await Layout.pdf(b)).blob, `${Store.project.name} ${b.title} Entwurf.pdf`.replace(/[\\/:*?"<>|]/g, "-")); say(T("PDF gespeichert.")); } catch { say(T("Das PDF konnte nicht erstellt werden."), true); }
    }
  });
  async function upload(key, file) {
    const id = Layout.current, block = chosen, src = URL.createObjectURL(file);
    say(T("Bild wird hochgeladen …"));
    try {
      const ref = await Covers.keep(src, 1800, /png|svg/.test(file.type) || key === "logo" ? "image/png" : "image/jpeg", id);
      if (id !== Layout.current) return;
      if (key === "image") change(block, { image: ref }); else put({ [key]: ref });
    } catch (e) { say(e?.text || T("Dieses Bild konnte nicht übernommen werden. Möglich sind PNG, JPG, WebP und SVG."), true); } finally { URL.revokeObjectURL(src); }
  }
  $("layout-notes").addEventListener("click", e => { const id = e.target.dataset.goto; if (id) choose(id); });

  // In der Vorschau: anklicken wählt, ziehen setzt vor oder hinter einen anderen Baustein
  let held = null;
  const spot = e => document.elementFromPoint(e.clientX, e.clientY)?.closest?.(".spot");
  sheets.addEventListener("pointerdown", e => { const s = e.target.closest(".spot"); if (s && e.button === 0) held = { id: s.dataset.block, x: e.clientX, y: e.clientY, moved: false }; });
  addEventListener("pointermove", e => {
    if (!held || !can() || !held.moved && Math.hypot(e.clientX - held.x, e.clientY - held.y) < 6) return;
    held.moved = true; e.preventDefault(); sheets.classList.add("dragging");
    const s = spot(e), r = s?.getBoundingClientRect(), after = r && (r.width < sheets.clientWidth * .6 ? e.clientX > r.x + r.width / 2 : e.clientY > r.y + r.height / 2);
    drop = s && s.dataset.block !== held.id ? { id: s.dataset.block, after } : null;
    for (const x of sheets.querySelectorAll(".spot")) x.classList.toggle("goal", x.dataset.block === drop?.id);
  });
  addEventListener("pointerup", () => {
    const h = held; held = null; sheets.classList.remove("dragging");
    if (!h) return;
    if (!h.moved) return choose(h.id);
    for (const x of sheets.querySelectorAll(".goal")) x.classList.remove("goal");
    const goal = drop, to = blocks().filter(x => x.id !== h.id).findIndex(x => x.id === goal?.id);
    drop = null; if (to < 0) return;
    chosen = h.id; move(h.id, to + (goal.after ? 1 : 0));
  });
  addEventListener("pointercancel", () => { held = null; sheets.classList.remove("dragging"); });
}
