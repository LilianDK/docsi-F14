/* Seite „KI und Suche einstellen“, nur für Administratoren: Token-Grenze (limit.js), alle Bestandteile von „Buch fragen“ und ein Testfeld, das jeden Schritt mit seinen Treffern zeigt.
   Das Testfeld rechnet mit den Werten im Formular, auch wenn sie noch nicht gespeichert sind. */
const Rag = {};
{
  const { $, esc, books } = Book, body = $("rag-body");
  const NAMES = { words: T("Wörter"), meaning: T("Bedeutung"), graph: T("Begriffsmodell"), mix: T("Zusammengeführt"), rerank: T("Reranker") };
  let info = null, verbs = [], result = null, busy = false, asked = "", problem = "";
  const say = (text, bad) => { $("rag-state").textContent = text; $("rag-state").classList.toggle("bad", !!bad); };

  // ---------- Einstellungen ----------
  const tick = (id, label, on, help = "") => `<label class="tick"><input type="checkbox" id="rag-${id}"${on ? " checked" : ""}${help ? ` aria-describedby="rag-${id}-help"` : ""}>${label}</label>${help ? `<p class="edited" id="rag-${id}-help">${help}</p>` : ""}`;
  const number = (id, label, low, high, help = "") => `<label>${label}<input type="number" id="rag-${id}" min="${low}" max="${high}" required value="${info.settings[id]}"${help ? ` aria-describedby="rag-${id}-help"` : ""}></label>${help ? `<p class="edited" id="rag-${id}-help">${help}</p>` : ""}`;
  const model = (id, label, standard) => `<label>${label}<input id="rag-${id}" maxlength="120" list="rag-models" autocomplete="off" value="${esc(info.settings[id])}" placeholder="${esc(standard || T("keins eingestellt"))}"></label>`;
  const part = (title, text, html) => `<fieldset><legend>${title}</legend><p class="edited">${text}</p>${html}</fieldset>`;
  function form() {
    const s = info.settings, std = info.standard;
    return `<form id="rag-form" class="user" autocomplete="off"><datalist id="rag-models">${info.models.map(m => `<option value="${esc(m)}">`).join("")}</datalist>
      ${part(T("Stellen"), T("Das Buch wird in kurze Stellen geteilt. Tabellen behalten ihren Kopf."),
        number("size", T("Zeichen je Stelle"), 200, 4000) + tick("overlap", T("Letzten Absatz in der nächsten Stelle wiederholen"), s.overlap)
        + number("whole", T("Kleine Bücher bis zu so vielen Zeichen ganz lesen"), 0, 400000, T("0 heißt: immer suchen. Passt ein Buch nicht in die Token-Grenze, sucht docsi auch.")))}
      ${part(T("Wörter"), T("Vergleicht Wortstücke. Stark bei Namen, Einstellungen und Nummern."), tick("words", T("Nach Wörtern suchen"), s.words))}
      ${part(T("Bedeutung"), T("Vergleicht den Sinn. Findet auch andere Formulierungen und andere Sprachen."), tick("meaning", T("Nach Bedeutung suchen"), s.meaning) + model("embed", T("Embedding-Modell"), std.embed))}
      ${part(T("Begriffsmodell"), T("Erkennt Begriffe der Frage, auch Synonyme und Wörter, die man nicht verwenden soll. Folgt dann ihren Beziehungen. Es zählt nur, was bestätigt ist."),
        tick("graph", T("Über das Begriffsmodell suchen"), s.graph) + number("hops", T("Schritte über Beziehungen"), 0, 3, T("0 heißt: nur die Begriffe der Frage selbst."))
        + tick("facts", T("Gefundene Beziehungen auch an die KI geben"), s.facts)
        + (verbs.length ? `<div role="group" aria-labelledby="rag-verbs"><p id="rag-verbs" class="edited">${T("Diesen Beziehungen folgen")}</p><div class="rag-verbs">${verbs.map(v => `<label class="tick"><input type="checkbox" data-verb="${esc(v.id)}"${s.without.includes(v.id) ? "" : " checked"}>${esc((v.texts[T.language] || v.texts.de).name)}</label>`).join("")}</div></div>` : ""))}
      ${part(T("Reranker"), T("Liest Frage und Stelle zusammen und ordnet neu. Das verbessert die Auswahl und kostet etwas Zeit."),
        `<label>${T("Womit")}<select id="rag-rerank">${[["off", T("Ohne Reranker")], ["server", info.reranker ? T("Reranker-Modell") : T("Reranker-Modell, noch kein Server eingestellt")], ["model", T("Antwortmodell, langsamer")]].map(([v, l]) => `<option value="${v}"${v === s.rerank ? " selected" : ""}>${l}</option>`).join("")}</select></label>`
        + (info.reranker ? "" : `<p class="edited">${T("Den Server trägt der Betrieb in LLM_RERANK_BASE_URL ein. Bis dahin entfällt dieser Schritt.")}</p>`) + model("rerank_model", T("Reranker-Modell"), std.rerank_model))}
      ${part(T("Antwort"), T("So viel geht an die KI, die antwortet."),
        number("most", T("Stellen je Schritt"), 3, 60) + number("keep", T("Stellen, die an die KI gehen"), 1, 30) + model("answer", T("Antwortmodell"), std.answer))}
      <p class="acts"><button type="submit" class="add">${T("Speichern")}</button><button type="button" class="link" data-act="defaults">${T("Vorgaben einsetzen")}</button></p></form>`;
  }
  function values() {
    const s = { ...info.settings };
    for (const k of ["size", "whole", "hops", "most", "keep"]) s[k] = $(`rag-${k}`).valueAsNumber;
    for (const k of ["overlap", "words", "meaning", "graph", "facts"]) s[k] = $(`rag-${k}`).checked;
    for (const k of ["embed", "rerank_model", "answer"]) s[k] = $(`rag-${k}`).value.trim();
    s.rerank = $("rag-rerank").value;
    // Beziehungsarten anderer Projekte bleiben, wie sie sind
    s.without = [...s.without.filter(id => !verbs.some(v => v.id === id)), ...[...body.querySelectorAll("[data-verb]:not(:checked)")].map(b => b.dataset.verb)];
    return s;
  }

  // ---------- Testfeld ----------
  const spot = (r, i) => { const s = r.spots[i]; return `<a href="#${esc(s.topic)}">${esc(s.nr)} ${esc(s.title)}</a> <span class="why">${esc(s.text.slice(0, 160))}${s.text.length > 160 ? " …" : ""}</span>`; };
  const step = (r, s) => `<details><summary>${NAMES[s.name]}: ${s.hits.length} ${s.hits.length === 1 ? T("Stelle") : T("Stellen")}${s.ms ? `, ${(s.ms / 1000).toLocaleString(T.locale, { maximumFractionDigits: 2 })} s` : ""}</summary>
    ${s.note ? `<p>${esc(T.said(s.note))}</p>` : ""}${s.model ? `<p class="meta">${T("Modell")}: ${esc(s.model)}</p>` : ""}
    ${s.concepts?.length ? `<p>${T("Begriffe")}: ${s.concepts.map(c => c.weight === 1 ? `<b>${esc(c.name)}</b>` : esc(c.name)).join(", ")}</p>` : ""}${s.facts?.length ? `<ul>${s.facts.map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : ""}
    ${s.hits.length ? `<ol>${s.hits.map(h => `<li>${spot(r, h.spot)} <span class="meta">${h.score.toLocaleString(T.locale, { maximumFractionDigits: 3 })}</span></li>`).join("")}</ol>` : ""}</details>`;
  const side = (title, r, other) => `<section class="rag-side"><h3>${title}</h3><p class="meta">${T("{n} von {total} Stellen gehen an die KI, zusammen {chars} Zeichen mit Inhaltsverzeichnis", { n: r.picked.length, total: r.total, chars: r.chars.toLocaleString(T.locale) })}</p>
    ${r.picked.length ? `<ol>${r.picked.map(i => `<li>${spot(r, i)}${other && !other.picked.includes(i) ? ` <span class="tag">${T("Nur hier")}</span>` : ""}</li>`).join("")}</ol>` : `<p>${T("Keine Stelle gefunden.")}</p>`}
    ${r.answer ? `<h4>${T("Antwort")}</h4><p class="rag-answer">${esc(r.answer)}</p>` : ""}<h4>${T("Schritte")}</h4>${r.steps.map(s => step(r, s)).join("")}</section>`;
  const shown = () => busy ? `<p>${T("Wird gesucht …")}</p>` : result ? `<div class="rag-sides">${side(result.without ? T("Mit Begriffsmodell") : T("Ohne Begriffsmodell"), result.with, result.without)}${result.without ? side(T("Ohne Begriffsmodell"), result.without, result.with) : ""}</div>` : "";
  const trial = () => books().length ? `<section class="rag-test"><h2>${T("Testfeld")}</h2><p>${T("Sucht mit den Werten oben, auch wenn sie noch nicht gespeichert sind. Links mit Begriffsmodell, rechts ohne.")}</p>
    <form id="rag-try" class="user" autocomplete="off"><label>${T("Buch")}<select id="rag-book">${books().map(b => `<option value="${b.id}">${esc(b.title)}</option>`).join("")}</select></label>
      <label>${T("Frage")}<input id="rag-question" maxlength="2000" required value="${esc(asked)}"></label>${tick("with-answer", T("Auch antworten lassen, dauert länger"), false)}
      <p class="acts"><button type="submit" class="add">${T("Suchen")}</button></p></form><div id="rag-result" tabindex="-1" role="region" aria-label="${T("Ergebnis")}"></div></section>` : "";
  function draw() {
    body.innerHTML = `<p class="from"><a href="#projekte">${T("Projekte")}</a></p><h1>${T("KI und Suche einstellen")}</h1>
      <section id="limit"></section><h2>${T("Suche")}</h2>
      <p class="intro">${T("So sucht „Buch fragen“ die Stellen, aus denen die KI antwortet. Die Einstellungen gelten für alle Projekte und Bücher.")}</p>
      ${problem ? `<p class="bad">${esc(problem)}</p>` : info ? form() + trial() : `<p>${T("Wird geladen …")}</p>`}`;
    if (info && $("rag-result")) $("rag-result").innerHTML = shown();
  }
  Rag.show = async () => {
    say(""); result = null; problem = ""; draw();
    try {
      info = await Api.json("GET", "rag");
      verbs = Store.project && Store.level("kern") > 1 ? (await Api.json("GET", Store.url("/books/kern/concepts"))).verbs : [];
    } catch (e) { info = null; problem = e.text; }
    draw();
    if (info) Limit.draw();
  };
  body.addEventListener("click", e => {
    if (e.target.dataset.act !== "defaults") return;
    info.settings = { ...info.defaults }; draw(); Limit.draw(); say(T("Vorgaben eingesetzt, noch nicht gespeichert.")); body.querySelector("[data-act=defaults]").focus();
  });
  body.addEventListener("submit", async e => {
    if (e.target.id === "limit-form") return;
    e.preventDefault();
    const button = e.target.querySelector("[type=submit]");
    if (e.target.id === "rag-form") {
      button.disabled = true;
      try {
        info.settings = await Api.json("PUT", "rag", values());
        if (Store.project) await Api.send("POST", Store.url("/index"));
        say(T("Gespeichert."));
      } catch (err) { say(err.text, true); }
      button.disabled = false;
      return;
    }
    if (!$("rag-form").reportValidity()) return;
    asked = $("rag-question").value.trim();
    if (!asked) return;
    busy = button.disabled = true; say(""); $("rag-result").innerHTML = shown();
    try { result = await Api.json("POST", Store.url(`/books/${$("rag-book").value}/search`), { question: asked, settings: values(), answer: $("rag-with-answer").checked }); }
    catch (err) { result = null; say(err.text, true); }
    busy = button.disabled = false;
    if ($("rag-result")) { $("rag-result").innerHTML = shown(); if (result) $("rag-result").focus({ preventScroll: true }); }
  });
}
