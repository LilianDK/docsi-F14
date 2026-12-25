/* Bilder im Text: Datei wählen, hineinziehen, einfügen oder mit draw.io zeichnen. Im Text steht ein Block ```bild, die Datei liegt auf dem Server.
   draw.io (vendor/drawio) läuft in einem abgeschotteten Rahmen: Er sieht weder diese Seite noch die Anmeldung und lädt nichts aus dem Internet.
   Eine Zeichnung wird als SVG gespeichert, das die Vorlage von draw.io enthält. Deshalb lässt sie sich später weiter ändern. */
const Pictures = {};
{
  const $ = id => document.getElementById(id), box = $("picture-box"), look = $("picture-look"), say = t => { $("picture-state").textContent = t; };
  const MAX_SIDE = 3000, MAX_BYTES = 8 * 1024 * 1024;
  let finish, book, file, blob, svg, url, turn = 0;

  const show = src => { look.innerHTML = src ? '<img alt="">' : ""; if (src) look.firstChild.src = src; $("picture-draw").textContent = svg ? T("Zeichnung ändern") : src ? T("Neu zeichnen") : T("Zeichnen"); };
  const drawing = text => /\scontent="[^"]*&lt;mxfile/.test(text) ? text : "";
  const hint = () => say(!look.firstChild ? "" : $("picture-descr").value.trim() ? "" : T("Bitte noch beschreiben, was zu sehen ist. Vorleseprogramme lesen diesen Satz vor."));
  // Fotos werden neu geschrieben: höchstens 3000 Pixel, ohne Aufnahmeort und andere versteckte Angaben
  async function smaller(f) {
    const src = URL.createObjectURL(f);
    try {
      const img = new Image(); img.src = src; await img.decode();
      const scale = Math.min(1, MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight)), c = Object.assign(document.createElement("canvas"), { width: Math.round(img.naturalWidth * scale), height: Math.round(img.naturalHeight * scale) });
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      return await new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error("leer")), f.type === "image/jpeg" ? "image/jpeg" : "image/png", .9));
    } finally { URL.revokeObjectURL(src); }
  }
  async function take(f) {
    const mine = ++turn;
    say(T("Bild wird gelesen …"));
    try {
      const vector = f.type === "image/svg+xml", next = vector ? f : await smaller(f), text = vector ? await f.text() : "";
      if (mine !== turn) return;
      if (next.size > MAX_BYTES) return say(T("Dieses Bild ist zu groß. Möglich sind 8 MB."));
      blob = next; svg = drawing(text);
      if (url) URL.revokeObjectURL(url);
      url = URL.createObjectURL(blob); show(url); hint();
      if (!$("picture-title").value && f.name && !/^image\.\w+$/.test(f.name)) $("picture-title").value = f.name.replace(/\.\w+$/, "").replace(/[_-]+/g, " ");
    } catch { if (mine === turn) say(T("Diese Datei lässt sich nicht als Bild lesen. Möglich sind PNG, JPG, WebP und SVG.")); }
  }

  // source: vorhandener Block oder undefined. first: gleich ein eingefügtes Bild
  Pictures.edit = async (source, bookId, save, first) => {
    const p = Diagrams.parse(source || "datei:"), mine = ++turn;
    finish = save; book = bookId; file = p.file; blob = null; svg = "";
    $("picture-title").value = p.title; $("picture-descr").value = p.descr; show(""); say("");
    box.showModal(); $(source ? "picture-title" : "picture-pick").focus();
    if (first) return take(first);
    if (!file) return;
    const r = await Diagrams.render(source, false, book);
    if (mine !== turn) return;
    if (r.error) return say(r.error);
    svg = drawing(r.svg || ""); show(r.url); hint();
  };
  $("picture-pick").addEventListener("click", () => $("picture-file").click());
  $("picture-file").addEventListener("change", e => { if (e.target.files[0]) take(e.target.files[0]); e.target.value = ""; });
  $("picture-descr").addEventListener("input", hint);
  box.addEventListener("paste", e => { const f = [...e.clipboardData.files].find(f => f.type.startsWith("image/")); if (f) { e.preventDefault(); take(f); } });
  box.addEventListener("dragover", e => { e.preventDefault(); look.classList.add("over"); });
  box.addEventListener("dragleave", () => look.classList.remove("over"));
  box.addEventListener("drop", e => { e.preventDefault(); look.classList.remove("over"); if (e.dataTransfer.files[0]) take(e.dataTransfer.files[0]); });
  box.addEventListener("close", () => { turn++; });
  $("picture-cancel").addEventListener("click", () => box.close());
  $("picture-form").addEventListener("submit", async e => {
    e.preventDefault();
    if (!blob && !file) return say(T("Wählen Sie eine Datei oder zeichnen Sie etwas."));
    const btn = $("picture-save"), mine = turn; btn.disabled = true;
    try {
      if (blob) { say(T("Bild wird gespeichert …")); file = (await Api.json("POST", Store.url(`/books/${book}/images`), Api.form([["file", blob]]))).id; blob = null; }
      if (mine !== turn) return;   // inzwischen abgebrochen
      const title = $("picture-title").value, descr = $("picture-descr").value;
      box.close(); finish(Diagrams.write({ title, descr, file }));
    } catch (e) { say(e.text || T("Das Bild ließ sich nicht speichern.")); } finally { btn.disabled = false; }
  });

  // ---------- Zeichnen mit draw.io ----------
  const draw = $("draw-box"), at = $("draw-area"), ask = $("draw-cancel");
  let frame = null, dirty = false, ready = false;
  const pack = text => { let out = ""; for (const b of new TextEncoder().encode(text)) out += String.fromCharCode(b); return btoa(out); };
  const tell = m => frame.contentWindow.postMessage(JSON.stringify(m), "*");   // der Rahmen hat keine Herkunft, die man nennen könnte
  $("picture-draw").addEventListener("click", () => {
    const more = new URLSearchParams({ embed: 1, proto: "json", offline: 1, stealth: 1, pwa: 0, lang: "de", ui: "min", spin: 1, libraries: 1, noSaveBtn: 1, noExitBtn: 1, plugins: 0, math: 0, dark: 0 });
    frame = Object.assign(document.createElement("iframe"), { title: "draw.io", src: `vendor/drawio/index.html?${more}` });
    frame.setAttribute("sandbox", "allow-scripts allow-modals");
    dirty = ready = false; ask.textContent = T("Abbrechen"); $("draw-save").disabled = true; $("draw-state").textContent = T("draw.io wird geladen …");
    draw.showModal(); at.replaceChildren(frame);
  });
  addEventListener("message", e => {
    if (!frame || e.source !== frame.contentWindow) return;
    let m; try { m = JSON.parse(e.data); } catch { return; }
    if (m.event === "init") tell({ action: "load", autosave: 1, xml: svg ? `data:image/svg+xml;base64,${pack(svg)}` : "" });
    if (m.event === "load") { ready = true; $("draw-save").disabled = false; $("draw-state").textContent = ""; frame.focus(); }
    if (m.event === "autosave") { dirty = true; ask.textContent = T("Abbrechen"); }
    if (m.event === "export" && typeof m.data === "string" && m.data.startsWith("data:image/svg+xml")) done(m.data);
  });
  async function done(data) {
    const [head, body] = [data.slice(0, data.indexOf(",")), data.slice(data.indexOf(",") + 1)];
    const text = head.endsWith(";base64") ? new TextDecoder().decode(Uint8Array.from(atob(body), c => c.charCodeAt(0))) : decodeURIComponent(body);
    draw.close();
    await take(new File([text], "", { type: "image/svg+xml" }));
    $("picture-title").focus();
  }
  // resetEditor schließt zuerst ab, was gerade getippt wird
  $("draw-save").addEventListener("click", () => { if (ready) { $("draw-state").textContent = T("Wird übernommen …"); tell({ action: "resetEditor" }); tell({ action: "export", format: "xmlsvg", spinKey: "saving" }); } });
  // Erst beim zweiten Klick verwerfen, wenn schon etwas gezeichnet ist
  ask.addEventListener("click", () => { if (dirty && ask.textContent === T("Abbrechen")) { ask.textContent = T("Zeichnung verwerfen"); return; } draw.close(); });
  draw.addEventListener("cancel", e => { if (dirty) { e.preventDefault(); ask.textContent = T("Zeichnung verwerfen"); ask.focus(); } });
  draw.addEventListener("close", () => { at.replaceChildren(); frame = null; });
}
