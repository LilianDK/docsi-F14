/* Seite „Begriffsmodell“ eines Buchs: Begriffe, Arten und Beziehungen als Tabelle oder Graph, in jeder angelegten Sprache.
   Begriffe gelten im ganzen Projekt. Pflegen darf sie, wer die vollständige Dokumentation bearbeitet, jedes Buch kann sie für sich anpassen. */
const Concepts = { current: null, parse: hash => /^begriffe-([\w-]+)$/.exec(hash)?.[1] || null };
{
  const { $, esc, store, books, bookIcon } = Book, box = $("concepts-body"), detail = $("concept-detail");
  let model = null, book = null, chosen = null, editing = null, problem = "", lang = store.get("begriffe-sprache") || T.language, view = store.get("begriffe-ansicht") || "table";
  let query = "", kind = "", state = "", zoom = 0;   // zoom 0: so groß, dass alles hineinpasst, aber lesbar bleibt

  const say = (text, bad) => { $("concept-state").textContent = text; $("concept-state").classList.toggle("bad", !!bad); };
  const text = e => e.texts[lang] || e.texts.de, name = e => text(e).name, by = (list, id) => model[list].find(e => e.id === id);
  const languages = () => Object.entries(model.languages).map(([l, label]) => [l, T.said(label)]);
  const kindName = id => { const k = by("kinds", id); return k ? name(k) : id; };
  const note = e => e.notes?.[lang] || text(e).note;
  const verb = (l, back) => { const v = by("verbs", l.verb), t = v && text(v); return !t ? l.verb : back ? t.inverse || `← ${t.name}` : t.name; };
  const relations = id => [...model.links.filter(l => l.source === id).map(l => ({ l, other: l.target, back: false })), ...model.links.filter(l => l.target === id && l.source !== id).map(l => ({ l, other: l.source, back: true }))];
  const tags = e => `${e.confirmed ? "" : `<span class="tag open">${T("Vorschlag")}</span>`}${e.planned ? `<span class="tag">${T("Geplant")}</span>` : ""}`;
  const url = more => Store.url(`/concepts/${more}`);

  const shown = () => {
    const words = query.toLowerCase(), list = state === "hidden" ? model.hidden : model.concepts;
    return list.filter(e => (!kind || e.kind === kind) && (state !== "open" || !e.confirmed) && (state !== "planned" || e.planned)
      && (!words || Object.values(e.texts).some(t => [t.name, t.short, t.note, ...t.also, ...t.avoid].join(" ").toLowerCase().includes(words)))).sort((a, b) => name(a).localeCompare(name(b), lang));
  };

  function table(list) {
    const others = Object.keys(model.languages).filter(l => l !== lang);
    return `<div class="scroll"><table class="concepts"><thead><tr><th scope="col">${T("Begriff")}</th><th scope="col">${T("Art")}</th><th scope="col">${T("Erklärung")}</th><th scope="col">${T("Beziehungen")}</th></tr></thead><tbody>
      ${list.map(e => `<tr${e.id === chosen ? ' class="on"' : ""}><th scope="row"><button type="button" class="cname" data-id="${e.id}" id="cname-${e.id}" aria-pressed="${e.id === chosen}">${esc(name(e))}</button>${text(e).short ? ` <span class="meta">${esc(text(e).short)}</span>` : ""}
        ${others.map(l => e.texts[l] && e.texts[l].name !== name(e) ? `<small lang="${l}">${esc(e.texts[l].name)}</small>` : "").join("")}${tags(e)}</th>
        <td>${esc(kindName(e.kind))}</td><td${lang === T.language ? "" : T.doc}>${esc(note(e))}</td><td>${relations(e.id).slice(0, 4).map(r => `<span class="rel">${esc(verb(r.l, r.back))} <b>${esc(name(by("concepts", r.other)))}</b></span>`).join("")}${relations(e.id).length > 4 ? `<span class="rel meta">${T("und {n} weitere", { n: relations(e.id).length - 4 })}</span>` : ""}</td></tr>`).join("")}</tbody></table></div>`;
  }
  function graph(list) {
    const ids = new Set(list.map(e => e.id)), one = chosen && by("concepts", chosen) ? chosen : null;
    const part = one ? model : { ...model, concepts: list, links: model.links.filter(l => ids.has(l.source) && ids.has(l.target)) };
    const g = ConceptGraph.draw(part, one, name, l => verb(l), zoom || 1), used = new Set(part.concepts.map(e => e.kind));
    return `<p class="gbar">${one ? `<button type="button" class="link" data-all>${T("Alle Begriffe zeigen")}</button>` : ""}<button type="button" class="link" data-zoom="1.25">${T("Größer")}</button><button type="button" class="link" data-zoom="0.8">${T("Kleiner")}</button><button type="button" class="link" data-zoom="0">${T("Ausgangsgröße")}</button>
      ${g.cut > 0 ? `<span class="meta">${T("{n} Begriffe mit wenigen Beziehungen fehlen im Bild. In der Tabelle stehen alle.", { n: g.cut })}</span>` : ""}</p>
      <div class="gbox" id="gbox">${g.html}</div><ul class="glegend">${model.kinds.map((k, i) => used.has(k.id) ? `<li class="${ConceptGraph.ink(i)}"><svg viewBox="-7 -7 14 14" aria-hidden="true">${ConceptGraph.shape(i, 5)}</svg>${esc(name(k))}</li>` : "").join("")}</ul>`;
  }

  function draw() {
    const b = books().find(b => b.id === Concepts.current);
    if (!b || !model) { box.innerHTML = b ? `<h1 id="concepts-title" tabindex="-1">${T("Begriffsmodell")}</h1><p>${esc(problem || T("Wird geladen …"))}</p>` : ""; detail.hidden = true; return; }
    const list = shown(), open = model.concepts.filter(e => !e.confirmed).length + model.links.filter(l => !l.confirmed).length, master = model.can.model && b.id === "kern", focus = document.activeElement?.id;
    const pick = (what, value, list) => `<div class="kinds2" role="group" aria-label="${what === "view" ? T("Ansicht") : T("Sprache der Begriffe")}">${list.map(([k, label]) => `<button type="button" class="link" id="c-${what}-${k}" data-${what}="${k}" aria-pressed="${k === value}">${esc(label)}</button>`).join("")}</div>`;
    const top = `<p class="from">${bookIcon(b)}<span>${esc(b.title)}</span></p><h1 id="concepts-title" tabindex="-1">${T("Begriffsmodell")}</h1>
      <p class="intro">${b.id === "kern" ? T("Die Begriffe dieses Projekts, was sie bedeuten und wie sie zusammenhängen. Sie gelten für alle Bücher, in jeder Sprache.") : T("Die Begriffe aus diesem Buch. Sie gelten im ganzen Projekt, hier lassen sie sich ausblenden oder anders erklären.")}</p>
      ${master && open ? `<div class="box"><p>${T("{n} Einträge sind Vorschläge. Andere Bücher und die Schreibhilfe nutzen nur, was bestätigt ist.", { n: open })}</p><p class="acts"><button type="button" class="link" data-confirm>${T("Alle angezeigten bestätigen")}</button></p></div>` : ""}`;
    const bar = `<div class="cbar">${pick("view", view, [["table", T("Tabelle")], ["graph", T("Graph")]])}${pick("lang", lang, languages())}
      <label class="field">${T("Suchen")}<input type="search" id="c-query" autocomplete="off"></label>
      <label class="field">${T("Art")}<select id="c-kind"><option value="">${T("Alle")}</option>${model.kinds.map(k => `<option value="${k.id}"${k.id === kind ? " selected" : ""}>${esc(name(k))}</option>`).join("")}</select></label>
      <label class="field">${T("Stand")}<select id="c-state">${[["", T("Alle")], ...(master ? [["open", T("Vorschläge")]] : []), ["planned", T("Geplant")], ...(model.hidden.length ? [["hidden", T("Nicht in diesem Buch")]] : [])].map(([k, l]) => `<option value="${k}"${k === state ? " selected" : ""}>${l}</option>`).join("")}</select></label></div>`;
    const body = list.length ? (view === "graph" && state !== "hidden" ? graph(list) : table(list)) : `<p>${model.concepts.length || model.hidden.length ? T("Kein Begriff gefunden.") : master ? T("Noch kein Begriff. Legen Sie den ersten an oder lesen Sie eine Datei ein.") : T("In diesem Buch kommt noch kein bestätigter Begriff vor.")}</p>`;
    const count = `<p class="meta" role="status">${T("{n} Begriffe", { n: list.length })}</p>`;
    const end = master ? `<p class="acts cacts"><button type="button" class="add" data-new>${T("Begriff hinzufügen")}</button><label class="link">${T("Datei einlesen")}<input id="concept-file" type="file" accept=".json,application/json"></label></p>
      <details class="cconf" id="cconf"${$("cconf")?.open ? " open" : ""}><summary>${T("Arten und Beziehungsarten")}</summary>${conf("kind", model.kinds)}${conf("verb", model.verbs)}</details>` : "";
    box.innerHTML = top + bar + count + body + end;
    $("c-query").value = query;
    drawDetail();
    if (focus && document.activeElement?.id !== focus) $(focus)?.focus({ preventScroll: true });
    centre();
  }
  // Der Graph ist oft größer als sein Fenster: Mitte oder gewählten Begriff zeigen
  const size = () => zoom || Math.min(1, Math.max(.65, $("gbox").clientWidth / $("gbox").firstElementChild.dataset.width));
  function centre() {
    const win = $("gbox"), svg = win?.firstElementChild, to = win?.querySelector(".gnode.on .gring");
    if (!svg) return;
    svg.style.width = `${Math.round(svg.dataset.width * size())}px`;
    const a = win.getBoundingClientRect(), r = to?.getBoundingClientRect();
    win.scrollLeft = r ? r.x + win.scrollLeft - a.x - a.width / 2 : (win.scrollWidth - a.width) / 2;
    win.scrollTop = r ? r.y + win.scrollTop - a.y - a.height / 2 : (win.scrollHeight - a.height) / 2;
  }

  // Arten und Beziehungsarten: eine Zeile je Eintrag, gespeichert wird beim Verlassen eines Felds
  function conf(sort, list) {
    const cols = languages().flatMap(([l, label]) => [["name", l, T(sort === "kind" ? "Art, {l}" : "Beziehung, {l}", { l: label })], ...(sort === "verb" ? [["inverse", l, T("Umgekehrt, {l}", { l: label })]] : [])]);
    return `<h2>${sort === "kind" ? T("Arten") : T("Beziehungsarten")}</h2><div class="scroll"><table class="conf"><thead><tr>${cols.map(c => `<th scope="col">${esc(c[2])}</th>`).join("")}<td></td></tr></thead><tbody>
      ${list.map(k => `<tr data-sort="${sort}" data-key="${k.id}">${cols.map(([f, l, label]) => `<td><input id="conf-${sort}-${k.id}-${f}-${l}" data-f="${f}" data-l="${l}" maxlength="60" aria-label="${esc(label)}" value="${esc(k.texts[l]?.[f] || "")}"></td>`).join("")}<td><button type="button" class="link" data-drop="${sort}" aria-label="${T("{name} entfernen", { name: esc(name(k)) })}">${T("Entfernen")}</button></td></tr>`).join("")}</tbody></table></div>
      <p><button type="button" class="link" data-add="${sort}">${sort === "kind" ? T("Art hinzufügen") : T("Beziehungsart hinzufügen")}</button></p>`;
  }

  // ---------- Ein Begriff ----------
  function drawDetail() {
    const e = editing?.id === "" ? null : by("concepts", chosen) || by("hidden", chosen);
    detail.hidden = !e && !editing;
    if (detail.hidden) { detail.innerHTML = ""; return; }
    if (editing) return;   // gerade in Arbeit, siehe edit()
    const master = model.can.model, topic = p => Book.topic(p.topic), rel = relations(e.id);
    const from = p => p.source === "doku" && topic(p) ? `<a href="#${p.topic}">${esc(topic(p).t.title)}</a>` : `<code>${esc(p.file)}${p.line ? `, ${T("Zeile")} ${p.line}` : ""}</code>`;
    detail.innerHTML = `<div class="chead"><h2 id="concept-name" tabindex="-1">${esc(name(e))}</h2><button type="button" class="link" data-close>${T("Schließen")}</button></div>
      <p class="meta">${esc(kindName(e.kind))}${text(e).short ? ` · ${esc(text(e).short)}` : ""} ${tags(e)}</p>${note(e) ? `<p>${esc(note(e))}</p>` : ""}
      <dl>${languages().filter(([l]) => l !== lang && e.texts[l]).map(([l, label]) => `<dt>${esc(label)}</dt><dd lang="${l}">${esc(e.texts[l].name)}</dd>`).join("")}
      ${text(e).also.length ? `<dt>${T("Auch")}</dt><dd>${esc(text(e).also.join(", "))}</dd>` : ""}${text(e).avoid.length ? `<dt>${T("Nicht")}</dt><dd>${esc(text(e).avoid.join(", "))}</dd>` : ""}</dl>
      ${rel.length ? `<h3>${T("Beziehungen")}</h3><ul>${rel.map(r => `<li><span>${esc(verb(r.l, r.back))} <button type="button" class="link" data-id="${r.other}">${esc(name(by("concepts", r.other)))}</button>${r.l.confirmed ? "" : `<span class="tag open">${T("Vorschlag")}</span>`}${r.l.planned ? `<span class="tag">${T("Geplant")}</span>` : ""}</span>
        ${master ? `<span class="acts">${r.l.confirmed ? "" : `<button type="button" class="link" data-ok-link="${r.l.id}">${T("Bestätigen")}</button>`}<button type="button" class="link" data-share="${r.l.id}" aria-pressed="${r.l.shared}">${r.l.shared ? T("In allen Büchern") : T("In andere Bücher")}</button><button type="button" class="link" data-cut="${r.l.id}">${T("Entfernen")}</button></span>` : ""}</li>`).join("")}</ul>` : ""}
      ${e.places.length ? `<details><summary>${T("Fundstellen")}: ${e.places.length}</summary><ul>${e.places.map(p => `<li>${from(p)}${p.quote ? `<q>${esc(p.quote)}</q>` : ""}</li>`).join("")}</ul></details>` : ""}
      <p class="acts">${master && !e.confirmed ? `<button type="button" class="link" data-ok="${e.id}">${T("Bestätigen")}</button>` : ""}${master ? `<button type="button" class="link" data-edit>${T("Bearbeiten")}</button><button type="button" class="link" data-link>${T("Beziehung hinzufügen")}</button>` : ""}
      ${model.can.book && Concepts.current !== "kern" ? `<button type="button" class="link" data-show="${by("hidden", e.id) ? "1" : "0"}">${by("hidden", e.id) ? T("In diesem Buch zeigen") : T("In diesem Buch ausblenden")}</button><button type="button" class="link" data-note>${T("Hier anders erklären")}</button>` : ""}
      ${master ? `<button type="button" class="link" data-remove>${T("Löschen")}</button>` : ""}</p>`;
  }
  const field = (label, id, value, max, area) => `<label>${label}${area ? `<textarea id="${id}" maxlength="${max}" rows="3">${esc(value)}</textarea>` : `<input id="${id}" maxlength="${max}" autocomplete="off" value="${esc(value)}">`}</label>`;
  const buttons = `<p class="acts"><button type="submit" class="add">${T("Speichern")}</button><button type="button" class="link" data-cancel>${T("Abbrechen")}</button></p>`;
  function form(what, html) {
    editing = what; detail.hidden = false;
    detail.innerHTML = `<form class="user" data-form="${what.form}" autocomplete="off">${html}${buttons}</form>`;
    detail.querySelector("input, textarea, select").focus();
  }
  const edit = e => form({ form: "concept", id: e?.id || "", rev: e?.rev || 0 }, `<h2>${e ? T("Begriff bearbeiten") : T("Neuer Begriff")}</h2>
    <label>${T("Art")}<select id="f-kind">${model.kinds.map(k => `<option value="${k.id}"${k.id === e?.kind ? " selected" : ""}>${esc(name(k))}</option>`).join("")}</select></label>
    ${languages().map(([l, label]) => { const t = e?.texts[l] || { name: "", short: "", also: [], avoid: [], note: "" }; return `<fieldset><legend>${esc(label)}</legend>${field(T("Begriff"), `f-name-${l}`, t.name, 80)}${field(T("Abkürzung"), `f-short-${l}`, t.short, 20)}${field(T("Auch, mit Komma getrennt"), `f-also-${l}`, t.also.join(", "), 800)}${field(T("Nicht verwenden, mit Komma getrennt"), `f-avoid-${l}`, t.avoid.join(", "), 800)}${field(T("Erklärung, gilt für alle Bücher"), `f-note-${l}`, t.note, 600, true)}</fieldset>`; }).join("")}
    <label class="tick"><input type="checkbox" id="f-planned"${e?.planned ? " checked" : ""}>${T("Geplant, gibt es noch nicht")}</label>`);
  const relate = e => form({ form: "link", id: e.id }, `<h2>${esc(name(e))}</h2><label>${T("Beziehung")}<select id="f-verb">${model.verbs.map(v => `<option value="${v.id}">${esc(name(v))}</option>`).join("")}</select></label>
    <label>${T("Begriff")}<select id="f-target">${model.concepts.filter(o => o.id !== e.id).sort((a, b) => name(a).localeCompare(name(b), lang)).map(o => `<option value="${o.id}">${esc(name(o))}</option>`).join("")}</select></label>`);
  const explain = e => form({ form: "note", id: e.id }, `<h2>${esc(name(e))}</h2><p class="edited">${T("Diese Erklärung gilt nur in diesem Buch. Leer gilt die allgemeine.")}</p>${languages().map(([l, label]) => field(`${T("Erklärung")}, ${esc(label)}`, `f-own-${l}`, e.notes[l] || "", 600, true)).join("")}`);

  // ---------- Laden und Speichern ----------
  async function load() {
    const id = Concepts.current;
    try { const got = await Api.json("GET", Store.url(`/books/${id}/concepts`)); if (id !== Concepts.current) return; model = got; book = id; problem = ""; if (!model.languages[lang]) lang = Object.keys(model.languages)[0]; }
    catch (e) { problem = e.text; model = null; }
    draw();
  }
  async function run(call, done) {
    try { await call(); editing = null; await load(); say(done || T("Gespeichert.")); return true; } catch (e) { say(e.text, true); return false; }
  }
  const slug = s => s.toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || Api.id(4);
  const fresh = (list, s) => model[list].some(e => e.id === s) ? `${s}-${Api.id(3)}` : s;
  const plain = l => ({ source: l.source, verb: l.verb, target: l.target, note: l.note, planned: l.planned, shared: l.shared, rev: l.rev });
  const choose = id => { chosen = id; editing = null; say(""); draw(); if (id) $("concept-name")?.focus({ preventScroll: matchMedia("(min-width: 1100px)").matches }); };
  const back = () => $(`cname-${chosen}`) || $(`gnode-${chosen}`) || $("concepts-title");

  $("concepts").addEventListener("click", async ev => {
    const hit = ev.target.closest("button, .gnode");
    if (!hit) return;
    const d = hit.dataset, e = by("concepts", chosen) || by("hidden", chosen);
    if (d.id) return choose(d.id);
    if (d.view) { view = d.view; store.set("begriffe-ansicht", view); return draw(); }
    if (d.lang) { lang = d.lang; store.set("begriffe-sprache", lang); return draw(); }
    if (d.zoom) { zoom = +d.zoom && Math.min(4, Math.max(.3, size() * d.zoom)); return centre(); }
    if ("all" in d) { chosen = null; editing = null; draw(); return $("c-view-graph").focus(); }
    if ("close" in d) { const to = back(); chosen = null; draw(); return ($(to.id) || $("concepts-title")).focus(); }
    if ("cancel" in d) { editing = null; drawDetail(); return ($("concept-name") || $("concepts-title")).focus(); }
    if ("new" in d) { chosen = null; return edit(null); }
    if ("edit" in d) return edit(e);
    if ("link" in d) return model.concepts.length > 1 ? relate(e) : say(T("Dafür braucht es einen zweiten Begriff."), true);
    if ("note" in d) return explain(e);
    if (d.ok) return run(() => Api.send("POST", url("confirm"), { concepts: [d.ok] }), T("Bestätigt."));
    if (d.okLink) return run(() => Api.send("POST", url("confirm"), { links: [d.okLink] }), T("Bestätigt."));
    if (d.share) { const l = by("links", d.share); return run(() => Api.send("PUT", url(`link/${l.id}`), { ...plain(l), shared: !l.shared })); }
    if (d.cut) return run(() => Api.send("DELETE", url(`link/${d.cut}`)), T("Entfernt."));
    if (d.show) return run(() => Api.send("PUT", Store.url(`/books/${book}/concepts/${e.id}`), { show: d.show === "1", notes: e.notes }));
    if ("remove" in d) {
      if (hit.dataset.sure !== "1") { hit.dataset.sure = "1"; hit.textContent = T("Wirklich löschen? Auch die Beziehungen gehen verloren"); return; }
      return run(() => Api.send("DELETE", url(`concept/${e.id}`)), T("Gelöscht."));
    }
    if ("confirm" in d) {
      const ids = new Set(shown().map(x => x.id)), all = !query && !kind && !state;
      const relations = model.links.filter(l => !l.confirmed && (all || ids.has(l.source) && ids.has(l.target))).map(l => l.id);
      return run(() => Api.send("POST", url("confirm"), { concepts: shown().filter(x => !x.confirmed).map(x => x.id), links: relations }), T("Bestätigt."));
    }
    if (d.add) {
      const id = Api.id(5), texts = Object.fromEntries(Object.keys(model.languages).map(l => [l, { name: T("Neu"), note: "", ...(d.add === "verb" && { inverse: "" }) }]));
      if (await run(() => Api.send("PUT", url(`${d.add}/${id}`), { texts, rev: 0 }))) $(`conf-${d.add}-${id}-name-de`)?.select();
      return;
    }
    if (d.drop) return run(() => Api.send("DELETE", url(`${d.drop}/${hit.closest("tr").dataset.key}`)), T("Entfernt."));
  });
  $("concepts").addEventListener("keydown", ev => {
    if (ev.target.closest(".gnode") && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); choose(ev.target.closest(".gnode").dataset.id); } else ConceptGraph.move(ev);
  });
  $("concepts").addEventListener("input", ev => { if (ev.target.id === "c-query") { query = ev.target.value.trim(); const at = ev.target.selectionStart, raw = ev.target.value; draw(); $("c-query").value = raw; $("c-query").setSelectionRange(at, at); } });
  $("concepts").addEventListener("change", async ev => {
    const el = ev.target;
    if (el.id === "c-kind") { kind = el.value; return draw(); }
    if (el.id === "c-state") { state = el.value; return draw(); }
    if (el.id === "concept-file" && el.files.length) {
      say(T("Wird eingelesen …"));
      let got;
      await run(async () => { got = await Api.json("POST", url("file"), Api.form([["file", el.files[0]]])); });
      if (got) say(T("Eingelesen: {new} neu, {changed} geändert, {same} gleich, {kept} von Ihnen bearbeitet und darum unverändert.", got));
      return;
    }
    const row = el.closest("[data-sort]");
    if (row) {
      const list = row.dataset.sort === "kind" ? "kinds" : "verbs", now = by(list, row.dataset.key), texts = structuredClone(now.texts);
      for (const f of row.querySelectorAll("input")) (texts[f.dataset.l] ||= { name: "", note: "" })[f.dataset.f] = f.value.trim();
      for (const l of Object.keys(texts)) if (!texts[l].name && l !== "de") delete texts[l];
      await run(() => Api.send("PUT", url(`${row.dataset.sort}/${now.id}`), { texts, rev: now.rev }));
    }
  });
  $("concepts").addEventListener("submit", async ev => {
    ev.preventDefault();
    const val = id => $(id).value.trim(), split = s => s.split(/[,;\n]/).map(x => x.trim()).filter(Boolean).slice(0, 20), what = editing;
    if (what.form === "concept") {
      const texts = Object.fromEntries(Object.keys(model.languages).filter(l => val(`f-name-${l}`)).map(l => [l, { name: val(`f-name-${l}`), short: val(`f-short-${l}`), also: split(val(`f-also-${l}`)), avoid: split(val(`f-avoid-${l}`)), note: val(`f-note-${l}`) }]));
      if (!texts.de) { say(T("Der deutsche Begriff fehlt."), true); return $("f-name-de").focus(); }
      const id = what.id || fresh("concepts", slug(texts.de.name));
      if (await run(() => Api.send("PUT", url(`concept/${id}`), { kind: val("f-kind"), texts, planned: $("f-planned").checked, rev: what.rev }))) choose(id);
    } else if (what.form === "link") {
      await run(() => Api.send("PUT", url(`link/${Api.id(8)}`), { source: what.id, verb: val("f-verb"), target: val("f-target"), rev: 0 }));
    } else {
      const e = by("concepts", what.id) || by("hidden", what.id);
      await run(() => Api.send("PUT", Store.url(`/books/${book}/concepts/${what.id}`), { show: e.show, notes: Object.fromEntries(Object.keys(model.languages).map(l => [l, val(`f-own-${l}`)])) }));
    }
    $("concept-name")?.focus({ preventScroll: true });
  });

  Concepts.show = () => {
    if (book !== Concepts.current) { model = null; chosen = editing = null; query = kind = state = ""; }
    if (!editing) { say(""); draw(); load(); }
  };
}
