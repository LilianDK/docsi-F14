/* Übersetzungen der Bücher (app/translate.py): in welcher Sprache man gerade liest, der Umschalter dazu
   und die Seite #uebersetzen-<Buch>, auf der jede Übersetzung neben ihrem Original steht.
   Wer dort das Englische ändert, kann das Deutsche von der KI anpassen lassen (app/both_ways.py). */
const Languages = {
  MAIN: "de", NAMES: { de: "Deutsch", en: "English" }, WHAT: { en: T("Englisch") },
  chosen: (() => { try { return localStorage.getItem("docsi-book-language") || "de"; } catch { return "de"; } })(),
  loaded: {},     // „Buch/Sprache“ -> { stamp, content }
  current: null,  // Buch der Seite „Übersetzen“
  goal: "",       // Abschnitt, der dort zuerst offen ist
  parse: hash => { const m = /^uebersetzen-([\w-]+?)(?:\.([\w-]+))?$/.exec(hash); if (m) Languages.goal = m[2] || ""; return m?.[1] || null; },
  has: (languages, code = Languages.chosen) => !!languages?.[code],
  // Welche Absätze haben ein geändertes Original? Für den Eingang
  changed: () => Store.books.filter(b => b.level > 2).flatMap(b => Object.entries(b.languages || {}).filter(([, n]) => n.changed).map(([code, n]) => ({ b, code, n: n.changed }))),
  // Was make zeichnet, gehört zu diesem Buch: T.doc und die festen Wörter („Tabelle 1“) passen dann zu seiner Sprache
  in(b, make) { return T.inBook(b?.language || Languages.MAIN, make); },
  // Das Buch zum Lesen in der gewählten Sprache. Bis sie geladen ist, bleibt das Original stehen
  shown(b) {
    const code = this.chosen, now = b.languages?.[code];
    if (!now || !["docs", "lists"].includes(S.view)) return b;
    const id = `${Store.project.id}/${b.id}/${code}`, got = this.loaded[id];
    if (got?.stamp !== now.stamp && !got?.wait) this.load(b, id, code, now.stamp);
    return got?.content ? this.overlay(b, got.content, code) : b;
  },
  async load(b, id, code, stamp) {
    const entry = this.loaded[id] ||= {};
    entry.wait = true;
    try { entry.content = await Api.json("GET", Store.url(`/books/${b.id}/translations/${code}/book`)); entry.stamp = stamp; } catch { entry.stamp = stamp; }
    entry.wait = false;
    Store.emit();
  },
  overlay(b, content, code) {
    const texts = new Map(content.chapters.flatMap(c => [c, ...(c.sections || [])]).map(t => [t.id, t]));
    const put = t => { const x = texts.get(t.id); return x ? { ...t, ...Versions.topic(x), type: t.type, edit: t.edit } : t; };
    return { ...b, language: code, title: content.title, abbr: content.abbr || [], chapters: b.chapters.map(c => ({ ...put(c), ...(c.sections && { sections: c.sections.map(put) }) })) };
  },
  // Umschalter, steht im Buch und im Release
  buttons(languages, now) {
    const codes = ["de", ...Object.keys(languages || {})];
    return codes.length < 2 ? "" : `<span class="langs" role="group" aria-label="${T("Sprache des Buchs")}">${codes.map(c => `<button type="button" data-language="${c}" lang="${c}" aria-pressed="${c === now}">${Languages.NAMES[c]}</button>`).join("")}</span>`;
  },
  state: n => n.done < n.total ? T("{a} von {b} Texten übersetzt, {c} geprüft", { a: n.done, b: n.total, c: n.checked }) : n.checked < n.total ? T("vollständig übersetzt, {c} von {b} Texten geprüft", { b: n.total, c: n.checked }) : T("vollständig übersetzt und geprüft")
};
{
  const { $, esc, bookIcon } = Book, box = $("translate-body");
  // Beim Umschalten an derselben Stelle bleiben: Der oberste sichtbare Abschnitt behält seinen Platz
  document.addEventListener("click", e => {
    const code = e.target.closest?.("[data-language]")?.dataset.language;
    if (!code) return;
    const all = () => [...document.querySelectorAll(S.view === "release" ? "#release [id^='r-']" : "#chapter .topic")];
    const list = all(), at = Math.max(0, list.findLastIndex(x => x.getBoundingClientRect().top < 160)), top = list[at]?.getBoundingClientRect().top;
    const back = () => { const x = all()[at]; if (x && scrollY > 0) scrollBy(0, x.getBoundingClientRect().top - top); document.querySelector(`main:not([hidden]) [data-language="${code}"]`)?.focus({ preventScroll: true }); };
    Languages.chosen = code;
    try { localStorage.setItem("docsi-book-language", code); } catch {}
    if (S.view === "release") { Releases.draw(); return back(); }
    S.editing = false; S.commenting = null; S.active = null;
    Docs.drawBooks(); Chapter.draw(); Chapter.drawVersion(); back();
  });

  // ---------- Seite „Übersetzen“ ----------
  let lang = "en", data = null, list = [], topic = "", timer, html = "", ticket = 0, only = true;
  const forms = new Map();   // Schlüssel -> angefangener Text
  const say = (text, bad) => { $("translate-state").textContent = text; $("translate-state").classList.toggle("bad", !!bad); };
  const url = (more = "") => Store.url(`/books/${Languages.current}/translations/${lang}${more}`);
  const act = (what, label, more = "") => `<button type="button" class="link" data-act="${what}"${more}>${label}</button>`;
  const STATUS = p => p.status === "checked" ? T("Geprüft") + (p.who ? `, ${esc(p.who)}` : "") : p.status === "failed" ? T("Nicht übersetzt") : p.status === "open" ? T("Noch nicht übersetzt") : p.old ? T("Neu, das Original hat sich geändert") : T("Maschinell übersetzt");
  let history = [], opened = false;   // Herkunft der Übersetzungen dieses Abschnitts
  const line = e => `<li class="pair"><p class="meta">${e.source.toUpperCase()} → ${e.target.toUpperCase()}, ${esc(Book.when(e.at))}, ${e.model ? T("Modell {a}, Fassung der Anweisung {b}", { a: esc(e.model), b: esc(e.prompt) }) : T("von Hand")}${e.who ? `, ${esc(e.who)}` : ""}</p><p></p><p class="text" lang="${e.source}">${esc(e.original)}</p><p class="text" lang="${e.target}">${esc(e.text)}</p></li>`;
  const left = t => t.total - t.checked, name = t => t.id === "deckblatt" ? T("Deckblatt und Abkürzungen") : `${t.nr} ${t.title}`;
  // Lässt sich das Original mitändern? Eine erste eigene Übersetzung ändert daran nichts
  const goes = p => p.back && !!p.text;
  const pair = p => `<article class="pair ${p.status}" id="t-${p.key}" data-key="${p.key}" tabindex="-1"><div lang="de"><p class="text">${esc(p.source)}</p></div>
      <div>${forms.has(p.key) ? `<form data-form="${p.key}"><label>${T("Übersetzung")}<textarea id="tt-${p.key}" lang="${lang}" rows="${Math.min(12, 2 + Math.ceil((p.source.length) / 60))}" maxlength="20000" required>${esc(forms.get(p.key))}</textarea></label><p class="acts">${goes(p) ? `<button type="submit" class="add">${T("Speichern, auch auf Deutsch")}</button>${act("one", T("Nur das Englische speichern"))}` : `<button type="submit" class="add">${T("Speichern und bestätigen")}</button>`}${act("close", T("Abbrechen"))}</p>${goes(p) ? `<p class="meta">${T("Die KI überträgt Ihre Änderung ins Deutsche und ersetzt dort den Absatz.")}</p>` : p.text && !p.back ? `<p class="meta">${T("Das Original kommt aus der Vorlage oder vom Deckblatt. Bitte dort ändern.")}</p>` : ""}</form>`
        : `${p.text ? `<p class="text" lang="${lang}">${esc(p.text)}</p>` : ""}<p class="meta">${STATUS(p)}</p>${p.rewrite === "waiting" ? `<p class="edited">${T("Das Deutsche wird an diese Fassung angepasst.")}</p>` : p.rewrite ? `<p class="bad">${T("Die KI konnte das Deutsche nicht anpassen. Bitte dort selbst ändern oder hier noch einmal speichern.")}</p>` : ""}${p.note ? `<p class="edited">${esc(T.said(p.note))}</p>` : ""}${p.missing.length && p.status !== "checked" ? `<p class="bad">${T("Bitte prüfen. In der Übersetzung fehlt:")} ${esc(p.missing.join(", "))}</p>` : ""}
          ${p.old && p.status === "machine" ? `<details><summary>${T("Vorherige Fassung")}</summary><p lang="de">${esc(p.old.source)}</p><p lang="${lang}">${esc(p.old.text)}</p></details>` : ""}
          <p class="acts">${p.status === "machine" ? act("check", T("Bestätigen")) : ""}${act("edit", p.text ? T("Bearbeiten") : T("Selbst übersetzen"))}${p.text || p.status === "failed" ? act("again", T("Neu übersetzen lassen")) : ""}</p>`}</div></article>`;
  function draw() {
    const b = Docs.books().find(b => b.id === Languages.current);
    if (!b) return;
    const what = Languages.WHAT[lang], n = data, open = list.filter(p => p.status !== "checked"), shown = only && open.length ? open : list, ready = shown.filter(p => p.status === "machine" && !forms.has(p.key));
    const next = `<p class="from">${bookIcon(b)}<span${T.doc}>${esc(b.title)}</span></p><h1 id="translate-title" tabindex="-1">${T("Übersetzen")}</h1>
      <p class="intro">${T("Die KI übersetzt das Buch Absatz für Absatz ins Englische. Code, Links und Zahlen bleiben gleich. Ändert sich im Deutschen ein Absatz, wird nur dieser neu übersetzt. Ändern Sie hier das Englische, passt die KI auf Wunsch den deutschen Absatz an.")}</p>
      ${!n ? `<p>${T("Wird geladen …")}</p>` : !n.on ? `<p>${T("Das Buch hat {n} Texte. Je nach Rechner dauert das eine Weile, Sie können die Seite verlassen.", { n: n.total })}</p><p class="acts"><button type="button" class="add" id="translate-start" data-act="start">${T("Ins Englische übersetzen")}</button></p>`
      : `<p id="translate-count">${what}: ${esc(Languages.state(n))}.${n.failed ? ` ${T("{n} Texte konnte die KI nicht übersetzen.", { n: n.failed })}` : ""}</p>
      ${n.problem ? `<p class="box warn" role="alert">${esc(T.said(n.problem))}</p>` : ""}
      <p class="acts" role="status">${n.paused ? `${T("Angehalten.")} ${act("start", T("Weiter übersetzen"), ' id="translate-start"')}` : n.done + n.failed < n.total ? `${T("Die KI übersetzt.")} ${act("stop", T("Anhalten"), ' id="translate-stop"')}` : n.failed ? act("start", T("Noch einmal versuchen"), ' id="translate-start"') : ""}</p>
      <div class="tfilter"><label>${T("Abschnitt")} <select id="translate-topic">${n.topics.map(t => `<option value="${esc(t.id)}"${t.id === topic ? " selected" : ""}>${esc(name(t))}${left(t) ? ` (${T("{n} offen", { n: left(t) })})` : ""}</option>`).join("")}</select></label>
        <label class="tick"><input type="checkbox" id="translate-only"${only ? " checked" : ""}> ${T("Nur Ungeprüftes zeigen")}</label></div>
      ${only && list.length && !open.length ? `<p>${T("In diesem Abschnitt ist alles geprüft.")}${n.topics.some(left) ? ` ${act("next", T("Zum nächsten offenen Abschnitt"))}` : ""}</p>` : ""}
      ${shown.map(pair).join("")}
      ${ready.length > 1 ? `<p class="acts"><button type="button" class="add" id="translate-all" data-act="all">${T("Alle {n} hier bestätigen", { n: ready.length })}</button></p>` : ""}
      ${history.length ? `<details id="translate-log"${opened ? " open" : ""}><summary id="translate-history">${T("Herkunft der Übersetzungen")}</summary><ul class="plain-list">${history.map(line).join("")}</ul></details>` : ""}`}`;
    if (next === html && box.firstChild) return;
    const at = document.activeElement, inside = box.contains(at), id = inside && at.id, key = inside && at.closest("[data-key]")?.dataset.key, what_ = at.dataset?.act, cursor = at.selectionStart;
    box.innerHTML = html = next;
    if (!inside || !id && !key) return;
    const el = id && $(id) || key && (box.querySelector(`[data-key="${key}"] [data-act="${what_}"]`) || $("t-" + key)) || $("translate-title");
    el.focus({ preventScroll: true });
    if (cursor != null && el.matches("textarea")) el.setSelectionRange(cursor, cursor);
  }
  async function load(first) {
    clearTimeout(timer);
    if (S.view !== "translate") return;
    const mine = ++ticket;
    try {
      const found = await Api.json("GET", url());
      if (mine !== ticket) return;
      if (data?.on && data.done + data.failed < data.total && found.done + found.failed >= found.total) say(T("Die Übersetzung ist fertig."));
      data = found;
      if (first) topic = data.topics.find(t => t.id === Languages.goal)?.id || (data.topics.find(left) || data.topics[0])?.id || "";
      const pairs = topic && data.on ? await Api.json("GET", url(`/topics/${topic}`)) : [];
      const lines = topic && data.on ? await Api.json("GET", url(`/topics/${topic}/log`)) : [];
      if (mine !== ticket) return;
      list = pairs; history = lines; draw();
    } catch (e) { say(e.text, true); }
    timer = setTimeout(load, data?.on && !data.paused && (data.done + data.failed < data.total || list.some(p => p.rewrite === "waiting")) ? 4000 : 30000);
  }
  Languages.show = () => { data = null; list = []; history = []; opened = false; forms.clear(); say(""); draw(); return load(true); };
  // Nach dem Bestätigen geht es beim nächsten Text weiter
  async function send(method, path, body, done, key) {
    const at = [...box.querySelectorAll(".pair")].findIndex(x => x.dataset.key === key);
    try { await Api.send(method, url(path), body); } catch (e) { say(e.text, true); return; }
    if (key) forms.delete(key);
    await Promise.all([load(), Store.poll()]);
    say(done);
    if (box.contains(document.activeElement) && document.activeElement.id !== "translate-title") return;
    const pairs = box.querySelectorAll(".pair");
    (pairs[Math.min(Math.max(at, 0), pairs.length - 1)] || $("translate-title"))?.focus({ preventScroll: true });
  }
  const confirm = pairs => ({ texts: Object.fromEntries(pairs.map(p => [p.key, p.text])) });
  box.addEventListener("click", e => {
    const what = e.target.closest("[data-act]")?.dataset.act, key = e.target.closest("[data-key]")?.dataset.key, p = list.find(p => p.key === key);
    if (what === "start") return send("POST", "", undefined, T("Der Auftrag läuft."));
    if (what === "stop") return send("DELETE", "", undefined, T("Angehalten. Was schon übersetzt ist, bleibt."));
    if (what === "next") { topic = data.topics.find(left).id; return load().then(() => $("translate-topic").focus()); }
    if (what === "all") return send("POST", "/checked", confirm((only ? list.filter(p => p.status !== "checked") : list).filter(p => p.status === "machine" && !forms.has(p.key))), T("Bestätigt."));
    if (!p) return;
    if (what === "check") return send("POST", "/checked", confirm([p]), T("Bestätigt."), key);
    if (what === "again") return send("DELETE", `/texts/${key}`, undefined, T("Wird neu übersetzt."), key);
    if (what === "one") return save(key, false);
    if (what === "close") { forms.delete(key); draw(); return $("t-" + key)?.focus({ preventScroll: true }); }
    if (what === "edit") { forms.set(key, p.text); draw(); $("tt-" + key).focus(); }
  });
  box.addEventListener("input", e => { const key = e.target.closest("[data-form]")?.dataset.form; if (key) forms.set(key, e.target.value); });
  box.addEventListener("change", e => {
    if (e.target.id === "translate-topic") { topic = e.target.value; load(); }
    if (e.target.id === "translate-only") { only = e.target.checked; draw(); }
  });
  box.addEventListener("toggle", e => { if (e.target.id === "translate-log") opened = e.target.open; }, true);
  function save(key, both) {
    const text = forms.get(key)?.trim();
    if (!text) return say(T("Der Text ist leer."), true);
    return send("PUT", `/texts/${key}`, { text, both }, T("Gespeichert."), key);
  }
  box.addEventListener("submit", e => { e.preventDefault(); const key = e.target.dataset.form, p = list.find(p => p.key === key); save(key, !!p && goes(p)); });
}
