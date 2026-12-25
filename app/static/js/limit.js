/* Token-Grenze der KI auf der Seite „KI und Suche einstellen“: Wert eingeben, auf dem Rechner prüfen, speichern. Rechnen tut der Server (llm/limit.py). */
const Limit = {};
{
  const { $, esc } = Book, n = x => x.toLocaleString(T.locale);
  let info = null, tried = "", bad = false;
  const now = () => !info.now ? T("Die Grenze ist noch nicht bekannt. docsi schickt höchstens {chars} Zeichen je Anfrage.", { chars: n(info.chars) })
    : (info.context ? T("Eingestellt sind {n} Token.", { n: n(info.context) }) : T("Der KI-Server nutzt gerade {n} Token.", { n: n(info.now) })) + " " + T("Damit passen rund {chars} Zeichen in eine Anfrage, der Rest bleibt für die Antwort.", { chars: n(info.chars) });
  const about = () => (info.applied ? T("docsi schickt den Wert mit jeder Anfrage mit, am KI-Server ändert sich nichts. Mehr Token brauchen mehr Grafikspeicher.")
    : T("Diesen KI-Server kann docsi nicht je Anfrage einstellen. Tragen Sie die Grenze ein, die dort gilt. docsi teilt Texte danach auf."))
    + (info.most ? " " + T("{model} kann höchstens {n} Token.", { model: info.model, n: n(info.most) }) : "");
  const say = (text, wrong = false) => { tried = text; bad = wrong; const p = $("limit-state"); p.textContent = text; p.classList.toggle("bad", wrong); };
  Limit.draw = async () => {
    if (!$("limit")) return;
    try { info = await Api.json("GET", "llm-limit"); } catch (e) { $("limit").innerHTML = `<p class="bad">${esc(e.text)}</p>`; return; }
    tried = ""; bad = false; show(info.context);
  };
  function show(value) {
    if (!$("limit")) return;   // die Seite wurde inzwischen verlassen
    $("limit").innerHTML = `<form id="limit-form" class="user" autocomplete="off"><fieldset><legend>${T("Token-Grenze")}</legend>
      <p class="edited">${T("So viel Text verarbeitet die KI auf einmal, Frage und Antwort zusammen. Gilt für alle KI-Funktionen. Was nicht passt, meldet docsi, statt es still zu kürzen.")}</p>
      <p id="limit-now">${esc(now())}</p>
      <label>${T("Token je Anfrage")}<input type="number" id="limit-context" min="0" max="${info.most || info.highest}" required value="${value}" aria-describedby="limit-help"></label>
      <p class="edited" id="limit-help">${T("0 heißt: wie am KI-Server eingestellt. Sonst mindestens {lowest}.", { lowest: n(info.lowest) })} ${esc(about())}</p></fieldset>
      <p class="acts"><button type="submit" class="add">${T("Speichern")}</button><button type="button" class="link" data-limit="suggest">${T("Vorschlag {n} einsetzen", { n: n(info.suggested) })}</button><button type="button" class="link" data-limit="try">${T("Auf diesem Server prüfen")}</button></p>
      <p id="limit-state" role="status"${bad ? ' class="bad"' : ""}>${esc(tried)}</p></form>`;
  }
  const field = () => $("limit-context");
  function valid() {
    const x = field().valueAsNumber;
    field().setCustomValidity(x > 0 && x < info.lowest ? T("Bitte 0 oder mindestens {lowest} eingeben.", { lowest: n(info.lowest) }) : "");
    return $("limit-form").reportValidity();
  }
  const result = r => {
    const values = { n: n(r.context), s: n(r.seconds) };
    if (!r.read) return T("{n} Token kommen nicht an: Die KI hat den Anfang des Textes nicht gelesen. Nehmen Sie einen kleineren Wert.", values);
    return T("{n} Token funktionieren, die Antwort kam nach {s} Sekunden.", values)
      + (r.gpu === null || r.gpu === undefined ? "" : " " + (r.gpu >= 0.99 ? T("Das Modell liegt ganz im Grafikspeicher.") : T("Nur {p} % des Modells liegen im Grafikspeicher, das macht jede Antwort langsamer.", { p: Math.round(r.gpu * 100) })));
  };
  const body = $("rag-body");
  body.addEventListener("input", e => { if (e.target.id === "limit-context") e.target.setCustomValidity(""); });
  body.addEventListener("click", async e => {
    const act = e.target.dataset.limit;
    if (act === "suggest") { field().value = info.suggested; say(T("Eingesetzt, noch nicht gespeichert.")); }
    if (act !== "try" || !valid()) return;
    e.target.disabled = true;
    say(T("Wird geprüft. Das kann eine Minute dauern …"));
    try { const r = await Api.json("POST", "llm-limit/test", { context: field().valueAsNumber || info.suggested }); if ($("limit-state")) say(result(r), !r.read); }
    catch (err) { if ($("limit-state")) say(err.text, true); }
    e.target.disabled = false;
  });
  body.addEventListener("submit", async e => {
    if (e.target.id !== "limit-form") return;
    e.preventDefault();
    if (!valid()) return;
    try { info = await Api.json("PUT", "llm-limit", { context: field().valueAsNumber }); tried = ""; show(info.context); say(T("Gespeichert.")); $("limit-form").querySelector("[type=submit]").focus(); }
    catch (err) { say(err.text, true); }
  });
}
