/* Deckblatt je Buch, Adresse #deckblatt-<Buch>.
   Bild und Logo: "" = Standard aus dem Ordner design, "none" = ohne, sonst die id eines hochgeladenen Bilds.
   Ein Release friert die Einstellungen ein und dazu, was sonst aus design käme (Feld look). */
const Covers = {
  current: null,   // id des Buchs, dessen Deckblatt offen ist
  parse: hash => /^deckblatt-(.+)$/.exec(hash)?.[1] || null,
  STANDARD: "einstieg.jpg",
  get: id => { const { rev, ...c } = Store.data.covers[id] || {}; return c; },
  url: (book, v) => /^[0-9a-f]{32}$/.test(v) ? "api/" + Store.picture(book, v) : "",
  design: file => file ? "design/bilder/" + file : ""
};
{
  const $ = id => document.getElementById(id), { esc, bookIcon } = Docs;

  // Alles, was auf dem Deckblatt steht, für Vorschau, Release und PDF
  Covers.of = b => {
    const r = b.release, c = (r ? b.cover : Covers.get(b.id)) || {}, { STANDARD } = Covers, look = r?.look || {}, hide = c.hide || {};
    const pick = (v, frozen, file) => v === "none" ? "" : v ? Covers.url(b.shelf || b.id, v) : frozen ? Covers.url(b.shelf || b.id, frozen) : Covers.design(file);
    const audience = r ? look.audience : b.audience?.name;
    return {
      title: c.title?.trim() || b.title, subtitle: c.subtitle?.trim(), text: c.text?.trim(), level: c.level?.trim(),
      image: pick(c.image, look.image, STANDARD), logo: pick(c.logo, look.logo, look.brand ? "" : MARKE.logo), brand: c.logo === "none" ? "" : look.brand || MARKE.name,
      rows: [
        !hide.release && [T.d("Stand"), r ? `Release ${r.n}, ${T.day(r.at)}` : `Release ${(Versions.releases(b.id).at(-1)?.n || 0) + 1}${T.d(", Datum beim Einfrieren")}`],
        !hide.audience && audience?.trim() && [T.d("Zielgruppe"), audience.trim()],
        c.org?.trim() && [T.d("Organisation"), c.org.trim()], c.contact?.trim() && [T.d("Ansprechpartner"), c.contact.trim()], c.level?.trim() && [T.d("Vertraulichkeit"), c.level.trim()]
      ].filter(Boolean)
    };
  };
  Covers.html = (b, id = "") => {
    const m = Covers.of(b);
    return `<div class="sheet"${T.doc}>${m.image ? `<img class="sheet-pic" src="${esc(m.image)}" alt="">` : '<div class="sheet-pic"></div>'}
      <div class="sheet-body">${m.logo ? `<img class="sheet-logo" src="${esc(m.logo)}" alt="${esc(m.brand)}">` : m.brand ? `<p class="sheet-brand">${esc(m.brand)}</p>` : ""}
        <h1${id && ` id="${id}" tabindex="-1"`}${m.title.length > 45 ? ' class="long"' : ""}>${esc(m.title)}</h1>
        ${m.subtitle ? `<p class="sheet-sub">${esc(m.subtitle)}</p>` : ""}${m.text ? `<p class="sheet-text">${esc(m.text)}</p>` : ""}</div>
      <dl>${m.rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl></div>`;
  };

  // Bild verkleinern oder zuschneiden. ratio = Breite durch Höhe, mittig beschnitten
  const canvas = async (src, width, ratio) => {
    const img = new Image(); img.src = src; await img.decode();
    let w = img.naturalWidth || 600, h = img.naturalHeight || 200, sw = w, sh = h;
    if (ratio) { if (w / h > ratio) sw = h * ratio; else sh = w / ratio; }
    const c = document.createElement("canvas"), scale = Math.min(width / sw, /\.svg$/.test(src) ? 4 : 1);
    c.width = Math.round(sw * scale); c.height = Math.round(sh * scale);
    c.getContext("2d").drawImage(img, (w - sw) / 2, (h - sh) / 2, sw, sh, 0, 0, c.width, c.height);
    return c;
  };
  Covers.canvas = canvas;
  const toBlob = (c, type) => new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error("leer")), type, .85));
  // Hochladen, vorher verkleinert. Auch SVG wird dabei zu PNG, der Server nimmt keins an
  const keep = Covers.keep = async (src, width, type, book = Covers.current) => (await Api.json("POST", Store.url(`/books/${book}/images`), Api.form([["file", await toBlob(await canvas(src, width), type)]]))).id;

  // Titelseite für das PDF, Maße in Punkt auf A4
  Covers.pdf = async (b, ink) => {
    const m = Covers.of(b), data = async (src, w, type, ratio) => { try { return src && (await canvas(src, w, ratio)).toDataURL(type, .85); } catch { return ""; } };
    const [pic, logo] = await Promise.all([data(m.image, 1600, "image/jpeg", 595.28 / 400), data(m.logo, 800, "image/png")]);
    return [
      ...(pic ? [{ image: pic, width: 595.28, height: 400, absolutePosition: { x: 0, y: 0 } }] : []),
      logo ? { image: logo, fit: [200, 34], margin: [0, 380, 0, 14] } : { text: m.brand || " ", fontSize: 12, color: ink("link"), margin: [0, 380, 0, 14] },
      { text: m.title, fontSize: m.title.length > 45 ? 24 : 32, bold: true, lineHeight: 1.1, margin: [0, 0, 0, 8] },
      ...(m.subtitle ? [{ text: m.subtitle, fontSize: 15, margin: [0, 0, 0, 8] }] : []),
      ...(m.text ? [{ text: m.text, margin: [0, 4, 0, 0] }] : []),
      { absolutePosition: { x: 60, y: 776 - m.rows.length * 20 }, layout: "noBorders", table: { widths: [90, 380], body: m.rows.length ? m.rows.map(([k, v]) => [{ text: k, color: ink("muted") }, v]) : [["", ""]] } }
    ];
  };

  // Einstellen
  const FIELDS = [["title", T("Titel"), 120], ["subtitle", T("Untertitel"), 160], ["org", T("Organisation"), 80], ["contact", T("Ansprechpartner"), 80], ["level", T("Vertraulichkeit"), 40], ["text", T("Freier Text"), 400]];
  const LEVELS = ["Öffentlich", "Intern", "Vertraulich", "Streng vertraulich"];
  const book = () => Docs.books().find(b => b.id === Covers.current);
  const put = (change, delay) => Store.put("covers", Covers.current, { ...Store.data.covers[Covers.current], ...change }, delay);
  const choice = (key, name) => `<div class="pick" role="group" aria-label="${name}"><span>${name}</span>
    <button type="button" data-key="${key}" data-set="">${T("Standard")}</button><button type="button" data-key="${key}" data-file>${T("Eigenes hochladen")}</button><button type="button" data-key="${key}" data-set="none">${T("Ohne")}</button></div>`;
  let shown = null, busy = "";
  Covers.draw = () => {
    const b = book();
    if (!b) return;
    const c = Covers.get(b.id) || {}, can = Store.canEdit(b.id);
    if (shown !== b.id) {
      shown = b.id; busy = "";
      $("cover").innerHTML = `<p class="from">${bookIcon(b)}<span></span></p><h1 id="cover-title" tabindex="-1">${T("Deckblatt")}</h1>
        <p class="intro">${T("Steht ganz vorne in jedem Release und im PDF. Leere Felder erscheinen nicht.")}</p>
        <div class="cols"><form id="cover-form" class="user" autocomplete="off">
          ${choice("image", T("Bild"))}${choice("logo", T("Logo oder Name"))}
          ${FIELDS.map(([k, name, max]) => `<label>${name}${k === "text" ? `<textarea data-k="${k}" maxlength="${max}" rows="3"></textarea>` : `<input data-k="${k}" maxlength="${max}"${k === "level" ? ' list="levels"' : ""}>`}</label>`).join("")}
          <datalist id="levels">${LEVELS.map(l => `<option value="${l}">`).join("")}</datalist>
          <label class="tick"><input type="checkbox" data-hide="release"> ${T("Release und Datum zeigen")}</label>
          ${b.audience ? `<label class="tick"><input type="checkbox" data-hide="audience"> ${T("Zielgruppe zeigen")}</label>` : ""}
          <input id="cover-file" type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml" hidden><p id="cover-state" class="state" role="status"></p></form>
        <section class="prompt" id="cover-sheet" aria-label="${T("Vorschau")}"></section></div>`;
    }
    $("cover").querySelector(".from span").textContent = b.title;
    for (const el of $("cover-form").elements) {
      el.disabled = !can || !!busy;
      if (el.dataset.k === "title") el.placeholder = b.title;
      if (el.dataset.k && el !== document.activeElement && el.value !== (c[el.dataset.k] || "")) el.value = c[el.dataset.k] || "";
      if (el.dataset.hide) el.checked = !c.hide?.[el.dataset.hide];
      if (el.dataset.key) { const v = c[el.dataset.key] || ""; el.setAttribute("aria-pressed", "file" in el.dataset ? !!v && v !== "none" : v === el.dataset.set); }
    }
    $("cover-state").textContent = busy || Store.status();
    const html = Covers.html(b), box = $("cover-sheet");
    if (box.dataset.html !== html) { box.innerHTML = html; box.dataset.html = html; }
  };
  $("cover").addEventListener("input", e => { const k = e.target.dataset.k; if (k) { put({ [k]: e.target.value }, 600); Covers.draw(); } });
  $("cover").addEventListener("change", e => {
    const h = e.target.dataset.hide;
    if (h) { put({ hide: { ...Covers.get(Covers.current)?.hide, [h]: !e.target.checked } }); Covers.draw(); }
    if (e.target.id === "cover-file" && e.target.files[0]) upload(e.target.dataset.key, e.target.files[0]);
  });
  $("cover").addEventListener("submit", e => e.preventDefault());
  $("cover").addEventListener("click", e => {
    const { key, set } = e.target.dataset;
    if (!key) return;
    if (set !== undefined) { put({ [key]: set }); Covers.draw(); return; }
    const f = $("cover-file"); f.dataset.key = key; f.value = ""; f.click();
  });
  async function upload(key, file) {
    const id = Covers.current, src = URL.createObjectURL(file);
    busy = T("Bild wird hochgeladen …"); Covers.draw();
    let problem = "";
    try {
      const ref = await keep(src, key === "logo" ? 800 : 1800, key === "logo" || /png|svg/.test(file.type) ? "image/png" : "image/jpeg");
      Store.put("covers", id, { ...Store.data.covers[id], [key]: ref });
    } catch (e) {
      problem = e?.text || T("Dieses Bild konnte nicht übernommen werden. Möglich sind PNG, JPG, WebP und SVG.");
    }
    URL.revokeObjectURL(src);
    busy = ""; Covers.draw();
    if (problem) $("cover-state").textContent = problem;
  }
}
